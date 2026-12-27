"""Choose an affordable effect for unpaired draw, token and counter proposals."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from random import Random

from generation.budget_builder import YEAR, BudgetBuilder, choose
from generation.text_synthesizer import (
    PAYLOAD_ABILITIES,
    TOKEN_SINGULAR_BY_COLOR,
    TRIGGER_ABILITIES,
    _activation_mana,
    creature_draw,
)
from models.budget_curve import RARITIES
from models.rules_budget import RULES
from models.rules_core import describe_rules
from models.starting_size import counters, starting_bodies
from utils.constants import COLOR_PIE_ABILITIES, INCOMPATIBLE_KEYWORD_ABILITY_PAIRS

FAMILIES = ("draw", "tokens", "counters")
ENTRY_COUNTER = "When this creature enters, put a +1/+1 counter on this creature."


@dataclass(frozen=True)
class Option:
    family: str
    timing: str
    text: str
    fact: str
    starting_counter: bool = False

    @property
    def name(self):
        return f"{self.family}/{self.timing}" if self.family else "body"


def menu(colors, mv, rarity):
    lead = colors[0] if colors else "C"
    for timing, when in (("self_etb", "enters"), ("dies", "dies")):
        draw = creature_draw(timing, colors, mv, rarity).render()
        yield Option("draw", timing, draw, f"{when}: draw")
        token = f"When this creature {when}, create a {TOKEN_SINGULAR_BY_COLOR[lead]}."
        yield Option("tokens", timing, token, f"{when}: make creature")
    yield Option(
        "draw",
        "activated",
        creature_draw("activated", colors, mv, rarity).render(),
        "activated: draw",
    )
    yield Option(
        "counters",
        "activated",
        _activation_mana(colors, mv) + ", {T}: Put a +1/+1 counter on this creature.",
        "activated: grow itself",
    )
    yield Option(
        "counters",
        "attack",
        "Whenever this creature attacks, put a +1/+1 counter on this creature.",
        "attacks: grow itself",
    )
    # The initial counter is funded by the body. Price its use on death separately.
    yield Option(
        "counters",
        "dies",
        "When this creature dies, if it had a +1/+1 counter on it, put a +1/+1 counter on target creature you control.",
        "dies: grow others",
        True,
    )


def unpaired(tags):
    slots = sum(tag in tags for tag in TRIGGER_ABILITIES)
    payloads = [tag for tag in PAYLOAD_ABILITIES if tag in tags]
    return [tag for tag in payloads[slots:] if tag in FAMILIES]


def retained_lines(text, proposed, options):
    """Remove only a unique, exact automatic line. Never rewrite other clauses."""
    fallback = {o.family: o.text for o in options if o.timing == "self_etb"}
    fallback["counters"] = ENTRY_COUNTER
    lines = text.splitlines()
    for tag in proposed:
        if lines.count(fallback[tag]) != 1:
            return None
        lines.remove(fallback[tag])
    return lines


class EffectBudget(BudgetBuilder):
    def __init__(self, year=YEAR, premiums=None):
        super().__init__(year, premiums, RULES)
        self.support = defaultdict(Counter)
        self.complexity = defaultdict(Counter)
        for r in self.sizes.creatures:
            if r["year"] < year:
                effects = sum(" / " in key for key in r["facts"])
                if effects:
                    self.complexity[(min(r["mv"], 7), r["uncommon"])][effects > 1] += 1
                for color in set(r["pips"] or "C"):
                    self.support[color].update(r["facts"].keys())

    def _build_slot(self, card, seed, slot):
        tags = card["abilities"]
        proposed = unpaired(tags)
        if not proposed or card["rarity_name"] not in RARITIES:
            return super()._build_slot(card, seed, slot)
        colors = list(card["colors"])
        options = list(menu(colors, slot["mv"], slot["rarity"]))
        lines = retained_lines(card["oracle_text"], proposed, options)
        if lines is None or counters("\n".join(lines)).at_entry:
            return super()._build_slot(card, seed, slot)

        # Use a single draw and common rounding random numbers for every quote.
        rng = Random(seed)
        allowance = choose(self._budget(slot)["probabilities"], rng)
        state = rng.getstate()
        kept = [tag for tag in tags if tag not in proposed]
        allowed = set().union(*(COLOR_PIE_ABILITIES[c] for c in colors or ["C"]))
        candidates = []
        effects = []
        plain = []
        for option in options + [Option("", "", "", "")]:
            selected = [option.family, option.timing] if option.family else []
            if any(
                tag not in allowed
                or tag in kept
                or any(
                    (kw, tag) in INCOMPATIBLE_KEYWORD_ABILITY_PAIRS
                    for kw in card["keywords"]
                )
                for tag in selected
            ):
                continue
            if option.text and option.text in lines:
                continue
            text = "\n".join(lines + ([option.text] if selected else []))
            trial = {**dict(card), "abilities": kept + selected, "oracle_text": text}
            rng.setstate(state)
            result = self._spend(
                trial,
                slot,
                rng,
                funded=allowance,
                min_power=int(option.starting_counter),
            )
            evidence = sum(self.support[c][option.fact] for c in set(colors or ["C"]))
            candidates.append(
                {
                    "name": option.name,
                    "status": result["status"],
                    "quoted": sum(result["prices"].values()),
                    "support": evidence,
                }
            )
            if result["status"] == "built":
                pool = effects if selected else plain
                pool.append((evidence, option, trial, result))

        if not effects and not plain:
            return {
                "status": "cannot_pay",
                "attempts": 1,
                "selection": {
                    "proposed": proposed,
                    "candidates": candidates,
                    "allowance": allowance,
                },
            }
        option, trial, result, prior = self._select(slot, seed, lines, effects, plain)
        variant = starting_bodies(*result["body"])[int(option.starting_counter)]
        effective = result["body"]
        result["body"] = list(variant.printed)
        result["selection"] = {
            "allowance": allowance,
            "proposed": proposed,
            "chosen": option.name,
            "extra_action_probability": prior,
            "tags": trial["abilities"],
            "candidates": candidates,
            "entry_counters": variant.counter_count,
            "effective_body": effective,
            "printed_body": list(variant.printed),
            "text": "\n".join([*lines, *filter(None, [variant.text, option.text])]),
        }
        return result

    def _select(self, slot, seed, lines, effects, plain):
        """Select among funded choices before converting stats to counters."""
        # Once an action is already present, let the historical frequency of
        # multiple actions at this mana and rarity inform whether to add one.
        selector = Random(f"{seed}:effect")
        counts = self.complexity[min(slot["mv"], 7), slot["rarity"] == "uncommon"]
        prior = (counts[True] + 1) / (sum(counts.values()) + 2)
        has_action = any(" / " in k for k in describe_rules("\n".join(lines))[2])
        # The proposal opens a slot. Any compatible, affordable effect can win.
        pool = effects or plain
        if has_action and plain and selector.random() >= prior:
            pool = plain
        _, option, trial, result = selector.choices(
            pool, weights=[1 + item[0] for item in pool], k=1
        )[0]
        return option, trial, result, prior if has_action else None
