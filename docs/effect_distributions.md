# How much mana does an effect add across card types?

## Plan

Use the pinned development catalogue and the prices frozen in [the ability study](ability_pricing.md). The seven reserved expansions, generator and production reader stay unchanged. These development periods have been examined before.

1. Revisit the eight black creatures from the [entry study](entry_prices.md) that weaken a creature on entry and cost five or six mana. Trace their body frequencies, likelihoods and historical neighbors. Distinguish a missing candidate, a rare starting body and a low probability of the printed cost.
2. Identify immediate card draw, targeted destruction, exile, toughness reduction and direct damage on instants, sorceries, creature entry triggers and enchantments. Separate ongoing Auras from one-shot effects. Track amount, variable quantities, conditions, extra costs, restrictions and other text. Compare strict single-effect cases with the broader sample. Treat reprints, fixed counters and classic keywords as in the earlier studies.
3. Use full printed mana on noncreatures. On creatures subtract the frozen expected mana of stats plus keywords. A spell packages an effect with a card, speed and targeting rules. Estimate a distribution relative to a specified context. Check comparable effects across types and contrasts within type before interpreting any shared component.
4. Train on designs before 2020 and before 2024. Evaluate 2020–23 and 2024 through June 2025 respectively. Compare the current model, a creature-only regression, shared effects with separate card-type baselines, partial sharing with type-specific effect adjustments and a 50/50 probability mixture of partial sharing and the current model. Compare shared and separate fits on noncreatures too. Use whole-set paired 90% intervals for changes in mana ranked probability score and joint body Brier, with unchanged body frequencies and identical candidate sets. Check individual effects, colors, rarities and clean versus bundled rules. Inspect the black examples separately.
5. Require evidence that other card types add information beyond the same regression on creatures alone. Keep small or unsupported groups visible. Save the distributions and diagnostics for further analysis without adjusting the generator.

## Decision

**Use draw as the first reference effect. Keep generation unchanged.** Adding a card draw typically cost one or two mana across all four card types. Borrowing information from the other types helped forecast mana for creatures with draw effects. It did little for the exact power/toughness prediction on the latest cards. Directly transferring the price of an effect on a spell also overestimated the cost of simple creatures.

The [results](../data/effect_distributions_v1.json) contain the individual matches, empirical distributions, regression contrasts, per-effect scores, neighbor traces and paired draft checks. The plan was committed in `3459399`. The release-year sensitivity check, direct transfer from matched spells, creature-only blend and draw-only follow-ups were exploratory.

## 1. Matching the same effect across cards

The [matching script](../scripts/effect_matches.py) compares card text after removing one draw instruction. The remaining rules, rarity and multiset of colored mana symbols must agree. For creatures the frame and starting power/toughness must agree too. Each group gets one vote after averaging the designs on each side. The resulting distribution allows negative and fractional differences. Its dispersion includes variation between designs and eras.

| Before 2024 | Matched groups | Average mana added | Middle 80% of group differences |
| --- | ---: | ---: | ---: |
| Instant | 18 | 1.62 | 0.85 to 2.30 |
| Sorcery | 2 | 1.67 | 1.40 to 1.93 |
| Creature entry | 9 | 1.78 | 1.00 to 2.00 |
| Enchantment entry | 4 | 1.63 | 1.00 to 2.35 |
| All types | 33 | 1.67 | 1.00 to 2.00 |

28 of the 33 differences were between one and two mana inclusive. The median was two. Restricting comparisons within each group to designs printed within five years left 16 groups averaging 1.75 mana. No sorcery group survived that restriction. The biggest outlier, Ember Shot, added 4.67 mana relative to the average of Open Fire, Searing Spear and Lightning Strike. We kept it in the distribution.

A second comparison held the entire spell text fixed and changed the speed. The instant cost **0.39 mana more** across 37 groups. Fourteen groups tied. Restricting to nearby releases left 16 groups averaging +0.25, with eleven ties. A fixed one-mana charge for instant speed would be too high on this sample.

Exact matches thin out quickly for other effects. Six instant groups averaged +1.26 mana per additional damage. A single instant group and a single enchantment group supported changing a balanced −X/−X amount, at +1.67 and +0.50 per step respectively. These are weak anchors. There was no clean creature entry example of unrestricted destruction or exile in the pre-2024 sample.

