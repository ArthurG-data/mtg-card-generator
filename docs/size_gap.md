# Why are printed creatures larger than forecast?

> **Later change:** keyword prices now depend on mana cost. The numbers on this page use the earlier flat prices. See [classic keywords](keyword_prices.md).

**Mostly because the model was wrong about expensive creatures, and it has been improved.** It assumed that every mana cost grew at the same speed. Creatures costing five or more have grown faster, so they came out 0.41 points too small. That gap is now 0.22 on sets from 2020 to June 2025. It is reduced, not solved.

![Average gap by mana cost before and after the change](distributions/gap-mana.png)

| Printed minus forecast, 2020 to June 2025 | Creatures | Before | After |
|---|---:|---:|---:|
| 1 mana | 208 | −0.24 | −0.07 |
| 2 mana | 629 | −0.07 | +0.01 |
| 3 mana | 608 | +0.11 | +0.13 |
| 4 mana | 408 | +0.12 | +0.05 |
| 5 or more mana | 464 | +0.41 | +0.22 |
| **All** | 2,317 | +0.09 | +0.08 |

The overall average hid the problem, because cheap and expensive creatures missed in opposite directions.

## What changed

1. **Growth depends on mana cost.** Expensive creatures may now grow faster than cheap ones.
2. **Old vanillas are updated.** A budget is pulled towards printed vanillas at the same cost. A 2012 vanilla now first grows by as much as the model says that cost has grown since.
3. **Long rules text levels off.** The effect of each extra word shrinks as the text gets longer.

Settings were chosen again on 2010–19. The first version can still be rebuilt.

## Did it help?

| Error removed | Creatures | |
|---|---:|---|
| 2010–19, used to choose | 2,951 | 0.4%, range −0.3% to 1.0% |
| 2020 to June 2025 | 2,317 | 2.4%, range 1.2% to 3.5% |
| `EOE`, `SPM` and `TLA` | 189 | 4.7%, better in all three sets |

The change was found by studying the 2020–25 cards, so that row is not an independent test. The three sets were scored after the change was committed in `57ef714`. They had already been opened for an [earlier test](creature_size.md), so they are supporting evidence only. No other reserved set was opened.

In those three sets, creatures costing five or more were still 0.59 larger than forecast, down from 0.86. There are only 34 of them.

Forecasts for simple cards moved less.

| Error, mean CRPS | 2010–19 before | After | 2020–25 before | After |
|---|---:|---:|---:|---:|
| No ability | 0.31 | 0.30 | 0.41 | 0.39 |
| One ability | 0.40 | 0.42 | 0.34 | 0.34 |
| Two abilities | 0.46 | 0.45 | 0.61 | 0.53 |

One-ability cards did not improve. Recent ones are still 0.34 larger than forecast. That group has only 16 cards.

## Is the rest chance?

Partly.

![Average gap for each year from 2010 to 2025](distributions/gap-years.png)

**Whole years swing by about 0.2 points.** The model cannot know next year's design choices. Since 2020 the average gap is +0.08, with a 90% range of −0.01 to +0.16.

![Typical miss beside the spread between printed twins](distributions/gap-floor.png)

**Near-identical cards differ too.** Printed twins with the same cost, rarity and abilities typically differ from their shared average by 0.45. The model misses the same cards by 0.68. No model using these facts can go below about 0.45, so there is still room to improve.

**The largest remaining weakness is other rules text.** The model sees its length, not what it does. Its average miss in 2010–19 is 0.93 on cards with such text and 0.68 on cards without.

## What would shrink it further

1. **Read the rules text.** Price common effects such as tokens, removal and activated abilities. This has the most room, since most modern creatures have such text.
2. **Study expensive creatures.** Their gap is smaller but still points one way.
3. **Do not chase single years.** Terms for more kinds of growth were tried and did not help consistently.

## Reproduce

```sh
python scripts/audit_gap.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_size_gap.py
```

The [summary](../data/size_gap_v1.json) holds every development figure. The [second file](../data/size_gap_reused_v1.json) holds the three opened sets, which need the pinned catalogue.
