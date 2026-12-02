import unittest
from types import SimpleNamespace
from unittest import mock

import game_state
from boss_logic import apply_boss_functionality, apply_boss_reward
from game_data import load_boss_rewards
from gameplay_deck import build_initial_deck
from gameplay_page import GameplayPage
from gameplay_price_helpers import BASE_MARKET_PROBABILITIES, build_market_probabilities


class MorseBossTests(unittest.TestCase):
    def test_shareholders_accumulate_from_regular_and_boss_round_starts(self):
        entry = load_boss_rewards()[18]
        page = SimpleNamespace(level_number=7, defeated_count=0, is_boss_fight=False)
        with mock.patch.multiple(game_state, earned_reward_cards={}, morse_shareholder_rounds=set()):
            original = build_initial_deck(7, {}).count(100)
            for round_num in range(1, 4):
                page.round_num = round_num
                apply_boss_functionality(entry["Functionalities"], page)
                apply_boss_functionality(entry["Functionalities"], page)
                self.assertEqual(build_initial_deck(7, game_state.earned_reward_cards).count(100),
                                 original + round_num)
            page.round_num = 4
            apply_boss_functionality(entry["Functionalities"], page)
            self.assertEqual(game_state.earned_reward_cards[7], [100] * 3)
            page.round_num = None
            page.is_boss_fight = True
            page._initial_saved_state = {}
            apply_boss_functionality(entry["Functionalities"], page)
            self.assertEqual(game_state.earned_reward_cards[7], [100] * 3)
            page._initial_saved_state = None
            apply_boss_functionality(entry["Functionalities"], page)
            apply_boss_functionality(entry["Functionalities"], page)
            self.assertEqual(game_state.earned_reward_cards[7], [100] * 4)
            self.assertEqual(build_initial_deck(7, game_state.earned_reward_cards).count(100),
                             original + 4)

    def test_reward_discounts_shop_prices_and_rounds_to_half(self):
        entry = load_boss_rewards()[18]
        page = GameplayPage.__new__(GameplayPage)
        with mock.patch.multiple(game_state, morse_shop_discount_active=False,
                                 bill_of_exchange_offer_bought=False):
            apply_boss_reward(entry["Reward"], page)
            self.assertEqual(game_state.get_effective_shop_discount_percent(), 20)
            self.assertEqual(game_state.get_discounted_shop_price(3), 2.5)
            self.assertEqual(game_state.get_discounted_shop_price(5), 4)
            probabilities = build_market_probabilities(base_probabilities=page._base_market_odds())
            self.assertEqual(probabilities, BASE_MARKET_PROBABILITIES)
