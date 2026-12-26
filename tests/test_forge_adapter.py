import json
import os
import shutil
import sys
from collections import Counter
from itertools import combinations

import pytest

from generation import forge_pairs
from generation.arrakis import TEMPLATE, as_slot
from generation.forge_adapter import (
    BASICS,
    DECKS,
    SCRIPTS,
    SPICE,
    draft_coverage,
    export,
    reviewed_cards,
)
from scripts import run_forge


@pytest.fixture
def inputs(tmp_path):
    cards = tmp_path / "cards.json"
    data = [
        dict(c, collector_number=str(i).zfill(3))
        for i, c in enumerate(reviewed_cards().values(), 1)
    ]
    cards.write_text(json.dumps({"data": data}))
    profile = tmp_path / "profile.json"
    profile.write_text(json.dumps({"arrakis": {"spice": SPICE}}))
    return cards, profile, tmp_path / "pilot"


def test_fresh_export_and_decks(inputs, monkeypatch):
    cards, profile, out = inputs
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_forge", str(cards), "--profile", str(profile), "--out", str(out)],
    )
    monkeypatch.setattr(
        run_forge, "run", lambda *a: pytest.fail("export launched the engine")
    )
    run_forge.main()
    manifest = json.loads((out / "manifest.json").read_text())
    assert len(manifest["cards"]) == 10
    assert SCRIPTS.keys() == set().union(*DECKS.values()) - BASICS
    for label, counts in DECKS.items():
        assert sum(counts.values()) == 40
        path = out / ".forge/decks/constructed" / (label + ".dck")
        assert sum(int(s.split()[0]) for s in path.read_text().splitlines()[3:]) == 40
    for key in (
        "Veil Reader",
        "Basin Prowler",
        "Sand Plume Skater",
        "Dew Basin Planner",
    ):
        assert any("TriggerZones$ Battlefield" in s for s in SCRIPTS[key])
    with pytest.raises(FileExistsError):
        export(*inputs)
    assert manifest == export(cards, profile, out.parent / "repeat")
    obj = json.loads(cards.read_text())
    obj["data"].append({"name": "Unused"})
    cards.write_text(json.dumps(obj))
    other = export(cards, profile, out.parent / "different")
    assert (
        other["edition"] != manifest["edition"] and other["token"] != manifest["token"]
    )


@pytest.mark.parametrize("mode", ["missing", "variant", "duplicate", "number", "spice"])
def test_reject_mismatched_designs(inputs, mode):
    cards, profile, out = inputs
    obj = json.loads(cards.read_text())
    data = obj["data"]
    if mode == "missing":
        data.pop()
    if mode == "duplicate":
        data.append(data[0])
    if mode == "variant":
        next(c for c in data if c["name"] == "Mist Current")["oracle_text"] = (
            "Draw a card."
        )
    if mode == "number":
        data[0]["collector_number"] = data[1]["collector_number"]
    if mode == "spice":
        profile.write_text(json.dumps({"arrakis": {"spice": "other"}}))
    cards.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        export(*inputs)
    assert not out.exists()


@pytest.mark.parametrize("mode", ["missing", "extra", "modified"])
def test_reject_broken_profile(inputs, mode):
    out = inputs[2]
    manifest = export(*inputs)
    card = next((out / ".forge/custom/cards").glob("*.txt"))
    if mode == "missing":
        card.unlink()
    if mode == "extra":
        card.with_name("other.txt").write_text("other")
    if mode == "modified":
        card.write_text("changed")
    with pytest.raises(ValueError, match="Missing"):
        run_forge.verify(out, manifest)


def loaded(manifest):
    lines = []
    for label, counts in manifest["decks"].items():
        for name, count in counts.items():
            entry = manifest["cards"].get(name, {"engine_name": name, "number": "-"})
            lines.append(
                f"LOADED\t{label}\t{entry['engine_name']}\t{entry['number']}\t{count}"
            )
    return "\n".join(lines + ["PROBE OK"])


