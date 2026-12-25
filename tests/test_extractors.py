import numpy as np
import pytest

from utils import test_processing
from utils.feature_extraction_utils import (
    extract_cycling_cost,
    extract_draw_count,
    extract_structure_features,
    extract_token_count,
    extract_ward_cost,
    parse_mana_cost_cmc,
    strip_reminder_text,
)


class TestTextCleaningAndManaParsing:
    def test_strip_reminder_text(self):
        text = "Flying (This creature can't be blocked except by creatures with flying or reach.)"
        assert strip_reminder_text(text) == "Flying"
        assert strip_reminder_text(None) == ""
        assert strip_reminder_text(np.nan) == ""

    @pytest.mark.parametrize(
        "mana_cost,expected",
        [
            ("{2}{U}", 3),
            ("{W}{W}{B}", 3),
            ("{X}{G}{G}", 2),
            ("{2/W}{R}", 3),
            ("{W/U}{B/P}", 2),
            ("{0}", 0),
            ("", 0),
            (None, 0),
        ],
    )
    def test_parse_mana_cost_cmc(self, mana_cost, expected):
        assert parse_mana_cost_cmc(mana_cost) == expected


class TestNumericalKeywordExtractors:
    def test_extract_ward_cost_single_and_multi_symbol(self):
        assert extract_ward_cost("Ward {2}") == (2, 0)
        assert extract_ward_cost("Ward {1}{W}") == (2, 0)
        assert extract_ward_cost("Ward {U}{U}") == (2, 0)
        assert extract_ward_cost("Ward—Pay 3 life.") == (0, 1)
        assert extract_ward_cost("Flying") == (0, 0)

    def test_extract_cycling_cost_single_and_multi_symbol(self):
        assert extract_cycling_cost("Cycling {2}") == 2
        assert extract_cycling_cost("Cycling {1}{R}") == 2
        assert extract_cycling_cost("Plainscycling {2}") == 2
        assert extract_cycling_cost("Flying") == 0
        assert extract_cycling_cost(None) == 0


class TestAbilityAndStructureExtractors:
    def test_draw_count_words_and_digits(self):
        assert extract_draw_count("When this creature enters, draw a card.") == 1
        assert extract_draw_count("Draw two cards, then discard a card.") == 2
        assert extract_draw_count("Target player draws 3 cards.") == 3
        assert extract_draw_count("Cycling {2} (Discard this card: Draw a card.)") == 0

    def test_token_count_words_and_digits(self):
        assert extract_token_count("Create a 1/1 white Soldier creature token.") == 1
        assert extract_token_count("Create two 2/2 black Zombie creature tokens.") == 2
        assert extract_token_count("Create 3 Treasure tokens.") == 3
        assert extract_token_count("Flying") == 0

    def test_modern_bloomburrow_etb_detected(self):
        text = "When this creature enters, draw a card."
        feats = extract_structure_features(text)
        assert feats["has_etb"] == 1
        assert feats["etb_ct"] == 1
        assert feats["has_triggered"] == 0
        assert extract_draw_count(text) == 1

    def test_legacy_etb_detected(self):
        text = "When Mulldrifter enters the battlefield, draw two cards."
        feats = extract_structure_features(text)
        assert feats["has_etb"] == 1
        assert feats["etb_ct"] == 1
        assert feats["has_triggered"] == 0
        assert extract_draw_count(text) == 2

    def test_at_word_in_prose_is_not_trigger(self):
        feats = extract_structure_features("Look at the top three cards of your library.")
        assert feats["has_triggered"] == 0
        assert feats["triggered_ct"] == 0

    def test_at_the_beginning_is_trigger(self):
        feats = extract_structure_features("At the beginning of your upkeep, scry 1.")
        assert feats["has_triggered"] == 1
        assert feats["triggered_ct"] == 1

    def test_attack_trigger_and_token_creation(self):
        text = "Whenever this creature attacks, create two 1/1 red Goblin creature tokens."
        feats = extract_structure_features(text)
        assert feats["has_triggered"] == 1
        assert feats["triggered_ct"] == 1
        assert extract_token_count(text) == 2

    def test_activated_ability_detected(self):
        feats = extract_structure_features("{2}{G}, {T}: Put a +1/+1 counter on target creature.")
        assert feats["has_activated"] == 1
        assert feats["activated_ct"] == 1

    def test_reminder_text_does_not_trigger_features(self):
        feats = extract_structure_features(
            "Backup 1 (When this creature enters, put a +1/+1 counter on target creature.)"
        )
        assert feats["has_etb"] == 0
        assert feats["has_triggered"] == 0

    def test_legacy_module_reexports_fixed_extractors(self):
        assert test_processing.extract_structure_features is extract_structure_features
        assert test_processing.extract_ward_cost is extract_ward_cost
