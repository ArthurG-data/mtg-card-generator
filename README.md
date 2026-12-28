# MTG Card Generator

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Statistical Magic: The Gathering set and complete playable card generator trained on historical MTG set distributions.**

The opt-in [Phase 5A historical model](docs/historical_profiles.md) uses one seeded draw from historical set profiles to shape card types and mana curves.

Use [the Arrakis draft plan](docs/draft_quality.md) with `--draft-plan arrakis --profile-out profile.json` to inspect historical color and pair evidence, compare the set with recent expansions, and revise likely draft filler. The [synergy graph](docs/draft_quality.md#three-color-strategies) covers all ten pairs and ten three-color combinations. Add `--three-color WBG WUR` to guide three-color draws.

Use [the Arrakis faction template](docs/arrakis_factions.md) with `--theme arrakis` to reserve ten two-color teaching cards, ten dual lands and five optional three-color faction rares. A seeded balance pass fills Spice and draft support needs, then reports remaining gaps for each pair. Add [`--auto-balance --profile-out profile.json`](docs/draft_simulation.md#automatic-draft-balancing) to test support swaps in simulated drafts and validate them on fresh tables.

[Simulate eight-player drafts](docs/draft_simulation.md) from a generated Arrakis export with `python scripts/simulate_drafts.py cards.json --pods 2000 --compare --out simulation.json`. The report covers archetype support, contested picks, stranded cards and mana consistency.

Review [per-card budget histories](docs/budget_audit.md) with `--budget-out trace.json`. Five interactive graphs cover historical data, component extraction, creature size, design revisions and individual card calculations. The [structured draw review](docs/draw_mechanics.md) separates one-time and repeatable effects. The [draw selection audit](docs/draw_selection.md) measures remaining gaps by rarity, product and reprint status. The [vanilla budget study](docs/vanilla_budget.md) compares creatures one ability at a time and measures instant timing against matching sorceries. A separate reprint analysis tracks changes in rarity by era and product family. Whole-card prices remain unestimated.

Inspect [time-aware price distributions](docs/temporal_prices.md) with `python scripts/audit_prices.py --axis body --cost '{1}{G}'`. The offline experiment compares earlier and later releases, shows the sampled reference card and evaluates how much existing abilities affect a price estimate.

Try the [joint affordability pilot](docs/joint_affordability.md) with `python scripts/audit_affordability.py --cost '{1}{G}'`. It chooses a creature's body and ability from one P+T budget, itemizes the ledger and records failed combinations. The generator does not use it.

The [budget distribution](docs/budget_curve.md) forecasts how much power and toughness a mana cost buys, including costs with no vanilla card. Try `python scripts/audit_budget.py --cost '{1}{G}'`.

To build cards from that budget, choose an ability mix and run `python scripts/audit_target.py --cost '{1}{G}' --count 8`. The [target budget pilot](docs/budget_target.md) picks the ability first, pays for it and spends the rest on the body.

Ability prices and budgets change over time. The [year-aware size model](docs/creature_size.md) learns both from 8,196 creatures. Add `--yearly` to the command above, or run `python scripts/audit_size.py --cost '{2}{G}'` to list the price of every ability. With `--yearly`, a mix can also contain pairs such as `--mix flying+vigilance=1`. See [two abilities on one card](docs/ability_pairs.md). The [gap study](docs/size_gap.md) compares forecast sizes with printed ones.

Add `--creature-budget` to `run_poc.py` to build common and uncommon creature bodies from these budgets. It is off by default. See [how it compares with the current method](docs/generator_budget.md).

Try the experimental [rules reader](docs/rules_budget.md) with `python scripts/run_poc.py --seed 42 --rules-budget --budget-out rules.json`. It prices amounts, activation costs and flying by color. It improves historical forecasts but produces smaller bodies than expected in generated sets.

Use `--effect-budget` to try [budgeted choices for counters, tokens and card draw](docs/effect_budget.md). It includes the rules reader and keeps explicit trigger pairs intact.

Use `python scripts/run_poc.py --seed 42 --color-budget --budget-out trace.json` to [sample creature bodies by color and mana price](docs/color_budget.md). This offline mode gives each extra point of power above four a progressively smaller price and preserves the set’s chosen costs and rules.

For the reverse question, [compare five forecasts of mana cost](docs/mana_layers.md) starting with vanilla creatures, adding one keyword and then other abilities. The [experimental mana baseline](docs/mana_stats.md#experimental-baseline-for-epic-21) uses separate power and toughness prices and a year-aware green power adjustment.

The price of a keyword depends on the creature's mana cost. See [classic keywords](docs/keyword_prices.md).

The optional [Forge adapter](docs/forge_pilot.md) can replay a simulated draft and export two seats or all eight main decks with their original mana bases. Run the coverage audit first for new card seeds. Add [`--translate`](docs/forge_pilot.md#translate-recurring-rules-across-seeds) to recognize recurring rules on new designs. Unknown main-deck effects block export. A separate offline Linux sandbox checks the deck lists and plays headless games. The ten-card pilot and ten colour-pair fixtures remain available.

The base generator covers **Phase 4** (Set Composition + Creature Statlines + Color Identity + Color-Pie Keywords/Abilities + RidgeCV Stat Budgeting & Calibration + Colored Mana Cost, Type Line, Rules Text, Loyalty & Card Naming Synthesis + **Limited Set Archetypes, Empirical Aura/Saga/Equipment/Vehicle Subtypes, Art & Flavor Synthesis, Printable Card PNGs & MSE / Scryfall JSON Export**), running completely offline from bundled training snapshots or directly against PostgreSQL.

---

## Table of Contents

- [Overview](#overview)
- [Current Capabilities](#current-capabilities)
- [Printable Card Showcase (Phase 4)](#printable-card-showcase-phase-4)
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

This project models Magic: The Gathering set composition, color identity, colored mana costs, creature kits, statlines, playable rules text, Limited draft archetypes, and print/MSE export empirically from historical sets (`n = 3,110` deduplicated cards, `n = 2,313` cleaned creatures):

1. **Set Composition**: Dirichlet-smoothed categorical models for `P(primary_type | rarity)`, `P(type_tags | primary_type, rarity)`, and `P(CMC | rarity, primary_type)` with an empirical `6+` tail distribution.
2. **Hierarchical Color Identity**: Empirical Bayes `color_model` conditioned on `(primary_type, is_artifact, rarity)` with `max_colors <= cmc` enforcement for non-lands, generating mono-color, multicolor gold, and colorless cards.
3. **Empirical Colored Mana-Cost Synthesis (Phase 3)**: Hierarchical Empirical Bayes `mana_cost_model` for `P(extra_pips | rarity, cmc_bucket, n_color_bucket, cmc > n_colors)` emitting canonical MTG wheel-ordered mana costs (`{1}{W}{W}`, `{2}{R}{G}`, `{0}`, `""` for lands) with 100% exact CMC and color-identity agreement.
4. **Color-Pie Keywords & Abilities**: CMC-conditioned keyword & ability counts with color-pie masking (including multicolor color-pie unions) and incompatibility constraints (`Defender + Haste/Vigilance/Menace/attack`, zero-power combat rules).
5. **RidgeCV Stat Budgeting & Size-Aware P/T Split**: Joint `RidgeCV` stat-association model (`5-fold CV R² = 0.702`, `CMC-only = 0.643 → +rarity = 0.662 → full = 0.702`, `grouped-by-set R² = 0.699`, `MAE = 1.10`) with CMC-aware Trample interaction, 95% bootstrap CIs, unbiased stochastic rounding, and a size- and color-aware integer `P - T` offset sampler trained on all 2,313 creatures.
6. **Playable Rules Text, Type Lines, Loyalty & Naming (Phase 3)**: Synthesizes canonical MTG type lines, color-pie-authentic rules text for all 7 card types (round-trip self-consistent with sampled creature keywords & abilities, `Reconfigure` on Equipment creatures, non-infinite `nontoken` triggers), Planeswalker loyalty + loyalty abilities, set-unique card names, and ASCII card frame rendering (`GeneratedCard.render_text_card()`).
7. **Limited Archetypes, Empirical Subtypes, Art/Flavor & Exporters (Phase 4)**:
   - Empirical Dirichlet-smoothed `subtype_model` (`P(Aura/Saga/Equipment/Vehicle | primary_type, rarity)`) + above-curve Vehicle P/T & `Crew N` synthesis.
   - Three built-in Limited set themes (`classic_core`, `artifacts_matter`, `graveyard_gothic`) with 10 two-color draft archetypes, signpost uncommon marking, WUBRG collector numbering, and format-health reports (`compute_limited_set_report()`).
   - Card-coherent art-direction prompts (`art_prompt`) & plane-themed `flavor_text`.
   - Printable MTG-frame PNG card renderer (`render_card_png()`), curated 8-card contact sheet gallery (`render_contact_sheet_png()`), Magic Set Editor 2 `.mse-set` archive export (`export_mse_set()`), and Scryfall-compatible JSON export (`export_scryfall_json()`).
8. **Validation & Reporting**: Strict domain/color-pie/combat/Phase-3+4 self-consistency/CSV round-trip validation (`generation/validators.py`) and distribution comparison reports (`pipelines/MTGCardAnalysisReport.py`).

---

## Current Capabilities

- **Offline-first execution**: Runs end-to-end with zero database setup from an immutable raw snapshot (`models/saved/raw_offline_snapshot.pkl`), from any working directory.
- **Optional PostgreSQL training**: Connects to a local Scryfall-backed Postgres database via `.env` when retraining on fresh sets.
- **Complete Phase 4 playable & exportable cards**: Outputs `card_name`, `mana_cost`, `type_line`, `oracle_text`, `loyalty`, `flavor_text`, `art_prompt`, `archetype_tag`, `collector_number`, `is_signpost`, `rarity_name`, `primary_type`, `type_tags`, `combo_key`, `cmc_bin`, `cmc`, `color`, `colors`, `stats`, `power`, `toughness`, `keywords`, `abilities`, and `kit_stat_cost`.
- **Strict domain & self-consistency validation**: `validate_generated_set(..., require_synthesis=True)` verifies rarity counts, valid colors/rarities, zero CMC & empty `mana_cost` for lands, exact `parse_mana_cost_cmc(mana_cost) == cmc` and color identity match, unique `card_name`, bi-directional `type_line` consistency, creature `oracle_text` keyword & ability round-trip match, Planeswalker `loyalty >= 1`, Creature & Vehicle `P/T` invariants, color-pie legality, and combat rules.
- **Cleaned MTG oracle text extractors**: `utils/feature_extraction_utils.py` and `models/keywords_model.py` strip reminder text, parse multi-symbol Ward/Cycling costs, separate `self_etb` vs `other_etb`, split removal into `creature_removal` (incl. red damage & green fight), `artifact_enchantment_removal`, and `graveyard_hate`, and detect `loot_rummage` and widened `ramp`.

---

## Printable Card Showcase (Phase 4)

Curated 8-card printable PNG contact sheet generated offline via `python scripts/run_poc.py --seed 11 --set-name "Aethelgard Core" --set-code AET --render-gallery docs/distributions/phase4_card_showcase.png`:

![Phase 4 Printable Card Showcase](docs/distributions/phase4_card_showcase.png)

---

## Distribution Calibration

Benchmarked over 40 generated sets (`9,960` cards, `0` validation failures) against the historical training set (`3,110` cards, `2,313` creatures). Regenerate via `python scripts/generate_distribution_charts.py`:

![Phase 3 Colored Mana-Pip Density Calibration](docs/distributions/mana_cost_pip_calibration.png)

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

Generate a validated 249-card Phase 4 set completely offline with Limited format diagnostics and ASCII previews:

```bash
python scripts/run_poc.py --seed 42 --size 249 --theme classic_core --show-cards 6
```

Generate a set with historical composition and save the sampled profile alongside it. Keep `--profile-seed` fixed and vary `--seed` to explore different cards with the same type and mana probabilities.

```bash
python scripts/run_poc.py --references MKM LTR HOU --reference-share 0.60 \
  --profile-seed 17 --seed 42 --role-analogue MKM:Clues \
  --profile-out out/profile.json --export-json out/cards.json
```

The optional Clue budget is a planning estimate. It does not add Clue rules to generated cards. See [historical profiles](docs/historical_profiles.md) for scope, data provenance and validation.

Export printable card gallery PNG, Magic Set Editor 2 (`.mse-set`) archive, Scryfall-compatible JSON, and lossless CSV in one command:

```bash
python scripts/run_poc.py --seed 11 --size 249 --theme artifacts_matter \
  --set-name "Kaladria Foundry" --set-code KLD \
  --render-gallery out/showcase.png \
  --export-mse out/kaladria.mse-set \
  --export-json out/kaladria.json \
  --output out/kaladria.csv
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
├── docs/distributions/            # Calibration charts & Phase 4 card showcase PNGs
│
├── generation/                    # Card & set generation pipeline
│   ├── set_generator.py           # sample_set, sample_set_with_cmc, sample_set_with_stats
│   ├── archetype_planner.py       # Limited themes, 10-guild signposts, subtypes & health report (Phase 4)
│   ├── art_prompt_synthesizer.py  # Card-coherent art prompts & plane-themed flavor text (Phase 4)
│   ├── exporters.py               # Pillow card PNG renderer, contact sheet, .mse-set & Scryfall JSON (Phase 4)
│   ├── card_sampler.py            # Primary/combo/mythic sampling helpers
│   ├── keyword_sampler.py         # Color-pie keyword/ability sampling & stochastic budgeting
│   ├── name_generator.py          # Deterministic set-unique MTG card name generator (Phase 3)
│   ├── stats_sampler.py           # Stat sampling & size/color-aware P/T split
│   ├── text_synthesizer.py        # Type line, rules text & loyalty synthesizer (Phase 3)
│   ├── power_share_sampler.py     # Legacy color-conditioned power share helper
│   └── validators.py              # Strict set, color-pie, combat, Phase 3+4 & CSV validator
│
├── models/                        # Probabilistic models & atomic persistence
│   ├── color_model.py             # Hierarchical Empirical Bayes color identity model
│   ├── mana_cost_model.py         # Empirical Bayes colored mana-pip synthesizer (Phase 3)
│   ├── subtype_model.py           # Empirical Aura/Saga/Equipment/Vehicle subtype & Vehicle P/T model (Phase 4)
│   ├── type_model.py              # Primary type & tag combo Dirichlet models
│   ├── cmc_model.py               # CMC bin + empirical tail model
│   ├── rarity_model.py            # Set rarity slot calculator
│   ├── stats_model.py             # Empirical Bayes P+T model & size-aware P-T split model
│   ├── keywords_model.py          # CMC-conditioned keyword/ability model & RidgeCV cost model
│   ├── model_utils.py             # Schema-validated atomic pickle/JSON save & load
│   └── saved/                     # Serialized models, raw snapshot, and CI cost CSVs
│
├── mtg_dataclasses/               # Typed card/set containers
│   ├── card_models.py             # GeneratedCard dataclass + ASCII render_text_card()
│   └── set_requests.py            # Set generation request schema
│
├── notebooks/                     # Exploratory analysis notebooks
│   └── mtg_power_level_analysis_stats.ipynb
│
├── pipelines/                     # End-to-end analysis workflow
│   └── MTGCardAnalysisReport.py   # Offline or DB-backed report generator
│
├── scripts/                       # CLI entry points
│   ├── run_poc.py                 # End-to-end offline POC runner, refit & export CLI
│   └── generate_distribution_charts.py
│
├── tests/                         # Pytest test suite (112 tests, 10 subtests)
│   ├── test_database.py
│   ├── test_extractors.py
│   ├── test_generation_and_poc.py
│   ├── test_keywords_and_budgeting.py
│   ├── test_phase3_synthesis.py
│   ├── test_phase4_archetypes_and_export.py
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

### Generate, Enrich, Validate, and Export a Complete Set

```python
import numpy as np

from generation.archetype_planner import apply_phase4_enrichment, compute_limited_set_report
from generation.exporters import export_mse_set, export_scryfall_json, render_contact_sheet_png
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from mtg_dataclasses.card_models import GeneratedCard
from utils.constants import MAX_TAGS_BY_RARITY

primary_model = load_model_from_disk("primary_model", "1")
combo_models = load_model_from_disk("combo_model", "1")
cmc_model = load_model_from_disk("cmc_model", "1")
color_model = load_model_from_disk("color_model", "1")
mana_cost_model = load_model_from_disk("mana_cost_model", "1")
subtype_model = load_model_from_disk("subtype_model", "1")
stats_model = load_model_from_disk("stat_model", "1")
power_share = load_model_from_disk("power_share_model", "1", validate=False)
keyword_model = load_model_from_disk("keyword_model", "1")
cost_model = load_model_from_disk("power_level_cost_model", "1")

rng = np.random.default_rng(11)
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
    mana_cost_model=mana_cost_model,
    set_name="Aethelgard Core",
    rng=rng,
)
enriched_set = apply_phase4_enrichment(
    generated_set,
    theme="classic_core",
    subtype_model=subtype_model,
    rng=rng,
)

validation = validate_generated_set(
    enriched_set,
    expected_rarity_counts=rarity_counts,
    max_tags_by_rarity=MAX_TAGS_BY_RARITY,
    require_synthesis=True,
)
assert validation.is_valid
report = compute_limited_set_report(enriched_set, theme="classic_core")
render_contact_sheet_png(enriched_set, "showcase.png", set_code="AET")
export_mse_set(enriched_set, "aethelgard.mse-set", set_name="Aethelgard Core", set_code="AET")
export_scryfall_json(enriched_set, "aethelgard.json", set_name="Aethelgard Core", set_code="AET")
print(GeneratedCard.from_row(enriched_set.iloc[0]).render_text_card())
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
| `color_model_v1.pkl` | `color_model` | Hierarchical Empirical Bayes `P(colors \| primary_type, is_artifact, rarity)` with `max_colors <= cmc` |
| `mana_cost_model_v1.pkl` | `mana_cost_model` | Hierarchical Empirical Bayes `P(extra_pips \| rarity, cmc_bucket, n_color_bucket, cmc > n_colors)` with canonical WUBRG wheel ordering |
| `subtype_model_v1.pkl` | `subtype_model` | Dirichlet-smoothed empirical `P(Aura/Saga/Equipment/Vehicle \| primary_type, rarity)` + above-curve Vehicle P/T & Crew sampling |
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

- **Phase 5A (Implemented):** Optional historical priors for card types and mana curves, correlated set profiles, joint two-role budgets and leave-one-product-out evaluation.

- **Phase 1 (Complete):** Data deduplication, fixed extractors, schema-validated models, Empirical Bayes stat smoothing, empirical CMC tail, end-to-end offline POC generator, validator, and test suite.
- **Phase 2 (Complete):** Color-pie-aware evergreen keyword & ability sampling (`models/keywords_model.py`, `generation/keyword_sampler.py`), joint `RidgeCV` stat-cost modeling, mean-centered stat-budget tradeoffs, and color-pie validation.
- **Phase 2.5 (Complete):** Stabilization & distribution calibration — size-aware `P-T` offset model fitted on all 2,313 creatures, unbiased stochastic rounding, hierarchical mono/multicolor/colorless `color_model`, CMC-conditioned keyword counts, Trample CMC interaction, cleaned ability taxonomy (`self_etb`/`other_etb`, split removal, `loot_rummage`), 95% bootstrap CIs, R² ablation + grouped-by-set CV, lossless CSV round-trip validation, and immutable raw snapshot with atomic model writes.
- **Phase 3 (Complete):** Empirical colored mana-cost synthesis (`{1}{W}{W}`, canonical wheel ordering), canonical MTG type lines, round-trip self-consistent playable rules text for all 7 card types, Planeswalker loyalty, deterministic set-unique card naming, ASCII card rendering, and strict Phase 3 validation.
- **Phase 4 (Complete):** Empirical structural subtype model (`Aura`/`Saga`/`Equipment`/`Vehicle` + Vehicle P/T), 3 Limited draft set themes (`classic_core`, `artifacts_matter`, `graveyard_gothic`) with 10-guild archetypes & signpost uncommons, structured art-direction prompts & flavor text, printable MTG-frame card PNG & contact-sheet gallery rendering, Magic Set Editor `.mse-set` archive export, and Scryfall-compatible JSON export.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

### Disclaimer

This project is unofficial and is not affiliated with or endorsed by Wizards of the Coast. Magic: The Gathering is a trademark of Wizards of the Coast LLC. Card data is sourced from [Scryfall](https://scryfall.com/).
