from scripts import listed_effects as listed
from scripts import own_triggers as own
from scripts import paragraph_bank as bank
from scripts.creature_ability_counts import describe

COUNTER = "when this creature enters, put a +1/+1 counter on target creature."
GROW = "whenever you gain life, put a +1/+1 counter on this creature."
ATTACK = "whenever this creature attacks, you gain 1 life."
TOKEN = "when this creature dies, create a 1/1 white soldier creature token."
THOPTER = (
    "when this creature enters, create a 1/1 colorless thopter artifact creature"
    " token with flying."
)
STATIC = "each creature you control with a +1/+1 counter on it has trample."
PLAIN = "whenever this creature attacks, it gets +1/+0 until end of turn."


def printed(text, group="AAA", color="W", mv=2):
    return {
        "text": text,
        "set": group,
        "color": color,
        "rarity": "common",
        "mv": mv,
        "desc": describe(text),
    }


def collected(rows):
    found = list(listed.collect(rows))
    return found, [
        p._replace(text=listed.named(bank.printed_case(p.text))) for p in found
    ]


def card(cost="{1}{W}", colors=("W",), keywords=(), text=""):
    return {
        "mana_cost": cost,
        "colors": list(colors),
        "keywords": list(keywords),
        "oracle_text": text,
        "abilities": [],
    }


def test_families_are_the_listed_effects_of_a_paragraph():
    assert listed.families(COUNTER) == ("counters",)
    assert listed.families(TOKEN) == ("tokens",)
    assert listed.families(PLAIN) == ()
    assert listed.label(("draw", "lifegain")) == "draw + lifegain"


def test_only_triggers_and_activations_with_a_listed_effect_are_collected():
    found = list(listed.collect([printed(f"{COUNTER}\n{PLAIN}\n{STATIC}")]))

    assert [p.text for p in found] == [COUNTER]
    assert found[0].kind == "entry"
    assert found[0].mv == 2


def test_the_colour_and_type_of_a_token_are_masked_and_named():
    assert "soldier" not in listed.masked(TOKEN)
    assert "white" not in listed.masked(TOKEN)
    assert listed.masked(COUNTER) == COUNTER
    assert listed.token_colours(TOKEN) == {"W"}
    assert listed.token_colours(THOPTER) == set()
    assert "white Soldier creature token" in listed.named(TOKEN)
    assert "Thopter artifact creature token" in listed.named(THOPTER)


def test_a_masked_token_type_is_not_a_creature_type():
    rows = [printed(TOKEN, group) for group in ("AAA", "BBB", "CCC")]
    found = list(listed.collect(rows))

    plain, why = bank.portable(found, {"soldier"}, payload=True)
    masked, _ = bank.portable(found, {"soldier"}, payload=True, mask=listed.masked)

    assert not plain
    assert why["creature type"] == 3
    assert len(masked) == 3


def test_composed_triggers_stay_on_their_side_and_read_back():
    cast = "whenever you cast a noncreature spell, you gain 1 life."
    team = "when this creature dies, put a +1/+1 counter on each creature you control."
    rows = [
        printed(f"{GROW}\n{cast}\n{COUNTER}\n{team}\n{TOKEN}", group)
        for group in ("AAA", "BBB", "CCC")
    ]
    found, kept = collected(rows)

    made = {p.text for p in listed.composed(kept, kept, found)}

    # A clause printed on a repeatable trigger moves to another repeatable trigger.
    assert (
        "Whenever you cast a noncreature spell, put a +1/+1 counter on this creature."
        in made
    )
    assert "Whenever you gain life, you gain 1 life." in made
    # A clause printed on entry moves to death and not to a trigger of every turn.
    assert "When this creature dies, put a +1/+1 counter on target creature." in made
    assert not any(
        text.startswith("Whenever") and "target creature" in text for text in made
    )
    # Print has no entry trigger that creates a creature here, so none is composed.
    assert not any(
        text.startswith("When this creature enters, create") for text in made
    )
    assert not made & {p.text for p in kept}
    for text in made:
        assert listed.families(text)


