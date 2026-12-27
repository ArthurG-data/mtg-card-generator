import pytest

from scripts.audit_mana_flexibility import classify, compare


def flags(text, mv=6):
    return classify(text, mv)


def test_landcycling_is_distinct_and_keeps_other_routes():
    r = flags(
        "Affinity for artifacts\nForestcycling {1} ({1}, discard this card: Search.)"
    )
    assert r["landcycling"] and not r["cycling"]
    assert r["other"] and r["early"] and r["reduction"]
    assert not r["hand"]
    assert flags("Cycling {2}")["cycling"]
    assert not flags("When this creature enters, return a card with cycling.")["any"]


@pytest.mark.parametrize(
    "text",
    [
        "This ability costs {2} less to activate.",
        "Instant and sorcery spells you cast cost {1} less to cast.",
        "You may cast target card without paying its mana cost.",
        "Ninjutsu abilities you activate cost {1} less to activate.",
        "Whenever you discard a card, draw a card.",
        "Return target creature card from your graveyard to your hand.",
    ],
)
def test_reject_unrelated_text(text):
    assert not any(flags(text).values())


def test_conditional_reduction_does_not_claim_a_fixed_price():
    r = flags("Domain — This spell costs {1} less to cast for each basic land type.")
    assert r["reduction"] and r["any"] and not r["early"]


@pytest.mark.parametrize(
    ("text", "mv", "cheaper", "early"),
    [
        ("Blitz {3}{R}", 4, False, False),
        ("Evoke {3}{W}", 7, True, False),
        ("Foretell {3}{U}", 6, True, False),
        ("Disguise {4}{B}{B}", 5, True, True),
        ("Morph {1}", 2, False, False),
        ("Suspend 4—{1}{R}", 7, True, True),
        ("You may pay {R}{G} rather than pay this spell's mana cost.", 4, True, True),
        (
            "You may sacrifice four tokens rather than pay this spell's mana cost.",
            7,
            True,
            True,
        ),
    ],
)
def test_alternative_payment_and_fixed_threshold(text, mv, cheaper, early):
    r = flags(text, mv)
    assert r["alternate"] == cheaper and r["early"] == early


def test_zone_matters_and_cheapest_mode_wins():
    r = flags(
        "Channel — {4}{U}, discard this card: Draw.\nChannel — {1}{U}, discard this card: Tap a creature."
    )
    assert r["hand"] and r["early"]
    assert flags(
        "{2}, Exile this card from your hand: Target land gains a mana ability."
    )["hand"]
    assert not flags("Channel — {X}{G}, discard this card: Draw X cards.")["any"]
    r = flags("Unearth {2}{B}")
    assert r["graveyard"] and not r["any"]
    assert flags("{1}{B}: Return this card from your graveyard to your hand.")[
        "graveyard"
    ]


def test_effect_gap_and_overlapping_routes():
    rows = []
    for s in range(4):
        for mv in (4, 5, 6, 7):
            text = {4: "", 5: "", 6: "Cycling {1}\nConvoke", 7: "Forestcycling {2}"}[mv]
            rows.append(
                {
                    "set": str(s),
                    "pips": "G",
                    "frame": "Creature",
                    "rarity": "common",
                    "mv": mv,
                    "routes": flags(text, mv),
                }
            )
    result = compare(rows)
    assert result["any"]["high"] == 8
    assert result["other"]["high"] == 4
    assert result["any"]["estimate"] == pytest.approx(1)
    assert result["other"]["estimate"] == pytest.approx(0.5)


def test_exiling_the_card_after_death_is_not_a_graveyard_option():
    text = "When this creature dies, you gain 1 life. If you do, exile this card from your graveyard."
    assert not flags(text)["graveyard"]
    assert flags("{2}, exile this card from your graveyard: Draw a card.")["graveyard"]


def test_exact_pairs_require_same_context_and_give_each_group_one_vote():
    from scripts.audit_mana_flexibility import matched

    def card(code, cost, color, text=""):
        return {
            "set": code,
            "mv": cost,
            "pips": color,
            "frame": "Creature",
            "rarity": "common",
            "routes": classify(text, cost),
        }

    rows = [card("A", 4, "R")] * 8 + [
        card("A", 6, "R", "Cycling {1}"),
        card("B", 5, "G"),
        card("B", 7, "G"),
        card("B", 6, "GG", "Convoke"),
    ]
    result = matched(rows)
    assert (result["groups"], result["cards"]) == (2, 11)
    assert result["any"]["gap"] == pytest.approx(0.5)
    assert result["other"]["gap"] == 0
