# Choosing effects within a creature budget

**Keep this pilot opt-in.** It reduces automatic entry bonuses, but the generated creatures still get them about five times as often as the printed reference. Body sizes move further from the reference. The next experiment should test how much of the budget to reserve for the creature itself.

## Try it

```bash
python scripts/run_poc.py --seed 42 --effect-budget --budget-out choices.json --output pilot.csv
```

This enables the [rules budget](rules_budget.md) and changes one decision in the first draft of common and uncommon creatures. The generator already pairs sampled triggers with effects. When draw, token creation or counters are left over, it normally adds an automatic entry trigger for each. The [pilot](../generation/effect_budget.py) replaces those leftovers with **at most one** choice. It requires an exact, unique match to the automatic text. Explicit pairs, unrelated lines, unsupported costs and rare or mythic designs stay on their existing paths.

1. Draw one allowance using mana value, colored symbols, rarity and year. Keep the draw and rounding sequence fixed across alternatives.
2. Check color and keyword constraints and exclude repeated tags. Price each complete alternative with the retained text. Draw can happen on entry, on death or by activation. Tokens can arrive on entry or death. A creature can grow by attacking or activating, or enter with a counter and give another creature a counter when it dies.
3. Keep alternatives that leave a legal body. If a recognized action already exists, use the historical share of multi-action designs at that rarity and mana value to decide whether to add another. This estimate uses distinct frequency/effect pairs, pools 7+ mana and adds one observation on each side. A single clause can have multiple effects.
4. Weight feasible effects by their historical timing and effect counts for the card's colors, plus one. A multicolor example can contribute once per shared color. Keep the body alone if no effect fits. If even the retained design cannot be funded, keep the original card and record the failure.
5. Spend the remainder on effective power and toughness. For the death ability, exchange one power and toughness for a fixed starting counter. The ability to give another creature a counter is priced separately. [Starting size](starting_size.md) explains why a delayed trigger cannot save a printed 0/0.

The budget export records candidates, historical counts, unrounded prices, affordability, chosen text, printed and effective stats under `history[].design.stat_model.selection`. The ledger reconciles the effective body. For example, in the pre-2024 replay, seed 133, slot 65, Radiant Paladin costs `{W}`. Its three points buy a 1/1 with one point spent on abilities after rounding. It prints as a 0/0 entering with a +1/+1 counter. Flying, scry and its conditional death ability remain in the rules calculation.

## Paired study

[Results](../data/effect_budget_v1.json) cover 120 first drafts of 249 cards each. Each method receives identical designs and body seeds. We used seeds 1–40 and 81–120 during development, then froze the choice policy before running 121–160. The budgets and effect counts use pre-2024 data. The rest of the generator has seen newer designs. All batches use the same 735 printed development creatures from 2024 through June 2025. The seven reserved sets remain closed.

Each pair below shows rules budget → pilot. Rates include all eligible common and uncommon creatures with positive, supported mana syntax, including unchanged fallback designs. Entry stats count fixed self-counters and fixed creature tokens, assuming entry triggers resolve. They exclude conditional and later effects.

| Seeds | Creatures | Entry stats | Blank text | Failed to pay | Built after retry |
|---|---:|---:|---:|---:|---:|
| 1–40 | 3,950 | 18.15% → 10.05% | 13.44% → 13.44% | 7 → 3 | 35 → 19 |
| 81–120 | 3,935 | 19.19% → 10.27% | 13.39% → 13.39% | 3 → 0 | 40 → 15 |
| 121–160 | 3,932 | 17.68% → 10.12% | 13.66% → 13.66% | 3 → 2 | 31 → 18 |

**What drove the change?** On the last batch 605 designs had pilot proposals and 601 received a selection. Of those, 300 switched effect family. Only 20 lost any compatible alternative to affordability. In three of the 20, no effect fit. Another 94 designs skipped an affordable effect because they already had an action. The policy for choosing effects explains most of the change. The pilot permits no retries on a selection, so fewer retries are partly mechanical.

Growth by activation rose from 2.26% to 3.97% (printed 2.45%). Activated draw rose from 1.22% to 2.92% (printed 3.27%). Immediate tokens remained frequent at 6.84% (printed 1.63%). Two selections printed as viable 0/0s. Blank text remains common compared with 0.27% printed.

### Size after fixed entry triggers

Match on the original mana value (7+ pooled), flying and other text length (0, 1–12 or 13+ words), requiring five printed creatures per group. Holding the groups fixed keeps both comparisons on the same designs. The signed gap is mean generated minus printed power plus toughness. Distance averages absolute differences at 200 matching quantiles within groups, weighted by generated count. Lower distance is better. Board stats add immediate tokens to the creature. This measure omits the gameplay value of extra bodies and future effects, and the reader misses some complex token instructions.

| Seeds | Matched | Body gap | Body distance | Board gap | Board distance |
|---|---:|---:|---:|---:|---:|
| 1–40 | 2,851 | −0.049 → −0.122 | 0.368 → 0.377 | +0.136 → −0.020 | 0.374 → 0.368 |
| 81–120 | 2,857 | −0.044 → −0.125 | 0.392 → 0.398 | +0.163 → −0.014 | 0.435 → 0.417 |
| 121–160 | 2,785 | −0.102 → −0.174 | 0.393 → 0.406 | +0.096 → −0.039 | 0.377 → 0.389 |

The average board gap moved closer to zero in every batch. Distribution distance worsened on the fresh batch, including when regrouping by final text (0.387 for the pilot). A better average alone would hide that regression.

**Next test.** Hold the menu and proposed cards fixed. Compare today's minimum legal body with a reserve based on historical body sizes at the same mana cost and rarity. Measure which effects that reserve displaces, how often the body alone wins and whether both size distributions improve without increasing blank designs. Include a control with the same sampling weights and only the legal minimum.

## Reproduce

Use the pinned catalogue and the same saved generator models. The normal CLI uses the default budget year. The study sets the historical cutoff explicitly.

```bash
OPENBLAS_NUM_THREADS=1 python scripts/audit_effect_budget.py --catalog /path/to/atlas/input/tagged.json --out /tmp/effect-budget.json
diff -u data/effect_budget_v1.json /tmp/effect-budget.json
python -m pytest -q tests/test_effect_budget.py tests/test_starting_size.py
```
