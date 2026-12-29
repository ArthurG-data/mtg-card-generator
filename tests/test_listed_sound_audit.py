import json
from pathlib import Path

import pytest

from scripts import audit_listed_effects as first
from scripts import audit_listed_sound as audit
from scripts import audit_pair_weights_confirmation as confirmation
from scripts.listed_effects_figures import figures, rows

ROOT = Path(__file__).resolve().parents[1]
SAVED = "data/listed_effects_sound_v1.json"
AWAY = "no other kind moved away"
ENTERS = "timing: enters"
ARTIFACT, CREATURE = audit.MORE


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / SAVED).read_bytes())


def kind(printed, sound, wider, step):
    return {
        "printed": printed,
        "sound_gap": [sound - printed, 0.0, 0.0],
        "wider_gap": [wider - printed, 0.0, 0.0],
        "step": list(step),
    }


def test_wider_must_be_closer_than_sound_with_a_settled_step():
    found = audit.more(
        {
            ARTIFACT: kind(2.5, 0.0, 2.9, (2.9, 2.5, 3.4)),
            CREATURE: kind(6.9, 11.1, 8.2, (-2.9, -3.4, -2.5)),
        }
    )

    assert all(v["passed"] for v in found.values())
    assert found[CREATURE]["closer"] == pytest.approx(2.9)
    # Closer, and the interval of the step includes zero.
    loose = audit.more(
        {
            ARTIFACT: kind(2.5, 0.0, 0.4, (0.4, -0.1, 0.9)),
            CREATURE: kind(6.9, 11.1, 12.0, (0.9, 0.4, 1.4)),
        }
    )
    assert not loose[ARTIFACT]["passed"]
    # Settled, and further from print.
    assert not loose[CREATURE]["passed"]


def test_each_variant_is_judged_on_its_own_criteria_on_every_set():
    def variants(sound, wider):
        return {
            "variants": {
                audit.SOUND: {"decision": {"criteria": {"targets closer": sound}}},
                audit.WIDER: {
                    "decision": {
                        "criteria": {"targets closer": True, audit.WROTE: wider}
                    }
                },
            }
        }

    found = audit.agreed(
        {"first": variants(True, True), "second": variants(True, False)}
    )

    assert found[audit.SOUND] == {
        "criteria": {"targets closer": {"first": True, "second": True}},
        "failed": [],
        "useful": True,
    }
    assert found[audit.WIDER]["failed"] == [audit.WROTE]
    assert not found[audit.WIDER]["useful"]


def test_the_paragraphs_are_counted_by_what_the_draw_did():
    status = {
        "paragraphs": 10,
        "rewritten": 6,
        "tokens: wrote a part of it": 2,
        "counters: wrote a part of it": 1,
        "tokens: no kept paragraph does it": 3,
        "kept the generator's paragraph": 1,
        "tokens: repeated within the set": 4,
    }

    assert audit.written(status) == {
        "paragraphs": 10,
        "rewritten": 6,
        "wrote a part": 3,
        "nothing kept does it": 3,
        "not read back": 1,
        "repeated within the set": 4,
    }


def test_no_earlier_test_generated_the_drafts_of_the_third():
    used = [*first.SETS.values(), *first.AGAIN.values(), *audit.FIT.values()]

    assert audit.SETS == {"first": range(681, 721), "second": range(721, 761)}
    assert max(max(seeds) for seeds in used) < audit.SETS["first"].start


def test_the_saved_verdict_is_that_only_the_wider_draw_passes(saved):
    sound, wider = saved["decision"][audit.SOUND], saved["decision"][audit.WIDER]

    assert not sound["useful"]
    assert sound["failed"] == [AWAY]
    assert sound["criteria"][AWAY] == {"first": False, "second": True}
    first_set = saved["sets"]["first"]["variants"][audit.SOUND]
    assert first_set["decision"]["moved_away"] == [ENTERS]
    assert first_set["kinds"][ENTERS]["change"][2] < 0
    assert wider["useful"]
    assert wider["failed"] == []
    assert audit.WROTE in wider["criteria"]
    assert audit.WROTE not in sound["criteria"]


def test_the_saved_results_use_the_saved_weights_and_new_drafts(saved):
    merged = confirmation.first()["weights"]["values"]

    assert saved["weights"] == {"source": confirmation.FIRST, "values": merged}
    assert {k: v["seeds"] for k, v in saved["sets"].items()} == {
        "first": [681, 720],
        "second": [721, 760],
    }
    earlier = json.loads((ROOT / "data/listed_effects_v1.json").read_bytes())
    assert saved["printed_sharing"] == earlier["printed_sharing"]
    assert saved["bank"][audit.SOUND]["kept"] == earlier["bank"]["kept"]
    assert saved["bank"][audit.SOUND]["composed"] < earlier["bank"]["composed"]
    assert saved["bank"][audit.WIDER]["kept"] > saved["bank"][audit.SOUND]["kept"]


def test_both_sets_read_back_and_every_paragraph_is_accounted_for(saved):
    for found in saved["sets"].values():
        assert found["generated"]["seeds"] == 40
        fallbacks = found["body_fallbacks"]
        assert len(set(fallbacks.values())) == 1
        for variant in audit.NEW:
            made = found["variants"][variant]
            wrote = found["written"][variant]
            assert made["unread"] == 0
            assert made["sharing"]["change"][2] < 0
            assert made["repeated_text"]["change"][0] < 0
            for target in first.TARGETS:
                assert made["decision"]["targets"][target]["passed"]
            assert (
                wrote["rewritten"]
                + wrote["nothing kept does it"]
                + wrote["not read back"]
                == wrote["paragraphs"]
            )
        sound, wider = (found["written"][v] for v in audit.NEW)
        assert sound["wrote a part"] == 0
        assert wider["nothing kept does it"] < sound["nothing kept does it"]


def test_the_sound_draw_writes_no_artifact_token(saved):
    for found in saved["sets"].values():
        kinds = found["variants"][audit.WIDER]["kinds"]
        assert kinds[ARTIFACT][audit.SOUND] == 0
        assert kinds[ARTIFACT][audit.WIDER] > 2
        assert kinds[CREATURE]["step"][2] < 0


def test_the_figures_are_rebuilt_from_the_saved_results(saved, tmp_path):
    found = rows(saved)

    assert len(found) == 10
    assert [seeds for _, seeds, *_ in found[:2]] == [[681, 720], [721, 760]]
    made = figures(tmp_path)
    assert [path.name for path in made] == [
        "listed-effects-kinds.png",
        "listed-effects-targets.png",
    ]
    assert all(path.stat().st_size > 20_000 for path in made)
