"""Phase 4 structured art-direction prompt and flavor-text synthesis."""

from __future__ import annotations

from typing import Any

import numpy as np

from models.color_model import parse_color_key
from utils.feature_extraction_utils import parse_list_field

PALETTE_BY_COLOR: dict[str, tuple[str, ...]] = {
    "W": (
        "radiant golden sunlight and alabaster marble",
        "warm ivory light beams through vaulted cathedral arches",
        "burnished bronze, white banners, and dawn horizon glow",
    ),
    "U": (
        "luminescent sapphire mist and arcane geometric runes",
        "moonlit cobalt waves and refracted crystalline light",
        "cerulean twilight over floating spire libraries",
    ),
    "B": (
        "obsidian shadows, pale moonlight, and eerie violet-green chiaroscuro",
        "ashen fog, weathered gravestones, and flickering soulfire",
        "gothic candlelight against deep charcoal and crimson velvet",
    ),
    "R": (
        "molten ember sparks, volcanic orange glow, and turbulent smoke",
        "crackling crimson lightning across jagged basalt ridges",
        "blazing furnace light, flying cinders, and windswept cliffs",
    ),
    "G": (
        "emerald canopy light shafts, ancient moss, and towering roots",
        "golden-hour meadow mist, wild ferns, and weathered monoliths",
        "deep primeval forest bathed in viridian luminescence",
    ),
    "C": (
        "brushed brass filigree, translucent aether, and carved stone",
        "iridescent silver geometry floating in stark astral light",
        "ancient clockwork machinery and weathered monolithic granite",
    ),
}

COMPOSITION_BY_TYPE: dict[str, str] = {
    "Creature": "dynamic three-quarter action portrait of",
    "Planeswalker": "heroic full-bleed low-angle character portrait of the planeswalker",
    "Instant": "high-energy mid-motion spellburst depicting",
    "Sorcery": "sweeping dramatic magical ritual depicting",
    "Enchantment": "ethereal glowing aura and mythic tableau illustrating",
    "Artifact": "ornate tabletop-to-monumental relic study showcasing",
    "Land": "panoramic wide-angle fantasy landscape vista of",
}

KEYWORD_VISUAL_CUES: dict[str, str] = {
    "Flying": "soaring high above storm clouds with outstretched wings",
    "Vigilance": "standing steadfast in gleaming sentinel armor",
    "Trample": "charging through splintered timber and shaking earth",
    "Haste": "blurring forward in a trail of wind and sparks",
    "Reach": "perched high on crags ready to strike airborne foes",
    "Flash": "materializing suddenly from a rift of shimmering mana",
    "Menace": "looming ominously with glowing eyes and jagged silhouette",
    "Deathtouch": "dripping iridescent venom along razor-sharp edges",
    "Lifelink": "wreathed in luminous threads of restorative energy",
    "Ward": "surrounded by an interlocking hexagonal arcane barrier",
    "First strike": "poised mid-lunge with a gleaming precision blade",
    "Double strike": "whirling twin incandescent arcs in rapid motion",
    "Defender": "anchored like an immovable fortress bulwark",
    "Prowess": "channeling swirling ribbons of spellcraft around its hands",
}

