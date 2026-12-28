# Do ability domains carry a cost?

## Plan

First part of issue #46, following the [companion mechanic study](companion_mechanics.md) at `bd2c3be`. That study found that 54 of 86 recent named mechanics have no earlier printed example, so history offers no template for them. This study tests one remedy: group abilities by domain, meaning what the player gets, and let each implementation of a domain carry its own cost. Keep it offline, keep the `color_power_v2` vanilla and keyword forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the domains by hand.** Use cards, bodies, growth, removal, mana, life, combat, timing, recursion, drawback and identity. Assign each of the generator's ten effect tags and every named mechanic in the development sample to one domain by what it gives the player. The per-mechanic averages were already visible when this list was written, so treat the grouping as informed and report it in full.
2. **Measure cost in mana.** For each creature take its printed mana value minus the expected mana value of its body and classic keywords under the frozen layers. Fit those layers on earlier years for each of 2010–19, 2020–23 and 2024–June 2025.
3. **Describe implementations.** Among creatures with exactly one additional ability, report designs and mean extra mana by domain and by how the ability is delivered: on entry, on another trigger, by activation, as a static rule or through a named mechanic.
4. **Test on named mechanics.** Forecast the extra mana of creatures with a named mechanic using only earlier years. Compare treating the mechanic as free, one price for any named mechanic, a price per domain, and a price per mechanic that falls back to its domain when the mechanic is new. Add the mechanic's own printed cost last. Score squared error with paired 90% intervals from reweighting whole printed sets, and separate mechanics that are new in the scored period from mechanics seen before.
5. **Test the relation.** Forecast whether a mechanic stands apart, is tied to the effect or holds it, from the pooled mix, from the domain's mix and from the mechanic's own history.
6. **Decide.** Call domains useful if the domain price beats one price on new mechanics with an interval that excludes zero. Otherwise report the result as inconclusive. Deliver the taxonomy, saved results, tests and graphs.

## Decision

**Use domains to organise a set's vocabulary, and attach the cost to the implementation. Do not price a brand-new mechanic from its domain alone.**

1. **How an ability is delivered moves its cost as much as its domain does.** Among creatures with one additional ability, creating creatures on entry sits 1.13 mana above body and keywords, on another trigger 0.78 and by activation 0.37. The gap between entry and activation is 0.4 to 0.8 mana in all six domains that have both.
2. **A mechanic tied to the effect is free. One that stands apart costs about 0.4 mana.** Fitted before 2024, a mechanic that stands apart adds 0.42 mana and a tied one adds −0.04. Pricing by that tie beat one price for every mechanic by 0.0380 squared error within sets (90% interval −0.0633 to −0.0149).
3. **Domain prices help once a mechanic has history. For new mechanics the test is inconclusive.** A price per domain beat one price by 0.0579 across all mechanics (−0.1046 to −0.0152). On mechanics new in the scored period the gain was 0.0398 with an interval that includes zero (−0.1010 to +0.0133). The plan set that as the test, so the result for new mechanics is inconclusive. Two domains stand well apart from the rest: paying less (about +0.9 mana on the printed cost) and built-in drawbacks (about −1.2).
4. **Prices hold as differences inside a set, not as levels.** Creatures without a named mechanic in each later period paid 0.27 to 0.37 mana less for their rules than earlier years predicted. Against that drift, treating a mechanic as free gave the lowest absolute error.

For the set replay this means each vocabulary entry should name its domain, how it is delivered and whether it is tied to the effect. A tied mechanic takes no extra budget. A mechanic that stands apart takes about 0.4 mana, or the domain's own price for cost reduction and drawbacks.

The [domains and forecasts](../scripts/ability_domains.py), [audit](../scripts/audit_ability_domains.py) and [results](../data/ability_domains_v1.json) follow the plan above with three changes made after seeing results. The first run showed the drift in point 4, so a second score was added that measures each error against the set's creatures without a named mechanic. Two fits were added that price by the tie to the effect. A linear release-year term was tried and dropped because it did not remove the drift.

## The domains

A domain is what the player gets. An implementation is one way of delivering it, with its own cost.

