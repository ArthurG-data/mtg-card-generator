# Structured card draw

See the [follow-up selection audit](draw_selection.md) for current coverage and limits on price estimation. The historical figures below preserve the original baseline.

The first shared mechanic represents a draw instruction as an event, an optional activation cost, a condition, an optional choice, a per-turn limit and an ordered sequence of effects. Each effect carries its amount and target. The [generator](../generation/text_synthesizer.py) now constructs this structure for creature draw payloads before rendering them. It preserves the previous sampling and wording. The [parser](../models/mechanics.py) also recognizes selected spell, artifact, enchantment and land lines.

## Inspect a generated card

Use the commands in [the budget audit](budget_audit.md) to regenerate the trace and open the review. Select a card and revision. In the JSON, `cards[].history[].design.draw_lines` includes the original line, a one-based line number, status and any recovered structure. Older traces without this field still open.

| Example in Arrakis seed 11 | Interpretation |
|---|---|
| Thorn Pathfinder | Another creature entering can trigger a draw repeatedly. |
| Sealed Field Kit | The cost consumes the source, so it offers one draw per instance. |
| Black Market Archivist | The cost consumes an artifact. The ability can be used again on a later turn if the source remains. The once-per-turn limit is explicit. |
| Fell Necromancer | Drawing one and losing one life are sequential effects. The life loss is not a cost to activate. |
| Custodian of the Ledger | The second draw is a trigger for a Spice token. This line grants no draw. |

In this seed, the 249 final cards contain 26 lines mentioning draw. Sixteen have one-time opportunities and nine have repeatable opportunities. One watches a draw. Unrecognized references in other sets stay `unresolved` with their original text. Each line stands alone. No estimate of uses per game or of card power follows from this classification.

## Check historical coverage

![Complete line matches by context, with sample sizes](distributions/draw-history.png)

The frozen [summary](../data/draw_audit_v1.json) uses the same 139 development products, filters and 33,079 observations as the first audit. A unit here is a normalized line mentioning “draw” or “draws”. Multiple lines can belong to the same card. Reprints count once per included product. No held-out expansion contributes. The earlier audit's full-line draw matches provide the baseline.

The [context screen](../scripts/audit_draw.py) runs independently of the exact parser. It uses wording such as entry, death, source sacrifice or spell resolution for one-time opportunities, and recurring triggers or reusable activations for repeatable opportunities. It separates ambiguous wording and other references such as draw steps. These are heuristic groups. Some unresolved lines may describe replacements or unusual restrictions. The percentages measure coverage of candidate lines. They are unsuitable as estimates of recognition accuracy or play frequency.

Of 3,409 mentions, 1,036 parsed completely. All 1,036 rendered back to the same normalized text and parsed to the same fields. Normalization ignores case, outer whitespace and straight versus curly apostrophes. The parser rejects unsupported conditions, costs and trailing clauses as a whole. A line with a variable draw amount can remain unresolved even when its trigger is recognizable.

## Check generated mechanics

![Reconstruction of all 37 generated forms by trigger](distributions/draw-generated.png)

The grid crosses five creature events, 26 colour choices (colourless and every one-, two- and three-colour combination in WUBRG order), mana values 0–10 and four rarities. It tests the structure directly, independently of how likely the generator is to sample each case. Many of the 5,720 cases render identical rules. The previous parser recognized 20 distinct forms. The new implementation recovers all 37, including tap and mana costs, life loss and per-turn limits.

The opt-in [Forge translator](../generation/forge_rules.py) derives selected existing binding keys from the same structures. Only reviewed whole lines are accepted for play. A newly recognized variant with a different cost or restriction needs separate validation. The offline execution boundary is unchanged.

## Reproduce

The first command uses the bundled summary and regenerates both PNG figures. The second rebuilds the historical summary from the exact local catalogue used by the original audit. It checks the source digest and population counts.

```bash
python scripts/audit_draw.py --graphs docs/distributions
python scripts/audit_draw.py --catalog /path/to/atlas/input/tagged.json
python -m pytest -q tests/test_mechanics.py tests/test_component_audit.py tests/test_forge_rules.py
```

Before estimating costs, examine the unmatched repeatable lines and annotate a sample independently. The current vocabulary favours simple abilities. Fitting only the recognized subset would underrepresent complicated triggers, variable amounts and conditional payments.
