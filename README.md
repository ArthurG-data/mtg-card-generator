# MTG Card Generator

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Statistical Magic: The Gathering set and creature stat generator trained on historical MTG set distributions.**

Currently implemented through **Phase 2.5** (Set Composition + Creature Statlines + Color Identity + Color-Pie Keywords/Abilities + RidgeCV Stat Budgeting & Calibration), running completely offline from bundled training snapshots or directly against PostgreSQL.

---

## Table of Contents

- [Overview](#overview)
- [Current Capabilities](#current-capabilities)
- [Distribution Calibration](#distribution-calibration)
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

This project models Magic: The Gathering set composition, color identity, creature kits, and statlines empirically from historical sets (`n = 3,110` deduplicated cards, `n = 2,313` cleaned creatures):

1. **Set Composition**: Dirichlet-smoothed categorical models for `P(primary_type | rarity)`, `P(type_tags | primary_type, rarity)`, and `P(CMC | rarity, primary_type)` with an empirical `6+` tail distribution.
2. **Hierarchical Color Identity**: Empirical Bayes `color_model` conditioned on `(primary_type, is_artifact, rarity)` generating mono-color, multicolor gold, and colorless creatures and artifacts.
3. **Color-Pie Keywords & Abilities**: CMC-conditioned keyword & ability counts with color-pie masking (including multicolor color-pie unions) and incompatibility constraints (`Defender + Haste/Vigilance/Menace/attack`, zero-power combat rules).
4. **RidgeCV Stat Budgeting & Size-Aware P/T Split**: Joint `RidgeCV` stat-association model (`5-fold CV R² = 0.702`, `CMC-only = 0.643 → +rarity = 0.662 → full = 0.702`, `grouped-by-set R² = 0.699`, `MAE = 1.10`) with CMC-aware Trample interaction, 95% bootstrap CIs, unbiased stochastic rounding, and a size- and color-aware integer `P - T` offset sampler trained on all 2,313 creatures.
5. **Validation & Reporting**: Strict domain/color-pie/combat/CSV round-trip validation (`generation/validators.py`) and distribution comparison reports (`pipelines/MTGCardAnalysisReport.py`).

---

## Current Capabilities

- **Offline-first execution**: Runs end-to-end with zero database setup from an immutable raw snapshot (`models/saved/raw_offline_snapshot.pkl`), from any working directory.
- **Optional PostgreSQL training**: Connects to a local Scryfall-backed Postgres database via `.env` when retraining on fresh sets.
- **Full Phase 2.5 card skeletons**: `sample_set_with_stats()` outputs `rarity_name`, `primary_type`, `type_tags`, `combo_key`, `cmc_bin`, `cmc`, `color`, `colors`, `stats`, `power`, `toughness`, `keywords`, `abilities`, and `kit_stat_cost`.
- **Strict domain validation**: `validate_generated_set()` parses both native Python lists and JSON/CSV-serialized lists, verifying rarity counts, valid colors/rarities, zero CMC for lands, rarity tag caps, integer `P/T` invariants, color-pie legality (mono/multicolor/colorless), duplicate prevention, and combat keyword rules.
- **Cleaned MTG oracle text extractors**: `utils/feature_extraction_utils.py` and `models/keywords_model.py` strip reminder text, parse multi-symbol Ward/Cycling costs, separate `self_etb` vs `other_etb`, split removal into `creature_removal` (incl. red damage & green fight), `artifact_enchantment_removal`, and `graveyard_hate`, and detect `loot_rummage` and widened `ramp`.

---

## Distribution Calibration

Benchmarked over 40 generated sets (`9,960` cards, `5,516` creatures, `0` validation failures) against the historical training set (`3,110` cards, `2,313` creatures). Regenerate via `python scripts/generate_distribution_charts.py`:

![Creature Power/Toughness Split Calibration](docs/distributions/pt_split_comparison.png)

![Creature Stat Curve & RidgeCV Cost Budgeting](docs/distributions/cmc_stats_and_budgeting.png)

![Color Identity & Set Composition Calibration](docs/distributions/color_identity_and_types.png)

![CMC-Conditioned Keyword Curve & Cleaned Ability Prevalence](docs/distributions/keywords_and_abilities_by_cmc.png)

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

Export generated cards to lossless JSON-encoded CSV:

```bash
python scripts/run_poc.py --seed 42 --size 249 --output generated_set.csv
```

Refit all models atomically from the bundled offline snapshot and run a fresh generation:

```bash
python scripts/run_poc.py --refit --seed 42 --size 249
```

Generate distribution comparison charts (`docs/distributions/*.png`):

```bash
python scripts/generate_distribution_charts.py
```

Generate the full analysis report offline:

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
│   ├── data_loader.py             # DB queries, creature cleaning, offline snapshot loader
│   └── card_select_queries.py     # SQL queries
│
├── docs/distributions/            # Calibration comparison screenshots (PNGs)
│
├── generation/                    # Card & set generation pipeline
│   ├── set_generator.py           # sample_set, sample_set_with_cmc, sample_set_with_stats
│   ├── card_sampler.py            # Primary/combo/mythic sampling helpers
│   ├── keyword_sampler.py         # Color-pie keyword/ability sampling & stochastic budgeting
│   ├── stats_sampler.py           # Stat sampling & size/color-aware P/T split
│   ├── power_share_sampler.py     # Legacy color-conditioned power share helper
│   └── validators.py              # Strict set, color-pie, combat & CSV round-trip validator
│
├── models/                        # Probabilistic models & atomic persistence
│   ├── color_model.py             # Hierarchical Empirical Bayes color identity model
│   ├── type_model.py              # Primary type & tag combo Dirichlet models
│   ├── cmc_model.py               # CMC bin + empirical tail model
│   ├── rarity_model.py            # Set rarity slot calculator
│   ├── stats_model.py             # Empirical Bayes P+T model & size-aware P-T split model
│   ├── keywords_model.py          # CMC-conditioned keyword/ability model & RidgeCV cost model
│   ├── model_utils.py             # Schema-validated atomic pickle/JSON save & load
│   └── saved/                     # Serialized models, raw snapshot, and CI cost CSVs
│
├── mtg_dataclasses/               # Typed card/set containers
│   ├── card_models.py             # GeneratedCard dataclass
│   └── set_requests.py            # Set generation request schema
│
├── notebooks/                     # Exploratory analysis notebooks
│   └── mtg_power_level_analysis_stats.ipynb
│
├── pipelines/                     # End-to-end analysis workflow
│   └── MTGCardAnalysisReport.py   # Offline or DB-backed report generator
│
├── scripts/                       # CLI entry points
│   ├── run_poc.py                 # End-to-end offline POC runner & refit CLI
│   └── generate_distribution_charts.py
│
├── tests/                         # Pytest test suite (52 tests)
│   ├── test_database.py
│   ├── test_extractors.py
│   ├── test_generation_and_poc.py
│   ├── test_keywords_and_budgeting.py
│   └── test_preprocessing_and_models.py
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

### Generate and Validate a Complete Set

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
color_model = load_model_from_disk("color_model", "1")
stats_model = load_model_from_disk("stat_model", "1")
power_share = load_model_from_disk("power_share_model", "1", validate=False)
keyword_model = load_model_from_disk("keyword_model", "1")
cost_model = load_model_from_disk("power_level_cost_model", "1")

rarity_counts = RarityModel().calculate_rarity_counts(249)
generated_set = sample_set_with_stats(
    rarity_counts=rarity_counts,
    primary_model=primary_model,
    combo_models=combo_models,
    cmc_model=cmc_model,
    stats_model=stats_model,
    power_share_config=power_share,
    keyword_model=keyword_model,
    cost_model=cost_model,
    color_model=color_model,
    set_name="MY_CUSTOM_SET",
    rng=np.random.default_rng(42),
)

validation = validate_generated_set(
    generated_set,
    expected_rarity_counts=rarity_counts,
    max_tags_by_rarity=MAX_TAGS_BY_RARITY,
)
assert validation.is_valid
print(generated_set[["rarity_name", "primary_type", "color", "cmc", "power", "toughness", "keywords", "abilities"]].head())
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
| `raw_offline_snapshot.pkl` | raw snapshot | Immutable offline training dataset (`n=3,110` cards, `n=2,313` creatures) |
| `primary_model_v1.pkl` | `primary_model` | Dirichlet-smoothed `P(primary_type \| rarity)` (`n=3,110`) |
| `combo_model_v1.pkl` | `combo_model` | Dirichlet-smoothed `P(type_tags \| primary_type, rarity)` with rarity tag caps |
| `cmc_model_v1.pkl` | `cmc_model` | `P(cmc_bin \| rarity, primary_type)` + empirical `6+` CMC tail distribution |
| `color_model_v1.pkl` | `color_model` | Hierarchical Empirical Bayes `P(colors \| primary_type, is_artifact, rarity)` |
| `stat_model_v1.pkl` | `stat_model` | Empirical Bayes CMC-marginal `P(P+T \| rarity, cmc_bin)` (`n=2,313`) |
| `power_share_model_v1.pkl` | `power_share_model` | Size- and color-aware `P-T` offset model (`pt_diff_model`) + legacy `PowerShareSampler` (`n=2,313`) |
| `keyword_model_v1.pkl` | `keyword_model` | Color-pie-masked `P(keywords, abilities \| color, rarity)` + CMC-conditioned counts |
| `power_level_cost_model_v1.pkl` | `power_level_cost_model` | Joint `RidgeCV` stat-association model (`CV R²=0.702`, `grouped-set R²=0.699`, `MAE=1.10`) + `keyword_costs.csv` & `ability_costs.csv` with 95% bootstrap CIs |

---

## Running Tests

```bash
pytest -v
```

---

## Roadmap

- **Phase 1 (Complete):** Data deduplication, fixed extractors, schema-validated models, Empirical Bayes stat smoothing, empirical CMC tail, end-to-end offline POC generator, validator, and test suite.
- **Phase 2 (Complete):** Color-pie-aware evergreen keyword & ability sampling (`models/keywords_model.py`, `generation/keyword_sampler.py`), joint `RidgeCV` stat-cost modeling, mean-centered stat-budget tradeoffs, and color-pie validation.
- **Phase 2.5 (Complete):** Stabilization & distribution calibration — size-aware `P-T` offset model fitted on all 2,313 creatures, unbiased stochastic rounding, hierarchical mono/multicolor/colorless `color_model`, CMC-conditioned keyword counts, Trample CMC interaction, cleaned ability taxonomy (`self_etb`/`other_etb`, split removal, `loot_rummage`), 95% bootstrap CIs, R² ablation + grouped-by-set CV, lossless CSV round-trip validation, and immutable raw snapshot with atomic model writes.
- **Phase 3 (Planned):** Colored mana cost synthesis (`{1}{W}{W}`), rules text templating/generation, and card name/art integration.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

### Disclaimer

This project is unofficial and is not affiliated with or endorsed by Wizards of the Coast. Magic: The Gathering is a trademark of Wizards of the Coast LLC. Card data is sourced from [Scryfall](https://scryfall.com/).
