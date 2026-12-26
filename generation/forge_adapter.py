"""Opt-in export of reviewed Arrakis designs to an isolated Forge profile."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from generation import forge_draft, forge_pairs

DESIGN = Path(__file__).resolve().parents[1] / "design"
SPICE = "Colorless artifact token with “{1}, Sacrifice this artifact: Scry 1.”"
FIELDS = (
    "type_line",
    "mana_cost",
    "power",
    "toughness",
    "oracle_text",
    "rarity",
    "loyalty",
)
BASICS = set(forge_pairs.LANDS.values())
DECKS = {
    "Basin": {
        "Island": 6,
        "Forest": 7,
        "Dew Catchment": 4,
        "Root Surveyor": 4,
        "Dew Basin Planner": 4,
        "Basin Prowler": 4,
        "Check the Bearings": 4,
        "Sand Plume Skater": 4,
        "Mist Current": 3,
    },
    "Caravan": {
        "Island": 10,
        "Plains": 7,
        "Veil Reader": 4,
        "Cartridge Hauler": 4,
        "Cistern Lookout": 4,
        "Check the Bearings": 4,
        "Sand Plume Skater": 4,
        "Mist Current": 3,
    },
}
ENTRY = "T:Mode$ ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Card.Self | Execute$ Arrive"
LANDFALL = "T:Mode$ ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Land.YouCtrl | TriggerZones$ Battlefield | Execute$ Landfall"
RESERVE = "S:Mode$ Continuous | Affected$ Card.Self | IsPresent$ Permanent.YouCtrl+namedSpice | AddPower$ 1"
# Explicit, hand-authored bindings for fixed designs. Unrecognized variants never
# inherit an implementation just because the generator reused their name.
SCRIPTS = {
    "Dew Catchment": forge_pairs.dual_land("G", "U"),
    "Root Surveyor": [
        ENTRY
        + " | TriggerDescription$ When CARDNAME enters, you may put a land card from your hand onto the battlefield tapped.",
        "SVar:Arrive:DB$ ChangeZone | Origin$ Hand | Destination$ Battlefield | ChangeType$ Land | ChangeNum$ 1 | Tapped$ True | Optional$ True",
    ],
    "Basin Prowler": [
        LANDFALL
        + " | TriggerDescription$ Whenever a land you control enters, CARDNAME gets +1/+0 until end of turn.",
        "SVar:Landfall:DB$ Pump | Defined$ Self | NumAtt$ 1 | NumDef$ 0",
    ],
    "Sand Plume Skater": [
        LANDFALL
        + " | TriggerDescription$ Whenever a land you control enters, CARDNAME gains flying until end of turn.",
        "SVar:Landfall:DB$ Pump | Defined$ Self | KW$ Flying",
    ],
    "Dew Basin Planner": [
        LANDFALL
        + " | CheckSVar$ LandsEntered | SVarCompare$ EQ2 | TriggerDescription$ Whenever your second land enters this turn, put a +1/+1 counter on target creature you control.",
        "SVar:LandsEntered:Count$ThisTurnEntered_Battlefield_Land.YouCtrl",
        "SVar:Landfall:DB$ PutCounter | ValidTgts$ Creature.YouCtrl | CounterType$ P1P1 | CounterNum$ 1",
    ],
    "Cartridge Hauler": [
        ENTRY + " | TriggerDescription$ When CARDNAME enters, create a Spice token.",
        "SVar:Arrive:DB$ Token | TokenScript$ @SPICE@ | TokenAmount$ 1",
        RESERVE
        + " | Description$ As long as you control a permanent named Spice, CARDNAME gets +1/+0.",
    ],
    "Cistern Lookout": [
        RESERVE
        + " | AddKeyword$ Flying | Description$ As long as you control a permanent named Spice, CARDNAME gets +1/+0 and has flying."
    ],
    "Veil Reader": [
        ENTRY + " | TriggerDescription$ When CARDNAME enters, scry 1.",
        "SVar:Arrive:DB$ Scry | ScryNum$ 1",
        "T:Mode$ Scry | TriggerZones$ Battlefield | ValidPlayer$ You | CheckSVar$ TimesScried | SVarCompare$ EQ1 | Execute$ Soar | TriggerDescription$ Whenever you scry for the first time each turn, up to one target creature you control gains flying until end of turn.",
        "SVar:TimesScried:Count$YouScryThisTurn",
        "SVar:Soar:DB$ Pump | ValidTgts$ Creature.YouCtrl | TargetMin$ 0 | TargetMax$ 1 | KW$ Flying",
    ],
    "Check the Bearings": [
        "A:SP$ Scry | ScryNum$ 1 | SubAbility$ DrawOne | SpellDescription$ Scry 1, then draw a card.",
        "SVar:DrawOne:DB$ Draw | NumCards$ 1",
    ],
    "Mist Current": [
        "A:SP$ Counter | TargetType$ Spell | ValidTgts$ Card | UnlessCost$ 2 | UnlessPayer$ TargetedController | SpellDescription$ Counter target spell unless its controller pays {2}."
    ],
}
PAIR_SCRIPTS = forge_pairs.scripts(SCRIPTS, ENTRY)
TOKEN = """Name:Spice
ManaCost:no cost
Types:Artifact
A:AB$ Scry | Cost$ 1 Sac<1/CARDNAME> | ScryNum$ 1 | SpellDescription$ Scry 1.
Oracle:{1}, Sacrifice this artifact: Scry 1.
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reviewed_cards(suite="pilot"):
    if suite == "pairs":
        names = PAIR_SCRIPTS.keys()
        sources = ("arrakis_factions.json",)
        expected = "1840370bbbf2a730d7f848b6c970649f9cb874ba77f6131f49ebf4626527924f"
    elif suite == "draft":
        sources = ("forge_draft.json", "arrakis_balance.json", "arrakis_factions.json")
        draft = json.loads((DESIGN / sources[0]).read_bytes())
        names = {c["name"] for c in draft["cards"]} | set(draft["templates"])
        expected = "ed851bb40b04ef5c50c654583693ce96d10443bc4cf7b98ec6159c690950d8da"
    elif suite == "pilot":
        names = SCRIPTS.keys()
        sources = ("arrakis_factions.json", "arrakis_balance.json")
        expected = "7bfee10737230681b9407cac87ad5aa96457e401d42d3fc55434d8a322644f26"
    else:
        raise ValueError("Unknown Forge suite")
    cards = {
        c["name"]: c
        for file in sources
        for c in json.loads((DESIGN / file).read_bytes())["cards"]
        if c["name"] in names
    }
    if suite == "pilot":
        cards["Mist Current"] = {
            "name": "Mist Current",
            "mana_cost": "{1}{U}",
            "type_line": "Instant",
            "rarity": "common",
            "oracle_text": "Counter target spell unless its controller pays {2}.",
        }
    # Changes to the source designs also need a review of the matching scripts.
    definitions = {name: [row.get(f) for f in FIELDS] for name, row in cards.items()}
    fingerprint = digest(json.dumps(definitions, sort_keys=True).encode())
    if fingerprint != expected or cards.keys() != names:
        raise ValueError(
            f"{suite} designs changed. Review the Forge bindings before export."
        )
    if suite == "draft":
        return {**reviewed_cards("pilot"), **reviewed_cards("pairs"), **cards}
    return cards


