# Arrakis compatibility checks for Forge

The draft suite exports two or eight decks built by the generator’s simulated drafters. The default pilot checks ten original designs, a Spice token and two decks. The optional pairs suite covers all ten colour pairs. Each hand-built test deck has 23 spells and 17 lands. The generator does not use game results to adjust cards, measure draft balance or predict win rates.

## Export without running Java

From the repository root, use a new output directory for each export. The reference input uses card seed 42, historical profile 17 and the draft feedback pass.

```bash
python scripts/run_poc.py --theme arrakis --seed 42 --profile-seed 17 \
  --auto-balance --profile-out profile.json --export-json cards.json
python scripts/run_forge.py cards.json --profile profile.json --out pilot
```

The command writes a private layout under `pilot/.forge` and a `pilot/manifest.json`. It neither installs Forge nor changes the user's Forge settings. The manifest maps original names and collector numbers to version-specific names and records SHA-256 hashes of the input card file, decks and scripts. The edition code derives from the input file hash, so even reformatting the input can produce a different edition.

By default, [the adapter](../generation/forge_adapter.py) binds specific designs to hand-written scripts. It checks the rules, cost, type, stats, rarity and Spice definition. The manifest lists excluded names, the deck lists and the match schedule. A missing, duplicate or changed required design stops the export. For example, card seed 11 uses the name Mist Current for a different effect. It cannot use this pilot's counterspell. When editing the source designs, review their scripts and update the definition fingerprint together.

## Ten colour pairs and draft coverage

```bash
python scripts/run_forge.py cards.json --profile profile.json --out pairs \
  --suite pairs --draft-seed 42
```

The [pairs suite](../generation/forge_pairs.py) uses 38 fixed designs from the Arrakis faction template. Each deck has 13 basics, four copies of its tapped dual, three copies of its two-colour signpost and four copies each of five support cards. It works with the reference export and card seed 11 because the required cards are shared. Each suite stands alone. Mist Current and other pilot-only designs are excluded from the pairs suite.

The optional `--draft-seed` runs one eight-seat pod using the generator's existing draft heuristics on the complete input. This audit requires no Java. In `draft-coverage.json`, each seat's basic lands, supported copies and missing copies add up to 40. The aggregate missing list ranks designs by copies in main decks, excluding sideboards. The input hash ties this list to the exact export. A name may refer to different rules in another seed.

With the pilot or pairs suite, the draft seed only requests an audit. Forge still plays the hand-built fixtures. A fully covered list indicates that every design has a binding in the selected suite.

## Replay an eight-seat draft

Use the reference export above with card seed 42, profile seed 17, auto-balance and draft seed 42. To export every main deck without launching Java, run

```bash
python scripts/run_forge.py cards.json --profile profile.json --out pod \
  --suite draft --draft-seed 42 --all-seats
```

This pod uses 103 distinct nonbasic designs across 320 cards. The adapter preserves the 45 picks per seat, sideboard decisions, duplicate cards and basic land counts. An unsupported main-deck design stops the whole export. No deck is partially filled or silently skipped.

To play one round with the offline runtime described below, run

```bash
python scripts/run_forge.py cards.json --profile profile.json --out checked-pod \
  --suite draft --draft-seed 42 --all-seats --games 2 --seed 42 \
  --jar /path/to/forge.jar --jdk /path/to/jdk-21
```

Seats 1 and 2 play each other, followed by 3 and 4, 5 and 6, then 7 and 8. Each pairing plays twice in each order for 16 games total. Each deck faces one opponent. This checks that the engine can play the lists. It does not measure balance or cover all possible matchups.

The probe verifies every deck through Forge before the games start. When the relevant designs are present, controlled positions also check conditional tapped lands, temporary exile, Thopter properties, sacrifice rewards, top-four land selection, graveyard recovery, damage targets and mana-value restrictions. The checks resolve selected abilities directly. They do not exercise every rules interaction or AI choice.

### Audit another card seed

For a new export, use a separate output directory and run

```bash
python scripts/run_forge.py other/cards.json --profile other/profile.json --out audit \
  --suite draft --draft-seed 42 --audit-only
```

This writes only `draft-coverage.json`. The `variants` list covers the whole input and flags reviewed names with different definitions. The missing-copy counts cover only main decks. With card seed 11 and draft seed 42, the audit identified six same-name variants and 68 missing main-deck designs. None of those eight decks was fully covered. Use the audit before choosing a new pod to play.

### Translate recurring rules across seeds

The draft suite accepts `--translate` for audits, exports and offline games. Generate a second set with the same profile and draft settings, then audit it without Java.

