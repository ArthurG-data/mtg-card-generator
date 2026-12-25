# MTG Card Generator 🎴

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**AI-powered Magic: The Gathering creature card generator using statistical models trained on recent sets.**

Analyzes power/toughness distributions, keyword costs, and ability values to create balanced cards across all rarities and mana costs.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [Project Structure](#project-structure)
- [Usage](#usage)
- [Methodology](#methodology)
- [Models](#models)
- [Analysis Notebooks](#analysis-notebooks)
- [Contributing](#contributing)
- [License](#license)

---

## 🎯 Overview

This project applies statistical analysis and machine learning to understand the "economics" of Magic: The Gathering card design. By analyzing thousands of creature cards from recent sets, we build models that can:

1. **Predict balanced Power/Toughness** for any combination of CMC, rarity, and color
2. **Quantify keyword costs** - how many stat points does Flying cost? Trample? Deathtouch?
3. **Value abilities** - what's the stat cost of an ETB draw effect vs. a dies trigger?
4. **Generate complete card sets** with realistic rarity distributions and power levels

The core insight is that MTG designers follow consistent "budgeting" rules:

```
Stat Budget = Baseline(CMC, Rarity) - Keyword_Costs - Ability_Costs + Drawback_Bonuses
```

---

## ✨ Features

### 🔬 Statistical Analysis
- **Vanilla baseline calculation** - Pure creatures with no abilities as reference points
- **Median-based cost estimation** - Robust to outliers, interpretable as P+T points
- **Multi-keyword additivity testing** - Validates that keyword costs sum linearly
- **CMC binning** - Groups mana costs (0, 1, 2, 3, 4, 5, 6, 7+) for analysis

### 🏷️ Keyword Cost Model
Estimates stat costs for common keywords:
- **Flying** - ~1.0 stat point cost
- **Vigilance** - ~0.5 stat point cost  
- **Trample** - ~0.0 stat point cost (often on already-large creatures)
- **Defender** - Negative cost (adds stats as compensation)
- And 15+ more keywords...

### 🎭 Ability Classification
Regex-based extraction of:
- **Effects**: Card draw, removal, bounce, ramp, tokens, lifegain, etc.
- **Triggers**: ETB, dies, attack, damage dealt, upkeep, end step
- **Costs**: Tap, mana, sacrifice, discard, life payment

### 🎲 Card Generation Pipeline
- Sample complete sets with proper rarity distribution
- Generate creature stats based on trained models
- Validate generated cards against baseline distributions

---

## 🚀 Installation

### Prerequisites
- Python 3.11+
- PostgreSQL database with MTG card data (via Scryfall import)

### Setup

```bash
# Clone the repository
git clone https://github.com/ArthurG-data/mtg-card-generator.git
cd mtg-card-generator

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate
# Activate (Linux/Mac)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure database connection
cp .env.example .env
chmod 600 .env
```

Set the five database values in the ignored `.env` file before starting Jupyter
from the repository root. Use a read-only account with access to the card data.
Keep its password out of notebooks and saved outputs. Environment variables
take precedence over `.env`. Restart the kernel after changing the file.

### Dependencies

```txt
pandas>=2.0.0
numpy>=1.24.0
matplotlib>=3.7.0
seaborn>=0.12.0
scikit-learn>=1.3.0
psycopg2-binary>=2.9.0
python-dotenv>=1.0.0
```

---

## 📁 Project Structure

```
mtg-card-generator/
├── analysis/                    # Visualization and analysis tools
│   ├── comparison_plot.py       # Model vs actual comparison charts
│   └── distribution_analysis.py # Stat distribution visualizations
│
├── data/                        # Data access layer
│   ├── database.py              # PostgreSQL connection handling
│   ├── data_loader.py           # Query functions for card data
│   └── card_select_queries.py   # SQL query definitions
│
├── generation/                  # Card generation pipeline
│   ├── set_generator.py         # Full set generation with rarity
│   ├── card_sampler.py          # Individual card sampling
│   ├── stats_sampler.py         # Power/Toughness sampling
│   └── validators.py            # Generated card validation
│
├── models/                      # Statistical models
│   ├── stats_model.py           # P+T distribution model
│   ├── cmc_model.py             # Mana cost distribution
│   ├── rarity_model.py          # Rarity distribution modeling
│   ├── type_model.py            # Card type modeling
│   ├── keywords_models.py       # Keyword probability models
│   ├── model_utils.py           # Save/load utilities
│   └── saved/                   # Serialized model files
│
├── mtg_dataclasses/             # Data structures
│   ├── card_models.py           # Card dataclass definitions
│   └── set_requests.py          # Set generation parameters
│
├── notebooks/                   # Jupyter notebooks
│   └── mtg_power_level_analysis.ipynb  # Main analysis notebook
│
├── pipelines/                   # End-to-end workflows
│   └── MTGCardAnalysisReport.py # Full analysis pipeline
│
├── utils/                       # Utility functions
│   ├── card_preprocessing.py    # Data cleaning and prep
│   ├── constants.py             # Global constants
│   ├── data_pipeline.py         # ETL utilities
│   └── feature_extraction_utils.py  # Keyword/ability parsing
│
├── .env.example                 # Environment template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 💻 Usage

### Quick Start: Load Pre-trained Models

```python
from models.model_utils import load_model_from_disk
import pickle
from pathlib import Path

# Load the power level cost model
with open('models/saved/power_level_costs_v1.0.0.pkl', 'rb') as f:
    cost_model = pickle.load(f)

# Access keyword costs
print(cost_model['keyword_cost_lookup'])
# {'Flying': 1.0, 'Vigilance': 0.5, 'Defender': -1.0, ...}

# Access ability costs
print(cost_model['ability_cost_lookup'])
# {'trig_etb': 0.8, 'eff_bounce': 1.2, 'cards_drawn': 0.5, ...}

# Get vanilla baseline by CMC
print(cost_model['baseline_by_cmc'])
# {1: 3.0, 2: 4.0, 3: 5.0, 4: 6.0, 5: 7.0, 6: 8.0, 7: 9.0}
```

### Predict Stats for a Card Design

```python
def predict_stats(cmc, keywords, abilities, cost_model):
    """Calculate expected P+T for a card design."""
    baseline = cost_model['baseline_by_cmc'].get(cmc, 9.0)
    
    kw_cost = sum(cost_model['keyword_cost_lookup'].get(kw, 0) 
                  for kw in keywords)
    
    ab_cost = sum(cost_model['ability_cost_lookup'].get(ab, 0) 
                  for ab in abilities)
    
    return max(0, baseline - kw_cost - ab_cost)

# Example: 3-mana creature with Flying and ETB draw
stats = predict_stats(
    cmc=3,
    keywords=['Flying'],
    abilities=['trig_etb', 'cards_drawn'],
    cost_model=cost_model
)
print(f"Expected P+T: {stats}")  # ~3.0-3.5
```

### Train Models from Scratch

```python
from data.data_loader import get_last_sets_creatures_stats_keywords_raw
from models.stats_model import fit_stats_model
from models.model_utils import save_model_to_disk

# Load creature data from last 20 sets
creature_df = get_last_sets_creatures_stats_keywords_raw(20)

# Fit the stats distribution model
model = fit_stats_model(creature_df, alpha_strength=10.0)

# Save for later use
save_model_to_disk(
    model,
    model_type="stat_model",
    version="1.0.0",
    training_df=creature_df,
    file_path="models/saved/stat_model.pkl"
)
```

### Generate a Complete Set

```python
from generation.set_generator import sample_set_with_cmc

# Define set structure
rarity_counts = {
    "common": 101,
    "uncommon": 80,
    "rare": 53,
    "mythic": 15
}

# Generate cards
generated_set = sample_set_with_cmc(
    rarity_counts=rarity_counts,
    primary_model=primary_model,
    combo_models=combo_models,
    cmc_model=cmc_model,
    set_name="MY_CUSTOM_SET"
)

print(generated_set.head())
```

---

## 📊 Methodology

### 1. Vanilla Baseline Establishment

We identify "vanilla" creatures - those with no keywords and no text abilities - as the baseline for each CMC:

| CMC | Median P+T (Common) |
|-----|---------------------|
| 1   | 3.0                 |
| 2   | 4.0                 |
| 3   | 5.0                 |
| 4   | 6.0                 |
| 5   | 7.0                 |
| 6   | 8.0                 |
| 7+  | 9.0                 |

### 2. Keyword Cost Calculation

For each keyword, we:
1. Filter to cards with **exactly one keyword** (no confounding)
2. Filter to cards with **no text abilities**
3. Calculate: `stat_cost = baseline_vanilla - actual_stats`
4. Take the **median** across all qualifying cards

This gives interpretable costs: "Flying costs ~1 stat point at common"

### 3. Multi-Keyword Validation

We validate the additive model on cards with 2+ keywords:
- **Predicted cost** = sum of individual keyword costs
- **Actual cost** = baseline - actual stats
- Test correlation between predicted and actual

### 4. Ability Classification

Regex patterns extract ability types:

```python
ABILITY_CATEGORIES = {
    'card_draw': ['draw', 'draws'],
    'bounce': ['return.*hand', 'to its owner'],
    'destroy': ['destroy'],
    'exile': ['exile'],
    # ... 20+ more categories
}

TRIGGER_TYPES = {
    'etb': r'when .* enters the battlefield',
    'dies': r'when .* dies',
    'attack': r'whenever .* attacks',
    # ... more triggers
}
```

---

## 🧠 Models

### Stats Model (`stats_model.py`)
- **Type**: Dirichlet-smoothed probability distribution
- **Input**: Rarity, CMC bin
- **Output**: P(Stats | Rarity, CMC)
- **Smoothing**: α = 10.0 (prevents zero probabilities)

### Power Level Cost Model (`power_level_costs_v1.0.0.pkl`)
- **Keyword costs**: Median stat cost for 15+ keywords
- **Ability costs**: Median stat cost for 17 ability features
- **Baseline lookup**: Vanilla P+T by CMC
- **Training data**: Common rarity, 50 sets

### CMC Model (`cmc_model.py`)
- **Type**: Empirical distribution
- **Output**: P(CMC | Rarity, Primary Type)

---

## 📓 Analysis Notebooks

### `notebooks/mtg_power_level_analysis.ipynb`

The main analysis notebook containing:
- Data loading and preprocessing
- Vanilla baseline calculation
- Keyword cost estimation with validation
- Ability classification and costing
- Visualization of cost distributions
- Model saving and loading

---

## 🤝 Contributing

Contributions are welcome! Areas for improvement:

1. **More ability patterns** - Expand regex coverage
2. **Non-creature support** - Extend to instants, sorceries, enchantments
3. **Color-specific analysis** - Keyword costs may vary by color
4. **Rarity scaling** - How do costs change at uncommon/rare/mythic?
5. **Set-specific trends** - Power creep analysis over time

### Development Setup

```bash
# Fork and clone
git clone https://github.com/YOUR_USERNAME/mtg-card-generator.git
cd mtg-card-generator

# Create branch
git checkout -b feature/my-improvement

# Make changes and test
python -m pytest tests/

# Submit PR
git push origin feature/my-improvement
```

---

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

### Disclaimer

This project is unofficial and is not affiliated with or endorsed by Wizards of the Coast. Magic: The Gathering is a trademark of Wizards of the Coast LLC.

Card data is sourced from [Scryfall](https://scryfall.com/), used in accordance with their terms of service.

---

## 🙏 Acknowledgments

- [Scryfall](https://scryfall.com/) for comprehensive MTG card data
- The MTG community for design analysis inspiration
- [Frank Karsten](https://twitter.com/karaborhaven) and other analysts for mana/stat analysis frameworks

---

<p align="center">
  <i>May your topdecks be favorable and your mana curves smooth. 🎴</i>
</p>
