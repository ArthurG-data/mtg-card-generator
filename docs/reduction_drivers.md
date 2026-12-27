# What predicts the starting stats of creatures with cost reductions?

## Plan

Reuse the [transfer study](reduction_cost.md) and its signed power plus toughness (P+T) errors. These development cards have been studied before. This is an exploratory comparison of forecasts, with no new holdout claims. Keep the locked generator and seven reserved products untouched.

- The primary comparison is a joint model against one shared estimate on non-affinity designs costing four through seven in 2020–June 2025. Train on all earlier reductions including affinity, first before 2020 and again before 2024. Compare mean squared error (MSE), absolute error and paired 90% intervals resampling whole sets. Repeat including affinity, at three through nine mana with the previous extrapolation, and on the separate mana slot forecast. Check individual set omissions.
- Compare a shared offset, generic mana alone, maximum generic reduction, setup alone, payment alone, all three reduction properties together and mechanic names. Separate fixed gates from amounts that scale. Mark conditions that explicitly require an event this turn. Separate tapping from sacrificing or exiling and from simply checking state. The maximum is the available generic cost after printed limits including domain, party and emerge's alternative symbols. For convoke only the generic portion is in the forecast. Use the same cap and three-step limit for every model.
- Fit the offset in mana by least squares on the first P+T step. Use an unpenalized intercept and shrink each coefficient toward zero with five average observations of penalty. Use one indicator per category, and express size per three mana. Score fractional offsets by interpolating adjacent forecasts. Include the printed and one-lower benchmarks. Show whether a pattern holds across mechanics and how much training evidence each payment type has.
- For a direct supply check, measure the share of other common and uncommon cards in the same product that cost less and have a qualifying front type or subtype. Weight by catalogue frequency. Use individually identifiable classes for affinity, improvise, convoke and per-card graveyard conditions. Exclude token-only, mixed and ambiguous requirements. Compare the mechanic model with and without supply on the same eligible cards, fitted only on eligible earlier cards. Express supply per 25 percentage points. Check equal card weights. These are opportunities in a set. Deck composition, timing, whether a permanent survives or a card reaches the graveyard, and actual payments remain unobserved.

## Findings

**Setup is the strongest individual predictor in this comparison.** The combined model lowered MSE by 17.7% against a shared estimate and improved 14 of 17 forecasts across 12 sets. It did not establish an advantage over the earlier midpoint or the earlier mechanic-specific integer choices. Keep the estimates experimental.

| Forecast at four through seven mana, excluding affinity | MSE | Mean absolute error in P+T |
| --- | ---: | ---: |
| Printed cost | 2.853 | 1.319 |
| One mana lower | 2.818 | 1.334 |
| Shared estimate | 2.630 | 1.306 |
| Generic mana available | 2.655 | 1.316 |
| Maximum reduction | 2.468 | 1.256 |
| Payment type | 2.449 | 1.259 |
| Setup | 2.259 | 1.233 |
| Mechanic name | 2.588 | 1.295 |
| Setup, payment and maximum together | 2.165 | 1.196 |

The shared fit used 0.92 mana for 2020–23 and 0.82 for 2024–June 2025. The combined fit gave Purple Worm 0.70 mana for a death this turn, Writhing Necromass 0.81 for creatures in the graveyard and Shivan Branch-Burner 0.95 for convoke. These describe the mana equivalent of starting stats. The printed discount can be larger.

The combined change in MSE was −0.465 with a paired 90% range of −0.878 to −0.144 from 2,000 whole-set bootstrap draws. Omitting one test set at a time gave changes from −0.534 to −0.287. The gain appeared in both windows, from 2.58 to 2.19 on 14 designs and from 2.85 to 2.05 on the last three. Only two sets contributed to this last comparison. The alternative slot forecast gave 2.60 to 2.21.

The result depends on which creatures are included. For the 14 affinity designs alone, MSE rose from 1.82 to 1.93. Including them gave an overall change of −0.206 (90% range −0.461 to +0.012). Widening the non-affinity sample to three through nine mana gave 3.38 to 2.85 (difference range −1.47 to +0.27). The high end relies on extrapolation.

### What the rules tell us

- **Setup.** The model distinguishes a fixed saving from a saving that scales with qualifying resources. It also marks an explicit requirement that something happen this turn. Only Bone Picker and Siren Reaver supplied earlier examples of that timing condition for the first window. The later three were Purple Worm, Gnoll War Band and Search Party Captain.
- **Payment.** The first fit included 12 cards checking state or events, 15 tapping resources and four consuming cards or permanents. The updated fit included 31, 17 and five respectively. The only recent example in the last category was Hamlet Glutton with bargain. That is little evidence for pricing a sacrifice or exile separately.
- **Maximum.** Printed reductions and party or domain limits can constrain the generic portion. Emerge also requires the non-generic symbols in its alternative cost. The primary test allows multiple opponents for Gnoll War Band. Restricting it to one opponent gave MSE 2.175. Convoke can pay colored costs in play, while this comparison varies only generic mana.
- **Supply.** Among the six eligible recent non-affinity cards (four graveyard and two convoke), adding cheaper qualifying cards' share of the set increased MSE from 1.081 to 1.272, or 1.234 with equal weights. The weighted change had a 90% range of −0.008 to +0.532. With 12 eligible affinity cases added, MSE went from 2.354 to 2.404. For example, in DMU the weighted shares were 30.5% for Tolarian Terror and 52.2% for Writhing Necromass. These shares use other single-face commons and uncommons in the development sample, including reprints. They omit inserts and indirect enablers such as token producers. They cannot tell us which cards reach a player's graveyard.

### Follow-up checks

Refitting without the same-turn indicator raised MSE by 0.110. Purple Worm accounted for 91% of that net increase. Without that card, the timing contribution fell to 0.010, while the whole model still improved on the shared estimate by 0.287. Removing payment raised MSE by 0.085, removing the fixed-versus-scaling distinction raised it by 0.043, and removing maximum size lowered it by 0.001. Every individual removal had a 90% range spanning zero. The evidence for a specific price per condition remains weak.

Replaying the previous study on the same 17 cards gave MSE 2.103 for averaging the printed and one-lower forecasts, and 1.870 for separate integer choices by mechanic. Relative to the combined model the differences were −0.062 (90% range −0.84 to +0.64) and −0.295 (−1.45 to +0.49). The latter policy made a discrete choice from earlier losses. The mechanic-name row above uses a regularized fit with fractional offsets. The small sample does not distinguish these approaches reliably.

## Reproduction

The [audit](../scripts/audit_reduction_drivers.py) follows the plan in `2b8b49e`. The feature removals, individual contributions, duel check and previous policy comparisons are under `follow_up`. Each comparison uses the same later targets for both forecasts. The ranges describe variation across the observed sets and do not correct for repeated development studies.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_reduction_drivers --catalog /path/to/atlas/input/tagged.json --out /tmp/reduction-drivers.json
python -m pytest -q tests/test_reduction_drivers.py
```
