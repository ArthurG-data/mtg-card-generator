"""Strength bounds for non-listed creature paragraphs drawn via Mix and Own."""

from random import Random

from models.keywords_model import extract_creature_ability_flags
from models.vanilla_budget import mana
from scripts.audit_color_generation import color
from scripts.creature_ability_counts import describe
from scripts.own_triggers import (
    FIXED,
    NEAR,
    ROLES,
    TIMINGS as OWN_TIMINGS,
    Own,
    scale,
    written as written_tags,
)
from scripts.paragraph_bank import BACKOFF
from scripts.trigger_mix import ENTERS, TAGS, TIMINGS, Mix, barred


class BoundedOwn(Own):
    """Own-trigger draw with optional printed-MV ceiling and color_power_v2 price bound."""

    def __init__(
        self,
        found,
        kept,
        allowed=OWN_TIMINGS,
        *,
        mv_ceil=False,
        price_tol=None,
        scorer=None,
    ):
        if price_tol is not None and scorer is None:
            raise ValueError("price_tol requires a PriceModel scorer")
        super().__init__(found, kept, allowed)
        self.mv_ceil = mv_ceil
        self.price_tol = price_tol
        self.scorer = scorer
        self.rewrites = []

    def _affordable_tier(self, card, make_text, pool, mv):
        if not pool or self.price_tol is None:
            return pool
        limit = mv + self.price_tol
        cands = sorted({p.text for p in pool})
        scores = self.scorer.score_many(card, [make_text(t) for t in cands])
        ok = {t for t, val in zip(cands, scores, strict=True) if val <= limit}
        return [p for p in pool if p.text in ok]

    def _select_fit(self, card, options, make_text, mv, group):
        """Select the highest-priority non-empty tier (near/far x own/other) within bounds.

        Evaluating tiers lazily is algebraically identical to filtering all options
        by `mv_ceil` and `price_tol` first, then preferring `near` and then `own`.
        """
        if self.mv_ceil:
            options = [p for p in options if p.mv <= mv + NEAR]
        if not options:
            return [], False, False

        def is_own(p):
            return p.color == group or p.color in card["colors"]

        near = [p for p in options if abs(p.mv - mv) <= NEAR]
        far = [p for p in options if abs(p.mv - mv) > NEAR]
        for tier, used_far, used_other in (
            ([p for p in near if is_own(p)], False, False),
            ([p for p in near if not is_own(p)], False, True),
            ([p for p in far if is_own(p)], True, False),
            ([p for p in far if not is_own(p)], True, True),
        ):
            fit = self._affordable_tier(card, make_text, tier, mv)
            if fit:
                return fit, used_far, used_other
        return [], False, False

    def pick_with_context(self, card, make_text, at, key, used=()):
        """Draw a paragraph for role `at` whose full text `make_text(t)` satisfies bounds."""
        options = [p for p in self.options(card, at) if p.text not in used]
        if not options:
            self.status[f"{at}: no paragraph fits"] += 1
            return None
        mv, pips = mana(card["mana_cost"])
        group = color(pips)
        fit, used_far, used_other = self._select_fit(card, options, make_text, mv, group)
        if not fit:
            self.status[f"{at}: no bounded paragraph fits"] += 1
            return None
        self.status[f"{at}: drawn"] += 1
        if used_far:
            self.status[f"{at}: no paragraph near the mana value"] += 1
        if used_other:
            self.status[f"{at}: printed in another colour"] += 1
        local, whole = self.mix[at, group], self.whole[at]
        choices = sorted({p.does for p in fit})
        weights = [
            (local[d] + BACKOFF * whole[d] / whole.total()) * scale(d, self.weights)
            for d in choices
        ]
        found = Random(f"{key}:does").choices(choices, weights=weights)[0]
        return self.worded([p for p in fit if p.does == found], at, key)

    def pick(self, card, at, key, used=()):
        """Uncontextual fallback matching Own.pick when called directly."""
        head = card["oracle_text"].splitlines()[: int(bool(card["keywords"]))]
        return self.pick_with_context(
            card,
            lambda t: "\n".join([*head, *used, t]),
            at,
            key,
            used=used,
        )

    def redraw(self, card, changed, target, key):
        """The changed creature with each of its own triggers drawn within bounds."""
        offset = int(bool(card["keywords"]))
        lines = changed["oracle_text"].splitlines()
        tags = written_tags(card, target)
        if len(lines) - offset != len(tags):
            self.status["other structure"] += 1
            return changed
        seed = int(key.split(":")[0])
        mv, _ = mana(card["mana_cost"])
        written = []
        for i, tag in enumerate(tags, offset):
            if tag is None:
                continue
            self.status["own paragraphs"] += 1
            self.status["fixed effects"] += bool(FIXED.search(lines[i]))
            at = ROLES[tag]
            new = self.pick_with_context(
                card,
                lambda t, idx=i: "\n".join([*lines[:idx], t, *lines[idx + 1 :]]),
                at,
                f"{key}:{tag}",
            )
            if new:
                lines[i] = new
                written.append(new)
        text = "\n".join(lines)
        before, after = describe(changed["oracle_text"]), describe(text)
        if (
            after.state != before.state
            or after.payload
            or after.evergreen != before.evergreen
        ):
            raise ValueError((before, after, text))
        seen = extract_creature_ability_flags(text)
        tags_kept = [a for a in changed["abilities"] if seen.get(a) == 1]
        self.status["tags dropped"] += len(changed["abilities"]) - len(tags_kept)
        if written:
            overshoot = (
                round(self.scorer.score(card, text) - mv, 4)
                if self.scorer is not None
                else None
            )
            for para in written:
                self.rewrites.append(
                    {
                        "seed": seed,
                        "mv": mv,
                        "cost": card["mana_cost"],
                        "paragraph": para,
                        "trial_text": text,
                        "overshoot_11": overshoot,
                        "via_spare": True,
                    }
                )
        return dict(changed, oracle_text=text, abilities=tags_kept)