FLAVOR_BY_COLOR: dict[str, tuple[str, ...]] = {
    "W": (
        '"Hold the line until dawn; the sun never breaks an oath."',
        '"Mercy is strongest when carried on a steady shield."',
        '"Every lantern lit in the dark is a promise kept."',
        '"Order is not the absence of storms, but the wall that endures them."',
        '"A banner raised together weighs less than one carried alone."',
        '"Where the watchtower stands, winter stops at the gate."',
    ),
    "U": (
        '"Predict the ripple, and the tide belongs to you."',
        '"Half of mastery is knowing which secrets are better left unspoken."',
        '"Time bends politely for those who read its margins."',
        '"The map changes every night; only the careful scholar arrives twice."',
        '"Every lock is merely a question waiting for a sharper lens."',
        '"Storms roar; currents decide."',
    ),
    "B": (
        '"Nothing in the vault is truly lost—merely waiting for a higher bidder."',
        '"Power never asks what you kept, only what you were willing to spend."',
        '"Even shadows remember the shape of the throne."',
        '"A debt paid in bone collects interest forever."',
        '"Mercy is a luxury of the undefeated."',
        '"The ledger closes only when the last candle fails."',
    ),
    "R": (
        '"If the bridge is burning, run faster."',
        '"Caution builds monuments; fury decides who stands beside them."',
        '"A single spark is enough to rewrite a quiet season."',
        '"Strike while the iron remembers the volcano."',
        '"Plans melt faster than steel when the vanguard arrives."',
        '"Let the cautious count the odds; we brought fire."',
    ),
    "G": (
        '"Roots do not argue with stone; they simply outlast it."',
        '"What the wild claims, it shapes into strength."',
        '"Listen to the canopy before drawing steel."',
        '"No wall stands taller than the forest that grew around it."',
        '"Every fallen bough feeds the next century of giants."',
        '"The hunt begins long before the prey hears footsteps."',
    ),
    "C": (
        '"Forged before the first banner was raised, and indifferent to the last."',
        '"Precision outlives passion."',
        '"Its gears turn to a calendar no mortal realm remembers."',
        '"Cold metal holds neither grudge nor mercy."',
        '"Built to endure a thousand kings, and already halfway there."',
        '"Stone remembers every chisel; bronze remembers every hand."',
    ),
}


def _extract_colors(row: dict[str, Any]) -> list[str]:
    raw_colors = row.get("colors")
    if isinstance(raw_colors, list):
        return [str(c) for c in raw_colors if str(c) in "WUBRG"]
    raw_c = row.get("color", "")
    if isinstance(raw_c, str) and raw_c:
        try:
            return parse_color_key(raw_c)
        except ValueError:
            pass
    return []


def synthesize_art_prompt(
    row: dict[str, Any],
    plane_style: str = "high-fantasy painterly oil illustration in classic Magic: The Gathering style",
    archetype_name: str = "",
    rng: np.random.Generator | None = None,
) -> str:
    """
    Build a deterministic, card-coherent visual art prompt for downstream image generation
    (Stable Diffusion / Flux / Midjourney / card_artist_ai.ipynb).
    """
    rng = rng if rng is not None else np.random.default_rng()
    card_name = str(row.get("card_name", "Unnamed Card")).strip()
    primary_type = str(row.get("primary_type", "Creature"))
    type_line = str(row.get("type_line", primary_type)).strip()
    type_tags = parse_list_field(row.get("type_tags", []))
    keywords = parse_list_field(row.get("keywords", []))
    oracle_text = str(row.get("oracle_text", "") or "").lower()
    colors = _extract_colors(row)

    # Palette from lead + optional secondary color
    if len(colors) >= 2:
        p1 = PALETTE_BY_COLOR[colors[0]][int(rng.integers(0, len(PALETTE_BY_COLOR[colors[0]])))]
        p2 = PALETTE_BY_COLOR[colors[1]][int(rng.integers(0, len(PALETTE_BY_COLOR[colors[1]])))]
        palette = f"contrasting dual-tone palette blending {p1} with {p2}"
    elif len(colors) == 1:
        opts = PALETTE_BY_COLOR[colors[0]]
        palette = opts[int(rng.integers(0, len(opts)))]
    else:
        opts = PALETTE_BY_COLOR["C"]
        palette = opts[int(rng.integers(0, len(opts)))]

    # Subject & subtype framing
    comp = COMPOSITION_BY_TYPE.get(primary_type, "fantasy illustration of")
    if "Saga" in type_tags:
        comp = "ornate vertical three-panel mythic tapestry frieze illustrating"
    elif "Vehicle" in type_tags:
        comp = "dramatic low-angle engineering action shot of the massive arcane vehicle"
    elif "Equipment" in type_tags and primary_type == "Artifact":
        comp = "heroic close-up relic composition of the masterwork weapon or gear"
    elif "Aura" in type_tags:
        comp = "luminous magical enchantment wrapping around a warrior depicting"

    subtype_desc = type_line.split("—", 1)[1].strip() if "—" in type_line else ""
    subject = f"{card_name} ({subtype_desc})" if subtype_desc else card_name

    cues: list[str] = []
    for kw in keywords[:2]:
        if kw in KEYWORD_VISUAL_CUES:
            cues.append(KEYWORD_VISUAL_CUES[kw])
    if "token" in oracle_text and len(cues) < 2:
        cues.append("surrounded by summoned allies rallying into formation")
    elif ("destroy target" in oracle_text or "exile target" in oracle_text) and len(cues) < 2:
        cues.append("unleashing decisive radiant or shadowy magic that shatters an adversary")
    elif "draw " in oracle_text and len(cues) < 2:
        cues.append("illuminated by swirling arcane runes and floating parchment pages")

    cue_clause = f", {', '.join(cues)}" if cues else ""
    theme_clause = f", {archetype_name} motif" if archetype_name else ""
    return (
        f"{comp} {subject}{cue_clause}; {palette}{theme_clause}; "
        f"{plane_style}, crisp focal lighting, rich atmospheric depth, no text or borders."
    )


