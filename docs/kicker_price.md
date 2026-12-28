# Does the effect it buys set a kicker's cost?

## Plan

Follow-up to the [set mechanic replay](set_mechanics.md) at `84772f8`. That replay gave kicker a hand-written cost of two or three mana, whatever the kicked effect was, and priced the creature's body from the whole text. Printed kicker costs run from one to eight mana. The working idea is that a kicker creature is two cards: the plain creature at its mana cost, and the kicked creature at its mana cost plus the kicker cost. If so, the kicker cost should equal the price of the effect it buys, and the body should be paid for by the mana cost alone. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the sample.** Use common and uncommon creatures in the development sample with one kicker cost paid in mana. Leave out multikicker, two kicker costs, a cost of X, a cost that is not mana and a kicker that changes a cast trigger. Report each exclusion.
2. **Write both cards.** The plain card drops the kicker line and every rule that needs the kick. The kicked card drops the kicker line and makes those rules unconditional. Counters and keywords granted by the kick go onto the body and the keyword line. An entry trigger loses its condition.
3. **Price both with the fixed model.** Use the staged mana forecast fitted on years before each period: 2010–19, 2020–23 and 2024–June 2025. A design is scored only by a fit that never saw it, so designs before 2010 are described and not scored. The effect price is the expected mana value of the kicked card minus that of the plain card.
4. **Check the two cards.** Report the printed mana value minus the plain card's price, and the printed mana value plus kicker cost minus the kicked card's price. Split kicks that grow the body from kicks that add an entry effect.
5. **Forecast the kicker cost.** Compare one cost for every kicker, taken as the mean of earlier designs, with the effect price. Add the effect price rescaled by a line fitted on designs scored in earlier periods. Score squared error with 90% intervals from reweighting whole printed sets. Few sets have kicker, so expect wide intervals and also report the correlation.
6. **Decide and apply.** Call the effect price useful if it beats one cost with an interval that excludes zero. If it does, give the sampler a second kicker rule: price the body from the text without the kicked paragraph and set the kicker cost to the rounded effect price, at least one mana. Replay the five kicker sets from seeds 521–560 under both rules on identical slots and report costs, bodies and validation. Leave the merged replay's results as they are. Deliver code, tests, saved results and graphs.

## Decision

**The mana cost pays for the plain card, so price a kicker creature's body from the plain card. Do not set the kicker cost from the fixed model's price of the kicked effect: it failed the plan's test. A kicked entry effect costs about what the same effect costs as a spell, and that is the price to build next.**

The sample is 67 printed kicker creatures in nine sets. The fixed model scores 39 of them out of time, in five sets from 2018 to 2024.

1. **The plain card is priced like any other creature.** Its printed mana value is 0.10 mana above the model's price (90% interval 0.05 to 0.13). The mana cost alone pays for the body and the rules that need no kick.
2. **A kick that grows the body is priced about right.** The kicked card costs 0.37 mana more than the model's price (0.17 to 0.51). All 11 kicker costs are within one mana of the rounded effect price.
3. **A kick that adds an entry effect costs far more than the model's price for that effect.** The kicked card costs 1.60 mana more than the model says (1.15 to 2.22). Ordinary entry effects in the same five sets are 0.22 above the model (0.05 to 0.46), so the model is not simply wrong about entry effects.
4. **The effect price fails as a cost forecast.** Its squared error is 2.61 against 1.56 for one cost for every kicker (difference +1.05, −0.35 to +2.58). The rescaled price is worse still at 3.68 (+2.12, 1.13 to 3.05). By the plan's rule the effect price is not useful, and the kicker cost in the sampler stays as it was.
5. **The same effect printed as a spell matches the kicker cost.** For 16 effect kicks an earlier instant or sorcery has exactly the same text. The kicker cost is 0.22 mana above that spell's cost (−0.11 to +0.54) and all 16 are within one mana. This comparison was added after the planned results were seen and covers few designs.
6. **Pricing the body from the plain card adds about one point of power plus toughness.** On the 31 generated kicker creatures of the merged replay the mean rises from 5.61 to 6.58 (+0.97, 0.41 to 1.27).

