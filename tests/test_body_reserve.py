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


def test_credit_only_counts_fixed_entry_tokens_and_does_not_round_up():
    from scripts.audit_body_reserve import token_credit

    soldier = "When this creature enters, create a 1/1 white Soldier creature token."
    assert token_credit(soldier, 0.25) == 0.5
    assert token_credit(soldier, 0.5) == 1
    assert token_credit(soldier.replace("1/1", "2/2"), 0.5) == 2
    assert token_credit(soldier.replace("enters", "dies"), 1) == 0
    assert (
        token_credit(soldier.replace("create", "if you control a land, create"), 1) == 0
    )
    assert token_credit("This creature enters with a +1/+1 counter on it.", 1) == 0


def test_token_credit_only_changes_the_reserve_check():
    sizes = [1, 2, 3]
    assert shortlist(sizes, 3, protect=True, credit=[0, 0.5, 0]) == [2]
    assert shortlist(sizes, 3, protect=True, credit=[0, 1, 0]) == [1, 2]
    # When nothing reaches the target, protect the largest actual body.
    assert shortlist(sizes, 5, protect=True, credit=[3, 0, 0]) == [2]
    assert shortlist(sizes, 5, protect=False, credit=[3, 0, 0]) == []


def test_half_credit_admits_a_token_without_subsidizing_its_price():
    from scripts.audit_body_reserve import ReserveAudit

    card = {
        "rarity_name": "common",
        "mana_cost": "{2}{G}",
        "colors": ["G"],
        "oracle_text": "When this creature enters, draw a card.",
        "abilities": ["draw"],
        "keywords": [],
    }
    # This fixture sets a five-point reserve. The token option leaves a 2/2.
    builder = ReserveAudit({(3, "G", "common"): [5] * 20}, 25, keep_text=True)
    baseline = builder.build(card, 6)
    builder.credit = 0.5
    result = builder.build(card, 6)
    before, after = baseline["selection"], result["selection"]
    assert before["chosen"] == "draw/dies"
    assert after["chosen"] == "tokens/self_etb"
    assert before["candidates"] == after["candidates"]
    assert after["allowance"] == before["allowance"] == 6
    assert after["effective_body"] == [2, 2]
    assert result["ledger"]["ability_costs"] == {"rules_text": 2}
    assert result["ledger"]["remainder"] == 0
    assert builder.counts["newly_eligible_won"] == 1
