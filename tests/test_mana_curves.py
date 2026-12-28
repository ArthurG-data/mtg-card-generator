import numpy as np
import pytest

from models.mana_layers import MANA_BASELINE, features, forecast


def row(p, t, pips="G", stage=0):
    return {
        "year": 2020,
        "pt": (p, t),
        "pips": pips,
        "stage": stage,
        "frame": "Creature",
        "family": "expansion",
        "rarity": "common",
        "keys": ["flying"] if stage == 1 else [],
        "facts": {},
        "words": 0,
    }


@pytest.mark.parametrize("stat", ["power", "toughness"])
def test_independent_bends_and_shared_threshold(stat):
    def changes(p, t):
        r = row(p, t)
        base = features(r, 0, "student", body="green_power")
        candidate = features(r, 0, "student", body="bend_" + stat)
        return {k: v for k, v in candidate.items() if base.get(k) != v}

    assert changes(3, 3) == {"extra " + stat: 0}
    assert changes(5, 4) == {"extra " + stat: 2 if stat == "power" else 1}


def test_color_deviations_share_a_multicolor_body_and_keep_pooled_effect():
    stats = features(row(5, 4, "GGR"), 0, "student", body="bend_color")
    assert stats["extra power"] == 2 and stats["extra toughness"] == 1
    assert stats["extra power G"] == stats["extra power R"] == 1
    assert stats["extra toughness G"] == stats["extra toughness R"] == 0.5
    assert stats["power G"] == 1.5


def test_log_tail_includes_the_green_term_without_changing_small_creatures():
    r = row(2, 3)
    assert features(r, 0, "student", body="log_tail") == features(
        r, 0, "student", body="green_power"
    )
    stats = features(row(5, 4), 0, "student", body="log_tail")
    assert stats["power"] == pytest.approx(3 + np.log(3))
    assert stats["toughness"] == pytest.approx(3 + np.log(2))
    assert stats["power G"] == pytest.approx(stats["power"] - 2)


@pytest.mark.parametrize(
    "curve", ["bend_power", "bend_toughness", "bend_both", "bend_color", "log_tail"]
)
def test_curves_keep_later_features_and_need_no_query_labels(curve):
    for stage in [1, 2]:
        r = row(5, 4, stage=stage)
        assert features(r, stage, "gaussian", body=curve) == features(
            r, stage, "gaussian", body="green_power"
        )
    train = [dict(row(p, 3, stage=s), mv=p + s) for s in range(3) for p in range(1, 6)]
    test = [row(5, 4, "GG", stage=s) for s in range(3)]
    pred = forecast("hybrid", train, test, body=curve)
    assert np.isfinite(pred).all() and pred.min() >= 0
    assert np.allclose(pred.sum(axis=-1), 1) and not pred[:, :, 0].any()
    with pytest.raises(ValueError):
        forecast(MANA_BASELINE, train, test, body=curve)


def test_selection_ignores_newer_and_pooled_scores():
    from models.mana_layers import BODY_CURVES
    from scripts.audit_mana_curves import select_curve

    earlier = {k: {"rps": i / 10} for i, k in enumerate(BODY_CURVES)}
    later = {k: {"rps": 1 - i / 10} for i, k in enumerate(BODY_CURVES)}
    assert (
        select_curve({"2020": earlier, "2024": later, "recent": later})
        == BODY_CURVES[0]
    )


def test_probes_fit_only_earlier_vanillas_and_count_single_colors():
    from scripts.audit_mana_curves import probe_curves

    train = [dict(row(p, 3), mv=p) for p in range(1, 6)]
    first = probe_curves(train)
    assert first["G"]["power"]["above_three"] == 2
    assert first["U"]["power"]["above_three"] == 0
    assert first["G"]["toughness"]["above_three"] == 0
    assert first == probe_curves(
        train + [dict(row(6, 4), year=2024, mv=12), dict(row(5, 5, stage=1), mv=6)]
    )
