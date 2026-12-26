# Review a generated set’s budget history

The existing generator estimates adjustments to creature power plus toughness (P+T). This audit records those estimates, including decisions that disappear during balancing. A full power budget still needs a calibrated model for the complete card.

## Reproduce the review

Run these commands from the repository root with the project dependencies installed. The bundled [historical summary](../data/component_audit_v1.json) and v1 models support an offline run.

```bash
mkdir -p output/budget
python scripts/run_poc.py --theme arrakis --seed 11 --profile-seed 17 \
  --auto-balance --profile-out output/budget/profile.json \
  --export-json output/budget/cards.json --budget-out output/budget/trace.json
python scripts/audit_components.py --trace output/budget/trace.json \
  --out output/budget/review.html
```

Open `review.html` locally. It contains all its data and needs no server or network. Use the card menu to choose any collector number, then the revision menu to inspect earlier designs if available. The separate `trace.json` contains every slot. Standard JSON and CSV exports retain their current schemas. The generator makes no extra random draws when tracing.

## Reading the five graphs

1. **Historical sample.** Each observation is one pack-visible nonbasic design per product, with alternate treatments grouped together. Products have equal weight per included design regardless of the frequency of a booster slot. The 139 earlier products contain 36,367 observations. Removing inserts, nonstandard rarities and multi-face or linked designs leaves 33,079. The sample includes 9,716 reprint appearances, which the printing filter isolates.
2. **Component coverage.** Group by type, rarity, mana value, coloured symbols, printed colour, product family, decade, reprint status or individual set. All 2,262 fully matched designs have at least one nonblank line and every line fits the small grammar. Another 10,169 have both recognized and unmatched lines. A further 19,118 have only broad markers, 1,092 have no match and 438 have no rules text. Hover over a row for counts. These are measures of the audit grammar’s reach. They do not measure correctness, pricing coverage or the Forge translator.
3. **Historical association.** Compare printed P+T among three-mana common creatures with numeric stats, excluding reprints. Flying comes from the source keyword list. Across colours, the 204 flyers average 3.71 and the other 1,068 average 4.31. Within blue the averages are 4.05 and 4.24. This change illustrates the importance of conditioning on colour. Neither gap estimates a causal price for flying. The sample includes creatures with other abilities, counters and variable game states.
4. **Generation stages.** Each bar describes all 249 slots after the named stage. Counts give the number with a stat trace and the number of slots that changed at that step. Changes include renames. A single slot can change more than once. In the reference run, 130 initial draws have stat traces. After reservations, refinement and balancing, 81 remain, alongside 87 authored designs and 81 other unpriced cards.
5. **Card history.** Signed bars give feature costs in P+T units, scaled to the largest absolute term on the selected revision. Positive costs reduce the proposed body relative to the expected feature load. Negative costs describe an association with a larger body. The trace stores bootstrap intervals when the model supplies them. An interval spanning zero warrants caution. An interaction-specific estimate without its own interval has a null interval.

## Four cases to inspect

| Collector number | Final card | What the trace establishes |
|---|---|---|
| 186 | Thorn Pathfinder | A sampled 4/4. The model includes vigilance, another creature entering and draw. It lacks a separate price for repeated draws. |
| 140 | Spark Flame | An instant. Its rules and mana cost survive, while the creature model supplies no price. |
| 226 | Sorting Crawler | The reserved 2/3 replaces Vigilant Herald, a sampled 2/1. The earlier stat estimate stays with the original design. |
| 001 | Aegis Protector | Refinement keeps the name and changes a 5/5 to a 2/4. The replacement has its own sample, rules and feature cost. |

### How to reconcile a stat trace

Join `cards[].collector_number` to the exported card and read the last `history[].design` as the final state. Earlier entries retain changed designs only. Slot IDs start at zero. The audit distinguishes the following quantities.

- The fitted baseline is the model’s median P+T for the rarity and mana bin. Adding the sampled deviation gives the starting body.
- The model sums sampled keyword and ability terms, rounding the total to three decimals. A missing coefficient is recorded as null even where the legacy arithmetic falls back to zero. The tags precede text synthesis, so a tag need not fully describe the rendered effect.
- Subtract that total from the expected feature cost in the rarity and mana bucket. The fallback is the rarity mean, then zero if unavailable. Add the recorded uniform draw and round down. Limit the change to three points in either direction, apply the body bounds and record any change made by the power/toughness split.
- For Thorn Pathfinder the baseline is 6 and the sample is 7. The terms sum to −0.158 after rounding. The expected cost is 0.3158, so the raw adjustment is +0.4738. Adding the draw of about 0.5386 and rounding down yields +1, producing 8 P+T. All three term intervals include zero.
- The per-card fields `available_budget`, `spent` and `remaining` are null for every card. These fields are reserved for the future whole-card model. The review checks the stat arithmetic before rendering and refuses inconsistent traces.

## Data sources and evaluation split

The current model and the new audit have different samples. The bundled `models/saved/raw_offline_snapshot.pkl` holds 3,110 card rows across 12 sets and 2,313 creature rows across 17 sets. The existing creature model uses rarity, mana value, keywords, broad ability flags and a mana-value interaction for trample. Earlier snapshot processing cannot be undone from the fitted coefficients.

The wider audit uses the [Limited atlas](historical_profiles.md) product metadata and the local normalized card catalogue used by `build_limited_atlas.py`. Of 185 products, 150 have draft or play recipes and eligible expansion, core, masters or draft innovation profiles. The split depends only on release dates and product family. The ten newest expansions, starting on 2025-08-01, are reserved for future evaluation. MBC is also outside development because of its date. The snapshot records the exact codes and source hashes.

EOE, SPM and TLA overlap the existing v1 creature data. Report those separately from ECL, TMT, SOS, MSH, HOB, FRA and TRK. Even the latter seven appear in broader historical resources. For an independent pricing evaluation, refit all relevant features on development products only and exclude cross-split reprints or repeated designs before scoring. No pricing model was trained in this audit.

To rebuild the summary from an existing local atlas catalogue, run the following command. The per-card catalogue is external to this repository.

```bash
python scripts/audit_components.py --catalog /path/to/atlas/input/tagged.json \
  --summary output/budget/history.json
python -m pytest -q tests/test_component_audit.py
```

The source normalizes case, removes parenthesized text and substitutes a self-reference marker for many card names. It can concatenate face text, so the audit excludes multi-face records and linked layouts. Primary type follows the generator’s priority. Coloured pips count cost symbols containing W, U, B, R or G, counting hybrid symbols once. Printed colour can differ from colour identity. The summary includes parsed field examples, the most frequent unmatched lines and counts of overlapping markers. For example, Scholar of Stars supplies an entry trigger, an artifact condition and a draw amount of one.

## Structured mechanics

The [card draw review](draw_mechanics.md) covers the first shared representation, including activation costs and per-turn limits. Future price estimates should compare similar mana, colour, rarity and product groups, and keep confidence intervals for sparse groups. Check the model on reserved expansions. Gameplay and draft outcomes need their own validation before they can inform a power adjustment.
