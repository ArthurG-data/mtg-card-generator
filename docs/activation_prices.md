# What changes when the same effect requires activation?

## Plan

Keep the vanilla and keyword reference from `40226bc` and the color frequencies fixed. Use development data only. Leave the seven reserved expansions closed.

1. Identify creatures with a single non-keyword paragraph. Compare literal entry effects against activated effects with the same normalized instructions after the trigger or payment. Exclude variable and unrecognized payments. Separate fixed mana, tapping, sacrificing the source, and sacrificing something else. A reusable source can still face other restrictions. Count exact matches on stats, symbols, rarity, frame and keywords. Where these are scarce, compare printed mana minus the frozen keyword quote within shared effects. Show the available evidence before interpreting a payment difference.
2. Check the 2020–23 and 2024–June 2025 periods separately. Report the error in the predicted mana addition by payment. For context, compare earlier designs as well. Do not infer a separate repeatability price when a payment already determines whether the source survives.
3. Compare the current forecast with keeping 0%, 25%, 50%, 75% or 100% of the final ability adjustment on eligible activations. Use the [previous selection rule](ability_pricing.md) on 2020–23 only. Also try selecting by payment group with a minimum of 20 observations and the pooled choice elsewhere. Leave entry effects alone. Compare to the exploratory 75% weight on single-paragraph commons. Check both mana RPS and joint power/toughness Brier scores in the later period with paired 90% intervals resampling sets.
4. Check the same policies on paired generated sets with pre-2024 prices and identical random draws. Compare exact pair frequencies in the [validation groups](color_validation.md). Keep fallback slots and verify legality. No change to generation in this study.

## Decision

**Keep the generator unchanged.** Accounting for the activation payment improved mana forecasts on the eligible historical cards. It barely changed the accuracy of generated power/toughness pairs. The [saved report](../data/activation_prices_v1.json) includes both tests.

## How much less does the same effect cost on activation?

For each card, subtract the [frozen vanilla and keyword estimate](ability_pricing.md) from its printed mana value. This estimates the remaining casting cost. It includes any errors in those earlier layers. The calculation never adds activation mana to casting mana.

The [audit](../scripts/audit_activation_prices.py) removes fixed starting counters, reminder text and classic keyword lines. It accepts one remaining line with a literal entry trigger or an activation paid with fixed mana symbols, tapping, sacrifice or a combination. It matches the entire instruction after the trigger or cost, ignoring case, extra whitespace and a final period. A separate keyword mechanic disqualifies the line. Unlike the earlier timing check, this comparison can match literal effects even when the rules reader cannot classify every word.

Within each shared instruction, average the activated residuals and subtract the average entry residual. Give every instruction the same weight.

| Years | Shared instructions | Activated cards | Entry cards | Mean difference in casting mana |
| --- | ---: | ---: | ---: | ---: |
| 2010–19 | 20 | 37 | 47 | −0.26 |
| 2020–23 | 11 | 24 | 23 | −0.18 |
| 2024–June 2025 | 4 | 7 | 5 | −0.19 |
| All periods together | 34 | 84 | 102 | −0.18 |

Pooling allows matches across periods. Twenty of the 34 instructions were cheaper on activation. Leaving out one instruction at a time gave pooled differences from −0.23 to −0.13 mana. In the latest period alone the range was −0.47 to +0.15. Matching exact starting stats and rarity as well left 14 groups across all periods (−0.32 mana). None also matched casting symbols, classic keywords, frame and product family. These data cannot isolate a causal price.

| Same instruction across all periods | On entry, mana above frozen quote | Activated, mana above frozen quote |
| --- | ---: | ---: |
| Draw one card | 1.34 (14 cards) | 0.14 (14 cards) |
| Draw one and discard one | 0.56 (5) | 0.10 (10) |
| Scry 1 | −0.25 (6) | 0.30 (7) |

The negative scry estimate means that the earlier layers already overpredicted the printed cost. Applying the draw discount to every effect would miss these differences.

## Which payment matters?