def test_engine_identity_and_counts(inputs):
    m = export(*inputs)
    output = loaded(m)
    run_forge.check_loaded(output, m)
    for invalid in [
        output.replace("PROBE OK", ""),
        output.replace("Island", "Forest"),
        output.replace("ARX", "Unknown"),
        output.replace("\t4\n", "\t3\n"),
    ]:
        with pytest.raises(ValueError):
            run_forge.check_loaded(invalid, m)


def test_runner_fails_closed(inputs, monkeypatch):
    _, _, out = inputs
    m = export(*inputs)
    with pytest.raises(ValueError, match="JAR"):
        run_forge.sandbox(out, inputs[0], out)
    fake = out / "fake.jar"
    fake.write_bytes(b"")
    (out / "res").mkdir()
    monkeypatch.setattr(run_forge, "JAR_SHA256", run_forge.digest(b""))
    cmd = run_forge.sandbox(out, fake, out)
    assert cmd[0] == "/usr/bin/bwrap" and "--unshare-all" in cmd and "--clearenv" in cmd
    assert "--unshare-net" in cmd and "--share-net" not in cmd
    assert cmd[cmd.index("--cap-drop") + 1] == "ALL"
    assert "--bind" not in cmd
    monkeypatch.setattr(run_forge, "execute", lambda *args: "PROBE OK")
    with pytest.raises(ValueError):
        run_forge.run(out, m, fake, out, 42, 1)
    assert not (out / "matches.json").exists()


def test_results_cannot_hide_a_clock_or_partial_run():
    order = ["Basin", "Caravan"]
    win = "Game Result: Game 1 ended in 712 ms. Ai(2)-Caravan has won!"
    draw = "Game Result: Game 2 ended in a Draw! Took 582 ms."
    log = win + "\n" + draw
    assert run_forge.parse_results(log, order, 2) == ["Caravan", "draw"]
    for invalid in (
        log + "\nStopping slow match as draw",
        win,
        log.replace("Ai(2)", "Ai(1)"),
        log.replace("Game 2", "Game 1"),
    ):
        with pytest.raises(ValueError):
            run_forge.parse_results(invalid, order, 2)


@pytest.mark.parametrize("mode", ["clock", "exception", "failure", "timeout"])
def test_reject_execution_errors(monkeypatch, tmp_path, mode):
    def launch(cmd, **opts):
        assert opts["env"] == {"PATH": "/usr/bin:/bin"}
        assert opts["close_fds"] is True
        if mode == "timeout":
            raise run_forge.subprocess.TimeoutExpired(cmd, 1)
        if mode == "clock":
            opts["stdout"].write(b"Stopping slow match as draw\n")
        if mode == "exception":
            opts["stdout"].write(b"java.lang.IllegalStateException\n")
        return run_forge.subprocess.CompletedProcess(cmd, int(mode == "failure"))

    monkeypatch.setattr(run_forge.subprocess, "run", launch)
    with pytest.raises((ValueError, run_forge.subprocess.TimeoutExpired)):
        run_forge.execute([*run_forge.OFFLINE, "test"], tmp_path / "run.log", 1)


def test_success_requires_both_orders(inputs, monkeypatch):
    m = export(*inputs)
    out = inputs[2]

    def simulate(cmd, path, timeout):
        if path.name == "probe.log":
            return loaded(m)
        first = cmd[cmd.index("-d") + 1].removesuffix(".dck")
        return f"Game Result: Game 1 ended in 102 ms. Ai(1)-{first} has won!"

    monkeypatch.setattr(run_forge, "sandbox", lambda *args: ["test"])
    monkeypatch.setattr(run_forge, "execute", simulate)
    run_forge.run(out, m, None, None, 11, 1)
    report = json.loads((out / "matches.json").read_text())
    assert [r["outcomes"] for r in report["runs"]] == [["Basin"], ["Caravan"]]
    assert report["seed"] == 11 and report["games_per_order"] == 1


