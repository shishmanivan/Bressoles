import unittest
from unittest.mock import patch
import game_state
import profile_manager
from gameplay_page import GameplayPage
from shop_page import ShopPage


class SwapTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(profile_manager.apply_profile_to_game_state,
                        {"progress": profile_manager._capture_progress()})
        game_state.swap_ready = False

    def test_purchase_and_resume(self):
        shop = ShopPage.__new__(ShopPage)
        shop.offers = [dict(kind="special", special_id="swap", cost=2)]
        shop.sold_offer_indexes = set()
        game_state.napoleondors = 3
        shop.level_number = 6
        shop._buy_offer(0)
        self.assertFalse(game_state.swap_ready)
        shop.level_number = 7
        shop._buy_offer(0)
        self.assertEqual(game_state.napoleondors, 1)
        progress = profile_manager._capture_progress()
        game_state.clear_swap()
        profile_manager.apply_profile_to_game_state({"progress": progress})
        self.assertTrue(game_state.swap_ready)
        self.assertFalse(game_state.is_swap_available(7))

    def test_same_count_and_single_use(self):
        for count in (4, 7):
            page = GameplayPage.__new__(GameplayPage)
            page.level_number = 7
            page.hand_cards = list(range(101, 101+count)) + [None]*(7-count)
            page.deck = [201, 202]
            game_state.swap_ready = True
            with patch.object(page, "_save_active_game") as save, patch.object(page, "_newspaper_event"), patch("gameplay_page.random.shuffle") as shuffle:
                page._swap_hand()
                page._swap_hand()
                save.assert_called_once()
                shuffle.assert_called_once()
            self.assertEqual(page.hand_cards[:2], [201, 202])
            self.assertEqual(page.hand_cards.count(None), 7-count)
            self.assertCountEqual(page.deck + page.hand_cards[:count], [201, 202, *range(101, 101+count)])
            self.assertTrue(game_state.is_swap_available(7))

    def test_shop_and_screening_exclude_unspent_swap(self):
        with patch("game_state.random.randint", return_value=1):
            for level, ready, expected in ((6, False, False), (7, False, True),
                                           (7, True, False), (8, True, False), (8, False, True)):
                game_state.swap_ready = ready
                self.assertEqual("swap" in game_state.build_shop_special_offer_pool(level, 100), expected)
                self.assertEqual("swap" in game_state._available_screening_offer_ids(level), expected)
