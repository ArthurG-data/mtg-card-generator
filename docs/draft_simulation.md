# Simulating an eight-player Arrakis draft

Run these commands from the repository root. Both steps work offline.

```bash
python scripts/run_poc.py --theme arrakis --seed 42 --profile-seed 17 --export-json cards.json
python scripts/simulate_drafts.py cards.json --pods 4096 --seed 42 --compare --out simulation.json
```

To replay a printed pod, add `--pack-list packs.csv`. The CSV needs one row per card with `pack` (1–24), `card` (1–15) and `name` matching the export. Every replay starts with those same packs at the same seats. Bot preferences, pick noise and mana draws vary. For exact reproduction keep the input order, pod count, seed and numerical library versions fixed.

## What changes between runs

- Each table opens 24 packs. Each has 10 commons, four uncommons and one upper-rarity card. Three packs contain mythics. Cards cannot repeat inside a pack.
- Eight seats pick simultaneously and pass left, right, then left. Every seat makes 45 picks. Seats start with small random color preferences and strengthen their commitment to colors they draft during the first twelve picks. Affinities continue updating afterward. Card ratings use rarity, stats, cost, color requirements, interaction, early creatures, card draw, keywords, Spice and teaching cards.
- The synergy policy rewards payoffs once it has compatible enablers, and vice versa. The optional baseline sees the same deals, initial preferences and position-based noise with these two bonuses disabled. Both policies use the same deck builder.
- After drafting, each seat scores all ten pairs and all ten triples. For each combination it considers the top 23 compatible spells and penalizes weak creature, curve and interaction counts. A one- or two-spell splash requires a drafted fixing land for the third color and no double pip in that color. A three-main-color deck requires three or more spells touching each color and at least two fixing lands, including one for the lightest color. These are simulation conventions. The lightest color is omitted when reporting the primary pair.
- Drafted on-color fixing and basic lands complete a 40-card deck. Basic-land allocation favors the square root of colored pip demand. A seat with fewer than 23 compatible spells plays extra basics and counts toward `short_pool`.

## Reading the report

Each policy contains a `summary` for all seats, primary pairs, mana configurations and seats sharing a pair with another drafter. Numbers are per-seat means or fractions, apart from seat counts. The overlapping breakdowns have different denominators. Check `first_pod` for eight example pools, the order of their picks, main-deck decisions and basic-land counts.

| Field | Interpretation |
|---|---|
| `has_plan` | At least one payoff with at least two other enabling cards in the main deck, using the primary pair's roles |
| `independent_plan` | The same check using only nonlegendary commons and uncommons outside the teaching cycle |
| `stranded_deck` | At least one main-deck payoff with fewer than two other enablers |
| `early_off_color` | Mean number of spells taken in the first three picks of each round that fell outside the final colors |
| `contested_rate` | Fraction of nonfinal choices where the next seat would also have selected that card from the same pack before the pick |
| `mana_ready` | Estimated share of known spells with sufficient lands and colored sources by their mana-value turn |
| `color_miss` | Share with enough lands but insufficient colors |
| `cards` | Copies picked, nonfinal opportunities, contested copies, copies played, early cuts and mean position within a pack |
| `three_main_decks` | Counts by color combination for decks classified as three main colors |

Each mana estimate samples 48 spells per deck with replacement. Given that a spell is available by turn T on the play, the other T + 5 cards are drawn without replacement from the other 39. Each land can pay only one pip. The check considers all subsets of the spell's colors to avoid spending a dual land twice. It assumes lands are available immediately and ignores mulligans, sequencing, extra draws, ramp, land search and nonland mana. It measures source availability.

Card ratings, role detectors and deck-building penalties are heuristics. The same role definitions guide picks and measure support, so that comparison measures how well a policy pursues its own goals. Games, opposing plays and match wins are outside this model. An apparent shortage can also come from a missing text pattern or how a bot values a card. Check the individual pools before adjusting the design.

## Automatic draft balancing

Generate an Arrakis set with the optional feedback pass and keep its decision record.

```bash
python scripts/run_poc.py --theme arrakis --seed 42 --profile-seed 17 \
  --auto-balance --profile-out profile.json --export-json cards.json
```

