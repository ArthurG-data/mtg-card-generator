# What do two abilities cost together?

> **Later change:** keyword prices now depend on mana cost. The numbers on this page use the earlier flat prices. See [classic keywords](keyword_prices.md).

**Usually less than two single prices.** At three mana, flying and lifelink cost 1.9 points together and 2.8 when priced separately. The [year-aware model](creature_size.md) already predicted this, so no setting was tuned for pairs. The [target builder](budget_target.md) can now make two-ability creatures. It is offline and opt-in. The generator does not use it.

![Six four-mana white creatures with their budget split between a pair of abilities and the body](distributions/pairs-cards.png)

```sh
python scripts/audit_target.py --cost '{3}{W}' --yearly --mix flying+vigilance=1 flying+lifelink=1 --count 6
python scripts/audit_target.py --cost '{2}{G}' --yearly --count 10
```

Without `--mix`, the builder copies the abilities and pairs of printed cards in the same colours. Add `--full` for the ledger, each single price and the discount.

## Why a pair is cheaper

![Pair prices beside the two single prices](distributions/pairs-discount.png)

Vanilla creatures are larger than any other creature. Part of an ability's price is for losing that bonus, and a card loses it only once. That shared part is about 0.9 points at three mana, near zero at one mana and larger on expensive creatures.

| Pair, three-mana common | Printed | Separately | Together | 90% range |
|---|---:|---:|---:|---:|
| Draw on entry + flying | 5 | 4.0 | 3.2 | 2.8 to 3.5 |
| Deathtouch + flying | 11 | 3.1 | 2.2 | 2.0 to 2.4 |
| First strike + flying | 20 | 2.9 | 2.0 | 1.7 to 2.2 |
| Flying + lifelink | 20 | 2.8 | 1.9 | 1.6 to 2.2 |
| Flash + flying | 50 | 2.7 | 1.8 | 1.5 to 2.0 |
| Flying + vigilance | 40 | 2.3 | 1.6 | 1.5 to 1.9 |
| Haste + trample | 13 | 1.1 | 1.1 | 0.8 to 1.3 |
| Defender + reach | 8 | 0.2 | −0.2 | −0.5 to 0.0 |

The printed count includes cards with other rules text.

## Does it predict real cards?

![Forecast error of three methods on two-ability cards](distributions/pairs-forecast.png)

Each printed card with two abilities and no other text is forecast from earlier years only.

| Error, mean CRPS | 2010–19 | 2020 to June 2025 |
|---|---:|---:|
| Cards compared | 58 | 16 |
| Copy a card at the same cost | 0.95 | 0.88 |
| Two single prices added up | 0.70 | 0.85 |
| **One price for the pair** | **0.45** | **0.53** |

The pair price saves 0.17 to 0.50 over adding prices on the recent cards, and 0.19 to 0.49 over copying (90% ranges from resampling sets). Another 22 cards had no earlier card at the same cost and are left out. All of these cards were available during earlier studies, so this is not an untouched test.

### An extra charge was tested and left out

Pairs from 2010–19 were about 0.5 points smaller than the model expected. Learning an extra charge from earlier pairs removed 9% of the error in that decade. It removed 3% from 2020 onward, with a range that includes zero, and made cards without other text 5% worse. The builder does not use it.

## Rules

- **Legal pairs only.** Both abilities must fit the card's colours. The generator's own conflict list applies, so flying never joins reach and defender never joins haste, menace, trample or vigilance.
- **A second ability never makes the body larger**, unless it is defender. Large tramplers would otherwise make trample pay for haste. This is a design rule. It lowered the error in 2010–19 from 0.50 to 0.45 and raised it from 0.42 to 0.53 on the 16 recent cards. Over all 74 cards the two versions are close, at 0.47 with the rule and 0.48 without. The rule stays because only a drawback may return points.
- **Defender returns no more in a pair than alone**, and only once.
- **Each ability needs evidence.** The exact pair may be new.
- **Bodies come from similar cards.** A printed card counts by the share of abilities it has in common. This predicts power with an error of 0.31 on 75 pairs from 2010–19, against 0.37 when copying creatures without regard to abilities. On 21 later pairs it is 0.26 against 0.37.

## The set keeps its pairs

![Requested and finished shares of cards with zero, one and two abilities](distributions/pairs-mix.png)

About 15% of simple commons and 35% of simple uncommons have two abilities. Finished cards keep those shares. The builder completes 99.2% of common and 98.5% of uncommon requests. The rest cannot pay for their abilities.

## Limits

- Recent pairs are still about 0.4 points larger than forecast. About half of that comes from the rule above.
- The discount is shared by all pairs at the same mana value. Sixteen recent cards cannot show whether some combinations deserve their own price.
- "Simple" cards have no other rules text. They are a minority of modern creatures.
- At most two abilities, from fifteen. Rare and mythic cards still need `--premium`.
- No reserved set was opened. Seven remain. Draft strength was not measured.

## Next

1. **Connect the builder to the generator behind a flag**, and compare whole sets with the current method.
2. Price abilities with their own costs and effects, such as activated abilities.

## Reproduce

```sh
python scripts/audit_pairs.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_ability_pairs.py
```

This page uses version 2 of the size model, from the [gap study](size_gap.md). The [summary](../data/ability_pairs_v1.json) stores every number on this page.