def render(card, name, tokens, script):
    mana = " ".join(re.findall(r"\{([^{}]+)\}", card["mana_cost"])) or "no cost"
    lines = [
        "Name:" + name,
        "ManaCost:" + mana,
        "Types:" + card["type_line"].replace(" — ", " "),
    ]
    if "power" in card:
        lines.append(f"PT:{card['power']}/{card['toughness']}")
    for line in script:
        for marker, token in tokens.items():
            line = line.replace(marker, token)
        lines.append(line)
    lines.append("Oracle:" + card["oracle_text"].replace("\n", "\\n"))
    return "\n".join(lines) + "\n"


def export(
    cards_path: Path,
    profile_path: Path,
    out: Path,
    *,
    suite="pilot",
    draft_seed=None,
    seats=None,
    translate=False,
):
    raw = cards_path.read_bytes()
    data = json.loads(raw)
    profile = json.loads(profile_path.read_bytes())
    if profile["arrakis"]["spice"] != SPICE:
        raise ValueError("Unsupported Spice definition")
    expected = reviewed_cards(suite)
    if translate and suite != "draft":
        raise ValueError("Rule translation requires the draft suite")
    if suite != "draft" and seats is not None:
        raise ValueError("Seat selection requires the draft suite")
    if suite == "draft":
        decks, trace = forge_draft.select(data["data"], draft_seed, seats)
        labels = list(decks)
        matchups = [labels[i : i + 2] for i in range(0, len(labels), 2)]
        required = set().union(*decks.values()) - BASICS
        generated = {}
        if translate:
            generated, translation = translate_pool(data["data"], expected)
            # A recognized variant uses its own frame and rules. Never select
            # a pinned script just because the generator reused a name.
            expected = {name: expected[name] for name in translation["pinned"]}
            expected.update(
                {c["name"]: c for c in data["data"] if c["name"] in generated}
            )
        if missing := required - expected.keys():
            raise ValueError(f"Unsupported draft designs: {sorted(missing)}")
        known = {**SCRIPTS, **PAIR_SCRIPTS, **generated}
        scripts = {}
        for name in required:
            scripts[name] = (
                known[name] if name in known else forge_draft.translate(expected[name])
            )
    elif suite == "pairs":
        scripts = PAIR_SCRIPTS
        decks = forge_pairs.decks()
        matchups = [list(m) for m in forge_pairs.MATCHUPS]
    else:
        scripts = SCRIPTS
        decks = DECKS
        matchups = [["Basin", "Caravan"]]
    selected = {}
    numbers = set()
    for card in data["data"]:
        key = card["name"]
        if key not in scripts:
            continue
        if key in selected or any(card.get(f) != expected[key].get(f) for f in FIELDS):
            raise ValueError(f"Duplicate or unsupported design: {key}")
        number = card["collector_number"]
        if not re.fullmatch(r"[0-9]{1,5}", number) or int(number) in numbers:
            raise ValueError("Invalid or duplicate collector number")
        numbers.add(int(number))
        selected[key] = card
    if missing := scripts.keys() - selected.keys():
        raise ValueError(f"Missing designs: {sorted(missing)}")
    code = "ARX" + digest(raw)[:10].upper()
    token = code.lower() + "_spice"
    edition = [
        "[metadata]",
        "Code=" + code,
        "Name=Arrakis " + code,
        "Date=2026-01-01",
        "Type=Custom",
        "",
        "[cards]",
    ]
    files = {f"custom/tokens/{token}.txt": TOKEN}
    tokens = {"@SPICE@": token}
    token_types = {"soldier": forge_draft.SOLDIER, "thopter": forge_draft.THOPTER}
    if translate:
        from generation.forge_rules import GOBLIN

        token_types["goblin"] = GOBLIN
    for kind, body in token_types.items():
        marker = f"@{kind.upper()}@"
        if any(marker in line for script in scripts.values() for line in script):
            tokens[marker] = code.lower() + "_" + kind
            files[f"custom/tokens/{tokens[marker]}.txt"] = body
    names = {}
    for key, card in selected.items():
        number = card["collector_number"]
        name = f"{key} {code}"
        names[key] = {"number": number, "engine_name": name}
        edition.append(f"{number} {card['rarity'][0].upper()} {name}")
        files[f"custom/cards/{code.lower()}_{number}.txt"] = render(
            expected[key], name, tokens, scripts[key]
        )
    edition.extend(["", "[tokens]"])
    edition.extend(f"{i} {t}" for i, t in enumerate(tokens.values(), 1))
    files[f"custom/editions/{code}.txt"] = "\n".join(edition + [""])
    for label, counts in decks.items():
        lines = ["[metadata]", "Name=" + label, "[main]"]
        for key, n in counts.items():
            entry = key if key in BASICS else names[key]["engine_name"] + "|" + code
            lines.append(f"{n} {entry}")
        files[f"decks/constructed/{label}.dck"] = "\n".join(lines) + "\n"
    manifest = {
        "source_sha256": digest(raw),
        "edition": code,
        "cards": names,
        "token": token,
        "suite": suite,
        "decks": decks,
        "matchups": matchups,
        "input_count": len(data["data"]),
        "excluded": [c["name"] for c in data["data"] if c["name"] not in scripts],
        "sha256": {k: digest(v.encode()) for k, v in files.items()},
    }
    if suite == "draft":
        manifest["draft"] = trace
        if translate:
            manifest["translation"] = translation
            manifest["translated"] = sorted(required & generated.keys())
        # Count all supported designs in the pool, including unselected seats.
        manifest["supported"] = matching_designs(data["data"], expected)
    out.mkdir(parents=True, exist_ok=False)
    for filename, content in files.items():
        path = out / ".forge" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def matching_designs(cards, expected):
    return [
        c["name"]
        for c in cards
        if c["name"] in expected
        and all(c.get(f) == expected[c["name"]].get(f) for f in FIELDS)
    ]


