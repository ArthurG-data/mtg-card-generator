# Can the budget build the card instead of rejecting it?

**Yes. The set keeps the abilities it asked for, and every finished card spends its whole budget.** The weak point is recent cards. Those with an ability come out about 0.7 points too small. The [year-aware model](creature_size.md) halves that miss. This is an offline pilot. The generator does not use it.

## How a card is built

![Six green two-drops with their budget split between ability and body](distributions/target-cards.png)

1. **Pick the ability** from the set designer's mix. Without one, use the abilities seen in the card's colours. The budget and price play no part in this choice.
2. **Draw the budget** from the [budget distribution](budget_curve.md).
3. **Draw the ability's price** from the [matched historical prices](temporal_prices.md). Defender gives points back.
4. **Buy the body.** Whatever is left becomes power + toughness.
5. **Split it into power and toughness** by copying the balance of a similar printed card.

```sh
python scripts/audit_target.py --cost '{1}{G}' --seed 1 --count 8
python scripts/audit_target.py --cost '{2}{G}' --mix vanilla=1 draw=2 trample=2 --count 8
python scripts/audit_target.py --cost '{3}{G}' --rarity rare --premium 2 --full
```

`--full` prints the complete record, including the ledger, the matched pair behind the price and the card whose shape was copied. The [ledger rules](joint_affordability.md) are unchanged, and the remainder is always zero.

## The ability mix survives

![Ability shares requested, with the budget as a limit and with the budget as a target](distributions/target-mix.png)

With the budget as a limit, the [first pilot](joint_affordability.md) raised creatures with no ability from 54% to 70% and cut entry draw from 3.8% to 0.7%. As a target, those shares are 56% and 3.7%. Most of the remaining gap comes from historical designs with two effects, which cannot be priced.

Over all 25 common costs, 96% of cards are finished. The rest return no card and a reason.

| Status | Meaning |
|---|---|
| `cannot_pay` | The price leaves no legal body. This is most common at one mana, up to 8% for `{G}` |
| `unsupported` | The historical mix picked a design with two effects |
| `unpriced` | No matched pair prices the ability at this rarity |
| `no_budget` | A rare or mythic without `--premium` |

Uncommon budgets exist, but most uncommon abilities have no price. Only 15% of uncommon cards can be finished. With `--yearly` it is 99.1%.

`cannot_pay` still removes a few expensive quotes. Trample's average price is 1.81 when quoted and 1.42 on finished cards, because one matched pair prices it at 6.

## Does it predict real cards?

![Forecast error for three methods on cards from 2010–19 and from 2020 onward](distributions/target-forecast.png)

Each printed card with one ability is forecast from earlier years only. Error is the mean CRPS in P+T.

| | 2010–19 | 2020 to June 2025 |
|---|---:|---:|
| Cards compared | 60 | 16 |
| Copy a card at the same cost | 0.58 | **0.39** |
| Budget, ability ignored | 0.92 | 0.48 |
| Budget minus ability price | **0.40** | 0.49 |
| Average miss of budget minus price | +0.04 | +0.66 |

**On 2010–19 cards the method is clearly best. On recent cards it is not.** Steadfast Paladin is a 2/2 with lifelink for `{1}{W}`, while the model expects 3.2 points. An earlier version of this page blamed falling ability prices. A [larger study](creature_size.md) shows that lifelink, reach and vigilance have no clear price change. Budgets learned only from vanilla creatures explain more of the miss, because few recent vanillas exist.

The 2010–19 cards also shaped the budget settings. The recent cards had already been inspected in the budget study. Neither column is an untouched test.

## Do the bodies suit their abilities?

![Power share of printed and built cards by ability](distributions/target-shape.png)

A shape is copied from a printed card and resized. Cards of similar size and the same colours count more. Cards with the same ability share a weight of `w / (w + 1)`, where `w` measures how many close ones exist. Settings were chosen on 229 cards from 2010–19. The error in power is 0.49, against 0.72 for an even spread of legal bodies. On 39 later cards it is 0.55 against 0.69.

Defenders copy only other defenders. This is a design rule, since a creature that cannot attack wastes its power. Red defenders still lean on power because the printed ones do. Only nine defenders exist in the sample.

## Limits

- One ability per card, from eight supported abilities. `--yearly` supports pairs from fifteen.
- The default mix describes simple printed cards, so vanilla creatures are far more common than in a real set. Use `--mix` for a set's own plan.
- Budget and price are drawn separately. The 80% range held 97% of cards from 2010–19, so built cards vary more than printed ones.
- The ten reserved sets were not used. Draft strength was not measured.

## Next

1. **Done:** the [year-aware model](creature_size.md) lets budget and prices follow recent sets. Add `--yearly` to use it here.
2. **Done:** `--yearly` also prices [two abilities on one card](ability_pairs.md).
3. **Connect it to the generator behind a flag** once recent cards are predicted at least as well as copying a card at the same cost.

## Reproduce

```sh
python scripts/audit_target.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_budget_target.py
```

The [summary](../data/budget_target_v1.json) stores all 100 costs, the shape settings tried, both forecast periods and the six sample cards.