| Domain | Effect tags | Named mechanics |
| --- | --- | --- |
| Cards | draw, loot or rummage, scry or surveil | cascade, cycling, hideaway, ripple, transmute |
| Bodies | tokens | afterlife, mobilize, myriad, offspring |
| Growth | counters | amplify, backup, bloodthirst, devour, evolve, exhaust, fabricate, graft, mentor, modular, outlast, reinforce, renown, riot, sunburst, training, tribute, unleash |
| Removal | creature, artifact or enchantment and graveyard removal | none |
| Mana | ramp | affinity, assist, convoke, delve, emerge, improvise, prowl, spectacle, surge |
| Life | life gain | extort |
| Combat | none | afflict, annihilator, banding, battle cry, bushido, dethrone, enlist, exalted, fear, flanking, indestructible, infect, ingest, intimidate, landwalk, melee, protection, provoke, rampage, saddle, shadow, shroud, skulk, soulbond, toxic, wither |
| Timing | none | bargain, bestow, blitz, dash, disguise, evoke, exploit, foretell, kicker, madness, megamorph, morph, multikicker, ninjutsu, plot, reconfigure, start your engines, suspend |
| Recursion | none | dredge, embalm, encore, eternalize, haunt, persist, scavenge, soulshift, undying, unearth |
| Drawback | none | champion, cumulative upkeep, echo, fading, phasing, vanishing |
| Identity | none | ascend, changeling, devoid, partner, split second |

Timing covers every other way or time to use the card, including optional payments such as kicker. All 102 named mechanics in the development sample have a domain. Several assignments are judgment calls. Exhaust and saddle deliver whatever effect follows them, and they sit under growth and combat for their usual use.

## What an implementation costs

Cost is the creature's printed mana value minus the mana value expected for its body and classic keywords under the frozen layers, fitted on earlier years. The table uses the 1,414 creatures from 2010 to June 2025 in these six domains whose single additional ability explains all of that difference. It shows mean extra mana with designs in brackets.

| Domain | On entry | Other trigger | Activated | Named mechanic |
| --- | ---: | ---: | ---: | ---: |
| Growth | +1.20 (59) | +0.67 (144) | +0.40 (49) | +0.54 (72) |
| Bodies | +1.13 (107) | +0.78 (108) | +0.37 (30) | +0.63 (11) |
| Removal | +1.02 (107) | +0.67 (44) | +0.49 (52) | none |
| Mana | +0.85 (18) | +0.65 (7) | +0.30 (69) | +1.10 (29) |
| Cards | +0.64 (104) | +0.57 (140) | +0.20 (78) | +0.29 (25) |
| Life | +0.63 (69) | +0.37 (61) | +0.16 (24) | +0.34 (7) |

![Mean extra mana by domain and delivery for creatures with one additional ability](distributions/domain-deliveries.png)

These are averages over different amounts, conditions and payments. They show that the delivery matters. They are not prices for a fixed effect. Standard errors run from 0.05 to 0.23 mana. Named mechanics in the mana domain are cost reductions, which raise the printed cost. Among mechanics that are a creature's only additional ability, cycling averages +0.28 (22 designs), infect +0.73 (14), morph +0.87 (13) and fabricate +1.12 (10).

## Forecasts for named mechanics

Each fit uses earlier years and forecasts the extra mana of creatures with a named mechanic in 2010–19, 2020–23 and 2024–June 2025. There are 949 such creatures in 67 sets. 611 carry a mechanic that no earlier year contains. Every fit also sees the number of rules paragraphs and the domain of the primary effect.

| Squared error in mana | Absolute | Within sets | Within sets, new mechanics | Within sets, seen before |
| --- | ---: | ---: | ---: | ---: |
| Mechanic is free | 0.8188 | 0.9174 | 0.8889 | 0.9689 |
| One price for any named mechanic | 0.9022 | 0.8555 | 0.8097 | 0.9385 |
| Price per domain | 0.9027 | 0.7977 | 0.7699 | 0.8479 |
| Add the mechanic's own price | 0.8694 | 0.7819 | 0.8006 | 0.7481 |
| Add the printed keyword cost | 0.8336 | 0.7659 | 0.7878 | 0.7264 |
| Price by tie to the effect (follow-up) | 0.8435 | 0.8175 | 0.7890 | 0.8691 |
| Tie and domain together (follow-up) | 0.8630 | 0.7715 | 0.7630 | 0.7868 |

