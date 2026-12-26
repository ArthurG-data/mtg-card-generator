# Which draw mechanics can support a price estimate?

**Keep broad repeatable-draw prices unset.** The parser disproportionately captures common, core-set and reprinted cards. It misses many variable payoffs and compound effects. A single price estimated from the matches would describe a different population from the one we want to generate.

## Coverage and evaluation

![Previous and current coverage for repeatable candidates and distinct wordings](distributions/draw-coverage.png)

This extends the [first draw audit](draw_mechanics.md). The unit is one rules line per eligible design per product. The audit reuses the exact source hash, eligibility rules and 139 development products from the [budget audit](budget_audit.md). The ten reserved expansions and later non-expansion product remain outside this study.

The original screen identified 3,409 mentions on 33,079 card observations. It assigned each line to a group by wording cues before parsing. We keep the original group even if the improved parser finds a different interpretation. This preserves denominators and makes screening errors visible.

| Original cue | Lines | Previous matches | Current matches | Unresolved |
|---|---:|---:|---:|---:|
| One-time | 1,677 | 867 | 947 | 730 |
| Repeatable | 1,069 | 169 | 323 | 746 |
| Uncertain | 517 | 0 | 2 | 515 |
| Other mentions | 146 | 0 | 1 | 145 |
| Total | 3,409 | 1,036 | 1,273 | 2,136 |

All prior matches retain their interpretation. Each accepted line must render back to the same normalized wording and reparse to the same fields. This checks internal consistency. An independent reading is still needed to assess meaning.

### Separate wording samples

Before extending the parser, we split by normalized wording, so identical lines across reprints stay together. We lowercase, normalize apostrophes, strip outer whitespace and hash the line prefixed with `draw26:` using SHA-256. The first eight hexadecimal digits interpreted as an integer select validation if divisible by five. The first sixteen identify the wording in the review file.

- Development has 2,486 mentions including 872 repeatable candidates. Complete repeatable matches rose from 143 to 275.
- Validation has 923 mentions including 197 repeatable candidates. Complete repeatable matches rose from 26 to 48. Of 138 distinct validation wordings with repeatable cues, matches rose from 12 to 20.

The split is by wording, so frequent phrases can make the line counts uneven. Previous audits already exposed common phrases and aggregate statistics. This is a check on the extension within a known catalogue. It cannot establish performance on new expansions. The exact counts describe this snapshot, with correlated observations from reprints and related designs.

### Review of 96 lines

[Review labels](../data/draw_review_v2.json) identify the card, product, line number and wording key. Each split contributes eight distinct wordings in each of six groups. These are previously matched and unresolved one-time candidates, previously matched and unresolved repeatable candidates, uncertain lines and other mentions. Selection orders wording keys by a second fixed hash and uses set code, card name and line number to break ties. Only the original match status is used to select examples.

The development sample informed the extension. The validation lines were labelled after freezing its vocabulary and before checking the new predictions. One reviewer (the coding assistant) interpreted each line from the text and card context. No second reviewer independently adjudicated these labels.

| Label | Development | Validation | Interpretation |
|---|---:|---:|---|
| Single | 19 | 20 | One opportunity per resolution or source instance |
| Repeatable | 20 | 20 | Further opportunities without replacing the source |
| Reference | 6 | 6 | Watches a draw or mentions a draw step without granting a draw |
| Replacement | 1 | 2 | Changes or substitutes a draw event |
| Ambiguous | 2 | 0 | Needs additional context, such as other modes or chapters |

The validation parser matched 18 of the 40 labelled draw instructions, up from 16. Ten of 20 repeatable instructions and eight of 20 single instructions matched. All 18 agreed on frequency and none of the eight references or replacements received a draw price or a draw effect. This small, deliberately balanced review cannot be extrapolated to an accuracy rate for the catalogue. For example, a validation ability that replaces a draw with a token appeared among repeatable candidates. Conversely, a rule granting extra cards during a draw step landed outside the usual candidate groups.

## Selection bias

![Matching varies by rarity, product family and printing status](distributions/draw-selection.png)

Counts in the [aggregate summary](../data/draw_selection_v2.json) cross rarity and product family with printing status within each split. Common candidates match at 52.8% and mythics at 18.0%. Restricting to new printings leaves a gap of 50.0% versus 13.4%. All 51 Masters matches are reprints. Only three original Masters candidates appear in this sample, all unresolved. Keep rarity, product and reprint effects separate in future comparisons.

The screen identifies wording patterns, so neither the denominator nor the unmatched population consists exclusively of real repeatable draws. The 323 matches cover only 126 distinct wordings. Pricing should group repeated designs, identify new printings, audit the rest of each card and check support within matched mana, colour and rarity groups before fitting.

## What remains unresolved

![Residual gaps among the 900 previously unmatched repeatable candidates](distributions/draw-gaps.png)

The chart uses overlapping text flags on the original 900 gaps. For instance, an activation can also have a target and a follow-up clause. Variable amount is a conservative text flag covering X, counts and similar phrases. The flags cannot establish rules semantics. The summary also includes mutually exclusive event families based on the leading clause. Damage events now match on 64 of 145 candidates. The death-event group still has zero matches among 42 candidates.

- **Suitable for descriptive comparisons now.** Count fixed draw amounts separately for one-time, reusable, optional and paid opportunities. Compare exact repeated templates within their observed contexts. For an initial pricing experiment, start with fixed single-card draws on entry and verify sample sizes and the rest of the card first.
- **Require more evidence.** Leave variable quantities, replacement effects, complex follow-up choices, sparse product-specific groups and unrecognized effects unpriced. All 87 variable-amount flags in the original gaps remain unresolved. A first estimate for repeatable draws needs a model of how often the trigger fires and how often a player can afford its payment.

## Structured examples

An upfront discard is recorded under `cost.discard`. An optional discard that enables a draw lives under `payment`. An optional draw followed by a required discard on acceptance uses `optional` with ordered draw and discard effects. These three uses of a card from hand have different timing. The same distinction applies to paying life and losing life. The parser also preserves sorcery timing, per-turn caps, draw-step recipients and delayed draws. Unknown clauses retain their complete source line. No price, generator distribution or Forge permission changes.

## Reproduce

Rebuild the figures without the historical catalogue using the committed aggregate.

```bash
python scripts/draw_selection.py --graphs docs/distributions
python -m pytest -q tests/test_draw_selection.py tests/test_mechanics.py
```

To recompute from the pinned local catalogue and inspect the 96 labelled lines alongside both parser results, use a separate output directory.

```bash
mkdir -p output/selection
python scripts/draw_selection.py --catalog /path/to/atlas/input/tagged.json \
  --summary output/selection/results.json --inspect output/selection/review.json \
  --graphs output/selection
```