![Printed kicker cost against the fixed model's price of the kicked effect, for kicks that grow the body and kicks that add an entry effect](distributions/kicker-costs.png)

## Sample

The development sample holds 89 common and uncommon kicker creatures that the model can price. The 22 left out are 10 with multikicker, 6 with two kicker costs, 3 whose kick the reader could not turn into a card, and one each with a cost of X, a cost that is not mana and a kick that changes a cast trigger.

| | Designs | Sets |
|---|---:|---|
| Kick grows the body | 24 | |
| Kick adds an entry effect | 43 | |
| Scored out of time | 39 | DMU 17 · DOM 10 · ZNR 10 · MH2 1 · FDN 1 |
| Before 2010, in sample | 28 | INV 15 · ZEN 10 · PLC 2 · FUT 1 |

Three sets carry 37 of the 39 scored designs. Dominaria is priced by the fit on years before 2010, the three sets from 2020 to 2022 by the fit before 2020, and Foundations by the fit before 2024. Printed kicker costs in the scored designs run from one to five mana with a mean of 2.64. A coloured symbol counts as one mana.

## The two cards

Each cell is the printed cost minus the model's price in mana. The plain card is compared with the mana value. The kicked card is compared with the mana value plus the kicker cost.

| | Designs | Plain card | Kicked card |
|---|---:|---:|---:|
| All scored | 39 | +0.10 (0.05 to 0.13) | +1.26 (0.96 to 1.60) |
| Kick grows the body | 11 | −0.19 (−0.32 to −0.08) | +0.37 (0.17 to 0.51) |
| Kick adds an entry effect | 28 | +0.21 (0.15 to 0.26) | +1.60 (1.15 to 2.22) |
| Before 2010, in sample | 28 | +0.42 (0.29 to 0.52) | +1.38 (1.21 to 1.58) |

For reference, the same check on printed creatures with an ordinary entry effect and no kicker gives +0.06 over 1,305 creatures in 74 sets (0.00 to 0.12) and +0.22 over the 92 in the five kicker sets (0.05 to 0.46). The plain card of an effect kick sits at the same +0.21. The kicked card sits about 1.4 mana higher. This reference was added after the planned results were seen.

So the two-card idea holds for the first card and for body kicks. It does not hold for entry effects when the second card is priced as a creature with an unconditional entry trigger. A player pays the kicker cost only when the effect is worth it and can cast the creature early without it. The cost printed for that choice is close to a separate spell's cost.

![Printed cost minus model price for the plain card, both kinds of kicked card and the spell comparison, with the replayed bodies below](distributions/kicker-checks.png)

## Forecasting the kicker cost

Squared error in mana squared, on the 39 scored designs. One cost is the mean kicker cost of all earlier designs.

| | Designs | Mean cost | Mean effect price | One cost | Effect price | Rescaled | Effect price − one cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| All scored | 39 | 2.64 | 1.48 | 1.56 | 2.61 | 3.68 | +1.05 (−0.35 to +2.58) |
| Kick grows the body | 11 | 3.36 | 2.80 | 0.61 | 0.80 | 0.75 | +0.19 (−0.00 to +0.30) |
| Kick adds an entry effect | 28 | 2.36 | 0.97 | 1.94 | 3.32 | 4.83 | +1.38 (−0.43 to +3.86) |

The effect price does follow the cost: the correlation is 0.44 (rank correlation 0.45) over all scored designs. Most of that is the split between the two kinds. Inside each kind it is weak, 0.23 for body kicks and 0.24 for effect kicks. Rounded to at least one mana, the effect price is exact for 14 designs and within one mana for 28. For body kicks it is within one mana for 11 of 11. For effect kicks it is within one for 17 of 28, and the misses are all too low. The largest are Krosan Druid (gain 10 life, cost 5, price 1.1), Elvish Hydromancer (copy a creature, cost 4, price 0.4) and Caligo Skin-Witch (each opponent discards two cards, cost 4, price 0.8).

The rescaling line is fitted on designs scored in earlier periods. For the 2020 period that is the ten Dominaria designs, which is too few to help.

## The same effect as a spell

This section was not in the plan. It was added after the result above, to test the reading that an effect kick is priced as a spell.

For each kicked effect the audit looks for instants and sorceries from earlier years whose whole rules text is that effect, after reminder text is dropped and the source of damage is normalized. The spell price is their median mana value. It exists for 16 of the 43 effect designs.

| Year | Set | Creature | Kicked effect | Kicker cost | Spell cost | Model's effect price |
|---|---|---|---|---:|---:|---:|
| 2007 | PLC | Citanul Woodreaders | Draw two cards. | 3 | 3 | 0.8 |
| 2009 | ZEN | Gatekeeper of Malakir | Target player sacrifices a creature of their choice. | 1 | 2 | 0.5 |
| 2009 | ZEN | Oran-Rief Recluse | Destroy target creature with flying. | 3 | 3 | 0.5 |
| 2018 | DOM | Caligo Skin-Witch | Each opponent discards two cards. | 4 | 4 | 0.8 |
| 2018 | DOM | Excavation Elephant | Return target artifact card from your graveyard to your hand. | 2 | 1 | 1.3 |
| 2018 | DOM | Ghitu Chronicler | Return target instant or sorcery card from your graveyard to your hand. | 4 | 3 | 1.2 |
| 2018 | DOM | Keldon Overseer | Gain control of target creature until end of turn. Untap it. It gains haste. | 4 | 3 | 1.1 |
| 2018 | DOM | Sergeant-at-Arms | Create two 1/1 white Soldier creature tokens. | 3 | 2 | 1.3 |
| 2020 | ZNR | Kitesail Cleric | Tap up to two target creatures. | 3 | 2 | 1.0 |
| 2020 | ZNR | Taunting Arbormage | All creatures able to block target creature this turn do so. | 3 | 4 | 0.4 |
| 2020 | ZNR | Tazeem Roilmage | Return target instant or sorcery card from your graveyard to your hand. | 4 | 3 | 1.6 |
| 2022 | DMU | Battlewing Mystic | Discard your hand, then draw two cards. | 1 | 2 | 0.7 |
| 2022 | DMU | Benalish Sleeper | Each player sacrifices a creature of their choice. | 1 | 1 | 1.2 |
| 2022 | DMU | Keldon Strike Team | Create two 1/1 white Soldier creature tokens. | 2 | 2 | 1.3 |
| 2022 | DMU | Phyrexian Missionary | Return target creature card from your graveyard to your hand. | 2 | 1.5 | 1.7 |
| 2022 | DMU | Vineshaper Prodigy | Look at the top three cards of your library. Put one into your hand and the rest on the bottom. | 2 | 2 | 1.0 |

The kicker cost is 0.22 mana above the spell cost on average (−0.11 to +0.54). It equals the spell cost for 6 designs and is within one mana for all 16. On the 13 scored designs, in three sets, the squared error is 0.63 for the spell cost, 1.32 for one cost and 3.73 for the model's effect price. The spell cost against one cost is −0.69 (−1.62 to +0.23). The interval includes zero, so this is a lead and not a result.

## Bodies on the generated kicker creatures

The merged replay priced the body of a kicker creature from its whole text, kicker and kicked paragraph included. The plain rule prices it from the text without the kicker line and the kicked paragraph. Both rules are drawn on the same 31 creatures in the five kicker sets, seeds 524, 532, 540, 548 and 556, with the same random numbers. The rules text is identical under both rules, so only the body moves.

| Body rule | Mean power plus toughness |
|---|---:|
| Count baseline, before the mechanic | 5.81 |
| Whole text, as merged | 5.61 |
| Plain card | 6.58 |

The plain rule adds 0.97 over the merged rule (0.41 to 1.27, reweighting the five sets) and 0.77 over the count baseline (0.25 to 1.19). The second gap arises because the baseline body also pays for the entry effect that kicker now makes optional. The audit stops unless the merged replay's 31 creatures and its change of −0.19 reproduce. One example: a black creature for {3}{B} with "Kicker {2}{B}" and "each opponent loses 2 life" was a 4/3 under the merged rule and is a 3/5 under the plain rule.

## Recommendation

1. **Price the body of a kicker creature from the plain card** in the next replay of set mechanics. The printed plain cards support it, and it returns about one point of power plus toughness that the merged rule removed.
2. **Keep the hand-written kicker cost for now.** Neither the model's effect price nor its rescaling beat one cost.
3. **Build a spell price for kicked entry effects and test it on all 43 effect designs.** Exact text finds a spell for only 16 of them. A forecast of the mana value of an instant or sorcery from its effect would cover the rest. Call it useful only if it beats one cost with an interval that excludes zero.
4. **Run the same two-card check on the other tied and held mechanics.** Exhaust, saddle and disguise also sell an effect at a separate price. Each may need the price of that effect under its own delivery.

## Deviations from the plan

- The plan's step 6 applies a second kicker rule only if the effect price beats one cost. It did not. The cost half of that rule was dropped. The body half was still replayed, because the plain-card check supports it and it needs no cost forecast.
- The spell comparison and the reference for ordinary entry effects were added after the planned results were seen.
- `rebuild` in `scripts/audit_set_mechanics.py` now takes priced texts per variant. Rerunning the merged 40-set replay gives a results file identical to the committed `data/set_mechanics_v1.json`.

## Limits

- Five sets are scored and three of them carry 37 of 39 designs. Intervals from reweighting five sets are rough.
- The spell comparison rests on 16 designs, 13 of them scored in three sets. Exact text favours short, common effects.
- The 28 designs before 2010 are priced by a fit that saw them and are described only.
- The sample is common and uncommon creatures with one kicker cost in mana. Multikicker, two costs and kicks that grow the body and add an effect are outside it.
- The gap for effect kicks mixes two things this audit cannot separate: the value of choosing when to pay, and any premium for a spell that comes with a body.
- The replay moves 31 bodies in five generated sets. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.kicker_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_kicker_price --catalog /path/to/atlas/input/tagged.json --out data/kicker_price_v1.json
python -m pytest -q tests/test_kicker_price.py tests/test_set_mechanics.py
```