def translate_pool(cards, expected):
    from generation.forge_rules import translate

    pinned = set(matching_designs(cards, expected))
    variants = sorted((expected.keys() & {c["name"] for c in cards}) - pinned)
    translated, rejected = {}, {}
    for card in cards:
        name = card["name"]
        if name in pinned:
            continue
        try:
            translated[name] = translate(card)
        except ValueError as e:
            rejected[name] = str(e)
    return translated, {
        "pinned": sorted(pinned),
        "variants": variants,
        "recognized": sorted(translated),
        "unsupported": rejected,
    }


def audit_draft(cards_path, profile_path, seed, *, translate=False):
    """Audit all bindings before committing to an export or an engine run."""
    if json.loads(profile_path.read_bytes())["arrakis"]["spice"] != SPICE:
        raise ValueError("Unsupported Spice definition")
    raw = cards_path.read_bytes()
    cards = json.loads(raw)["data"]
    expected = reviewed_cards("draft")
    supported = set(matching_designs(cards, expected))
    if translate:
        generated, translation = translate_pool(cards, expected)
        report = coverage(
            cards, seed, supported | generated.keys(), digest(raw), "draft"
        )
        report["translation"] = translation
        report["variants"] = translation["variants"]
        return report
    report = coverage(cards, seed, supported, digest(raw), "draft")
    report["variants"] = sorted(
        (expected.keys() & {c["name"] for c in cards}) - set(supported)
    )
    return report


