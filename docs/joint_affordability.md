# Can one budget choose the body and the ability together?

**Yes for commons, and it changes the set.** Joint selection keeps every accepted card within its P+T budget. It also raises the share of creatures with no ability from 54% to 70% and nearly removes entry draw. This is an offline pilot. The generator does not use it.

## One card

![Two ledgers for a common green two-drop. The independent card overspends by one and the joint card spends exactly five](distributions/affordability-ledger.png)

```sh
python scripts/audit_affordability.py --cost '{1}{G}' --seed 42
```

The reference is Jibbirik Omnivore, a 3/2, so the card has 5 P+T to spend. Trample and reach are each quoted at 1.

| | Independent | Joint |
|---|---:|---:|
| Card | 3/2 trample | 2/2 reach |
| Starting allowance | 5 | 5 |
| + Designer bonus | 0 | 0 |
| + Drawback credits | 0 | 0 |
| **Available** | **5** | **5** |
| Power + toughness | 5 | 4 |
| + Ability cost | 1 | 1 |
| + Rounding | 0 | 0 |
| + Remainder | −1 | 0 |
| **Accounted for** | **5** | **5** |

The output records the inputs, the reference design, the matched pair behind every price, both cards and each failed attempt with its reason. The same seed replays the same record. `extra_mana_comparison` shows what the chosen ability cost in mana on other cards. It never enters the ledger.

## How a card is chosen

1. **Fix the budget.** Draw one vanilla creature at the exact cost, using the [published forecast](temporal_prices.md). Its P+T is the starting allowance.
2. **Fix the prices.** Draw one historical price for each ability. A price is never drawn again for the same card, so retrying cannot find a cheaper one.
3. **Propose.** Draw an ability from recognized designs in the same colours, and separately draw a body printed at the same cost. Both draws give each historical card equal weight.
4. **Choose.** The independent method keeps the first proposal, even if it fails. The joint method repeats step 3 until a proposal fits. If nothing can fit, it returns no card.

The first joint attempt is the independent card, so any difference comes from the budget.

**Abilities.** The pilot covers flying, reach, haste, vigilance, lifelink, trample, defender and drawing one card on entry. An ability must be legal in the repository's colour pie. Each legal ability gets one extra count so that a design without a precedent, such as a green defender, can be proposed.

**Reasons for failure.** Checks run in this order.

| Reason | Meaning |
|---|---|
| `unsupported` | The historical design has two effects, such as flying and entry draw |
| `unpriced` | No matched pair prices this ability at this rarity |
| `invalid_body` | Toughness below 1, negative power, or a combat keyword on zero power |
| `overspend` | The body and ability cost more than the budget |
| `underspend` | More is left than `--max-remainder` allows. Off by default |

**Credits.** Only defender can add to the budget, and only once. When another ability has a negative historical price, it costs 0 and the difference is listed under `uncredited`.

**Rarity.** By default the slot uses evidence from its own rarity. `--premium 1.5` starts from a common reference and common prices, then adds 1.5 P+T as a designer choice. A seeded draw rounds a fractional budget up or down, and the ledger shows the signed adjustment.

## What the pilot found

The study covers one coloured symbol at mana values 1 to 5, in each colour and rarity. Each cost uses 1,000 seeded budgets. For each budget it computes exact probabilities over every proposal. Averages give each cost equal weight unless stated.

### Independent draws often overspend, and so do real cards

![Overspending by colour and mana value, and the rate for cards that were actually printed](distributions/affordability-rejections.png)

Across costs, 27% of independent draws exceed the budget. Another 3% contain two effects and cannot be priced. Weighting costs by their number of printed cards gives 28%.

**The same rule would reject 21% of the 220 commons that were actually printed.** Those cards also helped set the prices, so a fair test would probably look worse. One sampled vanilla is a noisy limit. A strong printed card fails whenever the reference is weak. The budget separates real designs from random ones only modestly.

### Rejection removes abilities

![Ability shares before and after joint selection](distributions/affordability-abilities.png)

Cards with abilities fail more often, so vanilla creatures replace them. Entry draw drops from 3.8% to 0.7%. Flying drops from 14.7% to 9.2%. Defender rises from 3.3% to 4.8% because its credit makes most bodies fit.

Accepted cards also pay less than the historical price. The table averages the costs where the ability is legal and was selected.

| Ability | Mean price quoted | Mean price on accepted cards |
|---|---:|---:|
| Entry draw | 2.69 | 1.81 |
| Trample | 1.83 | 0.99 |
| Flying | 1.18 | 0.62 |
| Haste | 1.00 | 0.81 |
| Lifelink | 0.85 | 0.43 |
| Reach | 0.82 | 0.32 |
| Vigilance | 0.69 | 0.43 |

A final check that every ledger balances would miss both effects.

### Unspent budget is a design decision

![Body sizes for a green two-drop and averages under three limits on unspent budget](distributions/affordability-bodies.png)

With no limit, accepted cards leave 0.78 P+T unspent on average and 21% leave 2 or more. Requiring a card to spend everything raises average P+T from 4.93 to 5.51 and accepts only 33% of proposals. Vanilla creatures still make up 66%. A defender often keeps its whole credit as remainder because its body is drawn without regard to the drawback.

### Evidence stops at common

![Vanilla share by colour and mana value, and supported costs by rarity](distributions/affordability-groups.png)

Vanilla share rises in every colour and at every mana value. A reference exists for 23 of 25 common costs, two uncommon costs and no rare or mythic costs. Black and red have no common one-drop reference. At the two uncommon costs every ability is unpriced, which blocks 80% of proposals.

## Limits

- The ability mix describes simple cards only. Vanilla creatures are far more common in this sample than in a real set.
- Many costs have few references. `{1}{G}` has two, and `{G}`, `{4}{U}` and both uncommon costs have one.
- Prices pool exact comparisons across costs. A price seen on a five-drop can be charged to a two-drop.
- The results are descriptive and in-sample. The ten reserved sets are excluded and were not used. Draft strength was not measured.

## Before this can drive the generator

1. **Hold the ability mix fixed.** Choose the ability first, then find a body that can pay for it. The set designer's mix would then survive the budget.
2. **Use a budget range.** Replace the single vanilla with a distribution that accepts most printed cards, and check it on later releases.
3. **Draw defender bodies from defenders**, so the credit pays for toughness.

## Reproduce

```sh
python scripts/audit_affordability.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_joint_affordability.py
```

The [summary](../data/joint_affordability_v1.json) stores results for all 100 costs, including unsupported ones. It rebuilds from the two bundled snapshots without the source catalogue.
