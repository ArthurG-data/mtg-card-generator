# What does a +1/+1 counter cost the creature?

## Decision for Epic #21

**Budget the effective starting power and toughness once, then choose how the card represents them.** After paying for the other effects, use the funded pair (P, T) as the target. For a fixed number N of +1/+1 counters present as the creature enters, print (P − N, T − N). Only use nonnegative printed values. Both dimensions must match the target on entry. The starting counter line consumes no second rules charge.

The [local model](../models/starting_size.py) enumerates all such representations. A funded 3/3 can be a printed 3/3, a 2/2 with one counter, a 1/1 with two or a 0/0 with three. They have the same starting stats. Their gameplay can differ when effects care about counters. Price the ability to move, spend, multiply or later add counters separately. Track tokens outside the creature's own stats.

This applies to fixed **enters with** instructions. Keep existing triggered and conditional abilities distinct. A trigger has to resolve before it grants the counter. The audit examines alternative designs without rewriting any existing card. The [opt-in effect pilot](effect_budget.md) now uses this representation and validates the body on entry.

## Three distinct quantities

1. **Body on entry** includes fixed counters the creature enters with. A 0/0 with modular 2 starts as a 2/2. A 0/0 waiting for its own trigger cannot survive on its own. The [starting size reader](../models/starting_size.py) recovers 57 of the 71 otherwise eligible 0/0s across the development catalogue. It leaves 14 unresolved. Only two of the recovered cards are in the recent reference.
2. **Body after triggers** also includes fixed counters placed on that creature by its own entry trigger, assuming it resolves. This is the primary measure. A later attack, an activation or a condition receives no guaranteed increment. A counter that can be spent still contributes to starting size. Future uses require separate evaluation.
3. **Immediate board stats** add the printed P+T of fixed creature tokens created on entry on both sides of the comparison. This counts stats without assigning a gameplay value to an extra creature, a keyword, removal risk or counter synergies. The [token reader](../scripts/audit_rules_gap.py) misses some multi-part printed instructions.

## Does the comparison hold up?

The audit uses seeds 1–80, with 249 cards per set. It replays the word budget, the rules budget and an experimental counter price on the same 7,822 eligible common and uncommon designs. The pre-2024 fit uses a reference of 735 printed creatures from 2024 through June 2025. The pre-2020 fit uses a separate reference of 1,599 creatures from 2020–23. Only the budgets are frozen at these cutoffs. The generator has seen newer cards. Both references are development data. All seven reserved sets stay closed.

As in the [previous study](rules_gap.md), a match requires five printed creatures at the same mana value (7+ pooled), flying status and amount of other text (0, 1–12 or 13+ words). Distribution distance is the mean absolute difference across 200 corresponding quantiles within each group, weighted by generated counts. Lower is closer.

| Printed reference | Matched designs | Word budget | Rules budget | Fixed two-point price | Split when feasible |
|---|---:|---:|---:|---:|---:|
| 2024–June 2025 | 5,624 | 0.422 | **0.364** | 0.373 | 0.368 |
| 2020–23 | 7,388 | 0.388 | 0.361 | 0.359 | **0.357** |

The rules budget beats the word budget after excluding each of the nine recent sets and each of the 21 earlier sets, one at a time. Each omission rechecks the minimum group size. Paired resampling of generated and printed sets (300 draws) gives a 90% range for the improvement of 0.005–0.071 recently and 0.007–0.063 earlier. Both experimental changes have ranges spanning zero in both periods. All comparisons are exploratory.

The advantage depends on what we match. On 2,582 recent designs with enough exact mana costs, distances are 0.464 for words and 0.454 for rules. With rarity matched, they are 0.439 and 0.419 on 4,795 designs. Recomputing length after taking out the fixed counter clauses changes which cards qualify. Among 5,187 designs qualifying either way, the rules advantage is 0.032 using original lengths and 0.036 using the remaining text.

## The mean hides two opposing effects

The recent rules budget averages −0.048 after counters resolve. The groups below split generated designs by fixed entry effects. Each uses the full printed reference for its matched groups, since direct matches on these particular effects are sparse. “Only” distinguishes the two entry effects and allows other abilities. These gaps describe the mix of designs within a group. They cannot establish an individual ability price.

