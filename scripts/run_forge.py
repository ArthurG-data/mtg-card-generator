"""Export Arrakis fixtures and optionally run isolated Forge compatibility checks."""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from generation.forge_adapter import BASICS, audit_draft, digest, draft_coverage, export

# Observed in both official 2.0.16 distribution formats. Pinning prevents
# accidental version drift, it does not authenticate an unsigned release.
JAR_SHA256 = "16b954c64eeb8444e99b109d91ec9c57ca394a0a07041b01b83b268e92d81a75"
PROBE = Path(__file__).with_name("ForgeProbe.java").resolve()
# Every Java invocation, including the card probe, must use this prefix.
OFFLINE = (
    "/usr/bin/bwrap",
    "--unshare-all",
    "--unshare-net",
    "--unshare-user",
    "--disable-userns",
    "--cap-drop",
    "ALL",
    "--die-with-parent",
    "--new-session",
    "--clearenv",
)


def verify(home, manifest):
    profile = home / ".forge"
    paths = list(profile.rglob("*"))
    if any(p.is_symlink() for p in paths) or profile.is_symlink():
        raise ValueError("Unexpected link in generated profile")
    actual = {
        str(p.relative_to(profile)): digest(p.read_bytes())
        for p in paths
        if p.is_file()
    }
    if actual != manifest["sha256"]:
        raise ValueError("Missing, modified or unexpected scripts or decks")


def sandbox(home, jar, jdk):
    """Linux only. The child sees a disposable home, no network and read-only inputs."""
    if digest(jar.read_bytes()) != JAR_SHA256:
        raise ValueError(
            "Unexpected desktop JAR. Expected the reviewed Forge 2.0.16 build."
        )
    profile = home / ".forge"
    cmd = [
        *OFFLINE,
        "--setenv",
        "HOME",
        "/home/sim",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "SENTRY_ENABLED",
        "false",
        "--tmpfs",
        "/tmp",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
    ]
    for src, dest in (
        (Path("/usr/lib"), "/usr/lib"),
        (Path("/usr/lib64"), "/usr/lib64"),
        (jdk, "/jdk"),
        (jar, "/app/forge.jar"),
        (jar.parent / "res", "/app/res"),
        (PROBE, "/app/ForgeProbe.java"),
        (profile / "custom", "/home/sim/.forge/custom"),
        (profile / "decks/constructed", "/home/sim/.forge/decks/constructed"),
    ):
        cmd.extend(["--ro-bind", str(src.resolve(strict=True)), dest])
    return cmd + [
        "--chdir",
        "/app",
        "/jdk/bin/java",
        "-Duser.home=/home/sim",
        "-Djava.awt.headless=true",
        "-XX:ActiveProcessorCount=4",
        "-Xmx2300m",
    ]


def check_loaded(log, manifest):
    expected = Counter()
    for deck, entries in manifest["decks"].items():
        for key, n in entries.items():
            name, number = key, "-"
            if key not in BASICS:
                row = manifest["cards"][key]
                name, number = row["engine_name"], row["number"]
            expected[(deck, name, number)] += n
    observed = Counter()
    for line in log.splitlines():
        if line.startswith("LOADED\t"):
            _, deck, name, number, n = line.split("\t")
            observed[deck, name, number] += int(n)
    if expected != observed or "PROBE OK" not in log.splitlines():
        raise ValueError(
            "Forge did not verify all card identities, counts and positions"
        )


def parse_results(log, order, games):
    if "Stopping slow match as draw" in log:
        raise ValueError("Forge clock expired")
    results = []
    for line in log.splitlines():
        if not line.startswith("Game Result:"):
            continue
        match = re.fullmatch(
            r"Game Result: Game (\d+) ended in (?:(?:a Draw! Took \d+ ms\.)|(?:\d+ ms\. Ai\(([12])\)-([A-Za-z]+[0-9]*) has won!))",
            line,
        )
        if (
            not match
            or int(match[1]) != len(results) + 1
            or (match[2] and order[int(match[2]) - 1] != match[3])
        ):
            raise ValueError("Unexpected Forge result")
        results.append(match[3] or "draw")
    if len(results) != games:
        raise ValueError("Incomplete Forge match")
    return results


def execute(command, path, timeout):
    if tuple(command[: len(OFFLINE)]) != OFFLINE or "--share-net" in command:
        raise ValueError("Refusing to start Forge without offline isolation")
    with path.open("xb") as log:
        result = subprocess.run(
            command,
            check=False,
            close_fds=True,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            env={"PATH": "/usr/bin:/bin"},
        )
    output = path.read_text(errors="replace")
    if result.returncode or re.search(
        r"Exception|\bERROR\b|\w+Error:|Could not load deck|Stopping slow match|[Uu]nsupported card",
        output,
    ):
        raise ValueError(f"Forge failed or timed out. See {path}")
    return output


