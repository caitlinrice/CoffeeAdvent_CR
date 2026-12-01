"""Tasting-note extraction (OpenAI or Claude) and embeddings (OpenAI), all cached via api_cache.

The file name is historical; it now also handles Claude models. Which extraction model is used
is set by config.EXTRACTION_MODEL (any model id starting with "claude-" goes to Anthropic).
"""
import os
from typing import List

from dotenv import load_dotenv
from pydantic import BaseModel

import api_cache
import config

load_dotenv()

SYSTEM_PROMPT = (
    "Extract the main scents or tasting notes or flavor descriptors from the following message. "
    "Strictly avoid adding smells or flavors that are not clearly present in the original. "
    "For example, for 'Got some white floral, jasmine early on and then some serious lemon acidity "
    "as it cooled, maybe a little white peach' you should return 'floral, jasmine, lemon acidity, "
    "white peach'. If the message is completely abstract like 'tastes like mowing the lawn', "
    "you should return something like 'grassy, fresh, loud'. Use your artistic license here but do "
    "not produce any notes or descriptors that can't be reasonably extracted from the message. "
    "Leave out overall judgments of quality or balance (e.g. 'harmonious', 'well balanced', "
    "'developed', 'interesting', 'indistinct'), bare intensity words ('faint', 'strong'), and comments "
    "about brewing or extraction ('underextracted'). Keep mouthfeel and acidity descriptors such as "
    "'silky', 'juicy', 'tart' or 'bright acidity', because those are tasting notes."
)


class CoffeeTasting(BaseModel):
    notes: List[str]


_openai_client = None
_anthropic_client = None


def _openai():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


def _anthropic():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic
        _anthropic_client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    return _anthropic_client


def _extract_openai(message, model):
    response = _openai().chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        response_format=CoffeeTasting,
    )
    usage = response.usage
    return {
        "notes": response.choices[0].message.parsed.notes,
        "served_by": response.model,
        "input_tokens": usage.prompt_tokens,
        "output_tokens": usage.completion_tokens,
    }


def _extract_claude(message, model):
    kwargs = dict(
        model=model,
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": message}],
        output_config={
            "effort": config.EXTRACTION_EFFORT,
            "format": {
                "type": "json_schema",
                "schema": {
                    "type": "object",
                    "properties": {"notes": {"type": "array", "items": {"type": "string"}}},
                    "required": ["notes"],
                    "additionalProperties": False,
                },
            },
        },
    )
    client = _anthropic()
    if model.startswith("claude-opus") or model.startswith("claude-sonnet"):
        # Server-side refusal fallback (not available for Haiku). The serving model is recorded
        # in the cache, so a fallback is visible rather than silently mixed into the scores.
        response = client.beta.messages.create(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    else:
        response = client.messages.create(**kwargs)

    if response.stop_reason == "refusal":
        raise RuntimeError(f"{model} refused to extract notes for: {message[:80]!r}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError(f"{model} hit max_tokens extracting: {message[:80]!r}")
    text = next(b.text for b in response.content if b.type == "text")
    return {
        "notes": CoffeeTasting.model_validate_json(text).notes,
        "served_by": response.model,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }


def extract_tasting_notes_detailed(message, model=None):
    """Extract descriptors from free text. Returns a dict with notes, served_by and token usage.
    Cached on (model, effort, prompt, message), so repeat calls are free and identical."""
    model = model or config.EXTRACTION_MODEL
    if message == "":
        return {"notes": [""], "served_by": None, "input_tokens": 0, "output_tokens": 0}
    is_claude = model.startswith("claude-")
    effort = config.EXTRACTION_EFFORT if is_claude else None
    key = api_cache.make_key(model, effort, SYSTEM_PROMPT, message)
    compute = (lambda: _extract_claude(message, model)) if is_claude else (lambda: _extract_openai(message, model))
    return api_cache.cached("extract", key, compute)


def extract_tasting_notes(message, model=None):
    """Backwards-compatible wrapper: returns an object with a .notes list."""
    return CoffeeTasting(notes=extract_tasting_notes_detailed(message, model)["notes"])


def get_embeddings(notes, model=None):
    """Embed a list of descriptors (lower-cased). Cached per (model, text); misses are sent
    to the API in one batched request."""
    model = model or config.EMBEDDING_MODEL
    texts = [n.lower() for n in notes]
    keys = [api_cache.make_key(model, t) for t in texts]
    results = [api_cache.get("embed", k) for k in keys]

    missing = sorted({t for t, r in zip(texts, results) if r is None})
    if missing:
        fresh = {}
        for start in range(0, len(missing), 512):
            batch = missing[start:start + 512]
            response = _openai().embeddings.create(model=model, input=batch)
            for text, item in zip(batch, response.data):
                fresh[text] = item.embedding
        for text, emb in fresh.items():
            api_cache.put("embed", api_cache.make_key(model, text), emb)
        results = [r if r is not None else fresh[t] for t, r in zip(texts, results)]
    return results


if __name__ == '__main__':
    import sys
    text = " ".join(sys.argv[1:]) or "Got some white floral, jasmine early on and then lemon acidity, maybe white peach"
    print(extract_tasting_notes_detailed(text))
