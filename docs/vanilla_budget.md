# Pricing cards from the simplest comparable design

**Start with a reference card and change one feature.** For a creature, ask what body its printed cost, colours, rarity and product family buy with no abilities. For an instant, start with the sorcery that does the same thing. Keep the reference, the observed differences and the set designer's adjustments separate.

This experiment gives the [budget project](https://github.com/ArthurG-data/mtg-card-generator/issues/21) its first empirical reference sampler and component comparisons. The production generator still uses its [existing stat model](budget_audit.md). These are historical design associations. Draft strength and gameplay need separate validation.

## 1. What budget does the mana buy?

![Vanilla bodies by mana value and matched differences from an extra coloured pip or a rarity change](distributions/vanilla-baseline.png)

At fixed mana value, replacing one generic mana with a second pip of the same colour corresponds to **0.45 more power plus toughness** across 12 matched groups. The uncommon difference is **+0.60** across seven groups. That estimate rises to +1.22 with the five-year restriction and +1.77 when product families are pooled. Treat it as fragile. Neither rare has a matching common, and there are no qualifying mythics.

The left chart pools the common cards with one coloured pip at mana values one through five for orientation. The sampler uses the actual colour symbols, including repeats. It draws one observed power/toughness pair uniformly from the matching cards so the two stats stay together. It returns the source card, sample size and starting P+T. An empty group returns `None`.

```python
import json
from pathlib import Path
from random import Random
from models.vanilla_budget import sample_budget

data = json.loads(Path("data/vanilla_budget_v1.json").read_bytes())
quote = sample_budget(data, "{1}{G}", "common", "expansion", Random(12))
# DFT Jibbirik Omnivore, 3/2, budget 5, one of two references
```

The default uses the requested rarity's own evidence. For a set with increasing rarity budgets, pass `premiums=` with a mapping from each rarity to its additional P+T allowance. Common must start at zero and each subsequent allowance must increase. This mode always draws from a matching **common** and adds the selected premium once. It records the bonus separately, leaves fractional allowances unrounded and never invents a missing common. With the same seed and inputs, changing rarity preserves the reference body. These are designer choices, so the experiment supplies no default premiums.

## 2. What changes when a creature gains one feature?

![Average stats surrendered at the same mana and extra mana at the same printed P/T, with group counts](distributions/vanilla-tradeoffs.png)

In Shards of Alara, Cylian Elf is a 2/2 for `{1}{G}`. Elvish Visionary has the same cost and rarity, draws one card on entry and is a 1/1. This pair gives up one power and one toughness.

- **Hold the printed cost fixed.** Subtract the variant's power and toughness from the reference. Nine of twelve plain draw creatures matched 26 vanillas in eight groups. The mean reduction was 1.45 power and 1.55 toughness.
- **Hold power and toughness fixed individually.** Keep the exact coloured pips and measure the variant's extra generic mana. Six of twelve draw creatures matched across six groups, averaging +2 mana.
- **Keep existing features fixed.** Compare a flyer that draws to a flyer. Only three stat groups and one mana group support this comparison. The three creatures that draw and lose one life have no matching plain draw creature. The life credit remains unknown.
- **Keep negative differences.** Defender bodies have about 0.60 less power and 2.43 more toughness. The net increase of 1.83 P+T hides a change in role. Treating all points as interchangeable would miss it.

The two payment views describe different subsets. **Never charge both for the same ability.** Neither supports a universal conversion rate between mana and stats.

## 3. How much is instant timing worth?

![Counts of groups where instants cost less, the same or more than equivalent sorceries, with sensitivity checks](distributions/vanilla-timing.png)

Only **33 of 2,658 instants** matched any of the 2,209 eligible sorceries. Across 29 groups, 15 cost more on average, nine tied and five cost less. The group mean was **+0.36 mana**. Using only pairs printed within five calendar years gives +0.30 across ten groups.

Even within one effect the premium varies. Counsel of the Soratami costs `{2}{U}` to draw two cards. Weave Fate costs one more at instant speed. Quick Study costs the same as the sorcery. That group contributes +0.5 to the average. Applying a fixed surcharge to every instant would discard that variation and extrapolate far beyond the sample.

## 4. What changes when a card is reprinted?

![Rarity shifts by period in core sets and expansions, with separate specialty-product counts](distributions/vanilla-reprints.png)

**Rarity belongs to a printing.** Hero's Downfall was rare in Theros and uncommon in Crimson Vow. Loyal Sentry was rare in Tenth Edition and common in Masters 25. Both cards kept their printed mana cost and catalogue rules. A change in rarity alone tells us how a product placed the design. It cannot tell us how many mana a feature is worth.

The reprint analysis starts from all eligible development observations, before the narrower cost filters. It follows 5,197 names with at least two printings, checking the same cost, body, types, keywords, layout and normalized rules. Among 8,742 consecutive observed pairs, 765 moved down, 476 moved up and 7,501 stayed at the same rarity. These are consecutive within this catalogue. Earlier editions or intervening products can be missing. Catalogue text reflects current normalization, so this cannot establish the exact wording printed at release.

Two views answer different questions.

- **All observed products.** Attribute the change to the later product's family and period. Of 12 observed rare-to-common jumps, 11 landed in Masters and one in draft innovation.
- **Core sets and expansions only.** Remove specialty products before linking successive observations. A temporary Masters downshift then has no effect on the next expansion's baseline. Of 86 pairs starting at rare and ending in this sample's 2020–June 2025 period, 13 ended at uncommon. This is conditional on being reprinted. The choice of reprints, set mix and time between editions can all change. The fraction does not estimate a random rare's probability of being downshifted.

Use `--card "Hero's Downfall"` to see the recorded chronology. The snapshot retains the full from/to rarity matrices, including unchanged printings, under `reprints.all` and `reprints.regular`. The chart's top denominators count all pairs starting at the indicated rarity, grouped by the later release date.

### Applying time to the budget

Each original-design comparison also runs with **both** cards in the same period under `by_era`. These broad calendar bins are an exploratory choice. Pass `period="before_2010"`, `"2010s"` or `"2020_onward"` to the sampler to enforce one of them. It never silently reaches into an earlier era when evidence runs out.

For timing, there is one matched group before 2010, nine in the 2010s and three from 2020 onward. The last two means are +0.78 and +0.33 mana, but the matched effects differ. The data cannot establish a general decline in the timing premium. No post-2019 group supports the plain entry draw versus vanilla stat comparison within that era. The pooled +3 P+T estimate needs independent validation before use for modern sets.

## Matching and uncertainty

The [component audit](budget_audit.md) supplies 33,079 eligible observations from 139 development products. This script checks both source hashes and the row counts. The original-design analysis skips reprints, non-normal layouts, supertypes, zero mana and costs outside generic plus WUBRG. This excludes legends and unusual costs that could change the comparison. No held-out set contributes.

Creature bodies require fixed nonnegative integer power and positive integer toughness. Vanillas have no rules or keywords. The [mechanic parser](draw_mechanics.md) must recognize the complete unconditional entry draw. Keyword comparisons require the whole rules text and keyword metadata to agree. Only the two explicitly tested combinations can carry a second feature. Match the complete set of card types, including artifact and enchantment. Creature subtypes, tribal synergies and draft context remain uncontrolled.

Spell matches require identical complete normalized catalogue text, including targets, additional costs, conditions and restrictions. The catalogue standardizes self-references and strips reminder text. Spells with subtypes such as Arcane are excluded. Equivalent effects worded differently can be missed.

Each primary group holds product family, rarity and the multiset of coloured symbols fixed except for the specific variable under study. Within each group average all qualifying reference–variant pairs. Then average groups equally, so frequently printed effects do not dominate. Each group stores its signed observations. A zero is a measured tie. A missing mean is unknown.

The report repeats each comparison with a five-year maximum gap and, separately, with the product-family restriction removed. It also removes each contributing set in turn and recomputes the primary mean, dropping groups that lose all matches. The range is absent if any removal leaves no estimate. These sensitivity checks measure dependence on individual sets. They provide no confidence interval. Changes in design over time, balance goals, small samples and selection for unusually simple cards limit inference. Validate on independent sets before using these values to spend a generated card's budget.

## Reproduce and inspect

From the repository root, use the bundled snapshot to inspect individual comparisons or redraw all four figures.

```sh
python scripts/audit_vanilla.py --card 'Elvish Visionary'
python scripts/audit_vanilla.py --card 'Quick Study'
python scripts/audit_vanilla.py --card "Hero's Downfall"
python scripts/audit_vanilla.py --graphs docs/distributions
python -m pytest -q tests/test_vanilla_budget.py
```

To rebuild the snapshot, supply the same local tagged catalogue as the component audit.

```sh
python scripts/audit_vanilla.py --catalog /path/to/tagged.json --graphs docs/distributions
```

In [the snapshot](../data/vanilla_budget_v1.json), `cards` contains the selected creatures and every spell in a primary pair. For each comparison, `same_family.matches` groups triples of reference ID, variant ID and signed difference. `group_means` follows that order. `matched` counts distinct variants, `controls` counts distinct references and `eligible` counts variants before matching. The alternative comparisons retain aggregate results only.