| Generated design | Matched | Body after counters | Including tokens |
|---|---:|---:|---:|
| Counter only | 716 | +1.054 | +0.967 |
| Tokens only | 563 | −1.253 | +1.037 |
| Both | 83 | −0.076 | +2.051 |
| Neither | 4,262 | −0.073 | −0.147 |
| All | 5,624 | −0.048 | +0.146 |

The two seed batches show the same pattern against a shared printed reference. Counter-only gaps are +1.078 and +1.030. Token-only body gaps are −1.313 and −1.200. In 2020–23 the corresponding pooled gaps are +1.258 and −1.368.

**Artifact creatures are worth tracking separately.** Among 256 matched to printed artifact creatures, counting tokens changes the recent rules gap from −0.472 to −0.058. The word budget has the closer body distribution (0.359 vs 0.504), but the rules budget is closer for immediate board stats (0.309 vs 0.530). Only 256 of the 739 generated artifact creatures have enough printed comparisons. Enchantment creatures have none in this period. A blanket artifact discount would be premature.

## Remove just the counter line

For each of the 849 generated creatures with a fixed self-counter trigger, replay the builder with the same seed, cost, rarity, other text and constraints, removing only that line. The fixed-price variant first prices the remaining text and then adds two points. This avoids billing the counter through the generic text charge as well. Neither the edited control nor the experimental quote is used in production.

The recent fit builds all three versions on 832 cards. The rules model charges an average of 1.512 before rounding and gives up 1.465 in actual body size. After the +1/+1 counter resolves, the card is **0.535 larger** than its control. The excess averages 0.272 when the trigger is the entire text and 0.722 with other text. The earlier fit gives +0.653 overall.

The fixed two-point charge reduces the recent excess to +0.085. A failed initial proposal can cause the builder to redraw the allowance. Across all 849 cards, designs requiring another attempt rise from 30 to 64, including failures. Unaffordable designs rise from 4 to 11, ten of them at one mana under the fixed charge. Six other cards lack historical support for either price. Whole-set metrics retain the original fallback body when construction fails.

An alternative is to build the control body first and subtract one power and one toughness for the counter only if the printed body remains legal. Otherwise keep the rules budget outcome. This preserves the control's final dimensions on 627 of 849 cards. It works for only 23 of 78 one-mana designs, 128 of 229 at two mana, 174 of 218 at three mana and 145 of 156 at four mana. It keeps the original trigger wording and applies the generator's current combat and toughness constraints.

## What fits and what comes next

On the same 849 designs, the audit first removes the fixed self-counter trigger and builds the control using the original seed. With the pre-2024 fit, 813 bodies can represent at least one counter as they enter. Of these, 207 can use a printed 0/0. Thirty controls have no power to exchange and six lack historical support. The 813 includes 186 more candidates than the original trigger test. The pre-2020 fit gives 810 candidates, including 197 possible 0/0s. These counts establish feasibility only.

**[Pilot follow-up](effect_budget.md).** Test a generator option that pairs counters with a use for them, starting with the automatic fallback on cheap creatures. Keep the plain body available. Preserve sampled triggers, avoid increasing the allowance and validate survival at the correct time. Export printed stats, counters and effective stats in the same ledger. Compare entry-effect frequency, missing rules text, failed builds, body size and total immediate stats against the current generator on paired seeds. A larger pool of feasible counter designs alone does not warrant increasing their frequency.

## Reproduce locally

Run from the repository root with the pinned catalogue. The [audit](../scripts/audit_counter_price.py) verifies both original seed batches against the saved study before scoring. The JSON keys `2024` and `2020` denote the two training cutoffs. In `vs_rules`, positive means the alternative has lower distance than the rules budget.

```bash
OPENBLAS_NUM_THREADS=1 python scripts/audit_counter_price.py --catalog /path/to/atlas/input/tagged.json --out /tmp/counter-analysis.json
python -m pytest -q tests/test_counter_price.py tests/test_starting_size.py
```
