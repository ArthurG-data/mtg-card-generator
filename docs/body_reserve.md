# Reserving room for a creature's starting body

**Carry the 25th percentile with the text safeguard into the next experiment.** It brought creature sizes closer to printed sizes in all four batches, cut immediate token creation and preserved the blank-card count. The average shortfall in immediate board stats grew slightly. The evidence supports a better fit for individual creatures and leaves the board result unresolved. Generation still uses the original pilot.

## Results across 160 paired sets

The replay compared 15,757 eligible common and uncommon creatures per method. There were 2,479 completed effect choices. Of these, 1,943 had enough historical examples at the exact cost and rarity, 522 used the broader mana value group and 14 kept the legal minimum. Every policy built the same number of creatures, with identical retry and failure counts. We matched 11,306 creatures to printed groups for the size comparison.

| Reserve | Body distance ↓ | Board distance ↓ | Entry token makers | Blank cards | Choices changed | Dropped effect |
|---|---:|---:|---:|---:|---:|---:|
| Pilot | 0.3991 | 0.3893 | 1,017 | 2,119 | 0 | 0 |
| 25th percentile | 0.3915 | 0.3884 | 891 | 2,120 | 287 | 40 |
| 25th with safeguard | 0.3915 | 0.3884 | 891 | 2,119 | 286 | 39 |
| Median | 0.3875 | 0.3884 | 729 | 2,163 | 680 | 204 |
| Median with safeguard | 0.3896 | 0.3901 | 729 | 2,119 | 668 | 160 |

The guarded lower reserve excluded at least one otherwise affordable effect on 563 choices. In 65 cases every affordable effect fell short. The most frequent change was moving a token from entry to death (50 cards). Of 286 changed choices, 247 kept an optional effect and 39 dropped it. The share with no text beyond recognized keywords rose from 25.24% to 25.40%, even though blank cards held steady. The guarded median raised that share to 25.95%.

The average creature shortfall shrank from 0.143 to 0.125 combined power and toughness at the guarded lower reserve. The average board shortfall grew from 0.035 to 0.041. Regrouping by final text left the improvement for bodies intact (0.4017 to 0.3950), while board distance moved slightly the other way (0.3978 to 0.3980). Small changes in board distance are sensitive to how the cards are grouped.

| Seeds | Matched | Body distance, pilot → guarded 25th | Board distance, pilot → guarded 25th |
|---|---:|---:|---:|
| 1–40 | 2,851 | 0.3774 → 0.3694 | 0.3681 → 0.3688 |
| 81–120 | 2,857 | 0.3983 → 0.3949 | 0.4170 → 0.4136 |
| 121–160 | 2,785 | 0.4062 → 0.3997 | 0.3889 → 0.3890 |
| 161–200 | 2,813 | 0.4149 → 0.4022 | 0.3829 → 0.3822 |

## Follow-up on token credit

Across 200 paired sets (the four batches below plus seeds 201–240), 19,580 eligible designs included 3,055 choices and 14,061 matched creatures. We let a fraction of the fixed entry token's P+T count toward the guarded lower quartile. The price, starting allowance and fallback to the largest feasible body stayed fixed. Credit never changes whether the creature can survive. We reproduced all four saved controls.

| Credit | Body distance | Board distance | Entry token makers | Changed choices | Newly eligible choice won |
|---|---:|---:|---:|---:|---:|
| None | 0.39471 | 0.38981 | 1,096 | 0 | 0 |
| 25% | 0.39384 | 0.38886 | 1,115 | 34 | 19 |
| 50% | 0.39888 | 0.38884 | 1,264 | 272 | 168 |
| 100% | 0.40243 | 0.38916 | 1,307 | 315 | 211 |

Quarter credit is only half a point for a 1/1 token. It cannot bridge a one-point deficit. It can do so for a 2/2. The 25% policy improved both original-group distances slightly in all five batches. Regrouping by final text reversed the board improvement (0.39878 to 0.39914). Half and full credit increased the body distance in every batch. No policy changed the 2,597 blank cards or the build failure counts. Keep the experiment local. The observed change is small and entry tokens were already too frequent compared with the 1.63% printed reference.

## What the reserve does

The [paired replay](../scripts/audit_body_reserve.py) starts from the [effect pilot](effect_budget.md). It holds the original design, allowance, candidate prices, rounding, historical weights and random seed fixed. A reserve restricts which optional effects can win. It never adds points or redraws the budget.

The reserve uses 7,518 historical common and uncommon creatures printed before 2024. It counts fixed stats present on entry, including counters on viable 0/0s. An entry trigger resolves too late to count toward the reserve. We take the nearest-rank 25th or 50th percentile of power plus toughness at the same mana cost and rarity. We require 20 examples, pooling by mana value and rarity when the full cost is sparse. If even that pool is too small, we keep the original legal minimum. For example, at common the lower quartile is 4 for `{2}{G}` and 3 for `{2}{U}`. The median is 5 and 4 respectively.

When all effects fall below the threshold, the strict version keeps only the already committed text and body. A card can still fall short if even that body costs too much. The safeguard keeps the effect options with the largest affordable body if removing them all would leave blank rules text. If no plain body is possible, every version keeps the best feasible size. Neither reserve can add an ability where the pilot had no affordable choice.

Restricting a weighted draw can change its winner even if the previous winner still fits. The switch counts include those changes. In the fresh batch, for example, Astral Weaver (seed 161, slot 70) costs `{1}{U}` and keeps flash. The pilot gives it a 0/1 body and a 1/1 token on entry. The lower quartile requires two points, so it becomes a 1/1 with activated draw. The creature gains one point, but immediate board stats fall from three to two.

## How to read the comparison

We reproduced the saved control for seeds 1–40, 81–120 and 121–160, then included 161–200 as a fresh batch. The median with the text safeguard is a follow-up after seeing the blank cards. All runs share the same 735 printed reference creatures from 2024 through June 2025. These are development comparisons. The generator has seen newer designs. The seven reserved sets remain closed.

The size comparison holds the original groups fixed by mana value (7+ pooled), flying and amount of other text. Each group needs at least five printed examples. Distance averages absolute differences across 200 corresponding quantiles, weighted by matched design count within each batch and across batches. Smaller is closer to printed cards. A signed gap measures the average generated size minus the printed average. Both measures assume fixed entry triggers resolve. Board stats add immediate creature tokens and omit future activations, combat and the value of extra creatures. Blank and token counts include unmatched cards.

## Reproduce

Use the same generator models and the pinned development catalogue.

```bash
OPENBLAS_NUM_THREADS=1 python scripts/audit_body_reserve.py --catalog /path/to/atlas/input/tagged.json --out /tmp/body-reserve.json
OPENBLAS_NUM_THREADS=1 python scripts/audit_body_reserve.py --token-credit --catalog /path/to/atlas/input/tagged.json --out /tmp/token-credit.json
python -m pytest -q tests/test_body_reserve.py tests/test_effect_budget.py
```

The JSON separates the 40-seed batches by first seed. Each method includes original and final text group comparisons, outcome counts, rates, and selected effects. The reserve runs also record cost matching, effects excluded and switches between options.