## 2. Separating card type, magnitude and other rules

The [study reader](../scripts/effect_text.py) recognized 1,420 common and uncommon designs from 13,601 eligible designs across the full development history. It covered 743 instants, 362 sorceries, 198 creatures and 117 enchantments. It uses single-face, normal-layout designs with supported costs, excluding reprints and supertypes. Enchantment creatures follow the creature model. Fixed starting counters count once. We excluded modal choices and looked for direct spell instructions, self-entry triggers and ongoing Aura penalties. A paid, conditional or variable effect can enter the broader sample. A clean example has a single, unconditional instruction after removing priced keywords. A separate enchant line is permitted for Auras.

The reader picks one primary effect per card, prioritizing removal over drawing. It records other rules with indicators such as sacrifice, discard, life, cost reduction and a second use. These are text patterns. A payment can be missed and a secondary effect can influence the price. The reader distinguishes the base −1/−1 on Tragic Banshee from a fixed −13/−13 by flagging the conditional upgrade, but does not estimate the probability that the upgrade occurs.

The [model](../scripts/audit_effect_distributions.py) fits the cost remaining after the expected frozen stat and keyword price on creatures. For the other types it fits printed mana. Type-specific intercepts absorb the different baselines. Color, colored symbols, rarity, product family and year also have type-specific coefficients. The shared model learns one effect adjustment across types. The partial model adds deviations for each type, shrinking deviations four times as strongly as the common terms via half-scale features. We fixed the ridge penalty at 4. A separate fit has independent effect coefficients for each type. Forecasts use the training residual spread for that type, a normal distribution rounded to mana values 1–20, and the minimum implied by the colored symbols.

### Estimated changes in mana

These are the common terms of the partial model trained before 2024, holding other features fixed. The intervals resample whole printed sets 500 times with frozen body offsets. They quantify uncertainty about coefficients. The [raw distribution tables](../data/effect_distributions_v1.json) under `2024.prices` instead show the variation between individual cards, with counts, quantiles and half-mana histograms.

| Change | Shared mana estimate | 90% range |
| --- | ---: | ---: |
| Draw one more card on an existing draw effect | +0.56 | +0.45 to +0.70 |
| Deal one more damage | +0.44 | +0.36 to +0.54 |
| Give one additional −1/−1 | +0.52 | +0.38 to +0.62 |
| Reduce toughness by one more point with power fixed | +0.43 | +0.25 to +0.55 |
| Replace draw one with destroy target creature | +0.56 | +0.37 to +0.78 |
| Replace draw one with exile target creature | +0.60 | +0.34 to +0.86 |

The first row concerns increasing an existing draw quantity. Adding a new draw instruction to an otherwise identical card is a different comparison. The last two rows are differences relative to drawing one card. They cannot establish a standalone destruction or exile price. Clean designs often lack common support across colors and types. For example, the 21 creature destruction examples before 2024 included restrictions or other rules. Their median **total residual** was 1.00 mana, with the middle 80% spanning 0.31–1.98.

Magnitude slopes use fixed amounts capped at seven. For shrinking a creature the model also uses the difference between power and toughness reductions, clipped to four points in either direction. The isolated toughness estimate is the difference of those slopes away from the caps. Only instants and enchantments supplied asymmetric examples. The type-specific estimates were +0.21 and +0.79 respectively. Duration, positive power bonuses and restrictions can differ between those cards. We do not have an independent creature estimate for toughness alone.

## 3. Does transfer improve predictions?

Each time split uses only earlier designs for fitting and matches. The current forecast uses the existing historical neighbors. Mixtures average the two mana distributions before indexing at printed cost and normalizing over the same candidate bodies. Lower scores are better. RPS measures the predicted mana distribution. Brier measures the exact starting power/toughness distribution given cost.

