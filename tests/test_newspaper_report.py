import json
import os
from pathlib import Path
from string import Formatter
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import pygame
import game_state
from gameplay_page import GameplayPage
from localization import SUPPORTED_LANGUAGES, get_language, set_language
from newspaper_report import articles, catalog, text, wrap_lines, summarize_round_rolls


def make_page():
    page = GameplayPage.__new__(GameplayPage)
    page.screen = pygame.Surface((1680, 1050))
    page.level_number, page.round_num, page.Day = 3, 2, 1
    page.Money, page.Aprice, page.BPrice, page.CPrice = 125, 12, 20, 27
    page.newspaper_opening = {'coins': 10, 'prices': [10, 20, 30]}
    page.newspaper_events = []
    page.win_lose_state, page.result_report_stage = 'win', 'newspaper'
    page.finance_report_entries = [{'source': 'victory_reward', 'label': 'Награда за победу', 'amount': 7}]
    page.last_earned_cards = [11, 15]
    page.frugality_bonus_turns = 0
    page.is_final_boss = False
    page.blocked_reward_cards = []
    page._save_active_game = Mock()
    page._play_result_report_rustle = Mock()
    return page


class NewspaperTests(unittest.TestCase):
    def test_bottom_reports_decelerate_and_restart_on_reopening(self):
        for stage, size in (('finance', (600, 800)), ('card_report', (600, 800)),
                            ('market_report', (1200, 700))):
            with self.subTest(stage=stage):
                page = make_page()
                page.result_report_stage = stage
                setattr(page, stage + '_image', pygame.Surface(size))
                # Finance uses a different asset attribute from its stage name.
                page.finance_report_image = pygame.Surface(size)
                page.finance_stamp_state = 'idle'
                page.finance_stamp_started_at = 0
                page.finance_report_y = 1080.0
                page._winlose_last_tick = 0
                positions = [page.finance_report_y]
                for now in range(40, 401, 40):
                    with patch('gameplay_page.pygame.time.get_ticks', return_value=now):
                        page.update_win_lose_animation()
                    positions.append(page.finance_report_y)
                distances = [a - b for a, b in zip(positions, positions[1:])]
                self.assertTrue(all(a > b for a, b in zip(distances[:6], distances[1:7])))
                self.assertEqual(page.finance_report_y, (1050 - size[1]) // 2)
                page.finance_report_y = 1080.0
                with patch('gameplay_page.pygame.time.get_ticks', return_value=440):
                    page.update_win_lose_animation()
                self.assertAlmostEqual(page.finance_report_y, positions[1])

    def test_market_table_is_reused_during_slide_and_refreshes_on_selection(self):
        page = make_page()
        rect = pygame.Rect(200, 100, 1200, 700)
        with patch.object(page, '_render_market_report_rows',
                          wraps=page._render_market_report_rows) as render:
            page._draw_market_report_rows(rect.move(0, 600))
            page._draw_market_report_rows(rect.move(0, 300))
            page._draw_market_report_rows(rect)
            self.assertEqual(render.call_count, 1)
            page.market_report_selection = 'invested'
            page._draw_market_report_rows(rect)
            self.assertEqual(render.call_count, 2)
            page.market_report_scope = 'other'
            page._draw_market_report_rows(rect)
            self.assertEqual(render.call_count, 3)

    def test_level_one_replaces_finance_with_trade_chronicle(self):
        page = make_page()
        page.level_number = 1
        page._newspaper_event('trade', stock='B', action='buy', quantity=3, price=4, cash=8)
        columns = page._newspaper_columns()
        self.assertEqual([name for name, _ in columns], ['cards', 'market', 'game_report'])
        self.assertIn('12', ' '.join(columns[2][1]))
        buttons = page._newspaper_button_layout()
        self.assertNotIn('finance', buttons)
        self.assertLess(buttons['card_report'].centerx, buttons['market_report'].centerx)
        self.assertEqual(buttons['continue'].centerx, buttons['market_report'].centerx)
        page.win_lose_state = 'lose'
        page.last_earned_cards = []
        self.assertEqual(set(page._newspaper_button_layout()), {'market_report', 'continue'})
        page._draw_newspaper()

    def test_red_exhaustion_notice_is_localized_and_only_shown_for_missing_reward(self):
        from asset_loaders import find_font_path_or_exit

        page = make_page()
        page.font_path = find_font_path_or_exit()
        page.is_boss_fight = False
        page.mouse_pos = lambda: (-1, -1)
        page._load_winlose_card = Mock(return_value=None)
        page._get_text = lambda key, default=None: default or key
        expected = {
            'RU': 'Вы уже получили все красные карты колоды.',
            'ENG': 'You have already received all the red cards in the deck.',
            'DE': 'Du hast bereits alle roten Karten des Decks erhalten.',
            'HU': 'Már megkaptad a pakli összes piros kártyáját.',
            'FR': 'Vous avez déjà reçu toutes les cartes rouges du paquet.',
        }
        for language in SUPPORTED_LANGUAGES:
            set_language(language)
            for rewards in ([], [124, 201]):
                page.last_earned_cards = rewards
                page.red_reward_exhausted = False
                self.assertIsNone(page._get_red_reward_exhaustion_notice())
                self.assertNotIn(expected[language], articles(page)[1])
                page.red_reward_exhausted = True
                self.assertEqual(page._get_red_reward_exhaustion_notice(), expected[language])
                self.assertEqual(articles(page)[1].count(expected[language]), 1)
                with patch.object(page, '_draw_card_report_bonus_items', wraps=page._draw_card_report_bonus_items) as draw:
                    page._draw_card_report_rows(pygame.Rect(300, 40, 800, 900))
                self.assertIn(expected[language], draw.call_args.args[1])

    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        language = get_language()
        self.addCleanup(set_language, language)
        set_language('RU')

    def test_turn_journal_is_factual_idempotent_and_json_serializable(self):
        page = make_page()
        with patch.object(game_state, 'napoleondors', 13):
            page._capture_newspaper_turn()
            page._capture_newspaper_turn()
            self.assertEqual(len(page.newspaper_events), 1)
            event = page.newspaper_events[0]
            self.assertEqual(event['change'], 3)
            self.assertEqual(event['before_prices'], [10, 20, 30])
            page.Money = 140
            page._capture_newspaper_turn(final=True)
            self.assertEqual(event['cash'], 140)
            self.assertEqual(len(page.newspaper_events), 1)
            finance, cards, market = articles(page)
        self.assertIn('140', ' '.join(finance))
        self.assertIn('повысилась с 10 до 12', ' '.join(market))
        self.assertIn('не изменилась', ' '.join(market))
        self.assertIn('снизилась с 30 до 27', ' '.join(market))
        self.assertIn('раунда 2', ' '.join(cards))
        self.assertEqual(json.loads(json.dumps(page.newspaper_events)), page.newspaper_events)

    def test_roll_journal_preserves_sample_without_random_calls(self):
        page = make_page()
        roll = dict(market=0, outcome='rise', random_value=24.5,
                    probabilities=dict(rise=30, fall=30, flat=40))
        with patch('random.random', side_effect=AssertionError('Reports cannot reroll')):
            page._newspaper_event('roll', **roll)
            roll['probabilities']['rise'] = 99
            value = ' '.join(articles(page, detailed=True)[2])
        self.assertIn('24.5', value)
        self.assertIn('30%', value)
        self.assertNotIn('99%', value)

    def test_income_article_uses_actual_source_deltas_not_carried_income(self):
        page = make_page()
        page.newspaper_opening['income_sources'] = {'sideway': 5}
        income = [{'source': 'sideway', 'amount': 8}]
        with patch.object(game_state, 'pending_finance_report_entries', income):
            page._capture_newspaper_turn()
            self.assertEqual(page.newspaper_events[-1]['income'], [{'source': 'sideway', 'amount': 3}])
            page.Day = 2
            income[0]['amount'] = 12
            page._capture_newspaper_turn()
            self.assertEqual(page.newspaper_events[-1]['income'], [{'source': 'sideway', 'amount': 4}])
            prose = ' '.join(articles(page)[0])
        self.assertIn('На ходу 1 игрок получил 3 наполеондоров благодаря Sideway.', prose)
        self.assertIn('На ходу 2 игрок получил 4 наполеондоров благодаря Sideway.', prose)

    def test_each_detail_button_opens_and_back_returns_for_both_results(self):
        page = make_page()
        page.finance_report_image = pygame.Surface((600, 800))
        page.card_report_image = page.finance_report_image
        for outcome in ('win', 'lose'):
            page.win_lose_state = outcome
            targets = ('finance', 'card_report', 'market_report') if outcome == 'win' else ('card_report', 'market_report')
            self.assertEqual(set(page._newspaper_button_layout()), {*targets, 'continue'})
            for target in targets:
                page.result_report_stage = 'newspaper'
                page.newspaper_y = 12
                page.newspaper_closing = False
                page.finance_stamp_state = 'idle'
                event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                           pos=page._newspaper_button_layout()[target].center)
                self.assertIsNone(page._handle_newspaper_input(event))
                self.assertEqual(page.result_report_stage, target)
                self.assertGreater(page.finance_report_y, page.screen.get_height())
                page.finance_report_y = (page.screen.get_height()-page.finance_report_image.get_height())//2
                page.finance_stamp_rect = pygame.Rect(900, 800, 100, 50)
                close = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=page.finance_stamp_rect.center)
                page._handle_newspaper_input(close)
                self.assertEqual(page.finance_stamp_state, 'pressing')
                page.finance_stamp_state = 'closing'
                page.finance_report_y = -page.finance_report_image.get_height()-30
                page.update_win_lose_animation()
                self.assertEqual(page.result_report_stage, 'newspaper')
                self.assertEqual(page.newspaper_y, 12)
            finish = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                       pos=page._newspaper_button_layout()['continue'].center)
            self.assertIsNone(page._handle_newspaper_input(finish))
            self.assertEqual(page.finance_stamp_state, 'pressing')
            self.assertFalse(page.newspaper_closing)
            for phase, elapsed in [('pressing', 180), ('flying', 310), ('stamped', 370)]:
                page.finance_stamp_state = phase
                page.finance_stamp_started_at = 1000-elapsed
                with patch('newspaper_report.pygame.time.get_ticks', return_value=1000):
                    page._update_newspaper_animation(0)
            self.assertTrue(page.newspaper_closing)
            page._update_newspaper_animation(1)
            self.assertEqual(page.result_transition_ready, 'round_select' if outcome == 'win' else 'level_select')

    def test_details_are_drawn_over_stationary_newspaper_and_stamp_sits_above_button(self):
        page = make_page()
        page.newspaper_y = 12
        calls = Mock()
        page._draw_newspaper = calls.newspaper
        page._draw_newspaper_detail = calls.detail
        for stage in ('finance', 'card_report', 'market_report'):
            page.result_report_stage = stage
            calls.reset_mock()
            page._draw_gameplay_overlays()
            self.assertEqual(calls.mock_calls, [unittest.mock.call.newspaper(active=False),
                                               unittest.mock.call.detail()])
            self.assertEqual(page.newspaper_y, 12)
        buttons = page._newspaper_button_layout()
        self.assertLess(buttons['continue'].bottom, buttons['market_report'].top)
        self.assertEqual(buttons['continue'].centerx, buttons['market_report'].centerx)

    def test_newspaper_and_details_use_the_same_stamp_size_during_flight(self):
        display_was_initialized = pygame.display.get_init()
        if not display_was_initialized:
            self.addCleanup(pygame.display.quit)
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((1, 1))

        page = make_page()
        page.approve_stamp_rotated = pygame.Surface((240, 120), pygame.SRCALPHA)
        page.stamp_on_paper_image = pygame.Surface((205, 123), pygame.SRCALPHA)
        page.finance_report_image = pygame.Surface((600, 800))
        page.card_report_image = page.finance_report_image
        page.market_report_image = pygame.Surface((1200, 800))
        page.finance_report_y = 125
        page.newspaper_y = 12
        page._newspaper_button = Mock()
        for report in ('finance', 'card', 'market'):
            setattr(page, f'_draw_{report}_report_rows', Mock())

        for outcome in ('win', 'lose'):
            page.win_lose_state = outcome
            rect = page._newspaper_target_rect()
            page._newspaper_surface_cache = (
                (get_language(), rect.size, outcome, page.level_number), pygame.Surface(rect.size),
            )
            for phase, elapsed in (('idle', 0), ('pressing', 85), ('flying', 150)):
                page.finance_stamp_state = phase
                page.finance_stamp_started_at = 1000
                with patch('pygame.time.get_ticks', return_value=1000 + elapsed):
                    page.result_report_stage = 'newspaper'
                    page._draw_newspaper()
                    newspaper_size = page.finance_stamp_rect.size
                    for stage in ('finance', 'card_report', 'market_report'):
                        with self.subTest(outcome=outcome, phase=phase, stage=stage):
                            page.result_report_stage = stage
                            page._draw_newspaper_detail()
                            self.assertEqual(page.finance_stamp_rect.size, newspaper_size)

    def test_newspaper_enters_from_above_and_ignores_clicks_during_slide(self):
        page = make_page()
        page._start_newspaper_entrance()
        first = page.newspaper_y
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=page._newspaper_button_layout()['continue'].center)
        page._handle_newspaper_input(event)
        self.assertFalse(page.newspaper_closing)
        page._update_newspaper_animation(.1)
        self.assertGreater(page.newspaper_y, first)
        self.assertLess(page.newspaper_y, 12)
        page._update_newspaper_animation(1)
        self.assertEqual(page.newspaper_y, 12)

    def test_newspaper_entrance_decelerates_and_is_frame_rate_independent(self):
        page = make_page()
        page._start_newspaper_entrance()
        positions = [page.newspaper_y]
        for _ in range(5):
            page._update_newspaper_animation(.1)
            positions.append(page.newspaper_y)
        distances = [b - a for a, b in zip(positions, positions[1:])]
        self.assertTrue(all(distance > 0 for distance in distances))
        self.assertTrue(all(a > b for a, b in zip(distances, distances[1:])))
        other = make_page()
        other._start_newspaper_entrance()
        for _ in range(50):
            other._update_newspaper_animation(.01)
        self.assertAlmostEqual(page.newspaper_y, other.newspaper_y)
        page._update_newspaper_animation(1)
        self.assertEqual(page.newspaper_y, page._newspaper_target_rect().top)
        page._start_newspaper_entrance()
        page._update_newspaper_animation(.1)
        self.assertAlmostEqual(page.newspaper_y, positions[1])

    def test_boss_victory_auto_opens_card_reward_report_after_newspaper(self):
        page = make_page()
        page.is_boss_fight = True
        page.card_report_image = pygame.Surface((500, 700))
        page.finance_report_y = page.screen.get_height() + 30
        page.finance_stamp_state = 'idle'
        page._save_active_game = Mock()
        page._play_result_report_rustle = Mock()
        page._start_newspaper_entrance()
        page.newspaper_y = page._newspaper_target_rect().top
        page.newspaper_reward_report_started_at = pygame.time.get_ticks() - 500
        page._update_newspaper_animation(0)
        self.assertEqual(page.result_report_stage, 'card_report')
        self.assertTrue(page.newspaper_reward_report_auto_opened)
        page._update_newspaper_animation(0)
        page._update_newspaper_animation(0)
        self.assertEqual(page._save_active_game.call_count, 1)

    def test_regular_victory_does_not_auto_open_reward_report(self):
        page = make_page()
        page.card_report_image = pygame.Surface((500, 700))
        page._start_newspaper_entrance()
        page.newspaper_y = page._newspaper_target_rect().top
        page.newspaper_reward_report_started_at = pygame.time.get_ticks() - 500
        page._update_newspaper_animation(0)
        self.assertEqual(page.result_report_stage, 'newspaper')

    def test_expected_percent_averages_the_probabilities_at_each_roll(self):
        page = make_page()
        page._newspaper_event('roll', market=0, outcome='rise', random_value=10,
                              probabilities=dict(rise=20, fall=30, flat=50))
        page._newspaper_event('roll', market=0, outcome='fall', random_value=90,
                              probabilities=dict(rise=80, fall=10, flat=10))
        summary = summarize_round_rolls(page.newspaper_events)
        self.assertEqual(summary['A']['rolls'], 2)
        self.assertEqual(summary['A']['outcomes']['rise'],
                         {'count': 1, 'expected_count': 1, 'actual_percent': 50, 'expected_percent': 50})
        self.assertAlmostEqual(summary['A']['outcomes']['fall']['expected_count'], .4)
        self.assertAlmostEqual(summary['A']['outcomes']['flat']['expected_count'], .6)
        self.assertAlmostEqual(sum(item['expected_count'] for item in summary['A']['outcomes'].values()), 2)
        self.assertEqual(summary['A']['outcomes']['fall']['expected_percent'], 20)
        self.assertEqual(summary['A']['outcomes']['flat']['expected_percent'], 30)
        self.assertEqual(summary['B']['rolls'], 0)
        self.assertIsNone(summary['B']['outcomes']['rise']['actual_percent'])
        self.assertIsNone(summary['B']['outcomes']['rise']['expected_percent'])

    def test_invested_filter_uses_holdings_for_each_roll_in_all_three_periods(self):
        from copy import deepcopy
        page = make_page()
        with patch.object(game_state, 'boss_progress', {}):
            for quantities, outcome, probability in (((1, 0, 2), 'rise', 80), ((0, 3, 0), 'fall', 20)):
                rolls = [dict(market=m, outcome=outcome,
                              probabilities=dict(rise=probability, fall=100-probability, flat=0))
                         for m in range(3)]
                page._record_run_market_rolls(rolls, quantities)
                for roll in rolls:
                    page._newspaper_event('roll', invested=quantities[roll['market']] > 0, **roll)
            page._lifetime_market_report_stats = deepcopy(page.run_market_roll_stats)
            for period in ('round', 'run', 'lifetime'):
                page.market_report_scope = period
                page.market_report_selection = 'all'
                self.assertEqual([s['rolls'] for s in page._market_report_summary().values()], [2, 2, 2])
                page.market_report_selection = 'invested'
                summary = page._market_report_summary()
                self.assertEqual([s['rolls'] for s in summary.values()], [1, 1, 1])
                self.assertEqual(summary['A']['outcomes']['rise']['count'], 1)
                self.assertEqual(summary['B']['outcomes']['fall']['count'], 1)
                self.assertEqual(summary['A']['outcomes']['rise']['expected_percent'], 80)
                self.assertEqual(summary['B']['outcomes']['rise']['expected_percent'], 20)

    def test_missing_holdings_history_is_not_shown_as_zero_investment(self):
        page = make_page()
        page._newspaper_event('roll', market=0, outcome='rise', probabilities=dict(rise=80, fall=20, flat=0))
        page.market_report_selection = 'invested'
        self.assertIsNone(page._market_report_summary())

    def test_bottom_filter_switches_and_is_hidden_in_other(self):
        page = make_page()
        page.result_report_stage = 'market_report'
        page.market_report_image = pygame.Surface((1323, 882))
        page.finance_report_y = 84
        page.finance_stamp_state = 'idle'
        rect = page.market_report_image.get_rect(center=(840, 525))
        for selection in ('invested', 'all'):
            page._handle_newspaper_input(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1,
                pos=page._market_report_selection_tabs(rect)[selection].center))
            self.assertEqual(page.market_report_selection, selection)
            self.assertEqual(page.finance_stamp_state, 'idle')
        page.market_report_scope = 'other'
        self.assertEqual(page._market_report_selection_tabs(rect), {})

    def test_run_counts_span_rounds_survive_serialization_and_reset(self):
        import profile_manager
        page = make_page()
        roll = dict(market=0, outcome='rise', probabilities=dict(rise=25, fall=25, flat=50))
        with patch.object(game_state, 'boss_progress', {}):
            page._record_run_market_rolls([roll])
            restored = profile_manager._restore_boss_progress(
                json.loads(json.dumps(profile_manager._serialize_boss_progress(game_state.boss_progress))))
            game_state.boss_progress = restored
            next_round = make_page()
            next_round._record_run_market_rolls([roll])
            next_round.market_report_scope = 'run'
            summary = next_round._market_report_summary()
            self.assertEqual(summary['A']['rolls'], 2)
            self.assertEqual(summary['A']['outcomes']['rise']['expected_count'], .5)
            self.assertEqual(next_round._market_report_summary(), summary)
            game_state.boss_progress[3] = game_state.new_boss_progress_state()
            fresh_run = make_page()
            fresh_run._record_run_market_rolls([roll])
            fresh_run.market_report_scope = 'run'
            self.assertEqual(fresh_run._market_report_summary()['A']['rolls'], 1)
            self.assertEqual(next_round._market_report_summary()['A']['rolls'], 2)

    def test_scope_tabs_switch_without_starting_stamp(self):
        from player_market_stats import empty_stats, accumulate
        page = make_page()
        page.result_report_stage = 'market_report'
        page.market_report_image = pygame.Surface((1323, 882))
        page.finance_report_y = 84
        page.finance_stamp_state = 'idle'
        page.run_market_roll_stats = empty_stats()
        accumulate(page.run_market_roll_stats,
                   [dict(market=1, outcome='flat', probabilities=dict(rise=20, fall=30, flat=50))], (0, 0, 0))
        page._lifetime_market_report_stats = None
        rect = page.market_report_image.get_rect(center=(840, 525))
        for scope in ('run', 'lifetime', 'round'):
            page._handle_newspaper_input(pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=page._market_report_tabs(rect)[scope].center))
            self.assertEqual(page.market_report_scope, scope)
            self.assertEqual(page.finance_stamp_state, 'idle')
            page._draw_market_report_rows(rect)
            summary = page._market_report_summary()
            if scope == 'lifetime':
                self.assertIsNone(summary)
            else:
                self.assertEqual(summary['B']['rolls'], 1 if scope == 'run' else 0)

    def test_other_tab_renders_two_statistic_periods_and_legacy_notice(self):
        from player_other_stats import empty_stats, record
        page = make_page()
        page.result_report_stage = 'market_report'
        page.market_report_image = pygame.Surface((1323, 882))
        page.finance_report_y = 84
        page.finance_stamp_state = 'idle'
        rect = page.market_report_image.get_rect(center=(840, 525))
        page._handle_newspaper_input(pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=page._market_report_tabs(rect)['other'].center))
        self.assertEqual(page.market_report_scope, 'other')
        for language in SUPPORTED_LANGUAGES:
            set_language(language)
            page.other_stats_run = page.other_stats_lifetime = None
            page._draw_market_report_rows(rect)
            stats = empty_stats()
            record(stats, 'round', 25, earned=1234,
                   label=dict(level=3, round=2, boss=False, boss_number=None))
            page.other_stats_run = page.other_stats_lifetime = stats
            page._draw_market_report_rows(rect)

    def test_languages_have_matching_placeholders_and_render_both_results(self):
        reference = catalog()['RU']
        fields = lambda value: {key for _, key, _, _ in Formatter().parse(value) if key}
        page = make_page()
        page.newspaper_report_image = pygame.image.load(str(Path(__file__).resolve().parents[1] / 'Arts' / 'BressolesNewspaperTemplate-v3.png'))
        with patch.object(game_state, 'napoleondors', 13):
            for day in range(1, 9):
                page.Day = day
                page._capture_newspaper_turn()
            for language in SUPPORTED_LANGUAGES:
                set_language(language)
                self.assertEqual(set(catalog()[language]), set(reference))
                for key in reference:
                    self.assertEqual(fields(reference[key]), fields(catalog()[language][key]))
                for outcome in ('win', 'lose'):
                    page.win_lose_state = outcome
                    page._draw_newspaper()
                    page._draw_market_report_rows(page._newspaper_target_rect())
                    rect = page._newspaper_rect()
                    for button in page._newspaper_button_layout().values():
                        self.assertTrue(page.screen.get_rect().contains(button))
                    self.assertLess(rect.bottom, page.screen.get_height())

    def test_golden_stocks_news_stays_in_middle_column_with_rebate_on_left(self):
        page = make_page()
        page._newspaper_event('rebate', sale_percent=90)
        page.golden_stocks_reward_card = 434
        for language in SUPPORTED_LANGUAGES:
            set_language(language)
            for level in (1, 4, 7):
                with self.subTest(language=language, level=level):
                    page.level_number = level
                    self.assertEqual(page._newspaper_featured_article(0),
                                     (text('rebate'), text('rebate_sale', percent=90)))
                    self.assertEqual(page._newspaper_featured_article(1), (
                        text('golden_stocks_triggered', card='Golden Stocks'),
                        text('golden_stocks_reward', card='Shareholder Base')))
                    self.assertIsNone(page._newspaper_featured_article(2))
                    page._newspaper_surface_cache = None
                    with patch.object(page, '_newspaper_featured_article',
                                      wraps=page._newspaper_featured_article) as featured:
                        page._draw_newspaper()
                    self.assertEqual([call.args[0] for call in featured.call_args_list], [0, 1, 2])

    def test_golden_stocks_news_requires_a_reward_from_this_round(self):
        page = make_page()
        # A spent card from an earlier round must not create a new article.
        with patch.object(game_state, 'golden_stocks_triggered', True):
            self.assertIsNone(page._newspaper_featured_article(1))
            page.golden_stocks_reward_card = None
            self.assertIsNone(page._newspaper_featured_article(1))
            page.golden_stocks_reward_card = 402
            self.assertIsNotNone(page._newspaper_featured_article(1))

    def test_legacy_missing_history_is_not_invented(self):
        page = make_page()
        page.newspaper_events = []
        page.last_earned_cards = []
        page.win_lose_state = 'lose'
        finance, cards, market = articles(page)
        self.assertIn(text('legacy'), finance)
        self.assertIn(text('legacy'), market)
        self.assertIn(text('no_rewards'), cards)

    def test_long_card_name_cannot_overflow_column(self):
        page = make_page()
        font = page._newspaper_font(12)
        lines = wrap_lines('A' * 400, font, 170)
        self.assertTrue(all(font.size(line)[0] <= 170 for line in lines))


if __name__ == '__main__':
    unittest.main()
