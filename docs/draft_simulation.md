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