```bash
python scripts/run_poc.py --theme arrakis --seed 11 --profile-seed 17 \
  --auto-balance --profile-out profile11.json --export-json cards11.json
python scripts/run_forge.py cards11.json --profile profile11.json --out audit11 \
  --suite draft --draft-seed 42 --translate --audit-only
```

The [translator](../generation/forge_rules.py) preserves exact matches to reviewed designs. For every other card, it checks the name, cost, type, stats and rarity, then compiles the complete rules using a limited set of templates. For example, seed 11's Mist Current is an enchantment that draws and discards at upkeep. It gets its own script. A single unknown clause leaves a card unsupported. Any unsupported card in a selected main deck stops the export before Java runs.

In `draft-coverage.json`, the `translation` section separates exact matches (`pinned`), new bindings (`recognized`) and rejections with reasons (`unsupported`) across the entire pool. The `variants` list flags changed definitions even when translation succeeds. In `manifest.json`, `translated` lists just the new bindings used by the exported decks.

If all eight decks are covered, use a fresh directory to play them. Omit the options starting with `--games` for an export alone.

```bash
python scripts/run_forge.py cards11.json --profile profile11.json --out pod11 \
  --suite draft --draft-seed 42 --translate --all-seats \
  --games 2 --seed 42 --jar /path/to/forge.jar --jdk /path/to/jdk-21
```

With card seed 11, the adapter recognized 164 of 249 designs. The decks used 35 pinned and 68 translated designs. All 16 games finished. When the relevant cards are available, the probe also checks upkeep draw and discard, Goblin creation, Vehicle animation, play permission from exile, optional-cost effects, Aura removal and fight damage. These checks resolve selected effects directly and do not verify every interaction, payment or timing rule.

For an independent coverage check, repeat the audit with card seed 73. Translation reduced the missing main-deck designs from 72 to 27 across the pod. The 51 remaining unsupported copies left every deck incomplete, so no games were scheduled.

## Play two drafted decks

Use the reference `cards.json` and `profile.json` generated above. To inspect the decks without launching Java, run

```bash
python scripts/run_forge.py cards.json --profile profile.json --out drafted \
  --suite draft --draft-seed 42 --seats 6 8
```

Use `--seats` to choose two distinct seats numbered 1 through 8. It runs the existing pick and deck-building heuristics on the whole input, then preserves every main-deck copy and the assigned basics. Sideboard picks stay in the trace. An unsupported main-deck card stops the export before Java runs. The adapter never replaces a card or changes the mana base.

The reference draft uses blue-black in seat 6 and white-blue-red in seat 8. Each deck has 23 spells. Seat 6 has ten Islands and seven Swamps. Seat 8 has five Plains, six Islands, three Mountains, two Screened Observatories and one Sifting Station. The two lists together use 29 distinct nonbasic designs.

- `manifest.json` records both 45-pick traces under `draft.seats`, main-deck flags, basic lands and the exported lists. The `cards` and `excluded` fields describe what was written. The `supported` list includes every supported design in this pool, even if neither seat plays it.
- `draft-coverage.json` audits all eight main decks against that wider list. All eight reference decks are covered, even when only two are exported.
- [The translator](../generation/forge_draft.py) combines reviewed rules lines for 72 designs. Nineteen come from the faction and balance templates and 53 from [the reference export](../design/forge_draft.json). They are checked against a fingerprint before translation. Pilot and pair scripts supply the other bindings.

To play the two lists, provide the trusted local runtime described below. The draft seed fixes the picks, while `--seed` goes to Forge. This command schedules three games in each order.

```bash
python scripts/run_forge.py cards.json --profile profile.json --out checked-draft \
  --suite draft --draft-seed 42 --seats 6 8 --games 3 --seed 42 \
  --jar /path/to/forge.jar --jdk /path/to/jdk-21
```

The probe checks every loaded card and count. When the relevant designs are present, it also checks ward, the once-per-turn limit on Reclamation Clerk, stun counters on two targets, Ivory Angel’s separate draw and Soldier effects, and Forecast Broker’s blocking restriction after a scry. It resolves selected abilities directly. The games use Forge AI with the generated main decks and no sideboarding. This is a compatibility check for the chosen decks. Six games cannot establish draft balance.

## Optional isolated run

