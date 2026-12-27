# Pricing the rules on a creature

The experimental `--rules-budget` option reads a creature's effects, timing, quantities and costs before buying its body. It improves forecasts on printed creatures. **Keep using `--creature-budget` for the closer match to printed sizes in generated sets.** Neither option changes how the generator selects the rules.

```bash
python scripts/run_poc.py --seed 42 --rules-budget --budget-out rules.json
python scripts/audit_rules.py --text 'When this creature enters, scry 2.'
python scripts/audit_rules.py --text '{2}, {T}, Discard a card: Draw two cards.'
python scripts/audit_rules.py --color B --text 'Flying, ward {2}'
```

The last three commands quote a common at three mana with one colored pip, blue by default. The set generator uses each card's own cost. Both work offline with the data in this repository.

## Reading the text

A creature that draws two cards on entry has a one-time effect. The activated example above can repeat and requires two mana, tapping and discarding. The reader records all three payments against draw. In contrast, drawing and then discarding has two effects. The generator charges for a single draw on entry through the same curve as two or three cards.

In the exported history, look under `design.stat_model.rules`. The effects and keywords keep the original quantities. The signed entries in `items` add up to the quoted rules price before rounding. The flying adjustment is included in the abilities price. The ledger shows the rounded charges actually paid. A negative combined rules price is floored at zero. Only a declared drawback can return budget.

- `evidence` counts prior cards with the feature and those with its exact numeric input. A match on one feature need not match the complete card.
- `unpriced` identifies unknown text, unsupported levels, variable amounts and unseen combinations. The model can still charge for the type of effect or the length of unread text. It does not assign a numeric size to X.
- Repeated and modal instructions remain in the trace. For fitting, the model uses one presence indicator per distinct fact and the largest amount for each effect on a card. For example, Cryptic Annelid keeps all three scry instructions and contributes one maximum of 3. This approximation cannot distinguish every sequence or choice.

The reader removes reminder text and recognizes classic keywords separately. Among 7,591 creatures with other words under the old definition, it found at least one fact on 7,395. There were 638 cards with at least one unread sentence. Those groups overlap. Coverage does not measure semantic accuracy.

Against catalogue tags on 8,196 development creatures it found all 25 toxic cards, all 32 ward cards, all 42 surveil cards and 88 of 91 scry cards. The three other scry tags belong to cards that create a Sorcerer Role. No scry instruction appears in the supplied text for those cards. The reader also distinguishes Vrock's ability label Toxic Spores from a toxic level. The [feature table](../data/rules_features_v1.json) stores both counts and card-level inputs. Its catalogue was previously checked against the [database keyword table](keyword_prices.md).

## Forecasts on printed cards

![Forecast error reductions with 90% ranges](distributions/rules-accuracy.png)

Each year uses only earlier years for fitting. The comparison uses the same weighted squared error as the [previous keyword model](keyword_prices.md) before rounding and price floors. The ranges resample whole sets 1,000 times. Both periods were inspected during development. No reserved sets were scored.

| Change and population | 2010–19 | 2020–June 2025 |
|---|---:|---:|
| Read rules instead of counting words, all | 11.7% | 15.5% |
| Then fit amounts, cards with modeled amounts | 5.4% | 0.1% |
| Then adjust flying by color, flyers | 1.4% | 1.4% |
| All changes together, all | 13.7% | 16.0% |

The overall recent reduction ranges from 12.6% to 19.4%. The separate recent gains for quantities and flying color both have ranges that include zero. The figures describe historical designs and cannot establish gameplay value.

## How the curves work

![Prices by amount, including token sizes and payment directions](distributions/rules-quantities.png)

Each numeric term scales with the square root of the amount. The fit constrains its sign both across all earlier cards and when weighting recent years more heavily. Scry, surveil and draw share a term for card selection, with an extra term for each effect. Two 1/1 tokens and one 2/2 token both contribute four total P+T. A controller paying more mana to cycle gets a discount. Paying more mana to activate a given effect cannot make it cost more body.

The model keeps the generic text charge for costs such as ward and cycling. It omits that charge on cards with a modeled benefit amount unless a sentence is unread. Unknown words still enter the length curve. The extra features use ridge penalties of 20, or 80 for flying by color. The recent fit doubles those extra penalties and uses the existing seven-year half-life.

All 25 toxic creatures are from one set. For ward, 20 of 29 mana examples charge two mana. Three others require life or a discard. The fit found no positive increment for mana ward, so it charges the base price and flags the unresolved level. More complex costs and other numbered keywords still need review.

![Cost of flying by color and number of monocolored examples](distributions/rules-flying.png)

Only flying gets an individual color adjustment in this experiment. A multicolored card averages the adjustments of its distinct colored symbols. A cost with no colored symbols has its own group. The model retains the existing mana cost, rarity, color commitment and year terms for the starting budget.

## Whole generated sets

![Matched size distributions for 40 sets per method](distributions/rules-bodies.png)

Each method generated 40 sets of 249 cards with identical seeds. All 120 passed validation. Names, costs, types, keywords and rules stayed the same. Both budget variants used cards printed before 2024. The comparison uses 733 printed creatures from 2024 through June 2025. As in the [generator study](generator_budget.md), the default generator had access to newer cards.

The [study](../data/rules_study_v1.json) matches by mana, flying and original text length, requiring at least five printed examples. Of 3,950 common and uncommon creatures per method, 2,851 qualified. The rules budget increased distribution distance by 0.058 P+T compared with the previous budget, with a 90% range of 0.022 to 0.114 from paired resampling of generated and printed sets.

| Additional words | Generated | Printed | Matched | Previous mean bias | Rules mean bias |
|---|---:|---:|---:|---:|---:|
| None | 985 | 12 | 0 | — | — |
| 1–12 | 1,728 | 134 | 1,628 | −0.13 | −0.33 |
| 13 or more | 1,237 | 587 | 1,223 | −0.15 | −0.32 |

The new bodies are too small in both matched groups. The comparison also leaves many simple creatures unmatched. The [follow-up analysis](rules_gap.md) traces the difference to creatures that make tokens or gain counters on entry. It also tests mana composition, creature types, rounding and price floors.

## Reproduce

```bash
OPENBLAS_NUM_THREADS=1 python scripts/audit_rules.py --rebuild --graphs docs/distributions
python -m pytest -q
```

Use `--extract /path/to/atlas/input/tagged.json` only to refresh the bundled features from the pinned development catalogue. The loader verifies the catalogue and atlas fingerprints and checks the set and name of every row before fitting.
