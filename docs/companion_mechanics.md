# What accompanies a creature's existing effect?

## Plan

Follow the [ability count study](creature_ability_counts.md) at `b0e58ef` for issue #45. Keep this analysis offline. Keep the `color_power_v2` vanilla and keyword forecasts fixed, leave the seven reserved expansions closed and leave production defaults unchanged.

1. **Audit the cards.** Take common and uncommon development creatures with at least one of the generator's ten effect tags after removing fixed starting counters. Reconcile the 157 recent designs with two or more abilities and the 63 that reach two only through a named mechanic. On every card separate a named mechanic on its own keyword line, an independent rules paragraph and several effects inside one instruction. Classify each named mechanic by its relation to the effect: the keyword line carries the effect itself, another paragraph refers to the mechanic, or the mechanic stands apart. Record unread sentences and ambiguous readings. Save examples of each category.
2. **Forecast three yes or no outcomes** for a creature with a known effect: a named mechanic, two or more nonkeyword paragraphs, and two or more abilities when both count. The primary effect is the first of the card's effect tags in the generator's order. Compare in sequence a single frequency from all creatures, a single frequency from creatures with an effect, adding the primary effect, adding mana value (6+ pooled), rarity and casting color, adding the size of the set's mechanic list, and adding how often the set's other creatures carry a named mechanic. Both set inputs leave out the scored card. Use regularized logistic regression so sparse groups pool toward the broader rate, and report support.
3. **Score later designs.** Evaluate 2020–21, 2022–23 and 2024–June 2025 using only earlier designs for each fit. Fit every forecast on all earlier years and on the previous four years. Report Brier scores, mean forecast against observed rate by period, by forecast bin and by set, and paired 90% intervals from reweighting whole printed sets.
4. **Report support for the set replay.** For the fit that #46 would use (designs before 2024), count designs and mechanic-bearing designs by primary effect, rarity and color. Mark groups with fewer than 20 designs as needing a fallback. For each recent set's mechanics, record how many cards carry it, its relation to the effect and whether earlier years include it. Report an inconclusive result where the data cannot support a conditional estimate.
5. **Deliver** the reader and forecasts, saved results, tests and three review graphs. Run `python -m scripts.frozen_prices`.

## Decision

**Give the set replay in #46 two set-level inputs, the set's mechanic list and how often its creatures carry one. Treat a mechanic that is tied to the effect as a different edit from a keyword line added beside it. Keep production unchanged.**

Three results from 1,070 common and uncommon creatures with a known effect in 30 sets support this.

1. **The set decides the named mechanic.** A forecast from the set's other creatures cut the Brier score for "this creature has a named mechanic" by 0.0221 against one overall frequency (90% interval −0.0426 to −0.0105). The card's primary effect, mana value, rarity and color gave no reliable gain, either before the set was known (−0.0003, −0.0029 to +0.0024) or after it.
2. **The card decides the second paragraph.** Mana value, rarity and color improved the forecast for a second rules paragraph by 0.0100 (−0.0145 to −0.0056). The set inputs did not.
3. **More than half of recent named mechanics are tied to the effect.** Of 84 effect creatures with a named mechanic in 2024–June 2025, 35 have an effect that refers to the mechanic and 13 have the effect written on the mechanic's own line. Adding a keyword line to an existing effect can reproduce only the other 36.

The four-year window showed no reliable advantage over all earlier years once these inputs were present. Use the longer history.

The [reader and forecasts](../scripts/companion_mechanics.py), [audit](../scripts/audit_companion_mechanics.py) and [results](../data/companion_mechanics_v1.json) follow the plan above. The forecast from set inputs alone is an exploratory follow-up, added after the planned sequence showed that card inputs did not help.

## What the 157 and the 63 contain

A creature has a known effect when its text, after removing fixed starting counters, matches one of the generator's ten effect tags. A named mechanic is a keyword on its own line other than the evergreen keywords and ward. Abilities and paragraphs are counted as in the [count study](creature_ability_counts.md).

| Common and uncommon creatures | 2020–21 | 2022–23 | 2024–June 2025 |
| --- | ---: | ---: | ---: |
| All | 804 | 795 | 735 |
| With a known effect | 354 | 335 | 381 |
| One ability | 235 | 228 | 224 |
| Two or more paragraphs, no named mechanic | 81 | 60 | 82 |
| Two or more paragraphs and a named mechanic | 5 | 7 | 12 |
| Two abilities only when the named mechanic counts | 33 | 40 | 63 |
| — mechanic stands apart | 24 | 31 | 30 |
| — effect is tied to the mechanic | 9 | 9 | 29 |
| — mechanic line holds the effect | 0 | 0 | 4 |

The recent column reconciles both counts from #45. The 157 creatures with two or more abilities are 82 + 12 + 63. The 63 are the last group.

![How recent creatures with a known effect reach a second ability](distributions/companion-routes.png)

The three relations, with the names used in the saved results:

