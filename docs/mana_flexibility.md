# Can an expensive creature do something before it can be cast?

## Study plan

Follow up the [six-mana study](mana_tiers.md) using the same printed designs. Compare six and seven mana with four and five in 2020–June 2025, then repeat for the 2010s and the two recent periods separately. Check six versus five alone. Show lower and higher costs for context. Use only development sets.

Count cards with at least one of the following routes. A route may require setup, another resource, a target or a delay.

- Ordinary cycling or landcycling, with a smaller printed activation cost.
- A reduction or substitute payment for this spell itself, including affinity, convoke, delve, improvise, assist and emerge.
- A lower alternative payment or a way to split the cost, such as evoke, suspend, foretell, disguise or ninjutsu. These modes can change what the player gets.
- A cheaper effect activated by discarding or exiling the card from hand, including channel.

Report graveyard use separately. Compare the full result with a count that ignores cycling while retaining any other route on the same card. Also exclude cyclers entirely. To avoid giving expensive creatures an automatic advantage in the definition of “cheaper”, repeat using explicit payments of three mana or less in both groups, omitting conditional reductions and requiring both installments of foretell to qualify.

Use set, color, colored symbol count, frame and rarity controls for adjusted percentage-point gaps. Cluster uncertainty by set. Show rates by cost, the number of sets behind the results and sensitivity to leaving one set out. Count each design once per comparison. This study measures printed options, not how often players use them.

## Findings

**Expensive creatures more often have a way around the full mana payment.** In the 2020–June 2025 sample, 81 of 183 creatures at six or seven mana had a qualifying option (44.3%), compared with 52 of 679 at four or five (7.7%). The difference was 34.1 percentage points after adjustment. No single set drove it. The adjusted gap ranged from 31.9 to 35.9 points when omitting each of the 30 sets in turn.

Two patterns stand out. At six mana, 23 of 28 cyclers could find a land. At seven, 16 of 48 creatures could reduce or substitute payment for the spell itself. A player can use a landcycler early to find a land, while a discount can depend on a board or graveyard that takes time to assemble.

| Mana | Cards | Any qualifying route | Ordinary cycling | Landcycling | Conditional reduction | Lower or split alternative | Other hand effect |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4 | 412 | 28 (6.8%) | 3 | 0 | 2 | 20 | 3 |
| 5 | 267 | 24 (9.0%) | 1 | 1 | 4 | 14 | 4 |
| 6 | 135 | 52 (38.5%) | 5 | 23 | 11 | 9 | 5 |
| 7 | 48 | 29 (60.4%) | 3 | 4 | 16 | 3 | 4 |

Columns overlap. Chitin Gravestalker has both cycling and a cost reduction. Sojourner's Companion has affinity and artifact landcycling. Among the 16 cards above seven, ten had a qualifying option. The smaller sample makes that estimate uncertain.

### What remains without cycling?

The table compares six or seven against four or five. Raw rates use all cards in each group. Differences use a linear probability model with set, color, colored symbol count, rarity and card type controls. Intervals are approximate 95% ranges clustered by set. Percentage points measure the difference between rates.

| Option | Four or five | Six or seven | Adjusted gap, percentage points |
|---|---:|---:|---:|
| Any qualifying route | 7.7% | 44.3% | +34.1 [23.5, 44.7] |
| Any route except cycling | 6.9% | 26.2% | +19.9 [11.8, 28.0] |
| Conditional reduction | 0.9% | 14.8% | +17.1 [10.2, 24.0] |
| Landcycling | 0.1% | 14.8% | +11.8 [3.6, 20.0] |
| Ordinary cycling | 0.6% | 4.4% | +3.8 [−0.4, 8.0] |
| Lower or split alternative | 5.0% | 6.6% | +0.04 [−2.9, 3.0] |
| Other hand effect | 1.0% | 4.9% | +2.7 [−0.2, 5.7] |
| Graveyard use, counted separately | 3.4% | 3.3% | −0.5 [−4.6, 3.7] |

**A cheaper route and an early play are different tests.** With a fixed ceiling of three mana per payment, excluding discounts that require setup, 27.3% of expensive creatures qualified versus 5.7% of the other group. Ignoring cycling reduced the adjusted gap from 16.0 points to 0.4 (−3.1 to +3.9). There is little evidence for a general increase in cheap early modes beyond cycling.

Removing all cyclers entirely left an adjusted gap of 22.6 points for any remaining route (13.7 to 31.5). For the main measure the adjusted gap was 14.0 points in the 2010s, 34.3 in 2020–23 and 29.4 in 2024–June 2025. Across these same periods, ignoring cycling gave gaps of 10.5, 20.5 and 17.1 points.

### Follow-up checks

- Within 68 groups matched on exact colored symbols, rarity, card type and set, the gap was 37.3 points, or 22.5 ignoring cycling. Each group counted once. The 182 matching cards covered 26 sets. Resampling whole sets 2,000 times gave paired 90% intervals of 24.1–49.6 and 14.6–30.8 points.
- Removing all seven sets with landcycling in this cost range left 23 sets. The adjusted gap was still 27.0 points (16.6 to 37.3).
- From six to seven, the adjusted increase in conditional reductions was 25.4 points (14.5 to 36.2). The change in fixed payments of three or less was less clear at +4.6 points (−6.3 to +15.5).

### How cards were counted

The audit reads normalized rules text. It counts a lower fixed activation or alternative cost only if below the printed mana value. Foretell requires a smaller payment on both turns. Morph and disguise use three for the face-down play. These options may give a different body, a different effect or a delayed spell. Variable activation amounts are excluded. The conditional reduction category includes ways to pay with other resources. It does not guarantee a particular number of mana saved.

The text check targets the card itself. It excludes discounts on other spells, cheaper activated abilities and effects that merely return another card from a graveyard. It reads a defined list of mechanisms and templates, so unusual wording can escape recognition. Among 5,289 development designs since 2010, the catalogue tagged 70 cyclers, including 28 landcyclers. All 28 landcyclers and 37 other cyclers had a lower printed payment. The remaining five cost as much or more to cycle as to cast.

The results favor testing separate choices for landcycling and conditional reductions during ability selection. The data do not justify a uniform body bonus, a fixed probability for every set or a conclusion about wins. Generation and the baseline remain unchanged. No reserved products were scored.

## Reproduce

The [audit](../scripts/audit_mana_flexibility.py) outputs the raw counts, adjusted gaps, matched groups, omission ranges and set breakdowns. The original definitions were committed in `e8ba5c9` before the rate comparison. Exact matching, excluding landcycling sets and seven versus six were follow-up checks.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_mana_flexibility --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-flexibility.json
python -m pytest -q tests/test_mana_flexibility.py
```

The [starting-body comparison](flex_cost.md) checks what landcyclers and affinity creatures give up and tests lower mana budgets against printed costs.