@pytest.mark.parametrize(
    "command",
    [
        ["java", "-jar", "forge.jar"],
        [*run_forge.OFFLINE, "--share-net", "java"],
        [flag for flag in run_forge.OFFLINE if flag != "--unshare-net"],
    ],
)
def test_no_direct_or_networked_execution(command, tmp_path, monkeypatch):
    monkeypatch.setattr(
        run_forge.subprocess, "run", lambda *a, **kw: pytest.fail("unsafe launch")
    )
    with pytest.raises(ValueError, match="offline isolation"):
        run_forge.execute(command, tmp_path / "unexpected.log", 1)


@pytest.mark.skipif(
    os.environ.get("FORGE_TEST_SANDBOX") != "1",
    reason="Opt in on a Linux host with Bubblewrap and user namespaces",
)
def test_live_sandbox_is_offline(inputs, monkeypatch):
    """Run a local interpreter in place of Java. Never open a network connection."""
    _, _, home = inputs
    export(*inputs)
    runtime = home / "runtime"
    (runtime / "bin").mkdir(parents=True)
    shutil.copyfile("/usr/bin/python3", runtime / "bin/java")
    (runtime / "bin/java").chmod(0o755)
    jar = home / "stub.jar"
    jar.write_bytes(b"offline test")
    (home / "res").mkdir()
    monkeypatch.setattr(run_forge, "JAR_SHA256", run_forge.digest(jar.read_bytes()))
    monkeypatch.setenv("FORGE_TEST_HOST", "host-only")
    cmd = run_forge.sandbox(home, jar, runtime)
    cmd = cmd[: cmd.index("/jdk/bin/java") + 1]
    # The sandbox has its own procfs. Inspect only its namespace and capabilities.
    code = """
import os, json
with open('/proc/net/dev') as f:
    interfaces = [line.partition(':')[0].strip() for line in f if ':' in line]
with open('/proc/self/status') as f:
    caps = {k: int(v, 16) for k,v in (line.split(':') for line in f if line.startswith(('CapEff:', 'CapBnd:')))}
print(json.dumps([os.stat('/proc/self/ns/net').st_ino,interfaces,caps,os.getenv('FORGE_TEST_HOST'),os.getenv('HOME')]))
"""
    output = run_forge.execute(cmd + ["-I", "-S", "-c", code], home / "sandbox.log", 10)
    namespace, interfaces, caps, inherited, user_home = json.loads(output)
    assert namespace != os.stat("/proc/self/ns/net").st_ino
    assert interfaces == ["lo"]
    assert caps == {"CapEff": 0, "CapBnd": 0}
    assert inherited is None and user_home == "/home/sim"


@pytest.fixture
def pair_inputs(inputs):
    cards, profile, out = inputs
    rows = json.loads(TEMPLATE.read_bytes())["cards"]
    rows.append({**rows[0], "name": "Test mythic", "rarity": "mythic"})
    for i, row in enumerate(rows, 1):
        slot = as_slot(row)
        row.update(
            collector_number=f"{i:03}",
            colors=slot["colors"],
            cmc=slot["cmc"],
            is_signpost=len(slot["colors"]) == 2,
        )
    cards.write_text(json.dumps({"data": rows}))
    return cards, profile, out


