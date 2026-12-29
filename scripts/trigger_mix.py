"""The paragraphs of a creature without a listed effect, in the printed mix of roles."""

from collections import Counter, defaultdict
from random import Random

from models.keywords_model import extract_creature_ability_flags
from models.vanilla_budget import mana
from scripts import own_triggers as own
from scripts.audit_color_generation import color
from scripts.creature_ability_counts import describe
from scripts.paragraph_bank import BACKOFF, ENTRY, does, lines
from utils.constants import INCOMPATIBLE_KEYWORD_ABILITY_PAIRS

ENTERS = "enters"
STATIC = "always"
# Triggers a paragraph beside the entry trigger may have, as the reader names them.
EVENTS = ("attacks", "dies", "event")
ROLES = (STATIC, "activated", *EVENTS)
# The collection's kinds and the timing a paragraph of each must have.
TIMINGS = {**own.TIMINGS, "other": (STATIC,)}
# The generator's tag for a role. A static rule has none.
TAGS = {at: tag for tag, at in own.ROLES.items()}


def barred(card):
    """Roles the generator forbids beside one of the creature's keywords."""
    return {
        at
        for at, tag in TAGS.items()
        if any((k, tag) in INCOMPATIBLE_KEYWORD_ABILITY_PAIRS for k in card["keywords"])
    }


def roles(text):
    """The role of each paragraph of a creature, None where it has none."""
    out = []
    for line in lines(text):
        kinds = describe(line).kinds
        kind = kinds[0] if len(kinds) == 1 else None
        if kind == ENTRY:
            out.append(ENTERS)
        elif kind == "activation":
            out.append("activated")
        elif kind == "other":
            out.append(STATIC)
        elif kind == "event":
            timings = {when for when, _ in does(line)[0]}
            (when,) = timings if len(timings) == 1 else (None,)
            out.append(when if when in EVENTS else None)
        else:
            out.append(None)
    return out


class Table:
    """Roles of the paragraphs beside the entry trigger, by count and entry trigger."""

    def __init__(self, train):
        self.pool = defaultdict(Counter)
        self.local = defaultdict(Counter)
        self.left_out = Counter()
        for r in train:
            state = n, entry = r["desc"].state
            if n == entry:
                continue
            rest = [at for at in roles(r["text"]) if at != ENTERS][: n - entry]
            if len(rest) < n - entry:
                self.left_out["too few paragraphs beside the entry trigger"] += 1
            elif None in rest:
                self.left_out["a paragraph without a role"] += 1
            else:
                self.pool[state][tuple(rest)] += 1
                self.local[state, r["color"]][tuple(rest)] += 1

    def draw(self, state, group, key, without=()):
        """Roles for one creature, weighted to its colour with the pool as backoff."""
        pool, local = self.pool[state], self.local[state, group]
        choices = sorted(c for c in pool if not set(c) & set(without))
        if not choices:
            return None
        weights = [local[c] + BACKOFF * pool[c] / pool.total() for c in choices]
        return Random(f"{key}:roles").choices(choices, weights=weights)[0]

    def shares(self, state):
        """Share of each role among the printed paragraphs of one state, per 100."""
        seen = Counter(at for found, n in self.pool[state].items() for at in found * n)
        total = seen.total() or 1
        return {at: round(100 * seen[at] / total, 1) for at in ROLES}


class Mix:
    """Every paragraph of an editable creature drawn again, roles first."""

    def __init__(self, train, found, kept, weights=None):
        self.table = Table(train)
        self.own = own.Own(found, kept, TIMINGS)
        self.own.weights = dict(weights or {})
        # The redraw of the generator's own triggers, for creatures no role fits.
        self.spare = own.Own(found, kept)
        self.status = Counter()
        self.drawn = defaultdict(Counter)

    def rewrite(self, card, changed, target, key):
        """The changed creature with its roles and its paragraphs drawn from print."""
        n, entry = target
        if not n:
            return changed
        group = color(mana(card["mana_cost"])[1])
        wanted = [ENTERS] if entry else []
        if n > entry:
            without = barred(card)
            self.status["creatures with a barred role"] += bool(without)
            found = self.table.draw(target, group, key, without)
            if found is None:
                self.status["kept the redraw"] += 1
                return self.spare.redraw(card, changed, target, key)
            wanted += found
        written = []
        for i, at in enumerate(wanted):
            # The entry trigger uses the redraw's key, so both write the same one.
            where = f"{key}:self_etb" if at == ENTERS else f"{key}:mix:{i}"
            text = self.own.pick(card, at, where, written)
            if text is None:
                self.status["kept the redraw"] += 1
                return self.spare.redraw(card, changed, target, key)
            written.append(text)
        self.status["creatures"] += 1
        self.drawn[target].update(at for at in wanted if at != ENTERS)
        head = changed["oracle_text"].splitlines()[: int(bool(card["keywords"]))]
        text = "\n".join(head + written)
        before, after = describe(changed["oracle_text"]), describe(text)
        if (
            after.state != target
            or after.payload
            or after.evergreen != before.evergreen
        ):
            raise ValueError((target, after, text))
        # The generator's validator wants every tag found in the text.
        seen = extract_creature_ability_flags(text)
        tags = [TAGS[at] for at in wanted if at in TAGS]
        kept = [tag for tag in dict.fromkeys(tags) if seen.get(tag) == 1]
        self.status["tags dropped"] += len(set(tags)) - len(kept)
        return dict(changed, oracle_text=text, abilities=kept)