- **Stands apart** (`apart`). No other paragraph mentions the mechanic. Balamb T-Rexaur gains 3 life on entry and has forestcycling {2}.
- **Tied to the effect** (`linked`). Another paragraph refers to the mechanic by name or by a known phrase such as "turned face up", "kicked" or "max speed". Bubble Smuggler has disguise {5}{U} and gets four +1/+1 counters as it is turned face up.
- **Holds the effect** (`carrier`). The effect tag comes from the mechanic's own line. Greenbelt Guardian has "Exhaust — {3}{G}: Put three +1/+1 counters on this creature."

Tied and held mechanics grew from 13 of 38 mechanic-bearing effect creatures in 2020–21 to 48 of 84 in 2024–June 2025. Saddle, disguise, start your engines and exhaust account for most of the recent ones.

**Several effects in one instruction** appear on 24 recent creatures, 18 of them with a single ability. Fear of Lost Teeth deals 1 damage and gains 1 life from one death trigger. These leave the ability count unchanged.

### Unread and ambiguous text

- 24 of the 381 recent creatures have at least one sentence the rules reader leaves unread, such as "you may forage".
- 40 carry an ability word such as landfall, survival or max speed. Those are set mechanics written inside an instruction, so they count as paragraphs and never as named mechanics.
- 11 have a modal instruction. The options stay with their parent and are not counted as several effects.
- One creature has its effect tag only inside a quoted ability.
- The relation looks for the mechanic's name or phrase. It misses thematic ties. Marauding Mako gets counters when you discard and has cycling {2}, and it reads as standing apart. Keywords inside a token description are ignored.
- A creature whose only effect sits on an exhaust line enters the sample because of that line.

## Forecasts on later designs

Each forecast is fitted on earlier years only and scored on 2020–21, 2022–23 and 2024–June 2025. The first two rows are single frequencies. The others are regularized logistic regressions (C = 0.5) that add inputs in turn. The set's mechanic list is the number of distinct named mechanics on the set's other common and uncommon creatures. The set's mechanic rate is the share of those other creatures with a named mechanic. Both leave out the scored card. Lower Brier scores are better.

| Inputs, fitted on all earlier years | Named mechanic | Second paragraph | Two or more abilities |
| --- | ---: | ---: | ---: |
| One frequency from all creatures | 0.1352 | 0.1900 | 0.2433 |
| One frequency from effect creatures | 0.1335 | 0.1809 | 0.2320 |
| Add primary effect | 0.1328 | 0.1800 | 0.2304 |
| Add mana value, rarity and color | 0.1332 | 0.1700 | 0.2245 |
| Add the set's mechanic list | 0.1239 | 0.1708 | 0.2188 |
| Add the set's mechanic rate | 0.1103 | 0.1712 | 0.2154 |
| Set inputs only (follow-up) | 0.1114 | 0.1814 | 0.2222 |

| Change in Brier score, 90% interval | Named mechanic | Second paragraph |
| --- | ---: | ---: |
| Effect creatures instead of all creatures | −0.0017 [−0.0066, +0.0041] | −0.0091 [−0.0115, −0.0067] |
| Add primary effect | −0.0006 [−0.0028, +0.0013] | −0.0010 [−0.0026, +0.0007] |
| Add mana value, rarity and color | +0.0003 [−0.0014, +0.0020] | −0.0100 [−0.0145, −0.0056] |
| Add the set's mechanic list | −0.0093 [−0.0156, −0.0042] | +0.0008 [−0.0008, +0.0024] |
| Add the set's mechanic rate | −0.0136 [−0.0302, −0.0045] | +0.0004 [−0.0008, +0.0014] |
| Then remove the card's own inputs | +0.0011 [−0.0013, +0.0038] | +0.0102 [+0.0060, +0.0145] |

The primary effect is inconclusive for both outcomes. For two or more abilities the card inputs helped (−0.0059, −0.0094 to −0.0017) and the set inputs pointed the same way without excluding zero (list −0.0057, −0.0131 to +0.0004).

![Change in Brier score against one frequency for the named mechanic and the second paragraph](distributions/companion-forecasts.png)

The set forecast held in every period. For the named mechanic, one frequency scored 0.0980, 0.1206 and 0.1777 across the three periods. Set inputs alone scored 0.0821, 0.1169 and 0.1338.

### Four years against all earlier years

| Recent window minus all earlier years | Change in Brier score, 90% interval |
| --- | ---: |
| Named mechanic, set inputs only | +0.0009 [+0.0000, +0.0025] |
| Named mechanic, all inputs | +0.0032 [+0.0000, +0.0070] |
| Second paragraph, one frequency | −0.0024 [−0.0040, −0.0011] |
| Second paragraph, with mana value, rarity and color | +0.0006 [−0.0028, +0.0042] |
| Two or more abilities, all inputs | +0.0002 [−0.0042, +0.0046] |

The short window helped only the single frequency for a second paragraph. With the card inputs added the difference disappeared. The [count study](creature_ability_counts.md) preferred four years for the count of abilities on creatures without an effect. Here the set inputs already carry what changes from year to year.

### Calibration

**By set.** The average distance between a set's mean forecast and its printed rate, weighted by designs, was 0.124 for one frequency, 0.124 with the card inputs, 0.091 with the mechanic list and 0.041 with set inputs alone.

