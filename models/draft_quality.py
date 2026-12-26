"""Shared, deliberately small feature vocabulary for historical and new designs."""

from __future__ import annotations

import re

import numpy as np
from scipy.special import expit


def clean_rules(text):
    while True:
        stripped = re.sub(r"\([^()]*\)", "", text)
        if stripped == text:
            return text.lower().replace("’", "'").strip()
        text = stripped


def entry_stats(power, toughness, text):
    """Only unconditional, fixed +1/+1 counters. Kicker and variable X stay out."""
    try:
        p, t = int(power), int(toughness)
    except (ValueError, TypeError):
        return None
    match = re.search(
        r"(?m)^(?:this creature|~) enters with (a|one|two|three|four|five|six|seven|eight|nine|ten) \+1/\+1 counters? on it\.",
        text,
    )
    if match:
        word = match.group(1)
        n = (
            1
            if word == "a"
            else [
                "zero",
                "one",
                "two",
                "three",
                "four",
                "five",
                "six",
                "seven",
                "eight",
                "nine",
                "ten",
            ].index(word)
        )
        p += n
        t += n
    return p, t


# Interpretable effect flags, including specialization and board tracking.
PATTERNS = {
    "answer": r"(?:destroy|exile|return) target (?:nonland |tapped |attacking |blocking )?(?:creature|permanent)\b|damage to (?:any target|target creature)|target creature gets -\d+/-\d+|fights? target|can.t attack or block",
    "draw": r"\bdraws? (?:a|two|three|x|that many) cards?\b",
    "selection": r"\bscry|surveil|look at the top",
    "tokens": r"\bcreate[sd]? .{0,90}token",
    "trick": r"gets? \+\d+/\+\d+ until end of turn",
    "narrow": r"destroy target (?:artifact|enchantment)|exile target (?:artifact|enchantment)|from (?:a|target player.s) graveyard|target creature with flying",
    "mana": r"\badd \{|mana of any color|basic land card",
    "discard": r"opponent discards|player discards",
    "counterspell": r"counter target",
    "modal": r"choose (?:one|two)|cycling|kicker",
    "flying": r"\bflying\b",
    "evasion": r"menace|can.t be blocked",
    "combat": r"death[t]ouch|first strike|trample|haste|lifelink|double strike",
    "defender": r"defender|this creature can.t block",
    "arrival": r"when (?:this [a-z]+|~) enters",
    "repeat": r"whenever|at the beginning of",
    "activated": r": ",
    "conditional": r"\bif |as long as|only if",
    "counters": r"\bcounters? on",
    "synergy": r"whenever (?:you cast|you sacrifice|another)|for each|as long as|you control (?:an?|another)|creatures you control",
}
PATTERNS = {k: re.compile(s) for k, s in PATTERNS.items()}


def features(primary, rarity, mv, colors, text, power, toughness):
    text = clean_rules(text)
    body = primary == "Creature"
    stats = entry_stats(power, toughness, text) if body else None
    f = {name: float(bool(pattern.search(text))) for name, pattern in PATTERNS.items()}
    f.update(
        {
            t: float(primary == t)
            for t in ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact"]
        }
    )
    f.update(
        uncommon=float(rarity == "uncommon"),
        gold=float(len(colors) > 1),
        colorless=float(not colors),
        mv=min(mv, 8),
        cheap=float(mv <= 2),
        heavy=float(mv >= 5),
        spell_mv=0 if body else min(mv, 8),
        blank=float(not text),
        size=0 if stats is None else np.clip(sum(stats) - 2 * mv, -5, 5),
        attack=0 if stats is None else np.clip(stats[0] - mv, -4, 4),
        words=min(len(text.split()), 40),
    )
    return f


def design_features(row):
    return features(
        row["primary_type"],
        row["rarity_name"],
        row["cmc"],
        row["colors"],
        row["oracle_text"],
        row["power"],
        row["toughness"],
    )


def predict(f, model):
    return float(
        expit(model["intercept"] + sum(f[k] * v for k, v in model["weights"].items()))
    )
