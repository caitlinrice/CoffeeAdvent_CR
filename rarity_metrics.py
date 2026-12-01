from openai_stuff import get_embeddings, extract_tasting_notes
import os
import numpy as np
import requests

import api_cache
from typing import List, Tuple, Any


level_1 = ["Floral", "Fruity", "Sour", "Fermented", "Green", "Vegetative", "Other", "Roasted", "Spices", "Nutty", "Cocoa", "Sweet"]
level_2 = [
    "Black Tea", "Floral", "Berry", "Dried Fruit", "Other Fruit", "Citrus Fruit",
    "Sour", "Alcohol", "Fermented", "Olive Oil", "Raw", "Green", "Vegetative", "Beany",
    "Papery", "Musty", "Chemical", "Pipe Tobacco", "Tobacco", "Burnt", "Cereal",
    "Pungent", "Pepper", "Brown Spice", "Nutty", "Cocoa", "Brown Sugar", "Vanilla",
    "Vanillin", "Overall Sweet", "Sweet Aromatics"]
level_3 = [
    "Chamomile", "Rose", "Jasmine",
    "Blackberry", "Raspberry", "Blueberry", "Strawberry",
    "Raisin", "Prune",
    "Coconut", "Cherry", "Pomegranate", "Pineapple", "Grape", "Apple", "Peach", "Pear",
    "Grapefruit", "Orange", "Lemon", "Lime",
    "Sour Aromatics", "Acetic Acid", "Butyric Acid", "Isovaleric Acid", "Citric Acid", "Malic Acid",
    "Winey", "Whiskey", "Fermented", "Overripe",
    "Under-ripe", "Peapod", "Fresh", "Dark Green", "Vegetative", "Hay-like", "Herb-like",
    "Stale", "Cardboard", "Papery", "Woody", "Moldy", "Damp", "Musty", "Dusty", "Earthy",
    "Animalic", "Meaty", "Brothy", "Phenolic",
    "Bitter", "Salty", "Medicinal", "Petroleum", "Skunky", "Rubber",
    "Acrid", "Ashy", "Smoky", "Brown", "Roast", "Grain", "Malt",
    "Anise", "Nutmeg", "Cinnamon", "Clove",
    "Peanuts", "Hazelnut", "Almond",
    "Chocolate", "Dark Chocolate",
    "Molasses", "Maple Syrup", "Caramelized", "Honey"]
flavor_wheel_terms = level_1 + level_2 + level_3

def _fetch_ngram_frequency(phrase: str) -> float:
    """Relative frequency of a phrase from api.ngrams.dev (1e-10 if not found)."""
    response = requests.get("https://api.ngrams.dev/eng/search",
                            params={"query": phrase, "flags": "cr", "limit": 1}, timeout=20)
    response.raise_for_status()
    data = response.json()
    return data["ngrams"][0]["relTotalMatchCount"] if data["ngrams"] else 1e-10


def get_ngram_frequency(phrase: str) -> float:
    """N-gram frequency, cached on disk (api_cache) so the live API is only hit once per phrase.
    Network errors fall back to 1e-10 and are not cached, so they get retried next run."""
    key = api_cache.make_key(phrase)
    hit = api_cache.get("ngram", key)
    if hit is not None:
        return hit
    try:
        freq = _fetch_ngram_frequency(phrase)
    except Exception as e:
        print(f"Error getting frequency for '{phrase}': {str(e)}")
        return 1e-10
    api_cache.put("ngram", key, freq)
    return freq

def compute_frequency_rarity(phrase: str) -> float:
    """Convert ngram frequency to rarity score"""
    freq = get_ngram_frequency(phrase)
    return 1 / (np.log(freq + 1e-10) + 0.1)

def get_flavor_wheel_embeddings(filename='./data/flavor_wheel_embeddings.npz'):
    if os.path.exists(filename):
        terms, embeddings = load_flavor_wheel_embeddings(filename)
    else:
        embeddings = get_embeddings(flavor_wheel_terms)
        np.savez_compressed(filename, terms=flavor_wheel_terms, embeddings=embeddings)
    return flavor_wheel_terms, embeddings

def load_flavor_wheel_embeddings(filename='./data/flavor_wheel_embeddings.npz'):
    data = np.load(filename, allow_pickle=True)
    terms = data['terms']
    embeddings = data['embeddings']
    return terms, embeddings

def cosine_similarity(vec1, vec2):
    vec1 = np.array(vec1)
    vec2 = np.array(vec2)
    if np.linalg.norm(vec1) == 0 or np.linalg.norm(vec2) == 0:
        return 0.0
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))

