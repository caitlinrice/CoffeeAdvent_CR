# Coffee Advent 2025: Comprehensive Analysis

## Overview

This analysis examines 21 days of coffee tasting data from the Onyx Coffee Advent Calendar 2025. Two participants (Shervin and Caitlin) tasted each coffee blind and recorded their tasting notes and ratings. These notes were then compared against official Onyx descriptions and Instagram community notes using AI-powered semantic similarity.

**Methodology:**
- Tasting notes extracted using GPT-4o-mini
- Notes converted to 3072-dimensional embeddings using OpenAI's text-embedding-3-large
- Cosine similarity used for semantic matching
- Hungarian algorithm for optimal 1-to-1 note pairing

---

## Correlation Analysis

### Key Correlations (|r| > 0.3)

| Variable Pair | Correlation | Interpretation |
|---------------|-------------|----------------|
| Shervin Rating vs Box Price | **-0.62** | Shervin tends to prefer cheaper coffees |
| Caitlin vs Onyx vs Caitlin vs Instagram | 0.58 | Caitlin's note style is consistent across references |
| Shervin Rating vs Caitlin Rating | 0.47 | Moderate agreement on overall quality |
| Pairwise Agreement vs Caitlin vs Onyx | 0.45 | When they agree, Caitlin matches Onyx better |
| Shervin vs Onyx vs Shervin vs Instagram | 0.42 | Shervin's style also consistent |
| Green Price vs Box Price | 0.38 | Expected price correlation |

### Notable Non-Correlations
- Cup Score shows weak correlation with participant ratings
- Agtron (roast level) shows minimal correlation with preferences
- Day number shows no significant trends (no palate fatigue or learning curve)

---

## Categorical Analysis

### By Process Method

| Process | Count | Shervin Rating | Caitlin Rating | Shervin vs Onyx | Caitlin vs Onyx | Pairwise Agreement |
|---------|-------|----------------|----------------|-----------------|-----------------|-------------------|
| Washed | 11 | 6.82 | 6.27 | 0.253 | 0.345 | 0.465 |
| Natural | 8 | 6.81 | 5.94 | 0.562 | 0.688 | 0.323 |
| Red Honey | 2 | 7.25 | 7.50 | 0.251 | 0.392 | 0.558 |

**Key Findings:**
- **Red Honey** coffees rated highest by both participants
- **Natural** process shows highest similarity to Onyx notes (especially Caitlin at 0.69)
- **Natural** process shows lowest pairwise agreement (0.32) - the funky fruit notes are divisive
- **Washed** coffees: Caitlin wins more often (7-4)

### By Origin Country

| Country | Count | Shervin Rating | Caitlin Rating | Agreement |
|---------|-------|----------------|----------------|-----------|
| Ethiopia | 5 | 6.60 | 7.10 | 0.361 |
| Colombia | 4 | 7.75 | 7.12 | 0.367 |
| Kenya | 3 | 7.00 | 7.00 | **0.683** |
| Uganda | 2 | 5.75 | 5.00 | 0.330 |
| El Salvador | 2 | 6.25 | 6.50 | **0.589** |
| Panama | 1 | **9.00** | 5.50 | **0.120** |
| Guatemala | 1 | 7.00 | 3.00 | 0.430 |

**Key Findings:**
- **Panama** coffee: Biggest rating disparity (Shervin 9.0, Caitlin 5.5) and lowest agreement (0.12)
- **Guatemala** coffee: Another major disagreement (Shervin 7.0, Caitlin 3.0)
- **Kenya** coffees: Highest pairwise agreement (0.68) - both appreciate the bright acidity
- **Colombia** rated consistently high by both participants
- **Uganda** rated lowest by both

### By Filter Type

| Filter | Count | Shervin Rating | Caitlin Rating | Shervin vs Onyx | Caitlin vs Onyx | Agreement |
|--------|-------|----------------|----------------|-----------------|-----------------|-----------|
| Cone | 13 | 7.14 | 6.14 | 0.361 | **0.589** | 0.338 |
| Flat | 11 | 6.55 | 6.40 | 0.381 | 0.361 | **0.509** |

**Key Findings:**
- Shervin prefers cone filter coffees (7.14 vs 6.55)
- Caitlin matches Onyx notes much better with cone filters (0.59 vs 0.36)
- Higher pairwise agreement with flat filter coffees (0.51 vs 0.34)
- **Onyx Winner Distribution:** Caitlin dominates cone (8-3), Shervin edges flat (6-4)

### By Varietal Group

