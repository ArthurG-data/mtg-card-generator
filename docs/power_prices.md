# Can progressively cheaper power improve mana forecasts?

## Plan

Test the [observed power prices](mana_threshold.md) on the same chronological splits as the [locked hybrid](mana_stats.md). This is an offline development comparison. Preserve the generator, locked implementation and seven reserved sets. These development periods have been studied previously.

- Change only power in the vanilla fit, including its green term. Keep toughness linear. Apply the transformation to training and query bodies. Use real stats in the subsequent keyword and ability fits. Refit every layer using only earlier cards. Verify that the linear replay matches the saved baseline and compare the earlier single bend and empirical neighbors too.
- Compare five fixed concave shapes. Try three logarithms of one plus power divided by 6, 2 or 0.5, normalized to equal two at two power and to span two units from one to three. Two more curves stay linear through two or three power and then use a logarithm with continuous slope, on scales of two and one respectively. These transformations never decrease. Coefficients are learned from vanilla cards alone.
- Select by lowest full-card ranked probability score (RPS) on 2020–23 alone. The main comparison is that choice against the lock in 2024–June 2025. Report absolute error, signed bias, paired 90% intervals resampling sets and the effect of leaving out individual sets. Show 2010–19 separately.
- Compare vanilla, simple keyword and other designs, power zero, one to three, four to five and six or higher. Check P+T at most ten separately from larger creatures, and remove the 12/8. Compare green to other monocolor designs. Probe vanilla price increments at constant toughness across colors. Check that differences survive the later layers before recommending any model change.

## Findings

**Keep the linear baseline for now.** A progressive discount after two power won the 2020–23 comparison by 3.6% against the lock. The advantage disappeared on the next 735 designs. All five candidates scored slightly worse than the lock on the latest period.

Ranked probability score measures error in the full predicted distribution over mana costs. Lower is better. The earlier single bend learns two straight slopes. The two logarithmic tails instead reduce each successive increment.

| Vanilla power feature | 2010–19 | 2020–23 selection | 2024–June 2025 check |
| --- | ---: | ---: | ---: |
| Cards | 2,955 | 1,599 | 735 |
| Locked linear | 0.4560 | 0.3896 | 0.3795 |
| Empirical neighbors | 0.4811 | 0.3802 | 0.3602 |
| Earlier single bend after three | 0.4497 | 0.3828 | 0.3830 |
| Gentle logarithm | 0.4493 | 0.3817 | 0.3800 |
| Medium logarithm | 0.4498 | 0.3778 | 0.3805 |
| Strong logarithm | 0.4613 | 0.3777 | 0.3811 |
| Logarithmic tail after two | 0.4453 | 0.3755 | 0.3801 |
| Logarithmic tail after three | 0.4452 | 0.3771 | 0.3819 |

In the latest nine sets the selected model's difference against the lock was +0.00054 (paired 90% range −0.00803 to +0.00817). Omitting one set at a time gave −0.00175 to +0.00373. Its mean absolute error for the median price improved from 0.544 to 0.529 mana, and average overpricing eased from 0.126 to 0.122. Empirical neighbors still led on the primary metric by 0.01988 (0.00733 to 0.03332).

### What changed?

The selected feature equals power through two. Above two, use `2 + 2 × log(1 + (power − 2) / 2)` with the natural logarithm. The vanilla model learns a new price per transformed unit. Even where the input stays the same, refitting can change the price. For example, for a common blue vanilla creature with one blue symbol and three toughness, the illustrative expected 2024 price of moving from one to two power rose from 0.77 to 1.07 mana. Moving from four to five fell from 0.79 to 0.55. The legal cost floor and integer mana bins also affect these expected increments.

Across all 735 later cards, the change in score was −0.00324 using the vanilla estimate alone, −0.00171 after applying keywords and +0.00054 after accounting for other rules. These comparisons use the same target cards at each stage. The latest sample has only two actual vanilla creatures and one simple keyword design. The other 732 cards determine most of the final score.

### Which bodies benefit?

The latest-period results show how a nearly flat average hides two large changes. Bias is predicted mean mana minus printed mana.

| Starting power | Cards | Locked RPS | Selected RPS | Locked bias | Selected bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 19 | 0.3429 | 0.4298 | −0.13 | −0.31 |
| 1 | 139 | 0.3191 | 0.3160 | +0.10 | −0.01 |
| 2 | 236 | 0.3205 | 0.3176 | −0.01 | +0.01 |
| 3 | 186 | 0.3659 | 0.3894 | +0.15 | +0.27 |
| 4 or 5 | 134 | 0.4770 | 0.4749 | +0.22 | +0.19 |
| 6 or higher | 21 | 0.9745 | 0.7739 | +1.21 | +0.90 |

The 21 designs with six or more power spanned all nine sets. Their score fell 20.6%, but empirical neighbors did even better at 0.5974. Omitting the 12/8 still gave a 13.8% gain against the lock on the remaining 20 cards (change −0.1221, paired 90% range −0.1935 to −0.0407). On the 186 three-power cards the score rose by 0.0235 (+0.0046 to +0.0427). Multiplying each change by its card count, the three-power loss alone offsets the six-plus gain.

Splitting by combined size gave a similar result. The selected curve lowered error by 19.0% on the 26 designs above ten combined stats but raised it by 1.8% on the remaining 709. In 2020–23 the corresponding changes were −31.1% on 60 cards and −1.1% on 1,539. Pooling the two periods puts 92% of the net gain on the 86 bodies above ten. This pooled result includes the selection period.

For the latest 127 monocolor green cards, scores moved from 0.4524 to 0.4495. For 494 other monocolor cards, scores moved from 0.3551 to 0.3607. Both differences had 90% ranges spanning zero.

### Holding the early power prices fixed

A follow-up kept the original vanilla coefficients and scale. For cards used to fit keywords and remaining abilities, and for new designs, apply each logarithmic tail to power only when evaluating the vanilla estimate. This preserves the vanilla price exactly through the chosen cutoff. The later adjustments can still shift because their training residuals change.

| Vanilla treatment | 2020–23 | 2024–June 2025 | Latest P+T ≤ 10 | Latest P+T > 10 |
| --- | ---: | ---: | ---: | ---: |
| Locked | 0.3896 | 0.3795 | 0.3625 | 0.8448 |
| Refit with tail after two | 0.3755 | 0.3801 | 0.3689 | 0.6842 |
| Preserve prices through two | 0.3892 | 0.3877 | 0.3754 | 0.7239 |
| Preserve prices through three | 0.3820 | 0.3815 | 0.3704 | 0.6848 |

Both fixed-price versions reduced error on large bodies. Neither improved the overall latest score. The practical issue is overpricing large creatures while keeping common three-power designs accurate. The results support a targeted investigation of the upper range. They do not justify replacing the full price curve.

## Reproduction

The [audit](../scripts/audit_power_prices.py) follows the plan committed in `d3f87f2`. It checks every probability at all three layers against the unmodified locked model for the linear replay and verifies saved metrics on all 5,289 designs. The fixed-price variants, individual one-, two- and three-power breakdowns, and removal of the 12/8 specifically within six-plus power are follow-ups. Intervals use 2,000 paired whole-set bootstrap draws. Small subgroups and repeated testing on these development periods limit generalization.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_power_prices --catalog /path/to/atlas/input/tagged.json --out /tmp/power-prices.json
python -m pytest -q tests/test_power_prices.py tests/test_mana_curves.py
```

The [color and threshold comparison](color_thresholds.md) tests a query-only discount above four or five and separates access to high stats from their mana price.
