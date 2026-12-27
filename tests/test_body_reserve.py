from scripts.audit_body_reserve import historical_bodies, reserve, shortlist


def sample(year=2023, text="", power="1", toughness="1", cost="{1}{G}"):
    return {"release": f"{year}-01-01"}, {
        "reprint": False,
        "supers": [],
        "layout": "normal",
        "rarity": "common",
        "front": "Creature",
        "cost": cost,
        "mv": 2,
        "power": power,
        "toughness": toughness,
        "text": text,
        "code": "ABC",
        "name": "Test",
    }


def test_history_uses_starting_body_and_excludes_future_and_nonviable_cards():
    rows = [
        sample(
            text="This creature enters with two +1/+1 counters on it.",
            power="0",
            toughness="0",
        ),
        sample(text="When this creature enters, put a +1/+1 counter on this creature."),
        sample(
            text="When this creature enters, put a +1/+1 counter on this creature.",
            power="0",
            toughness="0",
        ),
        sample(year=2024),
    ]
    history = historical_bodies(rows)
    assert history[2, "G", "common"] == [2, 4]
    assert history[2, None, "common"] == [2, 4]


def test_reserve_prefers_exact_cost_then_same_mana_and_rarity():
    history = historical_bodies(
        [sample()] * 5 + [sample(cost="{G}{G}", power="3")] * 20
    )
    slot = {"mv": 2, "pips": "G", "rarity": "common"}
    assert reserve(history, slot, 25) == (4, "pooled")
    assert reserve(history, dict(slot, pips="GG"), 25) == (4, "exact")
    assert reserve(history, dict(slot, rarity="uncommon"), 50) == (1, "unsupported")
    history = historical_bodies([sample()] * 5 + [sample(power="3")] * 15)
    assert reserve(history, slot, 25) == (2, "exact")
    assert reserve(history, slot, 50) == (4, "exact")


def test_reserve_filters_effective_stats_and_never_forces_a_redraw():
    choices = [2, 4, 3, 4]
    assert shortlist(choices, 3, protect=False) == [1, 2, 3]
    assert shortlist(choices, 5, protect=False) == []
    assert shortlist(choices, 5, protect=True) == [1, 3]
    assert shortlist([], 5, protect=True) == []


def test_reserve_only_changes_the_choice_and_leaves_quoted_designs_intact():
    from generation.effect_budget import EffectBudget
    from scripts.audit_body_reserve import FROZEN, ReserveAudit

    history = {(3, "G", "common"): [12] * 20}
    builder = ReserveAudit(history, 25)
    card = {
        "rarity_name": "common",
        "mana_cost": "{2}{G}",
        "colors": ["G"],
        "oracle_text": "When this creature enters, draw a card.",
        "abilities": ["draw"],
        "keywords": [],
    }
    pilot = EffectBudget(FROZEN).build(card, 7)
    strict = builder.build(card, 7)
    builder.keep_text = True
    protected = builder.build(card, 7)
    assert pilot["selection"]["chosen"] != "body"
    assert strict["selection"]["chosen"] == "body"
    assert strict["selection"]["text"] == ""
    assert protected["selection"]["text"]
    for version in (strict, protected):
        assert version["selection"]["candidates"] == pilot["selection"]["candidates"]
        assert version["selection"]["allowance"] == pilot["selection"]["allowance"]
        assert version["ledger"]["remainder"] == 0 and version["attempts"] == 1
    assert sum(protected["selection"]["effective_body"]) >= sum(
        pilot["selection"]["effective_body"]
    )
    assert builder.counts["all_below"] == 2
    assert builder.counts["to_body"] == 1
    assert builder.counts["below_floor"] == 2

    # Protecting text must still allow an optional effect to be dropped when
    # there is a keyword left to print.
    card["keywords"] = ["Trample"]
    card["oracle_text"] = "Trample\n" + card["oracle_text"]
    assert builder.build(card, 7)["selection"]["text"] == "Trample"
