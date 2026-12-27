# Creature budgets in the generator

> **Later change:** keyword prices now depend on mana cost. The numbers on this page use the earlier flat prices. See [classic keywords](keyword_prices.md).

**`--creature-budget` builds each common and uncommon creature body from one P+T budget. It is off by default.** Similar cards get bodies closer to printed ones, and flying costs about what it should. Average sizes are not clearly better than with the current method.

```bash
python scripts/run_poc.py --seed 42 --creature-budget --budget-out budget.json
```

## How it works

1. The generator writes the set as usual: costs, abilities and rules text.
2. For each creature, a budget is drawn for its mana cost, colours and rarity, using the [year-aware model](creature_size.md) set to 2026.
3. Its abilities and the length of its other rules text are paid for.
4. The rest becomes power and toughness, shaped like a printed card. Nothing is left over.

Only bodies change. Names, costs, types and rules text are identical with and without the option. Every ledger is in the `--budget-out` report, with the available budget, the amount spent and what remains.

Some creatures keep their usual body, because there is no evidence for a budget:

- **Rare and mythic creatures.** To build them too, choose how many points they get above a common: `--budget-premium rare=1 mythic=2`. That is a design choice, not a measurement.
- **Nine mana or more.** A mana value needs at least 20 printed creatures.
- **Costs with `X` or other unsupported symbols.**

## Compared with the current method

I generated 40 sets of 249 cards with each method, using the same seeds. That gives 3,950 common and uncommon creatures per method. All sets passed validation.

To keep the test fair, the budget was set to 2024, so it had not seen the 733 printed creatures from 2024 to June 2025 used here. The current method was trained on cards from those years, which favours it.

![Average size by mana cost for printed cards and both methods](distributions/generator-mana.png)

Both methods stay close to printed averages up to six mana. Above that both are too large, and there are only 15 printed cards to compare with.

![Distance from printed bodies for both methods](distributions/generator-bodies.png)

| Matched on mana, flying and amount of text | Current | Budget | Chance alone | Gain, 90% range |
|---|---:|---:|---:|---|
| Cards from 2024, distance between sizes | 0.47 | 0.40 | 0.23 | 0.08, +0.03 to +0.17 |
| Cards from 2024, difference in averages | 0.27 | 0.21 | 0.18 | 0.06, −0.01 to +0.14 |
| Cards from 2020, distance between sizes | 0.46 | 0.43 | 0.18 | 0.03, −0.02 to +0.09 |
| Cards from 2020, difference in averages | 0.25 | 0.30 | 0.13 | −0.04, −0.08 to +0.04 |

- "Distance" compares the whole spread of sizes. "Chance alone" is the distance expected just because there are few printed cards.
- In the 2020 rows the budget only knew cards from before 2020. There is no clear difference between the methods there.
- My first comparison set the budget to 2026 and used all printed cards since 2020. Its bodies looked too large because creatures have grown since. The table above matches the years instead.

![Power and toughness given up for flying](distributions/generator-flying.png)

**Flying is the clearest gain.** Printed flying creatures are 1.01 smaller than others at the same mana value. With budgets the difference is 1.04. With the current method it is only 0.57, so its flying creatures are too large.

## What still looks wrong

![Amount of rules text on printed and generated creatures](distributions/generator-words.png)

**Generated creatures say too little.** They average 10 words of other rules text, against 21 on printed cards. A quarter have none, against 2%. Budgets cannot fix this, because they only change bodies. A set made mostly of simple creatures will also have larger bodies than a printed set.

Other limits:

- Rules text is priced by its length, not by what it does.
- Noncreature cards have no budget.
- The comparison is about size. It does not show that games play better.
- Only two of the settings tested here can be checked against unseen cards. The 2026 default cannot be.

No reserved set was opened for this study.

Rebuild the numbers and graphs with `python scripts/audit_generator_budget.py --rebuild --graphs docs/distributions`.
