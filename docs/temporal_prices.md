# How much should an older card influence a new design?

**Use age selectively.** On the development sample, a seven-year half-life improved predictions of vanilla bodies. The earlier years favoured equal weights for ability costs and instant timing. Price forecasts remain experimental. The generator still uses its existing stat model.

## Inspect a budget or a payment

![Forecast distributions for a common green body, entry draw and instant timing](distributions/prices-distributions.png)

From the repository root, the bundled [snapshot](../data/temporal_prices_v1.json) answers four separate questions.

```sh
python scripts/audit_prices.py --axis body --cost '{1}{G}' --seed 42
python scripts/audit_prices.py --axis stats --feature draw
python scripts/audit_prices.py --axis mana --feature flying
python scripts/audit_prices.py --axis timing
```

Each result includes the probabilities, a middle 80% interval, the number of observations and a seeded sample with the source card or pair. A result of `null` means there is no historical support. For example, asking for an unsupported life-loss credit does not grant a discount.

The default query is for a common in an expansion, before 2026. Use `--year` for a forecast as of January 1 of 2020 or later, with data ending in June 2025. Use `--rarity`, `--family` and `--frame 'Artifact Creature'` to change the reference class. A set designer's [rarity premiums](vanilla_budget.md) remain a separate design decision.

For the common green example, two expansion vanillas qualify. Cylian Elf (2008) is a 2/2 and Jibbirik Omnivore (2025) is a 3/2. At a seven-year half-life, the older body receives about 16% of the mass. This reflects the two known designs and the fitted weighting rule. It is a particularly sparse reference for a new card.

### How to read the units

- **Body** draws a joint power/toughness pair at the exact mana value and coloured symbols, including repeats. The reported value is their sum.
- **Stats** measures P+T surrendered to add a feature at fixed mana and coloured symbols. Negative values indicate a larger body.
- **Mana** measures extra generic mana at fixed power, toughness and coloured symbols. Never add this to the stat estimate for the same feature.
- **Timing** measures instant mana minus sorcery mana for otherwise identical normalized spell text, including costs, targets and restrictions, at the same coloured symbols.

The model matches each pair on product family, rarity and card types. It then pools the resulting **differences** by feature, payment measure, family, rarity and card types. A component forecast therefore spans different bodies, colours and costs, and timing spans different effects. A price sampled independently from a body can exceed that body's available budget. This experiment does not assemble cards or enforce joint feasibility.

## Backtest on later releases

![Forecast errors with and without time weighting and coverage of predicted intervals](distributions/prices-validation.png)

For each forecast year, use cards printed strictly earlier. A pair becomes eligible only after **both** releases. Target variants need at least one earlier reference except for the vanilla body task. Each card-feature combination counts once per payment measure. If it has several earlier references, average its scores against their individual observed differences. A card can supply more than one feature. Repeated cards and controls make observations dependent.

The 139 [development products](vanilla_budget.md) supply all data. Reprints stay in the separate rarity study. The ten reserved evaluation sets remain excluded. These are rolling historical checks using a previously explored catalogue. The current normalized wording and keyword metadata may reflect later rules changes.

1. Use 2010–2019 forecasts to select a half-life separately for each measure. Compare no decay, 15 years, seven years and three years. Choose the lowest mean continuous ranked probability score (CRPS), preferring no decay on ties. The four tasks had 102, 94, 29 and 10 scored cases respectively.
2. Lock those choices. For 2020 through June 2025, add earlier releases to the evidence each year without retuning. The comparison model keeps equal group weights for all years.
3. Score each predicted distribution using mean absolute distance from the observation minus half the mean distance between two draws from that distribution. This is CRPS in the original units. Lower values indicate better predictions. Compare scores within a row because the units and test populations differ.
4. Measure the fraction of observed payments between the predicted 10th and 90th percentiles, inclusive. The intervals come from a discrete distribution and can collapse to one point.

Each exact group starts with unit weight shared equally among pairs. A group is defined by the fixed inputs for its measure and any shared abilities. For a finite half-life, multiply each pair's share by an exponential age weight based on the midpoint of its two release years. This gives the geometric mean of the two individual age weights. Normalize after filtering. Vanilla bodies use their own release year.

| 2020 onward | Eligible cases | With earlier comparison or vanilla target | Scored | Distinct scored designs | Products |
|---|---:|---:|---:|---:|---:|
| Vanilla body | 18 | 18 | 10 | 10 | 5 |
| Stats | 87 | 35 | 35 | 31 | 14 |
| Mana | 87 | 15 | 15 | 15 | 9 |
| Timing | 809 | 14 | 12 | 12 | 10 |

Eligible cases are limited to the recognized designs below. A score also requires historical evidence in the forecast pool. For timing, only 12 of 809 eligible instants could be scored. The vanilla forecast improved from 0.564 to 0.514 CRPS, but its middle 80% interval contained only six of ten bodies. The data do not justify a general instant surcharge or a production change.

## What if the reference already has an ability?

![Errors on common test cases with and without matching the other abilities](distributions/prices-packages.png)

For each feature, remove only that feature and require a card with precisely the remaining abilities. For example, Bounding Wolf has reach and flash. Against Gnottvold Recluse, which already has reach, the observed difference for flash is one point of P+T. Against Tajuru Snarecaster the difference is zero. Both observations contribute to one test case.

The opt-in parser accepts the [original study's](vanilla_budget.md) seven keywords plus first strike, double strike, deathtouch, menace, hexproof, flash, indestructible and prowess, and the complete unconditional draw-one entry trigger. The keyword list must agree with the rules. Unknown lines, repeated abilities, conditions and extra costs disqualify a creature. The original filters on rarity, card type, layout, printed stats and mana still apply.

Use `--plain` to restrict creature price evidence to vanilla references. The graph compares training evidence on the intersection of scorable cases with the selected half-lives fixed. Blood Glutton's mana case only gains support in the expanded model. Its exclusion keeps the error comparison paired. The ranges omit each test product's scores in turn, without refitting. They measure sensitivity to test composition and provide no confidence interval.

Only four extra stat pairs have both cards dated 2020 or later. None isolates entry draw. Pooling changes observed with other abilities assumes some transfer across contexts. Interactions, subtype synergies, set-specific mechanics and draft strength still need separate tests.

## Replay

```sh
python scripts/audit_prices.py --graphs docs/distributions
python -m pytest -q tests/test_temporal_prices.py tests/test_vanilla_budget.py
# Full rebuild from the same pinned catalogue used by the component audit
python scripts/audit_prices.py --catalog /path/to/tagged.json --graphs docs/distributions
```

The snapshot stores dated evidence, the candidate scores, selected half-lives, test cases and aggregate results. The replay test reconstructs tuning and evaluation from the stored observations and cross-checks original draw, flying and timing comparisons. In Python, use `models.temporal_prices.forecast` with the snapshot and the same query fields as the CLI.