The pass runs after [support selection](arrakis_factions.md#balance-and-draft-density) and uses the ten teaching cards from Phase 4. Generation without `--auto-balance` skips these simulations. The default search uses 1,024 eight-player tables per trial, up to five swaps and a 70% target for each pair's `independent_plan` rate. Set these with `--balance-pods`, `--balance-rounds` and `--balance-target` (a fraction). These thresholds are design choices for playtesting.

1. Start with the lowest rate below the target. Frequent stranded payoffs favor adding an enabler. Frequent missing payoffs favor adding a payoff. Candidates come from unused [support designs](../design/arrakis_balance.json) and six [extra designs](../design/arrakis_feedback.json) reserved for this pass.
2. Keep the core, earlier support choices, lands, legendaries, rares and mythics. Match color, rarity and primary type, stay within one mana value, preserve all audited roles and keep Spice counts unchanged. Prefer close curve matches and cards the bots seldom play. Each new card needs to add a role for the pair according to its rules text.
3. Test up to four designs per pair on identical deals and pick noise. Take the swap that most reduces the sum of squared shortfalls across all ten pairs. If none qualify, try the next weak pair. Stop when all pairs reach the target, candidates run out or the round limit is reached.
4. Compare the entire proposal with the original set once, using a separate seed and four times as many tables. If it fails, discard all swaps. The search never retries against those validation drafts.

The search checks each step and the cumulative change. Validation checks the cumulative change. Every pair needs 100 seats and must retain at least 85% of its previous seat count. Targeted pairs must gain at least one percentage point each, no pair may lose more than four points and total squared shortfall must fall. Overall plan rate and mana readiness may each fall by at most half a point. The same limit applies to increases in stranded decks and short pools. These tolerances allow sampling noise and are heuristic.

Read `arrakis.feedback` in the profile. The `rounds` list records trials and proposed changes. Only `changes` lists applied swaps. The `stop` field describes the search. An accepted improvement can still fall short in fresh drafts. When a proposal reaches validation, check `validation.final_below_target` for remaining gaps in the exported set. An empty list means every pair cleared the target there. A null value means too few seats. The final rules audit is in `arrakis.balance.after`.

To reproduce the validation, run the simulator with the recorded `validation.pods` and `validation.seed`. Use the same generator command without `--auto-balance` for the baseline. For an independent check after changing settings, compare both exports using a new simulator seed. Bot synergy scores and role detection share assumptions, so use human drafts to assess play quality and power.

## Testing drafted decks against one another

The **Expedition** model plays a simplified race using the actual 40-card decks. Its purpose is to find matchups worth testing with people. It uses original scoring and simultaneous combat. Its results do not estimate real match win probabilities. The generator never changes a card on the basis of an Expedition score.

```bash
python scripts/run_poc.py --theme arrakis --profile-seed 17 --seed 42 \
  --auto-balance --export-json cards.json
python scripts/simulate_matchups.py cards.json --pods 512 --seed 42 \
  --compare --out matchups.json
```

For the same input, draft seed and pod count, both simulation scripts deal the same packs, make the same picks and build the same decks. Each of eight seats faces the other seven at its table. Each matchup gets a fresh shuffle, then two games with identical draw order and opposite starting initiative. The first side alternates each round. Each pod produces 56 games per policy.

### Reading the report

- `keep.pairs.GU` includes decks with green-blue as the primary pair, including splashes. `keep.matchups.GU/RG` reports just those games against red-green from green-blue's perspective. The reverse entry describes the same games. Pair totals count both participants. Same-pair matchups include both perspectives.
- A win earns one point and a draw earns half. The score divides those points by the number of games. `initiative` gives the results for the side going first in round one. `example` includes starting draw orders and a round log for the first two seats.
- The approximate 95% interval groups repeat observations by pod. It uses the variation across pods in points minus the overall score times games, with a finite-sample correction. Fewer than 30 contributing pods gives a null interval. Intervals describe draft and play sampling within this model. They omit model error and do not adjust for multiple comparisons.
- `coverage` counts drafted nonland card copies by primary pair. `inert` counts cards without a body or modeled action. `inert_copies` ranks them by name. `partial` counts other spells with at least one unrecognized clause. The top-level `skipped` lists unrecognized text by design. Recognized text still uses approximations.
- In `keep`, an unsupported spell takes up a draw and can be discarded. With `--compare`, `replace` also runs the same shuffled decks with fully unsupported cards filtered out before drawing. This changes effective deck size and land density. A large change signals sensitivity to missing rules. Neither policy corrects for partially modeled cards.

### Expedition rules and limitations

Both sides start with six cards and draw one per round. Each can deploy one land and spend its available sources on as many cards as it can afford. A dual can cover either color once. Lands that enter tapped and extra lands become available next round. Each bot prefers high mana values and breaks ties by combined strength and endurance, then hand order. The bot has no access to its opponent's hand or future draws.

New units join the round immediately. Air units face each other in descending order of strength. Reach can cover excess air units. Remaining ground units face each other the same way. Opposing units wound each other simultaneously. Wounds persist, temporary guard absorbs wounds and defeated units leave the formation. Unopposed units advance by their strength unless they have defender. The higher total wins once either side reaches 18 progress at the end of a round. Equal totals at the goal and unfinished races after 16 rounds are draws.

The [effect interpreter](../generation/expedition.py) handles a limited vocabulary. Examples include drawing, scouting the next card, tokens, land search, Spice, removal and the ten teaching cards. Stuns and bounce both sideline a unit for one clash. Life gain and direct drain give progress. A spare source can spend Spice to scout. Some triggered effects have simplified conditions and targets. There is no reaction window, mulligan strategy, voluntary blocking or full timing system. Equipment, counterspells, many activated abilities and complex permanents are often missed. Large creatures can gain an advantage under these rules. Inspect missing effects and compare multiple generated sets before changing a design.
