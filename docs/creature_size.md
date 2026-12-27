# Does an ability's price depend on the year?

**Yes, but the change is small, and the budget changes more.** Since 2005, drawing a card on entry has become about 0.6 P+T dearer and flying about 0.3. The other six abilities show no clear change. A model that follows the year for both budget and price made smaller errors on three reserved sets it had never seen. It is offline and opt-in. The generator does not use it.

This page describes the first version. The builder now uses version 2, which the [gap study](size_gap.md) explains.

## Price by year

![Price of eight abilities from 2000 to 2025](distributions/size-prices.png)

A price is the power + toughness a creature gives up for an ability. The graph uses a three-mana green common.

| Ability | Creatures | Price in 2025 | Change since 2005 | 90% range |
|---|---:|---:|---:|---:|
| Draw on entry | 31 | 2.4 | **+0.58** | +0.07 to +0.97 |
| Flying | 1,210 | 1.6 | **+0.28** | +0.11 to +0.52 |
| Lifelink | 111 | 1.1 | +0.03 | −0.24 to +0.40 |
| Haste | 202 | 1.0 | −0.11 | −0.34 to +0.18 |
| Vigilance | 222 | 0.6 | −0.03 | −0.28 to +0.25 |
| Reach | 187 | 0.4 | −0.18 | −0.40 to +0.09 |
| Trample | 260 | −0.2 | −0.15 | −0.50 to +0.22 |
| Defender | 197 | −0.3 | +0.03 | −0.31 to +0.31 |

Eight abilities were checked, so one range could exclude zero by chance. Flying has by far the most evidence.

## How it works

Earlier pilots learned only from vanilla creatures and exact matched pairs. Those are now rare. The 14 products since 2023 contain one expansion creature with a single supported ability and no other text. They average 34 creatures with a keyword or entry draw.

The new model learns from **8,196 common and uncommon creatures**.

1. It explains P+T by mana, coloured pips, colour, rarity, year, abilities and the amount of other rules text.
2. **Cards near the target year count more.** A card five years away counts half as much.
3. Rare abilities fall back towards their all-years effect.
4. The budget is the forecast for a creature with no text, drawn from the same rounded Student t as [before](budget_curve.md). Printed vanillas at the same cost still pull it closer.
5. The price is the gap between that creature and one with the ability. A price of 1.3 is charged as 1 or 2, averaging 1.3.

Only defender can add points to a budget. Any other negative price is charged as zero.

## Does following the year help?

![Error removed by following the year, in three periods](distributions/size-gains.png)

Every card is forecast from earlier years only.

| Error removed | 2010–19 | 2020 to June 2025 | Reserved sets |
|---|---:|---:|---:|
| Creatures with an ability | 995 | 927 | 70 |
| Ability prices follow the year, against fixed prices | 1.2% | 1.9% | 2.2% |
| Budget and prices follow the year, against neither | 1.8% | 5.0% | 8.3% |

Settings were chosen on 2010–19 only. The model's structure was not: the terms for creatures with no text were added after seeing how a first version missed cards from both periods. Only the reserved sets are free of that influence.

### The reserved test

Ten sets were set aside when this work began. Three were opened for this test: `EOE`, `SPM` and `TLA`. They are the earliest, and an earlier study had already used them. The model, its settings and three criteria were committed in `d18260b` before any of those cards were read. The test ran once and nothing was changed afterwards.

| Criterion | Result | |
|---|---|---|
| Moving ability prices beat fixed ones | 2.2% less error, range 0.1% to 3.7% | Passed |
| The year-aware model beats the same model without year weights | 8.3% less error, range 4.6% to 10.3% | Passed |
| Average miss within 0.3 P+T | +0.08, standard error 0.16 | Passed |

This is supporting evidence, not proof. Three sets give a rough range, and single sets missed by +0.36 (`EOE`) to −0.27 (`SPM`). Only three reserved creatures had no other text, so the test says little about the simple cards the builder makes. **These three sets can no longer serve as an untouched test. Seven remain.**

## Against the earlier methods

![Forecast error of three methods on simple cards](distributions/size-forecast.png)

| Error, mean CRPS | 2010–19 | 2020 to June 2025 |
|---|---:|---:|
| **One ability** | 60 cards | 16 cards |
| Copy a card at the same cost | 0.58 | 0.39 |
| Previous budget and prices | **0.40** | 0.49 |
| Year-aware model | 0.40 | **0.34** |
| **No ability** | 111 cards | 12 cards |
| Copy a card at the same cost | 0.63 | 0.93 |
| Previous budget and prices | **0.31** | 0.45 |
| Year-aware model | 0.31 | **0.41** |

The average miss on recent one-ability cards falls from +0.66 to +0.33. The recent groups are small and had been inspected in earlier studies, so treat that column as encouraging, not settled.

## More cards can be finished

![Share of cards the builder can finish by rarity](distributions/size-finished.png)

Most uncommon abilities had no exact matched pair, so the [target builder](budget_target.md) could finish only 15% of uncommon creatures. It now finishes 99.1%, including cards with [two abilities](ability_pairs.md).

```sh
python scripts/audit_size.py --cost '{2}{G}'
python scripts/audit_target.py --cost '{1}{W}' --rarity uncommon --mix lifelink=1 --count 8 --yearly
```

## Limits

- Prices describe what was printed, not strength. Trample looks free because designers put it on large creatures.
- Other rules text is measured only by its length. A powerful line and a weak line of equal length look the same.
- Recent simple cards are still about 0.3 to 0.5 points larger than forecast. The [gap study](size_gap.md) looks at why.
- The 80% range held 94% to 95% of simple cards from 2010–19, so it is too wide.
- An uncommon costs the same per ability as a common. Only its budget differs.
- Draft strength was not measured.

## Next

1. **Done:** [two abilities on one card](ability_pairs.md).
2. **Connect the builder to the generator behind a flag.**
3. Keep the seven remaining reserved sets for the complete model.

## Reproduce

```sh
python scripts/audit_size.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_creature_size.py
```

The [creature rows](../data/creature_size_v1.json) hold development products only. The [study](../data/creature_size_study_v1.json) stores every setting tried. The [reserved result](../data/creature_size_reserved_v1.json) is stored as summary figures. The rows also keep each card's name and power, which the builder uses to copy body shapes. `--catalog` and `--reserved` need the pinned catalogue.