def draft_coverage(cards_path, manifest, seed):
    """Find missing main-deck copies for one simulated pod, with no replacements."""
    raw = cards_path.read_bytes()
    if digest(raw) != manifest["source_sha256"]:
        raise ValueError("Draft source does not match the Forge export")
    supported = set(manifest.get("supported", manifest["cards"]))
    report = coverage(
        json.loads(raw)["data"],
        seed,
        supported,
        manifest["source_sha256"],
        manifest["suite"],
    )
    if "translation" in manifest:
        report["translation"] = manifest["translation"]
        report["variants"] = manifest["translation"]["variants"]
    return report


def coverage(cards, seed, supported, source_hash, suite):
    pod = forge_draft.pod(cards, seed)
    seats = []
    missing = Counter()
    for seat in pod:
        main = Counter(p["name"] for p in seat["picks"] if p["main"])
        basics = sum(seat["basics"].values())
        if basics + main.total() != 40:
            raise ValueError("Incomplete draft deck")
        gaps = {k: n for k, n in main.items() if k not in supported}
        missing.update(gaps)
        seats.append(
            {
                "seat": seat["seat"],
                "colors": seat["colors"],
                "basic_lands": basics,
                "supported_copies": main.total() - sum(gaps.values()),
                "missing": gaps,
            }
        )
    return {
        "source_sha256": source_hash,
        "suite": suite,
        "draft_seed": seed,
        "fully_covered_decks": sum(not s["missing"] for s in seats),
        "missing_copies": dict(missing.most_common()),
        "seats": seats,
    }