def test_all_colour_pairs_and_script_coverage(pair_inputs):
    m = export(*pair_inputs, suite="pairs")
    run_forge.verify(pair_inputs[2], m)
    designs = reviewed_cards("pairs")
    assert len(m["cards"]) == 38
    assert set(m["cards"]) == set().union(*m["decks"].values()) - BASICS
    assert len(m["excluded"]) + len(m["cards"]) == m["input_count"] == 52
    assert "Test mythic" in m["excluded"]
    pairs = m["decks"].keys()
    assert {frozenset(p) for p in pairs} == set(
        map(frozenset, combinations("WUBRG", 2))
    )
    assert Counter(p for matchup in m["matchups"] for p in matchup) == Counter(pairs)
    for pair, counts in m["decks"].items():
        assert sum(counts.values()) == 40
        dual, signpost, *_ = forge_pairs.PAIRS[pair]
        assert counts[dual] == 4 and counts[signpost] == 3
        assert set(counts) & BASICS == {forge_pairs.LANDS[c] for c in pair}
        assert sum(counts[c] for c in set(counts) & BASICS) == 13
        assert set(as_slot(designs[signpost])["colors"]) == set(pair)
        for name in counts.keys() - BASICS:
            assert set(as_slot(designs[name])["colors"]) <= set(pair)
        a, b = pair
        assert f"Add {{{a}}} or {{{b}}}" in designs[dual]["oracle_text"]
        path = (
            pair_inputs[2]
            / ".forge/custom/cards"
            / (m["edition"].lower() + "_" + m["cards"][dual]["number"] + ".txt")
        )
        assert f"Produced$ Combo {a} {b}" in path.read_text()
    run_forge.check_loaded(loaded(m), m)
    with pytest.raises(ValueError):
        run_forge.check_loaded(loaded(m).replace("LOADED\tRW", "LOADED\tGU"), m)


@pytest.mark.parametrize("field", ["mana_cost", "oracle_text", "power", "type_line"])
def test_reject_signpost_variants(pair_inputs, field):
    cards, _, out = pair_inputs
    data = json.loads(cards.read_text())
    next(c for c in data["data"] if c["name"] == "Vault Listener")[field] = "changed"
    cards.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Vault Listener"):
        export(*pair_inputs, suite="pairs")
    assert not out.exists()


@pytest.mark.parametrize("fail_last", [False, True])
def test_pair_schedule_requires_every_order(pair_inputs, monkeypatch, fail_last):
    m = export(*pair_inputs, suite="pairs")
    out = pair_inputs[2]
    orders = []

    def simulate(cmd, path, timeout):
        if path.name == "probe.log":
            assert cmd[-10:] == list(m["decks"])
            return loaded(m)
        start = cmd.index("-d") + 1
        orders.append([d.removesuffix(".dck") for d in cmd[start : start + 2]])
        if fail_last and len(orders) == 10:
            return ""
        return f"Game Result: Game 1 ended in 102 ms. Ai(1)-{orders[-1][0]} has won!"

    monkeypatch.setattr(run_forge, "sandbox", lambda *args: ["test"])
    monkeypatch.setattr(run_forge, "execute", simulate)
    report = out / "matches.json"
    if fail_last:
        with pytest.raises(ValueError, match="Incomplete"):
            run_forge.run(out, m, None, None, 11, 1)
        assert not report.exists()
    else:
        run_forge.run(out, m, None, None, 11, 1)
        assert [r["order"] for r in json.loads(report.read_text())["runs"]] == orders
    assert orders == [order for pair in m["matchups"] for order in (pair, pair[::-1])]


def test_draft_coverage_uses_exact_export_and_counts_main_copies(
    pair_inputs, monkeypatch
):
    cards, profile, out = pair_inputs
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--suite",
            "pairs",
            "--out",
            str(out),
            "--draft-seed",
            "0",
        ],
    )
    run_forge.main()
    m = json.loads((out / "manifest.json").read_text())
    audit = json.loads((out / "draft-coverage.json").read_text())
    assert audit == draft_coverage(cards, m, 0)
    assert len(audit["seats"]) == 8
    missing = Counter()
    for seat in audit["seats"]:
        missing.update(seat["missing"])
        assert (
            seat["basic_lands"]
            + seat["supported_copies"]
            + sum(seat["missing"].values())
            == 40
        )
    assert missing == audit["missing_copies"] and max(missing.values()) > 1
    assert set(missing) <= set(m["excluded"])
    assert audit["fully_covered_decks"] == sum(not s["missing"] for s in audit["seats"])
    assert not (out / "matches.json").exists()
    cards.write_text(cards.read_text() + "\n")
    with pytest.raises(ValueError, match="source"):
        draft_coverage(cards, m, 0)