class BoundedMix(Mix):
    """Mix draw with optional printed-MV ceiling and color_power_v2 price bound."""

    def __init__(
        self,
        train,
        found,
        kept,
        weights=None,
        *,
        mv_ceil=False,
        price_tol=None,
        scorer=None,
    ):
        super().__init__(train, found, kept, weights)
        self.own = BoundedOwn(
            found,
            kept,
            TIMINGS,
            mv_ceil=mv_ceil,
            price_tol=price_tol,
            scorer=scorer,
        )
        self.own.weights = dict(weights or {})
        self.spare = BoundedOwn(
            found,
            kept,
            mv_ceil=mv_ceil,
            price_tol=price_tol,
            scorer=scorer,
        )
        self.scorer = scorer
        self.rewrites = []

    def rewrite(self, card, changed, target, key):
        """The changed creature with its roles and paragraphs drawn within bounds."""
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
                before_spare = len(self.spare.rewrites)
                out = self.spare.redraw(card, changed, target, key)
                self.rewrites.extend(self.spare.rewrites[before_spare:])
                return out
            wanted += found
        head = changed["oracle_text"].splitlines()[: int(bool(card["keywords"]))]
        written = []
        for i, at in enumerate(wanted):
            where = f"{key}:self_etb" if at == ENTERS else f"{key}:mix:{i}"
            text = self.own.pick_with_context(
                card,
                lambda t, prev=tuple(written): "\n".join([*head, *prev, t]),
                at,
                where,
                written,
            )
            if text is None:
                self.status["kept the redraw"] += 1
                before_spare = len(self.spare.rewrites)
                out = self.spare.redraw(card, changed, target, key)
                self.rewrites.extend(self.spare.rewrites[before_spare:])
                return out
            written.append(text)
        self.status["creatures"] += 1
        self.drawn[target].update(at for at in wanted if at != ENTERS)
        text = "\n".join(head + written)
        before, after = describe(changed["oracle_text"]), describe(text)
        if (
            after.state != target
            or after.payload
            or after.evergreen != before.evergreen
        ):
            raise ValueError((target, after, text))
        seen = extract_creature_ability_flags(text)
        tags = [TAGS[at] for at in wanted if at in TAGS]
        kept = [tag for tag in dict.fromkeys(tags) if seen.get(tag) == 1]
        self.status["tags dropped"] += len(set(tags)) - len(kept)
        seed = int(key.split(":")[0])
        mv, _ = mana(card["mana_cost"])
        overshoot = (
            round(self.scorer.score(card, text) - mv, 4)
            if self.scorer is not None
            else None
        )
        for para in written:
            self.rewrites.append(
                {
                    "seed": seed,
                    "mv": mv,
                    "cost": card["mana_cost"],
                    "paragraph": para,
                    "trial_text": text,
                    "overshoot_11": overshoot,
                    "via_spare": False,
                }
            )
        return dict(changed, oracle_text=text, abilities=kept)