def compute_min_distances(note_embeddings, wheel_embeddings, return_indices=False, metric='cosine'):
    min_distances = []
    min_indices = []
    for note_emb in note_embeddings:
        if metric == 'L2':
            distances = [np.linalg.norm(np.array(note_emb) - np.array(wheel_emb)) for wheel_emb in wheel_embeddings]
        elif metric == 'L1':
            distances = [np.linalg.norm(np.array(note_emb) - np.array(wheel_emb), 1) for wheel_emb in wheel_embeddings]
        else: # default to cosine (technically 1 - cosine)
            distances = [1 - cosine_similarity(note_emb, wheel_emb) for wheel_emb in wheel_embeddings]
        min_distance = min(distances)
        min_index = distances.index(min_distance)
        min_distances.append(min_distance)
        min_indices.append(min_index)
    if return_indices:
        return min_distances, min_indices
    else:
        return min_distances

def compute_weights(min_distances, scaling_const=1):
    # exponential scaling
    scaled_weights = np.array([np.exp(distance/scaling_const) for distance in min_distances])/np.exp(0)
    return scaled_weights

def get_rarity_scores(participants_notes, note_embeddings, semantic_weight=0.5, frequency_weight=0.5, print_info=False):
    #Compute combined rarity scores using both semantic distance and ngram frequency
    # Normalize weights
    total = semantic_weight + frequency_weight
    semantic_weight = semantic_weight / total
    frequency_weight = frequency_weight / total
    
    # Get semantic rarity scores
    min_distances, min_indices = compute_min_distances(note_embeddings, flavor_wheel_embeddings,
                                                     return_indices=True)
    closest_wheel_terms = [flavor_wheel_terms[index] for index in min_indices]
    semantic_scores = compute_weights(min_distances)
    
    # Get frequency-based rarity scores
    frequency_scores = [compute_frequency_rarity(note) for note in participants_notes]
    
    # Combine scores
    combined_scores = [
        semantic_weight * sem_score + frequency_weight * freq_score
        for sem_score, freq_score in zip(semantic_scores, frequency_scores)
    ]
    
    if print_info:
        for note, wheel_term, distance, sem_score, freq_score, combined in zip(
            participants_notes, closest_wheel_terms, min_distances, 
            semantic_scores, frequency_scores, combined_scores
        ):
            print(f"\nParticipant note: '{note}'")
            print(f"Closest flavor wheel term: '{wheel_term}'")
            print(f"Semantic distance: {distance:.4f}")
            print(f"Semantic rarity score: {sem_score:.4f}")
            print(f"Frequency rarity score: {freq_score:.4f}")
            print(f"Combined rarity score: {combined:.4f}")
    
    return [combined_scores, closest_wheel_terms, min_distances]

# Initialize global variables
flavor_wheel_terms, flavor_wheel_embeddings = get_flavor_wheel_embeddings()


def do_demo(word_list=['chocolate', 'fruity', 'chamomile', 'musty', 'blue gatorade', 'cat litter']):
    emb = get_embeddings(word_list)
    get_rarity_scores(word_list, emb, semantic_weight=0.5, frequency_weight=0.5, print_info=True)

def rank_rarity_all():
    """from daily_notes import get_manual_notes

    all_notes_raw = get_manual_notes() # raw dictionary of all days

    big_text_notes_list = []
    for day in all_notes_raw.keys():
        for person, raw_note in all_notes_raw[day].items():
            notes_lst = extract_tasting_notes(raw_note).notes # string list
            big_text_notes_list.extend(notes_lst)

    with open('./data/our_tasting_notes.txt', 'w') as f:
        for note in big_text_notes_list:
            f.write(note + '\n')"""

    #our_notes = open('./data/our_tasting_notes.txt','r').read().split('\n')

    #emb_lst = get_embeddings(our_notes)

    #np.savez_compressed("./data/our_tasting_notes_embeddings.npz", terms=our_notes, embeddings=emb_lst)

    data = np.load("./data/our_tasting_notes_embeddings.npz", allow_pickle=True)
    our_notes = data['terms']
    emb_lst = data['embeddings']

    scores, _, _ = get_rarity_scores(our_notes, emb_lst)

    for i, (sc, note) in enumerate(sorted(zip(scores, our_notes), reverse=True)):
        print(f"{i:02d}: {note} -- {sc:.4f}")

if __name__ == '__main__':
    rank_rarity_all()
    #do_demo()