- **Mana.** Within identical effects with the same tapping and sacrifice requirements, one additional activation mana corresponded to 0.07 less casting mana across 179 cards in 41 groups. The estimate rose to 0.25 less across the 40 recent cards in 13 groups. The calculation centers mana and casting residuals within each group and fits a common slope.
- **Tapping.** Holding activation mana value and sacrifice text fixed left two groups with and without a tap. They pointed in opposite directions.
- **Sacrifice.** At equal activation mana and tapping requirements, only one instruction had both a self-sacrifice and a no-sacrifice version. Two had versions with and without another sacrifice requirement. The latter category can include sacrificing a creature without specifying which creature.
- **Repeatability.** The follow-up comparing the same instruction with and without an explicit once-per-turn restriction at the same activation mana, tapping and sacrifice requirements left four groups, all involving older designs. Two were cheaper with the restriction. Sacrificing the source consumes it, while tapping limits availability. A source that survives payment can still face other restrictions. Separate fixed prices for those differences would be premature.

## Testing the forecast

The experiment keeps the candidate bodies and all earlier prices fixed. A 25% weight uses 25% of the final mana distribution and 75% of the frozen keyword distribution. The activation cost printed in the rules stays the same. The 2020–23 selection minimized joint body Brier subject to not increasing mana ranked probability score (RPS). All five payment groups reached the planned 20-card minimum. The pooled choice was 25%.

| Activation cost | 2020–23 cards | Later cards | Selected weight | Later mean forecast minus printed mana before adjustment |
| --- | ---: | ---: | ---: | ---: |
| Mana alone | 62 | 18 | 0% | +0.32 |
| Tap alone | 28 | 8 | 25% | −0.17 |
| Mana and tap | 28 | 11 | 50% | +0.30 |
| Sacrifice the source | 20 | 8 | 25% | +0.55 |
| Other sacrifice | 28 | 11 | 50% | +0.35 |

Sacrifice categories include additional mana or tapping. The zero weight on mana-only activations means the frozen forecast scored best under the selection rule. Individual effects may still be valuable. The tap-only error changed sign between periods.

On the 56 later activated cards, the payment-specific rule reduced mana RPS from 0.2470 to 0.1924 (22.1%) and joint body Brier from 0.7480 to 0.7187 (3.9%). Paired 90% intervals for changes were −0.1019 to −0.0096 and −0.0546 to −0.0045. Using a single 25% weight scored almost as well on mana (0.1929).

| Policy | Mana RPS on 735 cards | Joint Brier on 735 cards | Generated pair distance |
| --- | ---: | ---: | ---: |
| Existing color budget | 0.3651 | 0.8637 | 0.4568 |
| One activation weight | 0.3610 | 0.8622 | 0.4529 |
| Payment-specific weights | 0.3610 | 0.8615 | 0.4564 |
| Prior single-paragraph common experiment | 0.3512 | 0.8585 | 0.4542 |
| Payment-specific first, common experiment elsewhere | 0.3491 | 0.8569 | 0.4548 |
| Default generator | — | — | 0.4429 |

Lower is better in each column. The last combination was exploratory. Its advantage over the common experiment was uncertain for both historical scores. The activation-only rules leave entry prices unchanged. The common experiment can also affect entry abilities.

Only **one of the 22 black designs at five or six mana** qualified for the activation adjustment. Payment-specific pricing raised the expected number starting at five power from 5.24 to 5.30 against 13 observed. The next diagnostic should examine the other 21 designs, starting with which entry effects, conditional benefits and costs the last layer recognizes. A general black discount would extend beyond this evidence.

## Paired generation check

[Generation replay](../scripts/audit_activation_sets.py) used seeds 241–280 and 249 slots per draft, comparing five pricing policies and the default generator on identical designs. All 240 drafts passed validation. Each method covered 3,913 common and uncommon creatures including 22 fallback slots in the baseline. We checked the baseline draws against the actual color budget on all 105 eligible creatures in seed 241.

Using [the earlier grouping rule](color_validation.md), 3,445 slots matched across 60 groups. The payment-specific policy changed 172 bodies across 573 eligible activation slots. The change in total variation distance was −0.0004 (90% interval −0.0057 to +0.0029). The pooled policy changed 221 bodies and scored best among the color budgets, but its interval also included zero. Historical results resample whole printed sets 2,000 times. Generated results resample printed sets and paired seeds 1,000 times. These development checks cannot establish gameplay strength.

## Reproduction

The plan is in `047d9fe`. The follow-ups include the two intermediate matching levels, the once-per-turn condition, individual effect examples and the combined policy. Model selection used previously studied development periods. The generator, frozen reference and reserved expansions are unchanged.

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_activation_prices --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_activation_prices.py tests/test_color_generation.py tests/test_ability_pricing.py tests/test_color_budget.py tests/test_mana_layers.py
```