| Method | 2020–23 RPS | 2020–23 Brier | 2024–June 2025 RPS | 2024–June 2025 Brier |
| --- | ---: | ---: | ---: | ---: |
| Current | 0.4911 | 0.8625 | 0.4805 | 0.9108 |
| Creature-only regression | 0.4192 | 0.8592 | 0.4941 | 0.9494 |
| Shared effects | 0.3993 | 0.8428 | 0.5309 | 0.9575 |
| Partial sharing | 0.3801 | 0.8375 | 0.4989 | 0.9604 |
| Half current, half partial | 0.4006 | 0.8414 | 0.4337 | 0.9179 |
| Half current, half creature-only | 0.4215 | 0.8525 | 0.4445 | 0.9237 |

There were 52 earlier and 32 later creatures. Only five and two respectively qualified as clean. On the later sample the half-partial blend changed RPS by −0.0468 and Brier by +0.0071 relative to current. Both paired 90% intervals included zero (−0.1143 to +0.0160 and −0.0115 to +0.0210). Body predictions worsened for black creatures and improved across the other colors combined. Mana predictions improved for both rarities.

For the later noncreatures, separate → partial RPS was 0.5218 → 0.5169 on 67 instants, 0.6042 → 0.6064 on 34 sorceries and 0.4873 → 0.4079 on 11 enchantments. The enchantment estimate relies on very few designs.

### Drawing cards

For draw effects alone, the half-partial blend beat the half-creature-only blend on both metrics in 2020–23 (31 creatures). In 2024–June 2025 (18 creatures), RPS was 0.3636 versus 0.3997 and Brier was 0.8925 versus 0.8927. Neither difference was conclusive. Historical score intervals resample whole sets 2,000 times. The post-hoc subgroups carry additional selection uncertainty.

We also shifted the entire keyword distribution by the observed spell-only draw increments, giving equal weight to each matched group. This increased mean mana error to +0.53 on four simple draw creatures in 2020–23 and +0.68 on the single later example. On 21 earlier clean draw creatures the mean residual over frozen stat and keyword prices was 1.31 mana. The matched price of adding draw to a specific design can differ from the adjustment required by the frozen model.

### What happened to the black creatures?

All eight printed starting bodies were available. The old reader's broad weakening label mixed distinct effects. On the five later designs it flagged 65 of the 78 nearest historical examples counted across lookups, including ties. Only 29 of the 78 met the narrower targeted toughness definition. For Ambush Gigapede the starting 6/2 had only 0.0029% prior frequency and 0.0081% posterior probability despite a 20% likelihood of the printed six-mana cost. For Gurmag Rakshasa the printed 5/5 was already the most likely candidate.

Partial sharing improved mana RPS from 0.5785 to 0.4300 on those five cards but worsened Brier from 0.9739 to 1.0676. It expected 1.06 high-power bodies against five observed. An effect-price change alone left the original discrepancy largely intact.

## 4. Generated sets

The pre-2024 fit ran on 40 new paired seeds, 321–360. All nine variants passed draft validation on each seed. We checked the unchanged budget against production on the first draft. The 3,940 common and uncommon creature slots included 22 fallbacks. Of the 345 supported effects, 271 were draw, 42 damage, 16 destruction, nine exile and seven toughness reductions. We compared 3,518 slots across 60 matched groups, resampling whole printed sets and draft seeds 1,000 times.

| Method | Bodies changed from current | Joint total variation distance |
| --- | ---: | ---: |
| Default generator | 3,405 | 0.4438 |
| Current color budget | 0 | 0.4628 |
| Creature-only regression | 125 | 0.4673 |
| Shared effects | 140 | 0.4686 |
| Partial sharing | 128 | 0.4680 |
| Half current, half partial | 80 | 0.4640 |
| Matched spell increments on clean draw | 35 | 0.4649 |
| Draw only, half creature-only | 56 | 0.4628 |
| Draw only, half partial | 50 | 0.4636 |

For draw alone the cross-type blend changed distance by +0.00085 versus the creature-only blend (90% interval −0.00029 to +0.00168). Fully replacing current prices with shared or partial effects worsened distance. Keep these distributions as evidence for design analysis. The next useful experiment is to test whether the frequency of starting bodies depends on the effect family after controlling for color and rarity, using a separate estimate of mana given that body to avoid counting cost twice.

## Reproduction

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_effect_distributions --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_effect_distributions.py tests/test_activation_prices.py tests/test_entry_prices.py
```
