# How much starting body do landcycling and affinity cost?

## Plan

Use the [alternative-use study](mana_flexibility.md) and pinned development sample. Keep the generator and locked mana model unchanged. The comparison measures printed design choices. The available game tables record draws and deck contents but lack spell-by-spell mana payments.

1. Compare six-mana common landcyclers against six-mana commons without a recognized cheaper route. For affinity use four through seven mana, both rarities. Exclude the card with both mechanisms. Remove the focal rules line and its keyword metadata before measuring other abilities. Keep fixed starting counters exactly once.
2. First match printed mana value, exact colored symbols, frame and rarity. Average comparison cards within each match, giving each target one vote. Show the loss of coverage when adding set or product family. Then adjust for set, printed mana value, frame, color, colored symbol count, rarity and remaining rules. Measure differences in starting power, toughness and their sum. Repeat without rules controls and with each target set omitted. Repeat for all recent landcyclers and for affinity through nine mana.
3. For each mechanism, train the [quadratic body forecast](mana_tiers.md) only on earlier comparison cards at mana values one through seven, starting in 2010. Compare predictions at printed cost and one, two or three mana lower, never below the colored-symbol minimum or one. Choose the offset minimizing mean squared P+T error in 2020–23, favoring smaller offsets on ties. Freeze it for 2024–June 2025 and compare with printed cost on the same later targets. Also check the separate mana budgets and compare errors on ordinary cards. A better offset would estimate a design equivalent, not the mana paid during games.

The late sample contains 11 landcyclers and six affinity cards before the six-mana restriction. Results are exploratory. Do not use the seven reserved sets or reselect offsets on the later period.

## Results

**Use printed mana value for landcycling. Treat one generic mana less as an experimental starting point for affinity.** The evidence for affinity is promising but comes from very few cards. The comparison estimates a creature's starting power plus toughness (P+T), with the rest of its rules held constant. It does not measure actual mana spent.

### Six-mana landcyclers

In 2020–June 2025, 23 common six-mana landcyclers averaged **10.13 P+T**. The 37 comparison commons averaged **9.62**. Of the landcyclers, 21 had an exact match on printed mana value, colored symbols, rarity and frame. They averaged 0.66 more P+T than their matches. Requiring the same product family left 17 matches and a gap of +0.49. Requiring the same set left none.

Adjusting for set and other rules in the narrow sample reversed the sign. That estimate deserves little weight. Only four sets contained both kinds of six-mana common, and only trample met the ten-example threshold for an individual keyword or rule control. A follow-up kept the same 23 landcyclers and estimated the adjustment using all 729 comparison creatures from four through seven mana. All seven target sets then had comparison cards. The estimated difference shrank to −0.38 P+T and the interval included zero.

| Sample | Target cards | Comparison cards | Adjusted P+T difference | Approximate 95% interval |
|---|---:|---:|---:|---:|
| Six-mana landcyclers, commons at six only | 23 | 37 | −1.50 | −2.87 to −0.12 |
| Same landcyclers, broader controls | 23 | 729 | −0.38 | −0.99 to +0.23 |
| All landcyclers at four to seven mana | 27 | 729 | −0.39 | −0.95 to +0.17 |
| Affinity at four to seven mana | 14 | 729 | −2.21 | −2.86 to −1.57 |

The differences are target minus comparison. Each fit controls for printed mana value, set, rarity, color, colored symbol count, frame, ability tier, frequent keywords and rule facts, and unread text length. Intervals cluster by set. They can be optimistic with so few sets supporting the comparison. The wider fits assume the other features have a common effect across costs.

### Affinity

The 14 affinity cards came from 11 sets. Ten had exact matches across sets, with a mean gap of −1.24 P+T. Only one had an exact match within its set. After adjustment the average gap was −0.80 power and −1.42 toughness. The total stayed negative when leaving out each target set (−2.32 to −1.78), omitting rules controls (−1.33), or expanding through nine mana (−2.21).

### Which cost predicts later designs?

The 2020–23 comparison selected printed cost for landcycling and one mana lower for affinity. The quadratic forecast and the independent budget for each mana value selected the same offsets. The table shows mean squared error of the quadratic forecast on later cards from 2024–June 2025. Lower is better.

| Cards | Earlier / later | Printed | One less | Two less | Three less |
|---|---:|---:|---:|---:|---:|
| Six-mana common landcyclers | 13 / 10 | **0.90** | 3.89 | 11.84 | 23.13 |
| All landcyclers | 16 / 11 | **1.11** | 3.54 | 10.90 | 21.58 |
| Affinity | 8 / 6 | 2.15 | **0.86** | 4.64 | 11.96 |
| Other comparison cards | 512 / 217 | **2.22** | 4.52 | 10.33 | 17.76 |

At six mana, a landcycler's average absolute error rose from 0.85 to 1.73 P+T when quoted at five. The model at printed cost overestimated the body by just 0.01 P+T on average. A smaller price for landcycling remains plausible.

For the six later affinity cards, moving down one mana reduced mean absolute error from **1.18 to 0.85 P+T** and mean squared error by 60%. The lower forecast came closer on three cards and missed by more on three. It won on average even after dropping each of the five later sets in turn. The paired 90% interval for the change in mean squared error was −3.70 to +0.53, based on 2,000 whole-set resamples. It includes no improvement.

For example, Valkyrie Aerial Unit is a seven-mana 5/4. The printed-cost forecast was 11.53 P+T and the six-mana forecast was 9.60. For Hellspur Brute, a five-mana 5/4, the printed-cost forecast was closer at 9.14 versus 7.57. The cards use different affinity resources, and the sample cannot establish a separate price for each.

### Boundaries and reproduction

The [audit](../scripts/audit_flex_cost.py) uses the pinned catalogue only. It excludes Sojourner's Companion because it has both mechanisms. Comparison creatures have neither mechanism, no cycling and no other qualifying route from the flexibility audit. The forecast was fitted on 2,809 earlier comparison cards for the first period and 4,298 for the second. Exact matching uses the same cost and symbols across cards. The forecast experiment changes only the generic portion of a card's cost.

The plan and first tests were committed in `41e28d0`. The broader control pool for the 23 landcyclers, the six-mana forecast subset and the later set omissions are sensitivity checks. The local game and card tables inspected contain draws, deck composition and game summaries, with no payment or battlefield history for individual casts. A test of actual affinity discounts would need those events. The seven reserved expansions, locked forecast and generator remain unchanged.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_flex_cost --catalog /path/to/atlas/input/tagged.json --out /tmp/flex-cost.json
python -m pytest -q tests/test_flex_cost.py
```

The [follow-up study](reduction_cost.md) tests whether the affinity adjustment transfers to other cost reductions.
