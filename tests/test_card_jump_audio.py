import os
import unittest
from unittest import mock

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

from gameplay_page import GameplayPage


class CardJumpAudioTests(unittest.TestCase):
    def setUp(self):
        self.page = GameplayPage.__new__(GameplayPage)
        self.page.side_cards_top = [112]
        self.page.active_lifecycle_card_order = []
        self.page.active_silver_cards = [211]
        self.page.active_black_cards = []
        self.page.active_gold_cards = [416]
        self.page.side_card_jump_animations = {}
        self.page.lifecycle_card_jump_animations = {}
        self.page.card_jump_animations = {0: {}}
        self.page.market_cards = {0: {0: 11}}
        self.page.red_card_jump_sound = mock.Mock()
        self.page.gold_card_jump_sound = mock.Mock()

    def test_red_and_gold_jumps_have_distinct_sounds_and_silver_stays_silent(self):
        page = self.page
        page._start_card_jump_animation(page.side_card_jump_animations, 0)
        page._start_card_jump_animation(page.lifecycle_card_jump_animations, 0)
        page._start_card_jump_animation(page.lifecycle_card_jump_animations, 1)
        page.red_card_jump_sound.play.assert_called_once_with()
        page.gold_card_jump_sound.play.assert_called_once_with()

    def test_insider_and_spoofing_sound_on_activation_after_silent_reminder(self):
        page = self.page
        page.active_silver_cards = []
        page.insider_c_growth_turns_remaining = 2
        for card, day in ((405, 1), (405, 2), (411, 4), (412, 4), (412, 8)):
            with self.subTest(card=card, day=day):
                page.active_gold_cards = [card]
                page.lifecycle_reminder_days_started = set()
                page.lifecycle_card_shake_animations = {}
                page.gold_card_jump_sound.reset_mock()
                self.assertEqual(page._start_lifecycle_turn_reminder(day, now=0), [0])
                page.gold_card_jump_sound.play.assert_not_called()
                page._start_card_jump_animation(page.lifecycle_card_jump_animations, 0)
                page.gold_card_jump_sound.play.assert_called_once_with()

    def test_existing_bankruptcy_and_price_audio_is_not_doubled(self):
        page = self.page
        for card in (113, 114, 115, 117):
            page.side_cards_top = [card]
            page._start_card_jump_animation(page.side_card_jump_animations, 0)
        page.active_silver_cards = []
        for card in (409, 415, 420, 432):
            page.active_gold_cards = [card]
            page._start_card_jump_animation(page.lifecycle_card_jump_animations, 0)
        page._start_card_jump_animation(page.card_jump_animations[0], 0)
        page.red_card_jump_sound.play.assert_not_called()
        page.gold_card_jump_sound.play.assert_not_called()

    def test_liquidation_keeps_cash_register_without_coin_audio(self):
        page = self.page
        page.side_cards_top = [110]
        page.active_gold_cards = [407, 441, 445, 446]
        page._start_rebate_card_jump_animations()
        with mock.patch('gameplay_page.pygame.time.get_ticks', return_value=10**9):
            page.update_side_card_jump_animations()
        page.red_card_jump_sound.play.assert_not_called()
        page.gold_card_jump_sound.play.assert_not_called()

    def test_delayed_jump_plays_once_when_it_starts(self):
        page = self.page
        with mock.patch('gameplay_page.pygame.time.get_ticks', return_value=1000):
            page._start_card_jump_animation(page.side_card_jump_animations, 0, delay_ms=500)
        with mock.patch('gameplay_page.pygame.time.get_ticks', return_value=1499):
            page.update_side_card_jump_animations()
        page.red_card_jump_sound.play.assert_not_called()
        with mock.patch('gameplay_page.pygame.time.get_ticks', return_value=1500):
            page.update_side_card_jump_animations()
            page.update_side_card_jump_animations()
        page.red_card_jump_sound.play.assert_called_once_with()
