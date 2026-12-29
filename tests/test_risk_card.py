import unittest
from unittest.mock import Mock, patch

import game_state
from card_catalog import MARKET_CARD_TURNS
from gameplay_deck import setup_starting_deck_and_hand
from gameplay_turn import calculate_price_card_prices
from tests import test_red_card_effects


class RiskTests(unittest.TestCase):
    def test_shop(self):
        self.assertEqual(game_state.SHOP_CARD_COSTS[25], 4)
        with patch.object(game_state, "shop_deck_cards", []), patch.object(
            game_state, "get_rare_card_pool_chance", side_effect=lambda chance: chance
        ), patch.object(game_state, "build_gold_cards_pool", return_value=[]):
            with patch("game_state.random.randint", return_value=20):
                self.assertNotIn(25, game_state.build_shop_card_offer_pool(7))
                self.assertIn(25, game_state.build_shop_card_offer_pool(8))
            with patch("game_state.random.randint", return_value=21):
                self.assertNotIn(25, game_state.build_shop_card_offer_pool(8))
            self.assertIsNone(game_state.add_shop_card_to_level(7, 25))
            self.assertEqual(game_state.add_shop_card_to_level(8, 25), 25)
            self.assertNotIn(25, game_state.build_all_available_shop_cards(8))

    def test_hand_and_turns(self):
        deck, hand = setup_starting_deck_and_hand(8, 1, {}, shop_deck_cards=[25])
        self.assertEqual(hand, [25])
        self.assertNotIn(25, deck)
        page = test_red_card_effects.RedCardEffectTests._page()
        page.level_number = 8
        for day in range(1, 5):
            page.Day = day
            for market in range(3):
                self.assertEqual(page._can_play_dragged_hand_card_on_market(25, market), day <= 3)

    def test_resolves_once_on_market(self):
        page = test_red_card_effects.RedCardEffectTests._page()
        page.Aprice, page.BPrice, page.CPrice = 8, 12, 16
        page.market_cards = {0: {}, 1: {0: 25}, 2: {}}
        page.market_card_turns = {0: {}, 1: {0: MARKET_CARD_TURNS[25]}, 2: {}}
        page.card_actions = {}
        page.card_processing_delay = 0
        page._begin_effect_finalize_or_wait = Mock()
        page._start_card_jump_animation = Mock()
        page._queue_price_cards()
        with patch("gameplay_turn.random.randint", return_value=80):
            page.update_price_card_processing()
        self.assertEqual(page.BPrice, 24)
        page._queue_price_cards()
        self.assertIsNone(page.current_card_processing)

    def test_resolution(self):
        for roll, expected in ((80, 24), (81, 6)):
            with patch("gameplay_turn.random.randint", return_value=roll):
                self.assertEqual(calculate_price_card_prices((8, 12, 16), 1, 25, 0),
                                 (8, expected, 16))
