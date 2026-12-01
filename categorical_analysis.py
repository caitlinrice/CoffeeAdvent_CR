"""
Categorical variable analysis for Coffee Advent 2025.
Analyzes how process, origin, filter type, and varietal affect scores and ratings.
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

def load_data():
    """Load and merge all data."""
    # Load main CSV
    df = pd.read_csv('./data/onyx_advent_2025.csv')

    # Filter to valid days only (1-21)
    df = df[df['Day'].apply(lambda x: str(x).isdigit())].copy()
    df['day'] = df['Day'].astype(int)

    # Clean price columns
    df['box_price'] = df['onyx_box_price'].str.replace('$', '', regex=False).astype(float)
    df['green_price'] = df['onyx_green_price'].str.replace('$', '', regex=False).astype(float)

    # Load similarity scores
    scores_df = pd.read_csv('./analysis/daily_scores.csv')

    # Merge
    merged = df.merge(scores_df, on='day', how='left')

    # Fix rating columns
    if 'shervin_rating_x' in merged.columns:
        merged['shervin_rating'] = merged['shervin_rating_x']
    if 'caitlin_rating_x' in merged.columns:
        merged['caitlin_rating'] = merged['caitlin_rating_x']

    # Create derived categorical variables
    # Extract country from origin
    merged['country'] = merged['origin'].apply(lambda x: x.split(',')[-1].strip() if pd.notna(x) else None)

    # Simplify varietal
    def simplify_varietal(v):
        if pd.isna(v):
            return None
        v = str(v).lower()
        if 'landrace' in v:
            return 'Ethiopian Landrace'
        elif 'sl28' in v or 'sl34' in v:
            return 'SL28/34'
        elif 'pacamara' in v:
            return 'Pacamara'
        elif 'bourbon' in v:
            return 'Bourbon varieties'
        elif 'mixed' in v or 'field' in v:
            return 'Mixed/Field blend'
        else:
            return 'Other'

    merged['varietal_group'] = merged['varietal'].apply(simplify_varietal)

    return merged

def analyze_by_category(df, category_col, title):
    """Analyze scores and ratings by a categorical variable."""

    print(f"\n{'='*80}")
    print(f"ANALYSIS BY {title.upper()}")
    print(f"{'='*80}")

    # Group by category
    metrics = ['shervin_rating', 'caitlin_rating', 'shervin_vs_onyx', 'caitlin_vs_onyx',
               'shervin_vs_instagram', 'caitlin_vs_instagram', 'pairwise_agreement']

    # Filter to rows with valid category
    df_valid = df[df[category_col].notna()].copy()

    # Compute means by category
    grouped = df_valid.groupby(category_col)[metrics].agg(['mean', 'count', 'std'])

    print(f"\nSample sizes by {title}:")
    counts = df_valid[category_col].value_counts()
    print(counts)

    print(f"\nMean Ratings by {title}:")
    rating_means = df_valid.groupby(category_col)[['shervin_rating', 'caitlin_rating']].mean().round(2)
    print(rating_means)

    print(f"\nMean Similarity to Onyx by {title}:")
    onyx_means = df_valid.groupby(category_col)[['shervin_vs_onyx', 'caitlin_vs_onyx']].mean().round(3)
    print(onyx_means)

    print(f"\nMean Similarity to Instagram by {title}:")
    ig_means = df_valid.groupby(category_col)[['shervin_vs_instagram', 'caitlin_vs_instagram']].mean().round(3)
    print(ig_means)

    print(f"\nMean Pairwise Agreement by {title}:")
    pairwise_means = df_valid.groupby(category_col)['pairwise_agreement'].mean().round(3)
    print(pairwise_means)

    # Winner analysis
    print(f"\nOnyx Winner Distribution by {title}:")
    winner_counts = df_valid.groupby([category_col, 'onyx_winner']).size().unstack(fill_value=0)
    print(winner_counts)

    return grouped

def create_process_visualization(df, output_path='./analysis/process_analysis.png'):
    """Create visualization for process analysis."""

    df_valid = df[df['process'].notna()].copy()

    fig, axes = plt.subplots(2, 2, figsize=(14, 12))

    # 1. Ratings by Process
    ax1 = axes[0, 0]
    rating_data = df_valid.melt(
        id_vars=['process'],
        value_vars=['shervin_rating', 'caitlin_rating'],
        var_name='Participant',
        value_name='Rating'
    )
    rating_data['Participant'] = rating_data['Participant'].map({
        'shervin_rating': 'Shervin',
        'caitlin_rating': 'Caitlin'
    })
    sns.boxplot(data=rating_data, x='process', y='Rating', hue='Participant', ax=ax1)
    ax1.set_title('Ratings by Process Method', fontweight='bold')
    ax1.set_xlabel('Process')
    ax1.set_ylabel('Rating')

    # 2. Similarity to Onyx by Process
    ax2 = axes[0, 1]
    onyx_data = df_valid.melt(
        id_vars=['process'],
        value_vars=['shervin_vs_onyx', 'caitlin_vs_onyx'],
        var_name='Participant',
        value_name='Similarity'
    )
    onyx_data['Participant'] = onyx_data['Participant'].map({
        'shervin_vs_onyx': 'Shervin',
        'caitlin_vs_onyx': 'Caitlin'
    })
    sns.barplot(data=onyx_data, x='process', y='Similarity', hue='Participant', ax=ax2, ci='sd')
    ax2.set_title('Similarity to Onyx Notes by Process', fontweight='bold')
    ax2.set_xlabel('Process')
    ax2.set_ylabel('Similarity Score')

    # 3. Pairwise Agreement by Process
    ax3 = axes[1, 0]
    sns.barplot(data=df_valid, x='process', y='pairwise_agreement', ax=ax3, ci='sd', color='steelblue')
    ax3.set_title('Shervin-Caitlin Agreement by Process', fontweight='bold')
    ax3.set_xlabel('Process')
    ax3.set_ylabel('Pairwise Agreement')

    # 4. Winner counts by Process
    ax4 = axes[1, 1]
    winner_data = df_valid.groupby(['process', 'onyx_winner']).size().unstack(fill_value=0)
    winner_data.plot(kind='bar', ax=ax4, color=['coral', 'steelblue'])
    ax4.set_title('Onyx Winner by Process Method', fontweight='bold')
    ax4.set_xlabel('Process')
    ax4.set_ylabel('Count')
    ax4.legend(title='Winner')
    ax4.set_xticklabels(ax4.get_xticklabels(), rotation=0)

    plt.suptitle('Coffee Advent 2025: Analysis by Process Method', fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved process visualization to {output_path}")

def create_country_visualization(df, output_path='./analysis/country_analysis.png'):
    """Create visualization for country/origin analysis."""

    df_valid = df[df['country'].notna()].copy()

    # Only include countries with at least 2 samples
    country_counts = df_valid['country'].value_counts()
    valid_countries = country_counts[country_counts >= 2].index
    df_filtered = df_valid[df_valid['country'].isin(valid_countries)]

    fig, axes = plt.subplots(2, 2, figsize=(14, 12))

    # 1. Ratings by Country
    ax1 = axes[0, 0]
    rating_data = df_filtered.melt(
        id_vars=['country'],
        value_vars=['shervin_rating', 'caitlin_rating'],
        var_name='Participant',
        value_name='Rating'
    )
    rating_data['Participant'] = rating_data['Participant'].map({
        'shervin_rating': 'Shervin',
        'caitlin_rating': 'Caitlin'
    })
    sns.barplot(data=rating_data, x='country', y='Rating', hue='Participant', ax=ax1, ci='sd')
    ax1.set_title('Ratings by Country', fontweight='bold')
    ax1.set_xlabel('Country')
    ax1.set_ylabel('Rating')
    ax1.tick_params(axis='x', rotation=45)

    # 2. Similarity to Onyx by Country
    ax2 = axes[0, 1]
    onyx_data = df_filtered.melt(
        id_vars=['country'],
        value_vars=['shervin_vs_onyx', 'caitlin_vs_onyx'],
        var_name='Participant',
        value_name='Similarity'
    )
    onyx_data['Participant'] = onyx_data['Participant'].map({
        'shervin_vs_onyx': 'Shervin',
        'caitlin_vs_onyx': 'Caitlin'
    })
    sns.barplot(data=onyx_data, x='country', y='Similarity', hue='Participant', ax=ax2, ci='sd')
    ax2.set_title('Similarity to Onyx by Country', fontweight='bold')
    ax2.set_xlabel('Country')
    ax2.set_ylabel('Similarity Score')
    ax2.tick_params(axis='x', rotation=45)

    # 3. Sample count by country
    ax3 = axes[1, 0]
    all_countries = df_valid['country'].value_counts()
    all_countries.plot(kind='bar', ax=ax3, color='steelblue')
    ax3.set_title('Number of Coffees by Country', fontweight='bold')
    ax3.set_xlabel('Country')
    ax3.set_ylabel('Count')
    ax3.tick_params(axis='x', rotation=45)

    # 4. Average scores by country (all countries)
    ax4 = axes[1, 1]
    avg_scores = df_valid.groupby('country')[['shervin_vs_onyx', 'caitlin_vs_onyx']].mean()
    avg_scores['Total'] = avg_scores.sum(axis=1)
    avg_scores = avg_scores.sort_values('Total', ascending=True)
    avg_scores[['shervin_vs_onyx', 'caitlin_vs_onyx']].plot(kind='barh', ax=ax4)
    ax4.set_title('Average Similarity Score by Country', fontweight='bold')
    ax4.set_xlabel('Average Similarity Score')
    ax4.set_ylabel('Country')
    ax4.legend(['Shervin', 'Caitlin'])

    plt.suptitle('Coffee Advent 2025: Analysis by Origin Country', fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved country visualization to {output_path}")

def create_filter_visualization(df, output_path='./analysis/filter_analysis.png'):
    """Create visualization for filter type analysis."""

    df_valid = df[df['Filter type'].notna()].copy()

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    # 1. Ratings by Filter Type
    ax1 = axes[0]
    rating_data = df_valid.melt(
        id_vars=['Filter type'],
        value_vars=['shervin_rating', 'caitlin_rating'],
        var_name='Participant',
        value_name='Rating'
    )
    rating_data['Participant'] = rating_data['Participant'].map({
        'shervin_rating': 'Shervin',
        'caitlin_rating': 'Caitlin'
    })
    sns.boxplot(data=rating_data, x='Filter type', y='Rating', hue='Participant', ax=ax1)
    ax1.set_title('Ratings by Filter Type', fontweight='bold')

    # 2. Similarity by Filter Type
    ax2 = axes[1]
    sim_data = df_valid.melt(
        id_vars=['Filter type'],
        value_vars=['shervin_vs_onyx', 'caitlin_vs_onyx'],
        var_name='Participant',
        value_name='Similarity'
    )
    sim_data['Participant'] = sim_data['Participant'].map({
        'shervin_vs_onyx': 'Shervin',
        'caitlin_vs_onyx': 'Caitlin'
    })
    sns.barplot(data=sim_data, x='Filter type', y='Similarity', hue='Participant', ax=ax2, ci='sd')
    ax2.set_title('Similarity to Onyx by Filter Type', fontweight='bold')

    # 3. Pairwise Agreement by Filter Type
    ax3 = axes[2]
    sns.boxplot(data=df_valid, x='Filter type', y='pairwise_agreement', ax=ax3, color='steelblue')
    ax3.set_title('Agreement by Filter Type', fontweight='bold')

    plt.suptitle('Coffee Advent 2025: Analysis by Filter Type', fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved filter visualization to {output_path}")

def main():
    print("Loading data...")
    df = load_data()
    print(f"Loaded {len(df)} days of data")

    # Analyze by process
    analyze_by_category(df, 'process', 'Process Method')

    # Analyze by country
    analyze_by_category(df, 'country', 'Country')

    # Analyze by filter type
    analyze_by_category(df, 'Filter type', 'Filter Type')

    # Analyze by varietal group
    analyze_by_category(df, 'varietal_group', 'Varietal Group')

    # Create visualizations
    print("\nCreating visualizations...")
    create_process_visualization(df)
    create_country_visualization(df)
    create_filter_visualization(df)

    print("\nDone! Check ./analysis/ for output files.")

if __name__ == '__main__':
    main()
