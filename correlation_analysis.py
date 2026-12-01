"""
Correlation analysis of all numerical variables in the coffee tasting data.
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

def load_and_prepare_data():
    """Load CSV data and merge with similarity scores."""

    # Load main CSV
    df = pd.read_csv('./data/onyx_advent_2025.csv')

    # Filter to valid days only (1-21)
    df = df[df['Day'].apply(lambda x: str(x).isdigit())].copy()
    df['day'] = df['Day'].astype(int)

    # Clean price columns (remove $ and convert to float)
    df['box_price'] = df['onyx_box_price'].str.replace('$', '', regex=False).astype(float)
    df['green_price'] = df['onyx_green_price'].str.replace('$', '', regex=False).astype(float)

    # Load similarity scores
    scores_df = pd.read_csv('./analysis/daily_scores.csv')

    # Merge
    merged = df.merge(scores_df, on='day', how='left')

    return merged

def compute_correlation_matrix(df):
    """Compute correlation matrix for all numerical variables."""

    # Handle column name conflicts from merge (ratings appear twice)
    if 'shervin_rating_x' in df.columns:
        df['shervin_rating'] = df['shervin_rating_x']
    if 'caitlin_rating_x' in df.columns:
        df['caitlin_rating'] = df['caitlin_rating_x']

    # Select numerical columns of interest
    numerical_cols = [
        'day',
        'shervin_rating', 'caitlin_rating',
        'grind_size_µm', 'cup_score', 'agtron',
        'box_price', 'green_price',
        'shervin_vs_onyx', 'caitlin_vs_onyx',
        'shervin_vs_instagram', 'caitlin_vs_instagram',
        'pairwise_agreement'
    ]

    # Filter to columns that exist
    available_cols = [c for c in numerical_cols if c in df.columns]

    # Create subset with only numerical data
    num_df = df[available_cols].copy()

    # Compute correlation matrix
    corr_matrix = num_df.corr()

    return corr_matrix, num_df

def create_correlation_heatmap(corr_matrix, output_path='./analysis/correlation_heatmap.png'):
    """Create and save correlation heatmap."""

    # Rename columns for better readability
    rename_map = {
        'shervin_rating': 'Shervin Rating',
        'caitlin_rating': 'Caitlin Rating',
        'grind_size_µm': 'Grind Size',
        'cup_score': 'Cup Score',
        'agtron': 'Agtron',
        'box_price': 'Box Price',
        'green_price': 'Green Price',
        'shervin_vs_onyx': 'Shervin vs Onyx',
        'caitlin_vs_onyx': 'Caitlin vs Onyx',
        'shervin_vs_instagram': 'Shervin vs IG',
        'caitlin_vs_instagram': 'Caitlin vs IG',
        'pairwise_agreement': 'Pairwise Agreement',
        'day': 'Day'
    }

    corr_renamed = corr_matrix.rename(index=rename_map, columns=rename_map)

    # Create figure
    fig, ax = plt.subplots(figsize=(14, 12))

    # Create heatmap
    mask = np.triu(np.ones_like(corr_renamed, dtype=bool), k=1)  # Upper triangle mask
    sns.heatmap(
        corr_renamed,
        mask=mask,
        annot=True,
        fmt='.2f',
        cmap='RdBu_r',
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=0.5,
        cbar_kws={'shrink': 0.8, 'label': 'Correlation'},
        ax=ax
    )

    ax.set_title('Coffee Advent 2025: Correlation Matrix\n(Ratings, Prices, Scores, Similarity)', fontsize=14, fontweight='bold')
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()

    # Save
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()

    print(f"Saved heatmap to {output_path}")

def print_interesting_correlations(corr_matrix, threshold=0.3):
    """Print correlations above a threshold."""

    print("\n" + "="*80)
    print(f"INTERESTING CORRELATIONS (|r| > {threshold})")
    print("="*80)

    # Get pairs with high correlation
    pairs = []
    for i in range(len(corr_matrix.columns)):
        for j in range(i+1, len(corr_matrix.columns)):
            col1 = corr_matrix.columns[i]
            col2 = corr_matrix.columns[j]
            corr = corr_matrix.iloc[i, j]
            if abs(corr) > threshold and not np.isnan(corr):
                pairs.append((col1, col2, corr))

    # Sort by absolute correlation
    pairs.sort(key=lambda x: abs(x[2]), reverse=True)

    for col1, col2, corr in pairs:
        direction = "positive" if corr > 0 else "negative"
        print(f"{col1} vs {col2}: r = {corr:.3f} ({direction})")

def main():
    print("Loading and preparing data...")
    df = load_and_prepare_data()

    print(f"Loaded {len(df)} days of data")
    print(f"Columns: {list(df.columns)}")

    print("\nComputing correlation matrix...")
    corr_matrix, num_df = compute_correlation_matrix(df)

    # Save correlation matrix to CSV
    corr_matrix.to_csv('./analysis/correlation_matrix.csv')
    print("Saved correlation matrix to ./analysis/correlation_matrix.csv")

    # Print the full matrix
    print("\n" + "="*80)
    print("FULL CORRELATION MATRIX")
    print("="*80)
    print(corr_matrix.round(3).to_string())

    # Print interesting correlations
    print_interesting_correlations(corr_matrix, threshold=0.3)

    # Create heatmap
    print("\nCreating correlation heatmap...")
    create_correlation_heatmap(corr_matrix)

    # Summary statistics
    print("\n" + "="*80)
    print("SUMMARY STATISTICS")
    print("="*80)
    print(num_df.describe().round(3).to_string())

if __name__ == '__main__':
    main()