The tested environment was Linux x86-64 with Bubblewrap 0.9.0 at `/usr/bin/bwrap`, user namespaces, a standalone Temurin JDK 21 and the [Forge 2.0.16 desktop release](https://github.com/Card-Forge/forge/releases/tag/forge-2.0.16). The JDK must include the Java source launcher. Supply a trusted extracted desktop JAR beside its matching `res/` data directory. Use dedicated directories containing only the runtime and engine resources. No executable or engine data is bundled with the generator.

```bash
python scripts/run_forge.py cards.json --profile profile.json --out checked-pilot \
  --jar /path/to/forge-gui-desktop-2.0.16-jar-with-dependencies.jar \
  --jdk /path/to/jdk-21 --games 3 --seed 42
```

For the ten decks, add `--suite pairs` to the isolated command and choose a new output directory. The five fixed matchups are WU vs BR, UB vs RG, GW vs UR, WB vs GU and BG vs RW. Forge plays both seat orders for each matchup. With `--games 2`, this schedules twenty games. Each deck faces one opponent.

The runner pins the desktop JAR SHA-256 to `16b954c64eeb8444e99b109d91ec9c57ca394a0a07041b01b83b268e92d81a75`. This is the inner executable observed in both release packages. GitHub publishes different digests for the outer installers. A match detects version changes. It cannot establish publisher identity or guarantee the absence of malicious code or vulnerabilities. The runner trusts the host's Bubblewrap, system libraries, supplied JDK and resource files. It does not scan them or download anything.

Every Java process, including the card probe, runs offline. Bubblewrap creates a private network namespace with only loopback, drops all Linux capabilities and clears the environment. The runner closes inherited file descriptors except for standard streams. Standard input is disconnected and output goes to local logs. The sandbox has a temporary home and read-only mounts for system libraries, JDK, engine files, probe source and test fixtures. It shares the host kernel.

The runner refuses direct launches and requests to share the host network. If Bubblewrap or user namespaces are unavailable, execution stops. Keep the engine offline when changing versions and re-evaluate its dependencies before updating the pin.

On the target Linux host, run the following test to verify isolation using the system Python interpreter as a stand-in for Java. It checks the network namespace, available interfaces, capabilities and environment without opening a connection or requiring Forge.

```bash
FORGE_TEST_SANDBOX=1 python -m pytest -q tests/test_forge_adapter.py::test_live_sandbox_is_offline
```

## What the checks establish

[ForgeProbe.java](../scripts/ForgeProbe.java) reads every selected deck through Forge and reports the loaded names, editions, collector numbers and counts. The Python runner rejects mismatches. The pilot exercises these controlled positions.

- Dew Catchment enters tapped. Root Surveyor has an optional effect and can put a land from hand into play tapped. Dew Basin Planner's condition holds on the second land, excluding the first and third. The bonus resolves on a chosen creature.
- The recurring land and scry triggers are limited to the battlefield. Check the Bearings draws a card. Veil Reader's condition distinguishes the first and second scry.
- Cartridge Hauler creates the Spice artifact. Its presence changes the Hauler's and Cistern Lookout's stats and grants the Lookout flying. Removing the token ends the bonuses. The probe resolves the scry effect separately from removing the token.
- Mist Current counters a spell when the opponent lacks mana. With two untapped sources the test opponent pays and the spell stays on the stack.

The pairs probe checks every dual's tapped entry and mana options. It retains the second-land and first-scry checks and uses Filter Salvager to create Spice. Additional positions exercise the other signposts.

- Vault Listener checks for Spice and draws then discards. Separator Engineer distinguishes the second spell from the first and third.
- Quota Overseer distinguishes artifact sacrifices. Tithe Assessor excludes its own death and changes both life totals.
- Cistern Keeper excludes itself as a target. Drumline Pathfinder checks an entering creature's power. Ridge Ambusher checks attacker count and target power, then prevents blocking.
- Basin Reclaimer mills two and can recover a newly milled low-cost permanent.

These checks directly resolve selected effects and inspect trigger conditions. The probe checks optionality and an empty hand, without forcing a player to decline a legal choice. It does not test every event sequence or decision.

After the probe, Forge runs [command-line AI games](https://github.com/Card-Forge/forge/wiki/AI) in both seat orders. Keep `probe.log`, the log named for each first seat, the manifest and `matches.json` together. The runner rejects incomplete results, detected exceptions and clock expirations, including [timeouts Forge can report as draws](https://github.com/Card-Forge/forge/blob/forge-2.0.16/forge-gui-desktop/src/main/java/forge/view/SimulateMatch.java). The runner writes the match report only after every scheduled run completes. Changing seat order does not force a specific starting player. Supplying a seed does not guarantee repeatable AI decisions.

Run `python -m pytest -q tests/test_forge_adapter.py tests/test_forge_draft.py tests/test_forge_rules.py` for the Python checks without Java. The optional command above is the integration test against the real engine.