| Varietal | Count | Shervin Rating | Caitlin Rating | Agreement |
|----------|-------|----------------|----------------|-----------|
| Ethiopian Landrace | 5 | 6.60 | 7.10 | 0.361 |
| SL28/34 | 4 | 6.88 | 6.75 | **0.596** |
| Other | 4 | 7.50 | 7.00 | 0.307 |
| Bourbon varieties | 3 | 7.00 | **4.33** | **0.262** |
| Pacamara | 3 | 6.50 | 5.33 | 0.536 |
| Mixed/Field blend | 2 | 6.50 | 6.00 | 0.501 |

**Key Findings:**
- **Bourbon varieties**: Biggest rating gap (Shervin 7.0, Caitlin 4.33) and lowest agreement
- **SL28/34**: Highest agreement (0.60) - Kenyan varietals are well-understood by both
- **Ethiopian Landrace**: Caitlin rates higher (7.1 vs 6.6), also highest Onyx similarity for her (0.73)
- **Pacamara**: Caitlin wins all Onyx comparisons (3-0)

---

## Overall Winner Statistics

### Onyx Similarity Competition

| Metric | Shervin | Caitlin |
|--------|---------|---------|
| Onyx Wins | 9 | 12 |
| Instagram Wins | 11 | 10 |
| Average Onyx Similarity | 0.371 | 0.481 |
| Average Instagram Similarity | 0.372 | 0.387 |
| Average Pairwise Agreement | 0.418 | 0.418 |

**Caitlin is better at matching Onyx's official tasting notes** (12-9 wins, higher average similarity).

### Rating Statistics

| Metric | Shervin | Caitlin |
|--------|---------|---------|
| Mean Rating | 6.86 | 6.26 |
| Std Dev | 0.89 | 1.32 |
| Min | 5.0 | 3.0 |
| Max | 9.0 | 9.0 |
| Median | 7.0 | 6.5 |

**Shervin rates higher on average** but with less variance. Caitlin has a wider range (more extreme highs and lows).

---

## Interesting Observations

### 1. The Price Paradox
Shervin shows a strong negative correlation (-0.62) between rating and box price. He systematically prefers the less expensive coffees in the advent calendar. This could indicate:
- A preference for simpler, more approachable flavor profiles
- The expensive coffees having more "challenging" characteristics
- Random chance (n=21 is small)

### 2. Process Perception Gap
Natural processed coffees show the highest similarity to Onyx notes but the lowest pairwise agreement between Shervin and Caitlin. The funky, fruity characteristics of naturals are easier to identify but harder to agree on quality-wise.

### 3. The Kenya Consensus
Kenyan coffees (SL28/34 varietals) show the highest agreement between participants. The bright, citric acidity profile is distinctive and well-recognized by both tasters.

### 4. Filter Type Asymmetry
Caitlin dramatically outperforms Shervin on cone filter coffees in Onyx similarity (0.59 vs 0.36) but they're nearly equal on flat filter. This suggests different extraction methods may highlight different flavor characteristics that each taster perceives differently.

### 5. The Bourbon Divide
Bourbon variety coffees show the most dramatic disagreement: Shervin rates them 7.0, Caitlin rates them 4.33. This 2.67 point gap is the largest varietal-based difference in the dataset.

---

## Visualizations

The following visualizations are available in the `analysis/` directory:

- `correlation_heatmap.png` - Full correlation matrix of all numerical variables
- `process_analysis.png` - Ratings, similarity, and agreement by process method
- `country_analysis.png` - Analysis by origin country
- `filter_analysis.png` - Analysis by filter type

---

## Data Files

| File | Description |
|------|-------------|
| `daily_scores.csv` | Day-by-day similarity scores and winners |
| `correlation_matrix.csv` | Full correlation matrix |
| `extracted_notes_inspection.csv` | Raw and extracted tasting notes for QA |

---

## Methodology Notes

### Embedding Pipeline
1. Raw tasting notes are passed through GPT-4o-mini with structured output to extract individual flavor descriptors
2. Each descriptor is embedded using text-embedding-3-large (3072 dimensions)
3. Cosine similarity computed between all pairs of descriptors
4. Hungarian algorithm finds optimal 1-to-1 matching to maximize total similarity
5. Final score is mean of matched pair similarities

### Limitations
- Sample size of 21 days limits statistical power
- Single extraction model may introduce systematic bias
- Embedding similarity may not perfectly capture human perception of flavor similarity
- Some coffees missing Instagram notes

---

*Analysis generated January 2025*
*Data source: Onyx Coffee Lab Advent Calendar 2025*