def synthesize_flavor_text(
    row: dict[str, Any],
    plane_name: str = "Aethelgard",
    archetype_name: str = "",
    rng: np.random.Generator | None = None,
) -> str:
    """
    Generate concise MTG-style flavor text when the card's text box has room.

    Planeswalkers, Sagas, and dense cards (>= 3 rules lines or > 175 chars) leave
    flavor text blank so rendered card frames stay legible and authentic.
    """
    primary_type = str(row.get("primary_type", "Creature"))
    type_tags = parse_list_field(row.get("type_tags", []))
    oracle_text = str(row.get("oracle_text", "") or "").strip()

    if primary_type == "Planeswalker" or "Saga" in type_tags:
        return ""
    if oracle_text and (len(oracle_text.splitlines()) >= 3 or len(oracle_text) > 175):
        return ""

    rng = rng if rng is not None else np.random.default_rng()
    colors = _extract_colors(row)
    lead = colors[0] if colors else "C"

    if primary_type == "Land":
        land_lines = (
            f'"Travelers of {plane_name} judge a kingdom by the roads that still hold."',
            f'"Every border on {plane_name} was drawn first by water, then by iron."',
            f'"Stand long enough at the crossroads of {plane_name}, and every guild will pass."',
        )
        return str(land_lines[int(rng.integers(0, len(land_lines)))])

    if "Vehicle" in type_tags:
        veh_lines = (
            f'"No road across {plane_name} was built for its weight—so it makes its own."',
            '"Three hands at the helm, and the horizon surrenders."',
            f'"Built in the sky-docks of {plane_name} to outrun storms and sieges alike."',
        )
        return str(veh_lines[int(rng.integers(0, len(veh_lines)))])
    if "Equipment" in type_tags:
        eq_lines = (
            f'"Tempered in the foundries of {plane_name} for hands that refuse to falter."',
            '"A masterwork blade asks only that its bearer never look back."',
            '"Passed from champion to champion until the steel remembers the duel."',
        )
        return str(eq_lines[int(rng.integers(0, len(eq_lines)))])

    pool = FLAVOR_BY_COLOR.get(lead, FLAVOR_BY_COLOR["C"])
    quote = str(pool[int(rng.integers(0, len(pool)))])
    if archetype_name and int(rng.integers(0, 3)) == 0:
        return f"{quote}\n—Chronicles of {plane_name}"
    return quote
