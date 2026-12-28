# Does the affinity budget transfer to other cost reductions?

## Plan

Repeat the [affinity experiment](flex_cost.md) on original common and uncommon designs in the development catalogue. Measure starting power plus toughness (P+T) after fixing entry counters once. Remove only the cost-reduction line and its associated keyword metadata before quoting the remaining rules. Exclude assist, which depends on another player, and cards combining the discount with cycling. Keep affinity as a reference and exclude it from the primary transfer score.

- Separate convoke, delve, improvise, emerge and affinity. Classify explicit reductions on the spell itself by graveyard dependence (including mixed conditions), battlefield state including devotion or party, or other events such as attacks and deaths.
- Use the same ordinary comparison pool and quadratic rules-adjusted P+T forecast as before. For 2013–19, fit on comparison cards from 2010 through the preceding year. For 2020–23 and 2024–June 2025, freeze the fits at the respective cutoffs. Test printed mana value and one, two or three generic mana lower, respecting colored symbols.
- Primary comparison on non-affinity designs at four through seven mana in 2020–June 2025: does a fixed one-mana reduction beat printed cost on mean squared error? Report absolute error, signed bias, counts and paired 90% intervals from resampling whole sets. Compare a shared discount with separate discounts and partial pooling. Fit all choices using earlier forecast errors only. Include affinity in the earlier pool. Break ties toward smaller discounts. For partial pooling add the average loss of five pooled examples to each group's sum of losses. Fall back to the shared choice for unseen mechanisms.
- Repeat on the separate mana slot model. Report earlier-only examples as descriptive checks. For a separate three-to-nine-mana sensitivity check, extend the final six-to-seven slope linearly above seven and report how it behaves on ordinary expensive cards. Keep extrapolations separate from the main conclusion.

A discount here is a candidate starting-body budget in mana units. The data contain no record of actual mana spent. No generation settings change and the seven reserved expansions stay closed.

## Findings

**Keep the affinity result specific to affinity.** On the 17 other recent designs across 12 sets, subtracting one mana helped nine and hurt eight. Mean squared error (MSE) fell just 1.2%, while mean absolute error (MAE) rose. Including the 14 affinity cards would make the MSE improvement look like 39%.

The [audit](../scripts/audit_reduction_cost.py) follows the plan in `c79fecd`. The main comparison covers printed costs four through seven in 2020–June 2025. Bias is predicted minus observed P+T. Lower errors are better.

| Budget for non-affinity creatures | MSE | MAE | Bias |
| --- | ---: | ---: | ---: |
| Printed | 2.853 | 1.319 | +0.850 |
| One lower | 2.818 | 1.334 | −0.854 |
| Shared estimate | 2.818 | 1.334 | −0.854 |
| Separate estimates | 1.870 | 1.189 | −0.465 |
| Partially pooled estimates | 2.818 | 1.334 | −0.854 |

The one-mana change in MSE was −0.036, with a paired 90% range of −2.02 to +2.31 from 2,000 whole-set bootstrap draws. Omitting one set at a time moved the estimate from −0.85 without AFR to +0.69 without MOM. The separate mana slot model also gave a near tie (2.79 to 2.77). On 30 earlier designs the change was much larger (3.41 to 1.22). Within the recent sample, the change reversed between 2020–23 (14 cards, 2.09 to 2.84) and 2024–June 2025 (three cards, 6.42 to 2.70).

### Which conditions matter?

| Mechanic | Cards | Sets | Printed MSE | One lower MSE | Cards improved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Explicit graveyard condition | 4 | 3 | 5.53 | 0.91 | 4 |
| Convoke | 2 | 1 | 6.03 | 0.53 | 2 |
| Battlefield state | 7 | 5 | 0.55 | 2.38 | 2 |
| Events such as attacks, deaths or bargain | 4 | 4 | 2.62 | 6.65 | 1 |
| Affinity, for reference | 14 | 11 | 5.08 | 1.82 | 10 |

The graveyard and battlefield results keep their respective directions when any one contributing set is removed. Both convoke examples come from MOM. The two earlier forecast windows for affinity reproduce the [previous results](flex_cost.md) at all four offsets.

The shared and partially pooled estimates both chose one mana. The separate estimates differed on the four event cards alone, keeping their printed costs based on just two older examples. Purple Worm accounts for 80% of the gain over the shared estimate. Its 8/7 body already exceeds the printed-cost forecast by 2.68 P+T. Subtracting one mana increases that miss to 4.48. The separate estimate's MSE difference against the shared estimate was −0.95 (90% range −2.57 to +0.10). Including affinity reverses their ranking, since the first affinity choice relied on a single earlier card.

### Wider mana range and historical coverage

At three through nine mana, one lower improved 15 of 25 recent non-affinity predictions. MSE fell from 4.38 to 3.26 (difference range −3.18 to +1.53). Six of seven graveyard cards improved. Battlefield cases were close to tied at 4.76 versus 4.68. Treat forecasts above seven with caution. On ten ordinary eight- or nine-mana cards, the extrapolation missed low by 2.52 P+T on average and had MSE 12.75.

- Delve improved on four of five earlier cards across two sets (MSE 3.87 to 0.60). Improvise improved on five of nine (3.21 to 1.33), all from AER. Neither mechanic had a recent test case.
- Seven early emerge cards from EMN favored two mana lower (MSE 0.18). On the only later example, the eight-mana Twisted Riddlekeeper, two lower scored 4.08, against 3.24 at printed cost and 0.01 at one lower.
- Convoke improved on seven of nine earlier designs from three sets (4.93 to 1.83). Adding the three-mana Halo Hopper to the recent group still leaves only MOM.

### Follow-up checks after seeing the results

All four main graveyard examples cost seven mana. Quoting six instead of seven helped Tolarian Terror, Writhing Necromass, Eddymurk Crab and Hollow Marauder. The same change increased MSE on 19 ordinary seven-mana cards (7.29 to 8.27) and on the other four non-affinity reductions at seven (3.84 to 6.41). Only Eddymurk Crab had a recent ordinary match on cost, colored symbols, frame and rarity. Its match had the same P+T. More examples across costs and colors are needed to separate a graveyard effect from those design choices.

The near-symmetric biases motivated averaging the two P+T predictions. This midpoint scored MSE 2.10 and MAE 1.16 on the 17 recent cards. Its 90% MSE difference ranges included zero against both printed (−1.75 to +0.43) and one lower (−1.87 to +0.26). It lost to one lower in 2013–19 (1.74 versus 1.22) and in the three-card latest period (3.70 versus 2.70). Keep this exploratory comparison separate from the preselected budgets.

## Reproduction

The wider sample covers 84 designs after excluding nine assist cards and two with cycling. The output includes per-card signed errors for all four quadratic forecasts and the follow-up checks under `exploratory`. The seven reserved expansions remain closed and the locked model and generator are unchanged.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_reduction_cost --catalog /path/to/atlas/input/tagged.json --out /tmp/reduction-cost.json
python -m pytest -q tests/test_reduction_cost.py
```

The [setup and payment study](reduction_drivers.md) tests whether timing, available resources and maximum savings explain these differences.
