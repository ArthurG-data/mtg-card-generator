"""Opt-in export of the ten reviewed Arrakis designs to an isolated Forge profile."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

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
BASICS = {"Island", "Forest", "Plains"}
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
    "Dew Catchment": [
        "K:ETBReplacement:Other:Arrive",
        "SVar:Arrive:DB$ Tap | ETB$ True | Defined$ ReplacedCard | SpellDescription$ CARDNAME enters tapped.",
        "A:AB$ Mana | Cost$ T | Produced$ Combo G U | Amount$ 1 | SpellDescription$ Add {G} or {U}.",
    ],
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
TOKEN = """Name:Spice
ManaCost:no cost
Types:Artifact
A:AB$ Scry | Cost$ 1 Sac<1/CARDNAME> | ScryNum$ 1 | SpellDescription$ Scry 1.
Oracle:{1}, Sacrifice this artifact: Scry 1.
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reviewed_cards():
    cards = {
        c["name"]: c
        for file in ("arrakis_factions.json", "arrakis_balance.json")
        for c in json.loads((DESIGN / file).read_bytes())["cards"]
        if c["name"] in SCRIPTS
    }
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
    if (
        fingerprint
        != "7bfee10737230681b9407cac87ad5aa96457e401d42d3fc55434d8a322644f26"
    ):
        raise ValueError(
            "Pilot designs changed. Review the Forge bindings before export."
        )
    return cards


def render(card, name, token):
    mana = " ".join(re.findall(r"\{([^{}]+)\}", card["mana_cost"])) or "no cost"
    lines = [
        "Name:" + name,
        "ManaCost:" + mana,
        "Types:" + card["type_line"].replace(" — ", " "),
    ]
    if "power" in card:
        lines.append(f"PT:{card['power']}/{card['toughness']}")
    lines.extend(s.replace("@SPICE@", token) for s in SCRIPTS[card["name"]])
    lines.append("Oracle:" + card["oracle_text"].replace("\n", "\\n"))
    return "\n".join(lines) + "\n"


def export(cards_path: Path, profile_path: Path, out: Path):
    raw = cards_path.read_bytes()
    data = json.loads(raw)
    profile = json.loads(profile_path.read_bytes())
    if profile["arrakis"]["spice"] != SPICE:
        raise ValueError("Unsupported Spice definition")
    expected = reviewed_cards()
    selected = {}
    numbers = set()
    for card in data["data"]:
        key = card["name"]
        if key not in SCRIPTS:
            continue
        if key in selected or any(card.get(f) != expected[key].get(f) for f in FIELDS):
            raise ValueError(f"Duplicate or unsupported design: {key}")
        number = card["collector_number"]
        if not re.fullmatch(r"[0-9]{1,5}", number) or int(number) in numbers:
            raise ValueError("Invalid or duplicate collector number")
        numbers.add(int(number))
        selected[key] = card
    if missing := SCRIPTS.keys() - selected.keys():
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
    names = {}
    for key, card in selected.items():
        number = card["collector_number"]
        name = f"{key} {code}"
        names[key] = {"number": number, "engine_name": name}
        edition.append(f"{number} {card['rarity'][0].upper()} {name}")
        files[f"custom/cards/{code.lower()}_{number}.txt"] = render(card, name, token)
    files[f"custom/editions/{code}.txt"] = "\n".join(
        edition + ["", "[tokens]", f"1 {token}", ""]
    )
    for label, counts in DECKS.items():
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
        "decks": DECKS,
        "sha256": {k: digest(v.encode()) for k, v in files.items()},
    }
    out.mkdir(parents=True, exist_ok=False)
    for filename, content in files.items():
        path = out / ".forge" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