![Printed and forecast share of effect creatures with a named mechanic in nine recent sets](distributions/companion-sets.png)

**By forecast.** Sorting the 1,070 creatures by forecast into five equal groups, set inputs alone forecast 1.1%, 5.8%, 9.8%, 20.1% and 32.8% against 1.4%, 7.9%, 7.9%, 22.0% and 39.7% printed. The card inputs forecast 6.2% to 24.9% against printed rates that do not rise in order (7.9%, 15.0%, 19.6%, 17.3%, 19.2%).

**Where it runs low.** The top group is under-forecast. In DFT 66% of effect creatures have a named mechanic against a 49% forecast, and in MH3 46% against 30%. Part of this comes from exhaust lines, which make a creature an effect creature. In 2024–June 2025 the named mechanic rate was 22.0%, against 18.7% forecast from set inputs and 14.4% from one frequency.

The second-paragraph forecast also runs low. Printed rates were 24.3%, 20.0% and 24.7%. The fit on all earlier years forecast 16.1%, 16.9% and 19.4%. The four-year fit forecast 16.8%, 18.1% and 25.3%, closer in the last period only.

## Support and fallbacks for the set replay

The fit that #46 would use has 2,178 effect creatures before 2024, 689 of them from 2020–23.

- **Use the regression, not cell frequencies.** The 689 recent designs fall into 309 groups by primary effect, rarity, color and mana value. None reaches 20 designs.
- **Two primary effects are thin.** Artifact or enchantment removal has 18 designs in 2020–23 and graveyard removal has 8. Scry or surveil has 40 designs and none carries a named mechanic. Since the primary effect showed no reliable gain, pool all effects for the named mechanic.
- **Second paragraphs differ most by rarity.** Before 2024, 134 of 1,185 commons and 261 of 993 uncommons with a known effect had a second paragraph, and 71 of 203 multicolor designs did.
- **Most mechanics are new to their year.** In 2024–June 2025 effect creatures carry 86 named mechanics. 83 use a mechanic that another creature in the set also has. 54 use a mechanic that no earlier year in this sample contains, including plot, disguise, exhaust, start your engines, offspring and mobilize. History cannot supply a template for those.

| Set | Creatures with a named mechanic | Effect creatures with one | Main mechanics on effect creatures |
| --- | ---: | ---: | --- |
| DFT | 48 of 84 | 33 of 50 | exhaust 13 held · start your engines 11 tied · cycling 4 apart, 1 tied · saddle 4 tied |
| MH3 | 31 of 75 | 16 of 35 | devoid 11 apart · kicker 2 tied · cycling 2 tied · three others once each |
| MKM | 28 of 96 | 12 of 46 | disguise 9 tied, 3 apart |
| OTJ | 28 of 95 | 15 of 59 | plot 9 apart, 1 tied · saddle 5 tied |
| BLB | 12 of 92 | 2 of 39 | offspring 1 apart · changeling 1 apart |
| TDM | 7 of 89 | 3 of 47 | mobilize 2 apart · affinity 1 apart |
| FIN | 6 of 45 | 3 of 24 | cycling 2 apart · affinity 1 apart |
| DSK | 5 of 98 | 0 of 41 | none |
| FDN | 1 of 61 | 0 of 40 | none |

Across the 30 development sets since 2020 the share of creatures with a named mechanic runs from 0% to 59%, with a median of 13%.

### What #46 should take from this

1. Make the mechanic rate and the mechanic list explicit inputs for each generated set. Record the values used. Six of the 30 sets have a rate below 5%, so a set with no named creature mechanic is a normal case.
2. Decide whether an effect creature gets a named mechanic from the set's rate alone. Do not condition on its effect, mana value, rarity or color.
3. Give each mechanic in the vocabulary a relation. A mechanic that stands apart adds a line. A tied mechanic replaces the trigger or prerequisite of the existing effect and keeps its quantity and target. A mechanic that holds the effect replaces the paragraph.
4. Forecast a second paragraph from mana value, rarity and color with the fit on all earlier years. Expect it to run a few points low.
5. Count every creature whose mechanic has no template as unsupported and leave it unchanged. Do not substitute a different mechanic silently.

## Limits

- The set inputs are read from the set's own other creatures. A generated set has no such creatures in advance, so both inputs become design settings. This study shows that they carry the information. It does not show that they can be predicted before the set exists.
- The forecast from set inputs alone was added after seeing the planned results, and the intervals ignore that choice. All three periods have informed earlier model selection.
- There are 30 sets. DFT and MH3 drive much of the gain for the mechanic rate, and the interval for that step is wide.
- The sample covers commons and uncommons. A mechanic that appears only at higher rarities or on other card types is missing from a set's list here.
- These forecasts describe printed designs. They make no claim about gameplay strength. ECL, TMT, SOS, MSH, HOB, FRA and TRK stayed closed.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.companion_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_companion_mechanics --catalog /path/to/atlas/input/tagged.json --out data/companion_mechanics_v1.json
python -m pytest -q tests/test_companion_mechanics.py tests/test_creature_ability_counts.py
```
