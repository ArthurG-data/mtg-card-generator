# MTG Card Generator

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Statistical Magic: The Gathering set and creature stat generator trained on historical MTG set distributions.**

Currently implemented as a **Phase 1 Proof-of-Concept** that samples validated MTG sets (rarity, primary type, type tags, mana value/CMC, color, and integer creature Power/Toughness) completely offline from bundled training datasets or directly from PostgreSQL.

---

## Table of Contents

- [Overview](#overview)
- [Current Capabilities (Phase 1 POC)](#current-capabilities-phase-1-poc)
- [Installation](#installation)
- [Quick Start (Offline POC)](#quick-start-offline-poc)
- [Project Structure](#project-structure)
- [Python API Usage](#python-api-usage)
- [Models](#models)
- [Running Tests](#running-tests)
- [Roadmap](#roadmap)
- [License](#license)

---

## Overview

This project models Magic: The Gathering set composition and creature statlines empirically from historical sets:

1. **Set Composition**: Dirichlet-smoothed categorical models for `P(primary_type | rarity)`, `P(type_tags | primary_type, rarity)`, and `P(CMC | rarity, primary_type)` with an empirical `6+` tail distribution.
2. **Creature Statlines**: Empirical Bayes CMC-marginal Dirichlet model for `P(Power + Toughness | rarity, CMC)` paired with color-specific power-share distributions to produce valid integer `P/T` pairs (`power >= 0`, `toughness >= 1`).
3. **Validation & Reporting**: Automated domain validation (`generation/validators.py`) and distribution comparison reports (`pipelines/MTGCardAnalysisReport.py`).

---

## Current Capabilities (Phase 1 POC)

- **Offline-first execution**: Runs end-to-end with zero database setup using the deduplicated training snapshots bundled in `models/saved/`.
- **Optional PostgreSQL training**: Connects to a local Scryfall-backed Postgres database via `.env` when retraining on fresh sets.
- **Set + Stat generation**: `sample_set_with_stats()` generates complete sets with `rarity_name`, `primary_type`, `type_tags`, `combo_key`, `cmc_bin`, `cmc`, `color`, `stats`, `power`, and `toughness`.
- **Domain validation**: `validate_generated_set()` enforces rarity counts, zero CMC for lands, rarity tag caps, and integer creature `P/T` invariants.
- **Modern + legacy MTG text extractors**: `utils/feature_extraction_utils.py` parses multi-symbol Ward/Cycling costs, strips reminder text, and detects both post-Bloomburrow (`"enters"`) and legacy (`"enters the battlefield"`) triggers plus English number words (`"draw a/two cards"`, `"create a/two ... tokens"`).

---

## Installation

### Prerequisites
- Python 3.11+
- *(Optional)* PostgreSQL database with Scryfall card data (only required if loading new sets from DB)

### Setup

```bash
# Clone the repository
git clone https://github.com/ArthurG-data/mtg-card-generator.git
cd mtg-card-generator

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Optional: configure PostgreSQL credentials for DB-backed training
cp .env.example .env
# Edit .env with your PostgreSQL credentials
```

---

## Quick Start (Offline POC)

Generate a validated 249-card set completely offline:

```bash
python scripts/run_poc.py --seed 42 --size 249
```

Export generated cards to CSV:

```bash
python scripts/run_poc.py --seed 42 --size 249 --output generated_set.csv
```

Refit all Phase 1 models from the bundled offline datasets and run a fresh generation:

```bash
python scripts/run_poc.py --refit --seed 42 --size 249
```

Generate the full distribution comparison plots and text report offline:

```bash
python scripts/run_poc.py --seed 42 --size 249 --run-report --report-dir poc_report
```

---

## Project Structure

```text
mtg-card-generator/
├── analysis/                      # Distribution and comparison visualizations
│   ├── comparison_plot.py         # Training vs generated comparison charts
│   └── distribution_analysis.py   # Set & CMC distribution plots
│
├── data/                          # Data access layer
│   ├── database.py                # PostgreSQL connection handling (.env)
│   ├── data_loader.py             # DB queries, creature cleaning, offline loader
│   └── card_select_queries.py     # SQL queries
│
├── generation/                    # Card & set generation pipeline
│   ├── set_generator.py           # sample_set, sample_set_with_cmc, sample_set_with_stats
│   ├── card_sampler.py            # Primary/combo/mythic sampling helpers
│   ├── stats_sampler.py           # Deterministic baselines, stat sampling, P/T split
│   ├── power_share_sampler.py     # Color-conditioned power share sampling
│   └── validators.py              # Set & card invariant validation
│
├── models/                        # Probabilistic models & persistence
│   ├── type_model.py              # Primary type & tag combo Dirichlet models
│   ├── cmc_model.py               # CMC bin + empirical tail model
│   ├── rarity_model.py            # Set rarity slot calculator
│   ├── stats_model.py             # Empirical Bayes P+T model, OLS & PowerShareSampler
│   ├── model_utils.py             # Schema-validated pickle/JSON save & load
│   └── saved/                     # Serialized Phase 1 models & cost lookups
│
├── mtg_dataclasses/               # Typed card/set containers
│   ├── card_models.py             # GeneratedCard dataclass
│   └── set_requests.py            # Set generation request schema
│
├── notebooks/                     # Exploratory analysis notebooks
│   └── mtg_power_level_stats.ipynb
│
├── pipelines/                     # End-to-end analysis workflow
│   └── MTGCardAnalysisReport.py   # Offline or DB-backed report generator
│
├── scripts/                       # CLI entry points
│   └── run_poc.py                 # Phase 1 offline POC runner
│
├── tests/                         # Pytest test suite
│   ├── test_extractors.py
│   ├── test_preprocessing_and_models.py
│   └── test_generation_and_poc.py
│
├── utils/                         # Preprocessing, constants & regex extractors
│   ├── card_preprocessing.py
│   ├── constants.py
│   ├── data_pipeline.py
│   ├── feature_extraction_utils.py
│   └── test_processing.py         # Backward-compatible re-exports
│
├── .env.example
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## Python API Usage

### Generate and Validate a Complete Set (with Creature P/T)

```python
import numpy as np

from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from utils.constants import MAX_TAGS_BY_RARITY

primary_model = load_model_from_disk("primary_model", "1")
combo_models = load_model_from_disk("combo_model", "1")
cmc_model = load_model_from_disk("cmc_model", "1")
stats_model = load_model_from_disk("stat_model", "1")
power_share = load_model_from_disk("power_share_model", "1", validate=False)

rarity_counts = RarityModel().calculate_rarity_counts(249)
generated_set = sample_set_with_stats(
    rarity_counts=rarity_counts,
    primary_model=primary_model,
    combo_models=combo_models,
    cmc_model=cmc_model,
    stats_model=stats_model,
    power_share_config=power_share,
    set_name="MY_CUSTOM_SET",
    rng=np.random.default_rng(42),
)

validation = validate_generated_set(
    generated_set,
    expected_rarity_counts=rarity_counts,
    max_tags_by_rarity=MAX_TAGS_BY_RARITY,
)
assert validation.is_valid
print(generated_set[["rarity_name", "primary_type", "color", "cmc", "power", "toughness"]].head())
```

### Generate Set Skeleton Only (CMC without Creature Stats)

```python
import numpy as np
from generation.set_generator import sample_set_with_cmc

rarity_counts = {"common": 101, "uncommon": 80, "rare": 53, "mythic": 15}
skeleton = sample_set_with_cmc(
    rarity_counts=rarity_counts,
    primary_model=primary_model,
    combo_models=combo_models,
    cmc_model=cmc_model,
    set_name="MY_CUSTOM_SET",
    rng=np.random.default_rng(42),
)
```

---

## Models

| Artifact (`models/saved/`) | Model Type | Description |
|---|---|---|
| `primary_model_v1.pkl` | `primary_model` | Dirichlet-smoothed `P(primary_type \| rarity)` + deduplicated training snapshot (`n=3,110`) |
| `combo_model_v1.pkl` | `combo_model` | Dirichlet-smoothed `P(type_tags \| primary_type, rarity)` with rarity tag caps enforced |
| `cmc_model_v1.pkl` | `cmc_model` | `P(cmc_bin \| rarity, primary_type)` + empirical `6+` CMC tail distribution |
| `stat_model_v1.pkl` | `stat_model` | Empirical Bayes CMC-marginal `P(P+T \| rarity, cmc_bin)` + creature snapshot (`n=2,313`) |
| `power_share_model_v1.pkl` | `power_share_model` | Color-conditioned picklable `PowerShareSampler` distributions (W/U/B/R/G) |
| `keyword_model_v1.pkl` | `keyword_model` | Color-pie-masked `P(keywords \| color, rarity)` & `P(abilities \| color, rarity)` |
| `power_level_cost_model_v1.pkl` | `power_level_cost_model` | Joint `RidgeCV` stat-cost model (5-fold CV `R²=0.707`, `MAE=1.11`) + `keyword_costs.csv` & `ability_costs.csv` |

---

## Running Tests

```bash
pytest -v
```

---

## Roadmap

- **Phase 1 (Complete):** Data deduplication, fixed extractors, schema-validated models, Empirical Bayes stat smoothing, empirical CMC tail, end-to-end offline POC generator, validator, and test suite.
- **Phase 2 (Complete):** Color-pie-aware evergreen keyword & ability sampling (`models/keywords_model.py`, `generation/keyword_sampler.py`), joint `RidgeCV` stat-cost modeling (`R²=0.707`), mean-centered stat-budget tradeoffs, incompatibility & color-pie validation.
- **Phase 3 (Planned):** Colored mana cost synthesis (`{1}{W}{W}`), rules text templating/generation, and card name/art integration.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

### Disclaimer

This project is unofficial and is not affiliated with or endorsed by Wizards of the Coast. Magic: The Gathering is a trademark of Wizards of the Coast LLC. Card data is sourced from [Scryfall](https://scryfall.com/).
