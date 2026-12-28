import json
from pathlib import Path

import numpy as np
import pytest

from generation.text_synthesizer import PAYLOAD_ABILITIES
from scripts.ability_domains import (
    BASE,
    DOMAINS,
    EFFECTS,
    FITS,
    MECHANICS,
    Price,
    Relation,
    domain,
    features,
    implementation,
    keywords,
)
from scripts.audit_ability_domains import implementations, split_scores
from scripts.companion_mechanics import RELATIONS, reading
from scripts.domain_figures import figures

ROOT = Path(__file__).resolve().parents[1]
DRAW = "When this creature enters, draw a card."


def row(text, extra=0.0, mv=3, year=2015, code="A"):
    return {
        "text": text,
        "seen": reading(text),
        "extra": extra,
        "mv": mv,
        "year": year,
        "set": code,
    }


def test_every_mechanic_and_effect_has_exactly_one_domain():
    listed = [n for words in DOMAINS.values() for n in words.split()]
    assert len(MECHANICS) == len(set(MECHANICS))
    assert domain("start your engines!") == "timing"
    assert domain("cumulative upkeep") == "drawback"
    assert domain("battle cry") == "combat" and domain("split second") == "identity"
    assert "cry" not in MECHANICS and "upkeep" not in MECHANICS
    assert len(listed) > len(MECHANICS)
    assert set(EFFECTS) == set(PAYLOAD_ABILITIES)
    assert set(EFFECTS.values()) <= set(DOMAINS)
    assert domain("a mechanic nobody listed") == "other"
    assert set(BASE) | {"free"} == set(FITS)


@pytest.mark.parametrize(
    "text,expected",
    [
        (DRAW, ("cards", "entry", None)),
        ("{T}: Add {G}.", ("mana", "activation", None)),
        ("Whenever this creature attacks, you gain 1 life.", ("life", "trigger", None)),
        ("Cycling {2}", ("cards", "mechanic", "cycling")),
        ("This creature can't block.", ("other", "static", None)),
        (DRAW + "\nCycling {2}", None),
        ("Flying", None),
    ],
)
def test_implementation_needs_exactly_one_additional_ability(text, expected):
    assert implementation(row(text)) == expected


def test_each_price_fit_adds_only_its_inputs():
    card = row(DRAW + "\nCycling {2}\nKicker {4}", mv=3)
    assert keywords(card["text"]) == [("cycling", 2), ("kicker", 4)]
    assert set(features(card, "free")) == {"paragraphs", "effect"}
    assert features(card, "named")["named"] == 2
    assert features(card, "domain")["domain cards"] == 1
    assert "mechanic cycling" not in features(card, "domain")
    assert features(card, "mechanic")["mechanic kicker"] == 1
    assert features(card, "cost")["cost cards"] == -1
    assert features(card, "cost")["cost timing"] == 1
    tied = row("Kicker {2}\nWhen this creature enters, if it was kicked, draw a card.")
    assert features(tied, "relation")["tied"] == 1
    assert "apart" not in features(tied, "relation")
    assert features(card, "joint") == {
        "paragraphs": "1",
        "effect": "cards",
        "apart": 2,
        "domain cards": 1,
        "domain timing": 1,
    }


def test_an_unseen_mechanic_keeps_its_domain_price():
    train = (
        [row("Affinity for artifacts", 1.5) for _ in range(30)]
        + [row("Convoke", 1.5) for _ in range(30)]
        + [row("Fear", 0.0) for _ in range(30)]
        + [row("", 0.0) for _ in range(30)]
    )
    new = [row("Improvise"), row("Intimidate"), row("")]
    by_domain = Price(train, "mechanic").predict(new)
    assert by_domain[0] > 1 and by_domain[1] < 0.3 and abs(by_domain[2]) < 0.1
    one_price = Price(train, "named").predict(new)
    assert one_price[0] == pytest.approx(one_price[1])
    assert Price(train, "free").predict(new)[0] == pytest.approx(0.75)
    assert Price(train, "mechanic").terms("domain ")["mana"] > 0.5


def test_relation_falls_back_from_mechanic_to_domain_to_pooled():
    kicked = "Kicker {2}\nWhen this creature enters, if it was kicked, draw a card."
    train = [row(kicked) for _ in range(20)] + [row("Fear") for _ in range(60)]
    tied = RELATIONS.index("linked")
    pooled = Relation(train, "pooled").predict("bargain")
    assert pooled[tied] == pytest.approx(20.5 / 81.5)
    by_domain = Relation(train, "domain")
    assert by_domain.predict("bargain")[tied] > 0.8 > pooled[tied]
    assert by_domain.predict("intimidate")[tied] < 0.05
    assert by_domain.predict("cycling")[tied] == pytest.approx(pooled[tied])
    own = Relation(train, "mechanic")
    assert own.predict("kicker")[tied] > by_domain.predict("kicker")[tied]
    assert own.predict("bargain") == pytest.approx(by_domain.predict("bargain"))
    assert own.predict("kicker").sum() == pytest.approx(1)


def test_scores_split_new_from_seen_and_compare_with_the_base_fit():
    records = [
        (True, "A", [4.0, 1.0]),
        (True, "B", [4.0, 1.0]),
        (False, "A", [1.0, 4.0]),
        (False, "B", [1.0, 4.0]),
    ]
    out = split_scores(records, ["free", "named"], {"named": "free"})
    assert out["new"]["named"]["vs_base"] == [-3, -3, -3]
    assert out["seen"]["named"]["vs_base"] == [3, 3, 3]
    assert out["all"]["named"]["vs_base"][0] == 0
    assert out["all"]["designs"] == 4 and out["new"]["sets"] == 2
    assert "seen" not in split_scores(records[:2], ["free", "named"], {})


def test_implementation_table_needs_ten_designs_for_a_mechanic():
    scored = [row("Cycling {2}", 0.5) for _ in range(10)] + [row(DRAW, 1.0)] * 3
    table = implementations(scored + [row("Plot {2}", 0.2)])
    assert table["domains"]["cards"]["mechanic"] == {
        "designs": 10,
        "mean": 0.5,
        "error": 0.0,
    }
    assert table["domains"]["cards"]["entry"]["mean"] == 1.0
    assert table["mechanics"] == {
        "cycling": {"designs": 10, "mean": 0.5, "error": 0.0, "domain": "cards"}
    }


def test_saved_report_covers_every_mechanic(tmp_path):
    saved = json.loads((ROOT / "data/ability_domains_v1.json").read_bytes())
    assert saved["taxonomy"]["unassigned"] == []
    assert sum(map(len, saved["taxonomy"]["mechanics"].values())) == len(MECHANICS)
    price = saved["price"]
    for part in ("overall", "difference"):
        for group in ("all", "new", "seen"):
            assert set(price[part][group]) == {*FITS, "designs", "sets"}
        assert price[part]["all"]["designs"] == sum(
            f["with_mechanic"] for f in price["folds"].values()
        )
    mixes = saved["before_2024"]["domains"]
    assert all(np.isclose(sum(v["forecast"]), 1, atol=1e-3) for v in mixes.values())
    figures(tmp_path)
    assert len(list(tmp_path.glob("domain-*.png"))) == 2
