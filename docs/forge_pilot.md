# Arrakis compatibility pilot for Forge

The adapter checks whether ten original designs, a Spice token and two 40-card test decks work with an independent engine. Each deck has 23 spells and 17 lands. These are hand-built test fixtures. The generator does not use their results to adjust cards, measure draft balance or predict win rates.

## Export without running Java

From the repository root, use a new output directory for each export. The reference input uses card seed 42, historical profile 17 and the draft feedback pass.

```bash
python scripts/run_poc.py --theme arrakis --seed 42 --profile-seed 17 \
  --auto-balance --profile-out profile.json --export-json cards.json
python scripts/run_forge.py cards.json --profile profile.json --out pilot
```

The command writes a private layout under `pilot/.forge` and a `pilot/manifest.json`. It neither installs Forge nor changes the user's Forge settings. The manifest maps original names and collector numbers to version-specific names and records SHA-256 hashes of the input card file, decks and scripts. The edition code derives from the input file hash, so even reformatting the input can produce a different edition.

[The adapter](../generation/forge_adapter.py) binds specific designs to hand-written scripts. It checks the rules, cost, type, stats, rarity and Spice definition. Other designs in the input are ignored. A missing, duplicate or changed pilot design stops the export. For example, card seed 11 uses the name Mist Current for a different effect. It cannot use this pilot's counterspell. When editing the source designs, review their scripts and update the definition fingerprint together.

## Optional isolated run

The tested environment was Linux x86-64 with Bubblewrap 0.9.0 at `/usr/bin/bwrap`, user namespaces, a standalone Temurin JDK 21 and the [Forge 2.0.16 desktop release](https://github.com/Card-Forge/forge/releases/tag/forge-2.0.16). The JDK must include the Java source launcher. Supply a trusted extracted desktop JAR beside its matching `res/` data directory. Use dedicated directories containing only the runtime and engine resources. No executable or engine data is bundled with the generator.

```bash
python scripts/run_forge.py cards.json --profile profile.json --out checked-pilot \
  --jar /path/to/forge-gui-desktop-2.0.16-jar-with-dependencies.jar \
  --jdk /path/to/jdk-21 --games 3 --seed 42
```

The runner pins the desktop JAR SHA-256 to `16b954c64eeb8444e99b109d91ec9c57ca394a0a07041b01b83b268e92d81a75`. This is the inner executable observed in both release packages. GitHub publishes different digests for the outer installers. A match detects version changes. It cannot establish publisher identity or guarantee the absence of malicious code or vulnerabilities. The runner trusts the host's Bubblewrap, system libraries, supplied JDK and resource files. It does not scan them or download anything.

Every Java process, including the card probe, runs offline. Bubblewrap creates a private network namespace with only loopback, drops all Linux capabilities and clears the environment. The runner closes inherited file descriptors except for standard streams. Standard input is disconnected and output goes to local logs. The sandbox has a temporary home and read-only mounts for system libraries, JDK, engine files, probe source and test fixtures. It shares the host kernel.

The runner refuses direct launches and requests to share the host network. If Bubblewrap or user namespaces are unavailable, execution stops. Keep the engine offline when changing versions and re-evaluate its dependencies before updating the pin.

On the target Linux host, run the following test to verify isolation using the system Python interpreter as a stand-in for Java. It checks the network namespace, available interfaces, capabilities and environment without opening a connection or requiring Forge.

```bash
FORGE_TEST_SANDBOX=1 python -m pytest -q tests/test_forge_adapter.py::test_live_sandbox_is_offline
```

## What the checks establish

[ForgeProbe.java](../scripts/ForgeProbe.java) reads both decks through Forge and reports the loaded names, editions, collector numbers and counts. The Python runner rejects mismatches. The probe exercises the engine in controlled positions, including the following cases.

- Dew Catchment enters tapped. Root Surveyor has an optional effect and can put a land from hand into play tapped. Dew Basin Planner's condition holds on the second land, excluding the first and third. The bonus resolves on a chosen creature.
- The recurring land and scry triggers are limited to the battlefield. Check the Bearings draws a card. Veil Reader's condition distinguishes the first and second scry.
- Cartridge Hauler creates the Spice artifact. Its presence changes the Hauler's and Cistern Lookout's stats and grants the Lookout flying. Removing the token ends the bonuses. The probe resolves the scry effect separately from removing the token.
- Mist Current counters a spell when the opponent lacks mana. With two untapped sources the test opponent pays and the spell stays on the stack.

These checks directly resolve selected effects and inspect trigger conditions. The probe checks optionality and an empty hand, without forcing a player to decline a legal choice. It does not test every event sequence or decision.

After the probe, Forge runs [command-line AI games](https://github.com/Card-Forge/forge/wiki/AI) in both seat orders. Keep `probe.log`, `Basin.log`, `Caravan.log`, the manifest and `matches.json` together. The runner rejects incomplete results, detected exceptions and clock expirations, including [timeouts Forge can report as draws](https://github.com/Card-Forge/forge/blob/forge-2.0.16/forge-gui-desktop/src/main/java/forge/view/SimulateMatch.java). Only two complete runs produce a match report. Changing seat order does not force a specific starting player. Supplying a seed does not guarantee repeatable AI decisions.

Run `python -m pytest -q tests/test_forge_adapter.py` for the Python checks without Java. The optional command above is the integration test against the real engine.