| Change within sets, 90% interval | All | New mechanics | Seen before |
| --- | ---: | ---: | ---: |
| One price against free | −0.0618 [−0.1286, −0.0039] | −0.0793 [−0.1620, −0.0114] | −0.0303 [−0.1258, +0.0639] |
| Domain against one price | −0.0579 [−0.1046, −0.0152] | −0.0398 [−0.1010, +0.0133] | −0.0906 [−0.1827, −0.0148] |
| Mechanic's own price against domain | −0.0158 [−0.0505, +0.0146] | +0.0307 [+0.0078, +0.0549] | −0.0998 [−0.1631, −0.0359] |
| Printed keyword cost against mechanic | −0.0160 [−0.0503, +0.0140] | −0.0128 [−0.0627, +0.0325] | −0.0217 [−0.0552, +0.0103] |
| Tie to the effect against one price | −0.0380 [−0.0633, −0.0149] | −0.0207 [−0.0497, +0.0071] | −0.0694 [−0.1089, −0.0331] |
| Tie and domain against tie alone | −0.0460 [−0.0907, −0.0036] | −0.0259 [−0.0847, +0.0285] | −0.0823 [−0.1740, −0.0063] |

![Change in squared error within sets for mechanics new that period and mechanics seen before](distributions/domain-prices.png)

**Absolute scores.** Any positive price made the absolute forecast worse (one price against free +0.0834, +0.0299 to +0.1356). The level moved between periods by more than any mechanic's price. Creatures without a named mechanic came in 0.27, 0.37 and 0.32 mana below forecast in the three periods.

**New mechanics.** The domain price points the right way without excluding zero. A mechanic's own price cannot help a mechanic with no history, and fitting those terms made new mechanics slightly worse.

**Printed keyword cost.** The mana printed on a keyword line, such as cycling {2}, added no reliable information about the card's own cost.

### Prices fitted before 2024

One price for any named mechanic is +0.42 mana. Split by the tie to the effect it is +0.42 for a mechanic that stands apart and −0.04 for a tied one. With both the tie and the domain in the fit, a mechanic that stands apart costs +0.41 plus the amount for its domain.

| Domain | Added to the +0.41 for standing apart | Mechanics on cards before 2024 | Tied to the effect |
| --- | ---: | ---: | ---: |
| Mana | +0.91 | 79 | 3 |
| Bodies | +0.27 | 14 | 0 |
| Growth | +0.27 | 164 | 15 |
| Recursion | +0.24 | 116 | 6 |
| Cards | +0.04 | 117 | 27 |
| Combat | +0.04 | 470 | 16 |
| Life | +0.04 | 9 | 0 |
| Timing | −0.01 | 382 | 164 |
| Identity | −0.24 | 99 | 0 |
| Drawback | −1.20 | 79 | 2 |

### The tie to the effect

Timing is the only domain where a mechanic is often tied to the effect, 164 of 382 times. Every other domain stands apart at least 77% of the time. Forecasting the tie from the domain improved the multiclass Brier score from 0.3584 to 0.2924 across all mechanics (−0.0660, −0.1168 to −0.0217). On new mechanics the gain was −0.0417 with an interval that includes zero (−0.0999 to +0.0164). On mechanics seen before, the mechanic's own history is best at 0.1613.

## Limits

- The domains were assigned by hand after the per-mechanic averages were visible. The scored mechanics are new to the fit, and their domain labels are not.
- Extra mana mixes every rule on the card. The implementation table isolates one ability per card and still averages over amounts and conditions.
- The within-set score, the tie fits and the dropped release-year term were added after seeing results. The intervals ignore those choices.
- Removal has no named mechanic and life has one, so those domains are tested only through effect paragraphs.
- The sample covers commons and uncommons through June 2025. All three periods have informed earlier model selection. The seven reserved expansions stayed closed. Cost here is printed mana, with no claim about gameplay strength.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.domain_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_ability_domains --catalog /path/to/atlas/input/tagged.json --out data/ability_domains_v1.json
python -m pytest -q tests/test_ability_domains.py
```