def run(home, manifest, jar, jdk, seed, games):
    verify(home, manifest)
    cmd = sandbox(home, jar, jdk)
    # Only validated collector numbers reach the Java launcher. A translated
    # variant must not run a probe intended for a pinned same-name design.
    numbers = [
        manifest["cards"][name]["number"] for name in manifest.get("translated", [])
    ]
    flags = ["-DtranslatedNumbers=" + ",".join(numbers)] if numbers else []
    log = execute(
        cmd
        + flags
        + [
            "-cp",
            "forge.jar",
            "ForgeProbe.java",
            manifest["edition"],
            manifest["token"],
            manifest["suite"],
            *manifest["decks"],
        ],
        home / "probe.log",
        90,
    )
    check_loaded(log, manifest)
    report = {
        "suite": manifest["suite"],
        "forge_sha256": JAR_SHA256,
        "seed": seed,
        "games_per_order": games,
        "clock_seconds": 30,
        "source_sha256": manifest["source_sha256"],
        "runs": [],
    }
    if "draft" in manifest:
        report["draft_seed"] = manifest["draft"]["seed"]
        report["decks"] = manifest["decks"]
    orders = [order for pair in manifest["matchups"] for order in (pair, pair[::-1])]
    for order in orders:
        filename = order[0] + ".log"
        log = execute(
            cmd
            + [
                "-jar",
                "forge.jar",
                "sim",
                "-d",
                *(d + ".dck" for d in order),
                "-n",
                str(games),
                "-s",
                str(seed),
                "-c",
                "30",
            ],
            home / filename,
            90 + 30 * games,
        )
        report["runs"].append(
            {
                "order": order,
                "log": filename,
                "outcomes": parse_results(log, order, games),
            }
        )
    (home / "matches.json").write_text(json.dumps(report, indent=2) + "\n")


def write_audit(out, audit):
    (out / "draft-coverage.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(
        f"All cards covered in {audit['fully_covered_decks']} of {len(audit['seats'])} drafted decks",
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cards", type=Path)
    p.add_argument("--suite", choices=("pilot", "pairs", "draft"), default="pilot")
    p.add_argument(
        "--draft-seed",
        type=int,
        help="Seed for one eight-seat pod. Required with --suite draft",
    )
    p.add_argument(
        "--translate",
        action="store_true",
        help="Allow complete rule-based translations in the draft suite",
    )
    selection = p.add_mutually_exclusive_group()
    selection.add_argument(
        "--all-seats",
        action="store_true",
        help="Export all eight draft decks in four adjacent pairings",
    )
    selection.add_argument(
        "--audit-only",
        action="store_true",
        help="Report draft coverage without exporting or playing decks",
    )
    selection.add_argument(
        "--seats",
        nargs=2,
        type=int,
        metavar=("FIRST", "SECOND"),
        help="Two distinct seats from 1 to 8 for the draft suite",
    )
    p.add_argument("--profile", type=Path, required=True)
    p.add_argument(
        "--out",
        type=Path,
        required=True,
        help="New directory for a standalone Forge profile",
    )
    p.add_argument(
        "--jar",
        type=Path,
        help="Forge desktop 2.0.16 JAR beside res/ (enables execution)",
    )
    p.add_argument(
        "--jdk", type=Path, help="Standalone JDK 21 home for sandboxed execution"
    )
    p.add_argument("--games", type=int, default=2, help="Games per seat order")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    if args.draft_seed is not None and args.draft_seed < 0:
        p.error("Choose a nonnegative draft seed")
    if bool(args.jar) != bool(args.jdk) or args.games < 1 or not 0 <= args.seed < 2**63:
        p.error(
            "Supply --jar and --jdk together, positive games and a nonnegative signed-long seed"
        )
    if args.audit_only and (
        args.jar or args.suite != "draft" or args.draft_seed is None
    ):
        p.error(
            "--audit-only requires --suite draft and --draft-seed without a runtime"
        )
    try:
        if args.audit_only:
            audit = audit_draft(
                args.cards, args.profile, args.draft_seed, translate=args.translate
            )
            args.out.mkdir(parents=True, exist_ok=False)
            write_audit(args.out, audit)
            return
        manifest = export(
            args.cards,
            args.profile,
            args.out,
            suite=args.suite,
            draft_seed=args.draft_seed,
            seats=range(1, 9) if args.all_seats else args.seats,
            translate=args.translate,
        )
        verify(args.out, manifest)
        print(
            f"Exported {len(manifest['cards'])} of {manifest['input_count']} designs to {args.out}",
            flush=True,
        )
        if args.draft_seed is not None:
            audit = draft_coverage(args.cards, manifest, args.draft_seed)
            write_audit(args.out, audit)
        if args.jar:
            run(args.out, manifest, args.jar, args.jdk, args.seed, args.games)
            print(
                f"Checked {len(manifest['decks'])} decks and completed {2 * len(manifest['matchups']) * args.games} smoke-test games"
            )
    except (OSError, KeyError, ValueError, subprocess.TimeoutExpired) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
