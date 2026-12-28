# Is six mana a distinct creature budget?

## Comparison plan

Start from printed mana value and forecast the starting body and rules. This reverses the [earlier pricing question](mana_access.md). Use original common and uncommon creatures at one through seven mana from the pinned development catalogue. Only 16 recent creatures cost eight or more. Count fixed entry counters once and keep later triggers in the rules.

- Measure starting power plus toughness (P+T), the number of distinct recognized keywords and effect types, and P+T after holding recognized rules and amounts fixed. The count includes drawbacks and omits unrecognized effects. It measures variety, not strength. The rules-adjusted body is a proxy for the budget at a common mix of abilities.
- Compare the adjusted gain from five to six with the average gains from four to five and from six to seven. This contrast is zero for any quadratic curve. Also compare six with the midpoint of five and seven to check for a local bump. Account for set, frame, rarity, colored symbol count and color. Report approximate 95% intervals clustered by set. Repeat for the 2010s, one colored symbol only, sets containing all three costs from five to seven, and after excluding recognized cycling or cost reductions.
- Compare linear, quadratic and cubic curves with a quadratic plus a six-only bonus, a quadratic plus a step at six and above, and seven separate budgets. Fit the same other features, with seven-year half-life, separately for each outcome. Six-only and step coefficients are free to go negative. Do not tune on later sets.
- Primary predictive checks are mean squared error of rules-adjusted P+T for separate budgets versus a quadratic across all costs, and for the six-only term versus a quadratic at six mana. Check the cubic too. Train on earlier years for 2020–23 and 2024–June 2025. Use the latter as the main check. Separately train through June 2025 and check EOE, SPM and TLA together. These three expansions were opened previously. All seven final sets stay closed.

The comparison can identify patterns in printed designs and test whether a slot table helps predict later designs. Integer prices alone cannot distinguish a deliberate tier from every possible smooth curve.

## Result

**Keep the smooth stat budget.** Six-mana creatures gain about as much body as the neighboring costs would suggest. Their extra rules are interesting for a different reason. Cycling is unusually common at six mana.

### What the next mana buys

The 2,318 designs from 2020 through June 2025 span 30 sets. The table estimates each cost at the same mix of colors, colored symbol counts, rarities, frames and sets. P+T also holds the distribution of rules constant. The effect counts let the rules vary. The last column shows raw counts.

| Mana | Cards | Adjusted P+T | Gain | Distinct keywords and effects | With cycling |
|---:|---:|---:|---:|---:|---:|
| 1 | 212 | 2.37 | — | 1.93 | 2 |
| 2 | 632 | 3.55 | +1.18 | 1.82 | 4 |
| 3 | 612 | 4.74 | +1.18 | 1.96 | 2 |
| 4 | 412 | 6.05 | +1.31 | 1.95 | 3 |
| 5 | 267 | 7.62 | +1.57 | 1.92 | 2 |
| 6 | 135 | 9.10 | +1.48 | 2.20 | 28 |
| 7 | 48 | 10.77 | +1.67 | 2.33 | 6 |

The five-to-six gain fell **0.14 P+T below** the average of its neighbors (95% interval −0.60 to +0.32 for the difference). The six-mana estimate also sat 0.10 below the midpoint of five and seven (−0.39 to +0.20). Without controlling for abilities the excess gain was +0.18 (−0.39 to +0.75). None establishes a six-mana bonus.

The rules-adjusted excess was +0.13 in the 2010s, −0.16 across the 22 recent sets represented at all three costs, and −0.16 after removing recognized cycling and explicit cost reductions. Removing the 12/8 in a follow-up gave −0.22. Every interval included zero. Only six seven-mana designs required exactly one colored symbol, making that narrower comparison imprecise.

### What changes at six

Cycling appeared on **28 of 135** six-mana designs (20.7%), versus 2 of 267 at five (0.7%) and 6 of 48 at seven (12.5%). The six-mana examples came from nine sets.

The adjusted increase from five to six was 0.273 distinct keywords and effects per card (95% interval 0.115 to 0.431). As an exploratory check, keep every card and omit just the cycling tag from its count. The increase drops to 0.084 (−0.085 to +0.254). Cycling accounts for about 69% of the increase. The excess over the neighboring gains drops from +0.219 to −0.004.

The single-symbol subset warrants caution. Its effect count rose more sharply at six, with an excess of 0.71 (0.24 to 1.19). Omitting cycling brought that excess to 0.38 (−0.07 to +0.82). With so few seven-mana cards there, this is a lead for future testing.

### Do tiers help predict later designs?

The table shows mean squared error in starting P+T given the rules. Lower is better. The test used 733 creatures from nine development sets in 2024–June 2025. Of those, 43 six-mana creatures came from eight sets.

| Forecast | All mana values 1–7 | Six mana only |
|---|---:|---:|
| Linear | 1.2396 | 3.9212 |
| Quadratic | 1.2406 | 3.9911 |
| Cubic | 1.2425 | 3.9882 |
| Quadratic plus a six-only adjustment | 1.2409 | 3.9982 |
| Quadratic plus a step from six | 1.2419 | 4.0018 |
| Separate budget for each mana value | 1.2390 | 3.9953 |

Separate budgets reduced error by 0.13% overall versus the quadratic. The paired difference was −0.0016 (90% interval −0.0071 to +0.0028). At six mana the six-only adjustment increased error by 0.18% (+0.0071, interval −0.0164 to +0.0281). We resampled whole sets 2,000 times. The 2020–23 results were similar, with a 0.04% reduction overall and a 0.33% increase at six. The three previously opened expansions favored separate budgets by 0.72% overall, but only ten creatures cost six and they came from two sets.

For forecasting the **count of effects**, the six-only term reduced six-mana error by 2.59% in 2024–June 2025. Omitting the cycling tag from both training and scoring reduced that advantage to 0.02%. That check was added after seeing the counts. The ten later six-mana cards give too little evidence to generalize the pattern.

### Interpretation and reproduction

The results support testing how often expensive designs offer a cheaper alternative use, such as cycling, before changing the stat budget. The observed association does not establish design intent or gameplay value. Generation, the experimental mana baseline and the seven untouched sets remain unchanged.

The comparison plan and models were committed in `675240f` before scoring. The forecasts apply the same ridge penalty to shared features and leave the cost terms unpenalized. They use product family and release year instead of unavailable future set effects. The JSON also includes absolute errors, bias, interval estimates and sensitivity checks. Omit `--opened` for the development-only run.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_mana_tiers --catalog /path/to/atlas/input/tagged.json --opened --out /tmp/mana-tiers.json
python -m pytest -q tests/test_mana_tiers.py
```

The [alternative uses study](mana_flexibility.md) separates landcycling from ordinary cycling and tests how often expensive creatures can reduce their casting costs or offer an earlier play.

The [four-mana study](mana_threshold.md) separates changes in the power and toughness budgets from the price of an extra point of power.