def test_a_clause_that_points_back_is_not_moved():
    back = "whenever you discard a card, put that many +1/+1 counters on this creature."
    rows = [printed(f"{back}\n{ATTACK}", group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)

    assert not any("that many" in p.text for p in listed.composed(kept, kept, found))


def test_the_draw_keeps_the_effect_and_never_takes_the_share_of_the_unwritten():
    rows = [printed(f"{COUNTER}\n{GROW}", group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    only = [p for p in kept if p.kind == "entry"]
    draw = listed.Listed(found, only)
    text = "When this creature enters, put a +1/+1 counter on this creature."

    seen = set()
    for i in range(40):
        made = draw.rewrite(card(), card(text=text), f"7:{i}")
        seen.add(made["oracle_text"])

    # Half of the printed mix is a trigger the kept paragraphs cannot write.
    assert seen == {
        text,
        "When this creature enters, put a +1/+1 counter on target creature.",
    }
    assert draw.status["counters: no kept paragraph does it"] > 5
    assert draw.status["rewritten"] > 5
    assert draw.status["paragraphs"] == 40


def test_a_token_is_of_the_colours_of_its_card():
    rows = [printed(TOKEN, group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    draw = listed.Listed(found, kept)

    assert draw.options(card(colors=("W",)), "tokens")
    assert not draw.options(card(cost="{1}{R}", colors=("R",)), "tokens")


def test_a_creature_keeps_one_trigger_on_its_own_entry():
    rows = [printed(COUNTER, group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    draw = listed.Listed(found, kept)
    text = (
        "When this creature enters, draw a card.\n"
        "Whenever this creature attacks, put a +1/+1 counter on this creature."
    )

    made = draw.rewrite(card(), card(text=text), "7:1")

    assert made["oracle_text"] == text
    assert draw.status["rewritten"] == 0


def test_the_memory_prefers_a_wording_new_to_the_set():
    rows = [
        printed(
            f"{COUNTER}\nwhen this creature enters, put a +1/+1 counter on target"
            " creature you control.",
            group,
        )
        for group in ("AAA", "BBB", "CCC")
    ]
    found, kept = collected(rows)
    texts = {p.text for p in kept}
    draw = listed.Listed(found, kept)
    draw.memory = own.Memory()
    start = "When this creature enters, put a +1/+1 counter on this creature."

    first = draw.rewrite(card(), card(text=start), "7:1")["oracle_text"]
    second = draw.rewrite(card(), card(text=start), "7:2")["oracle_text"]
    third = draw.rewrite(card(), card(text=start), "7:3")["oracle_text"]
    again = draw.rewrite(card(), card(text=start), "8:0")["oracle_text"]

    assert {first, second} <= texts
    assert first != second
    assert third in texts
    assert draw.status["counters: repeated within the set"] == 1
    # A new set starts with an empty memory.
    assert again in texts
    assert draw.status["counters: repeated within the set"] == 1


def test_a_memory_starts_again_with_each_set():
    memory = own.Memory()

    memory.of("5:3").add("a")
    assert memory.of("5:4:fill") == {"a"}
    assert memory.of("6:0") == set()
    memory.of("6:1").add("b")
    # The same set drawn again starts empty too.
    assert memory.of("6:0") == set()


def test_it_needs_something_to_point_at():
    own = "when this creature enters,"
    turn = "at the beginning of combat on your turn,"
    other = "whenever another creature you control dies,"
    grow = "put a +1/+1 counter on it."

    # The creature itself, when the lead names it and nothing else.
    assert not listed.dangling(own, grow)
    assert listed.dangling(turn, grow)
    assert listed.dangling(other, grow)
    assert listed.dangling("whenever this creature blocks a creature,", grow)
    # A noun earlier in the clause.
    assert not listed.dangling(turn, "target creature gets +1/+0. it gains haste.")
    assert not listed.dangling(turn, "you gain 1 life.")


def test_strict_composing_drops_a_clause_whose_it_points_at_nothing():
    attack = "whenever this creature attacks, put a +1/+1 counter on it."
    rows = [printed(f"{attack}\n{GROW}", group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    loose = "Whenever you gain life, put a +1/+1 counter on it."

    assert loose in {p.text for p in listed.composed(kept, kept, found)}
    assert loose not in {p.text for p in listed.composed(kept, kept, found, True)}


def test_a_defined_artifact_token_is_masked_only_where_it_is_created():
    made = "when this creature enters, create a treasure token."
    spent = "sacrifice a food: draw a card."

    assert listed.masked_wide(made) == "when this creature enters, create a made token."
    assert listed.masked_wide("create two tapped clue tokens.") == (
        "create two tapped made tokens."
    )
    assert listed.masked_wide(spent) == spent
    rows = [printed(made, group) for group in ("AAA", "BBB", "CCC")]
    found = list(listed.collect(rows))
    assert bank.portable(found, {"treasure"}, True, listed.masked)[0] == []
    kept, _ = bank.portable(found, {"treasure"}, True, listed.masked_wide)
    assert {p.text for p in kept} == {
        "When this creature enters, create a Treasure token."
    }


def test_backing_off_writes_the_part_a_kept_paragraph_does():
    both = (
        "whenever you gain life, put a +1/+1 counter on this creature. it gains"
        " menace until end of turn."
    )
    rows = [printed(f"{both}\n{GROW}", group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    only = [p for p in kept if "menace" not in p.text]
    text = "When this creature enters, put a +1/+1 counter on this creature."
    grown = "Whenever you gain life, put a +1/+1 counter on this creature."

    plain = listed.Listed(found, only)
    wide = listed.Listed(found, only, back_off=True)
    seen = {m: set() for m in ("plain", "wide")}
    for i in range(40):
        seen["plain"].add(
            plain.rewrite(card(), card(text=text), f"7:{i}")["oracle_text"]
        )
        seen["wide"].add(wide.rewrite(card(), card(text=text), f"7:{i}")["oracle_text"])

    assert seen["plain"] == {text, grown}
    assert seen["wide"] == {grown}
    assert wide.status["counters: wrote a part of it"] > 5
    assert wide.status["counters: no kept paragraph does it"] == 0


def test_a_trigger_at_a_step_needs_no_limit_of_once_a_turn():
    limit = "put a +1/+1 counter on this creature. this ability triggers only once each turn."

    assert listed.twice("at the beginning of your upkeep,", limit)
    assert not listed.twice("whenever you gain life,", limit)
    assert not listed.twice("at the beginning of your upkeep,", "you gain 1 life.")


def test_a_trigger_must_not_set_itself_off():
    token = "create a 1/1 white soldier creature token."
    thopter = "create a 1/1 colorless thopter artifact creature token with flying."

    assert listed.feeds("whenever you gain life,", "you gain 1 life.")
    assert listed.feeds("whenever you gain life,", "scry 1 and you gain 2 life.")
    assert listed.feeds("whenever another creature you control enters,", token)
    assert listed.feeds("whenever an artifact you control enters,", thopter)
    assert listed.feeds(
        "whenever an artifact you control enters,", "create a treasure token."
    )
    # Its own entry happens once, and a counter is not a gain of life.
    assert not listed.feeds("when this creature enters,", token)
    assert not listed.feeds("whenever you gain life,", "put a +1/+1 counter on it.")
    assert not listed.feeds(
        "whenever you draw your second card each turn,", "draw a card."
    )


def test_strict_composing_drops_a_trigger_that_sets_itself_off():
    cast = "whenever you cast a noncreature spell, you gain 1 life."
    rows = [printed(f"{GROW}\n{cast}", group) for group in ("AAA", "BBB", "CCC")]
    found, kept = collected(rows)
    loop = "Whenever you gain life, you gain 1 life."

    assert loop in {p.text for p in listed.composed(kept, kept, found)}
    assert loop not in {p.text for p in listed.composed(kept, kept, found, True)}


def test_strict_composing_keeps_an_event_clause_off_a_step_of_every_turn():
    upkeep = "at the beginning of your upkeep, scry 1."
    cast = "whenever you cast a noncreature spell, scry 2."
    rows = [
        printed(f"{upkeep}\n{cast}\n{GROW}", group) for group in ("AAA", "BBB", "CCC")
    ]
    found, kept = collected(rows)
    free = "At the beginning of your upkeep, scry 2."

    assert listed.side("at the beginning of your upkeep,", "each turn") == "step"
    assert listed.side("whenever you gain life,", "event") == "event"
    assert listed.side("when this creature dies,", "dies") == "once"
    assert free in {p.text for p in listed.composed(kept, kept, found)}
    strict = {p.text for p in listed.composed(kept, kept, found, True)}
    assert free not in strict
    assert "Whenever you gain life, scry 2." in strict


def test_a_dead_creature_does_not_fight_or_grow():
    dies = "when this creature dies,"

    assert listed.gone(dies, "you may have it fight target creature you don't control.")
    assert listed.gone(dies, "put a +1/+1 counter on this creature.")
    assert not listed.gone(dies, "it deals 2 damage to any target.")
    assert not listed.gone(dies, "put a +1/+1 counter on target creature.")
    assert not listed.gone("when this creature enters,", "put a +1/+1 counter on it.")
