from adaptive_page import AdaptivePage, adaptive_draw
from app_settings import card_information_enabled
from localization import translate as _tr
import os
import sys

import native_render as pygame

import game_state
from deck_view import CARD_SIZE, deck_layout, draw_grid, draw_panel, panel_rect
import profile_manager
from asset_loaders import load_scaled_image
from gameplay_tutorial import (STORAGE_HINT_ID, STORAGE_HINT_TEXT,
                               SILVER_STORAGE_HINT_ID, SILVER_STORAGE_HINT_TEXT,
                               BLACK_STORAGE_HINT_ID, BLACK_STORAGE_HINT_TEXT, TutorialHint)
from next_button import create_next_button, draw_ornate_action
from sound_assets import load_button_sound
from card_catalog import MARKET_CARD_TURNS, PRICE_CARD_ACTIONS, get_card_image_base_id
from game_data import REWARD_TOKEN_RANDOM_SILVER
from gameplay_card_rendering import (
    draw_bear_modifier_text,
    draw_bid_modifier_text,
    draw_card_action_text,
    draw_card_turns_text,
)
from gameplay_deck import get_card_investment_bonus
from gameplay_assets import load_card_placing_sound
from sound_assets import load_sound
from round_page_assets import load_round_page_static_assets
from shared_utils import wrap_text


SCREEN_WIDTH = 1680
SCREEN_HEIGHT = 1050
FPS = 60

PAPER_COLOR = (83, 76, 70)
GOLD = (184, 134, 11)
SILVER = (165, 165, 170)
BLACK_CARD_TINT = (18, 16, 16, 125)
GOLD_CARD_TINT = (184, 134, 11, 70)
BUTTON_COLOR = (238, 228, 205)
BUTTON_HOVER_COLOR = (248, 239, 216)
PANEL_SIZE = (1440, 900)
PANEL_POS = ((SCREEN_WIDTH - PANEL_SIZE[0]) // 2, (SCREEN_HEIGHT - PANEL_SIZE[1]) // 2)
CARD_ROW_SLOTS = 8
CARD_WIDTH = 102
CARD_ASPECT_RATIO = 99 / 171.0
ACTIVE_ROW_Y = 59
SILVER_ROW_Y = 252
BLACK_ROW_Y = 450
GOLD_ROW_Y = 648
INVENTORY_ROW_GAP = 34


def is_markdown_effective_for_round(round_number, is_boss_fight=False):
    if is_boss_fight:
        return False
    try:
        return int(round_number) in (3, 4)
    except (TypeError, ValueError):
        return False
ACTIVE_ROW_GAP = 42
POSITIONING_CARDS_PER_PAGE = 24
POSITIONING_GRID_COLUMNS = 8


def get_positioning_selection_limit(active_gold_cards):
    positioning_count = 0
    positioning_plus_count = 0
    for card_id in active_gold_cards or []:
        try:
            normalized_id = int(card_id)
        except (TypeError, ValueError):
            continue
        if normalized_id == 417:
            positioning_count += 1
        elif normalized_id == 418:
            positioning_plus_count += 1
    synergy_pairs = min(positioning_count, positioning_plus_count)
    return positioning_count * 2 + positioning_plus_count * 3 + synergy_pairs

CARD_TOOLTIPS = {
    225: ("Stop-Loss", "Перед банкротством или биржевым крахом продаёт затронутые акции по цене до падения."),
    201: (
        "Rebate",
        "В последний ход автоматически продаёт все оставшиеся акции по полной текущей цене.",
    ),
    202: ("Futures", "Добавляет 1 ход к длительности раунда."),
    203: ("Futures", "Добавляет 2 хода к длительности раунда."),
    204: (
        "Contango",
        "Удваивает силу всех Gain/Drop-карт. Несколько копий умножают эффект повторно.",
    ),
    205: (
        "Controlling Stake",
        "Отключает все Conditions уровня на время действия карты. Также блокирует попадание в колоду карт Shareholder",
    ),
    206: (
        "Basket Trading",
        "Если за ход выросли все три рынка, дополнительно повышает цену каждой акции на 2.",
    ),
    207: (
        "Forward Trading",
        "За каждые две сыгранные карты Shareholder добавляет 1 ход к раунду.",
    ),
    208: (
        "Rollover",
        "Добавляет 1 ход всем Gain/Drop-картам.",
    ),
    209: (
        "Frugality",
        "Переносит все неиспользованные ходы в следующий раунд.",
    ),
    210: (
        "Catalyst",
        "Усиливает числовые процентные эффекты карт на 10 процентных пунктов (не касается карт Upside и Downside).",
    ),
    211: (
        "Short Seller",
        "Если вы вложили все деньги в акции, которые упали 5 раз, вы сразу выигрываете. Не работает на боссах",
    ),
    212: (
        "Manipulation",
        "Если игрок владеет акциями C и цена C упала в этом ходу, сразу даёт 4 акции A.",
    ),
    213: (
        "Concentration",
        "Пока активна, убирает из игры все Upside и Downside.",
    ),
    214: ("Grant", "Добавляет 4 к стартовым деньгам в начале раунда."),
    215: (
        "Bill of exchange",
        "После победы снижает цены всех предложений в следующем магазине на 50%.",
    ),
    216: (
        "Nabob",
        "Удваивает всю прибыль, полученную за раунд, после применения остальных бонусов.",
    ),
    217: ("Obligation", "После победы приносит дополнительно 5 наполеондоров."),
    218: ("Obligation", "После победы приносит дополнительно 10 наполеондоров."),
    219: ("Obligation", "После победы приносит дополнительно 15 наполеондоров."),
    222: ("Flash Sale −10%", "Снижает цель раунда на 10%."),
    223: ("Flash Sale −20%", "Снижает цель раунда на 20%."),
    224: ("Flash Sale −40%", "Снижает цель раунда на 40%."),
    221: (
        "25%",
        "Никто не знает, что эта карта делает.",
    ),
    220: (
        "Insurance",
        "В обычном раунде превращает поражение в победу. Недостающая сумма добавляется к цели следующего обычного раунда. Нельзя использовать против боссов.",
    ),
    301: ("Futures", "Добавляет 1 ход к длительности раунда."),
    302: (
        "Golden Stocks",
        "В конце победного раунда может дать случайную редкую золотую карту. Базовый шанс 15%, после неудачи шанс растёт на 2%. После успеха больше не срабатывает до следующего забега.",
    ),
    304: ("25%", "Никто не знает, что эта карта делает."),
    305: ("100%", "В три раза увеличивает Rebate эффект"),
    303: (
        "Комиссия",
        "После победы даёт 1 наполеондор. За победу над боссом даёт 2 наполеондора и 1 переброс магазина.",
    ),
    401: (
        "Bear",
        "Снижает цель на 2%. После каждой победы снижение увеличивается ещё на 2 процентных пункта.",
    ),
    402: (
        "Forward Trading",
        "Каждая сыгранная карта Shareholder добавляет 1 ход.",
    ),
    403: (
        "Grant",
        "Добавляет 8 к стартовым деньгам.",
    ),
    405: (
        "Insider",
        "Первые два хода акции C гарантированно растут.",
    ),
}


CARD_TOOLTIPS.update(
    {
        404: (
            "Flat",
            "Отключает случайные падения и взлёты акций. Рыночный бросок всегда Flat.",
        ),
        406: (
            "Gambling",
            "Усиливает карты Upside и Downside.",
        ),
    }
)


CARD_TOOLTIPS.update(
    {
        407: (
            "Rebate",
            "Продаёт акции за 130% их стоимости. Каждое падение акций A добавляет 2 процентных пункта до конца забега.",
        ),
        408: (
            "Hedger",
            "Один раз за раунд позволяет взять любую карту из колоды в руку, если есть место.",
        ),
        409: (
            "Momentum",
            "После случайного роста или падения акция повторяет то же движение ещё раз.",
        ),
        410: (
            "Uptrend",
            "Добавляет к эффекту Rebate по 2% за каждый имеющийся наполеондор.",
        ),
        411: (
            "Spoofing",
            "На четвёртом ходу акции, которыми владеет игрок, гарантированно растут.",
        ),
        412: (
            "Spoofing+",
            "На четвёртом и восьмом ходах акции, которыми владеет игрок, гарантированно растут.",
        ),
        413: (
            "Shakeout",
            "Удваивает вероятность падения акций, которыми игрок не владеет.",
        ),
        414: (
            "Catalyst",
            "Усиливает числовые процентные эффекты карт на 15 процентных пунктов (не касается карт Upside и Downside).",
        ),
        415: (
            "Surge",
            "Если игрок четыре хода подряд ничего не покупает и не продаёт, в конце четвёртого такого хода цена акций A увеличивается в 3 раза.",
        ),
        416: (
            "Sideway",
            "Даёт 5 наполеондоров, если ни один из трёх рынков не вырос (флэт или падение). Если все три рынка во флэте, даёт 8 наполеондоров вместо 5.",
        ),
        417: (
            "Positioning",
            "Перед началом раунда позволяет выбрать 2 карты, которые гарантированно попадут в стартовую руку.",
        ),
        418: (
            "Positioning+",
            "Перед началом раунда позволяет выбрать 3 карты, которые гарантированно попадут в стартовую руку.",
        ),
        419: (
            "Continuation",
            "После первого роста удерживаемой акции каждый следующий последовательный рост дополнительно умножает её цену на 1.2. Flat, падение или продажа акции прерывают её серию.",
        ),
        420: (
            "Advance",
            "С шансом 15% увеличивает в 1,5 раза цены всех акций, которыми владеет игрок.",
        ),
        421: (
            "Issue Price",
            "В начале раунда устанавливает стартовую цену акций A на 6 долларов.",
        ),
        422: (
            "Markdown",
            "Снижает цель третьего и четвёртого обычных раундов на 30%. В остальных раундах и боях с боссами не действует.",
        ),
        423: (
            "Stewardship",
            "Каждый Shareholder в руке добавляет 20 процентных пунктов к итоговому эффекту Rebate.",
        ),
        424: (
            "Volatility",
            "Увеличивает шаг роста и падения каждого рынка на 2.",
        ),
        425: (
            "Volatility+",
            "Увеличивает шаг роста и падения каждого рынка на 4.",
        ),
        426: (
            "Windfall",
            "После каждой победы над боссом добавляет 50 процентных пунктов к итоговому эффекту Rebate. "
            "Гарантирует, что красная карта Rebate будет в стартовой руке.",
        ),
        427: (
            "Disclosure",
            "Показывает игровые вероятности и немного усиливает все карты с вероятностями",
        ),
        428: (
            "Full Deployment",
            "Даёт 7 наполеондоров при завершении хода, если все карты из колоды выложены на поле.",
        ),
        429: (
            "Concentration",
            "Пока активна, убирает из игры все Upside и Downside, а также стартового Shareholder. Полученные позднее Shareholder остаются.",
        ),
        430: (
            "Waterloo",
            "С вероятностью 25% показывает следующий рыночный бросок и позволяет переиграть ход.",
        ),
        431: (
            "Risk Premium",
            "Каждый раз, когда вы выбираете сложный раунд (H), вы добавляете 10% к итоговому эффекту Rebate",
        ),
        432: (
            "Selling Pressure",
            "Гарантирует, что за ход упадёт хотя бы одна акция.",
        ),
        433: (
            "Downside Risk",
            "Гарантирует две Drop-карты в стартовой руке, если они есть в колоде.",
        ),
        439: (
            "Shareholder Value",
            "За каждую сыгранную карту Shareholder даёт сумму, равную текущей цене акции C.",
        ),
        440: (
            "Standardization",
            "В начале раунда рынки B и C один раз копируют цену и вероятности рынка A. Затем каждый рынок изменяется независимо.",
        ),
        441: (
            "Overvaluation",
            "Каждый раз, когда акция А достигла цены 100, добавляет множитель 1 к общему эффекту Rebate. Повысить множитель можно только один раз за раунд",
        ),
        442: (
            "Leverage",
            "Удваивает полный эффект карт, усиленных инвестициями. Несколько копий умножают эффект повторно.",
        ),
        443: ("Uplift", "Добавляет 2 к Gain/Drop картам"),
        448: ("Allowance", "Увеличивает добор на одну карту."),
        447: ("Amplification", "Каждая сыгранная карта Upside или Downside усиливает собственный эффект на 1 процентный пункт до конца забега."),
        446: ("Dividend", "За каждую карту Gain или Drop, усиленную инвестициями до +10 или −10 и выше по модулю, утраивает эффект Rebate."),
        445: ("Strategic Default", "Каждая сыгранная карта Crash или Bankruptcy увеличивает множитель эффекта Rebate на 0,5."),
        444: ("Uplift+", "Добавляет 4 к Gain/Drop картам"),
        438: (
            "25%",
            "Никто не знает, что эта карта делает.",
        ),
        437: (
            "Cash Yield",
            "Начисляет 20% на остаток наличных денег.",
        ),
        436: (
            "Golden Stake",
            "Отключает все Conditions уровня на время действия карты: раунд проходит по обычным правилам. Также блокирует попадание в колоду каждую вторую карту Shareholder",
        ),
        435: (
            "Efficiency",
            "За ход с одной картой или без карт добавляет 4% к эффекту Rebate, с двумя картами — 2%. Бонус накапливается до конца забега.",
        ),
        434: (
            "Shareholder Base",
            "В конце раунда даёт 1 наполеондор за каждого Shareholder в колоде.",
        ),
    }
)


def current_rebate_description(description, value, *, multiplier=False):
    if not value:
        return description
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    amount = f"{value}×" if multiplier else f"{value}%"
    detail = f"Сейчас {amount}"
    return f"{description} {detail}"


def current_run_rebate_description(card_id, description):
    if card_id == 407 and game_state.rebate_a_fall_bonus_percent:
        return current_rebate_description(description, 130 + game_state.rebate_a_fall_bonus_percent)
    if card_id == 435:
        return current_rebate_description(description, game_state.efficiency_bonus_percent)
    if card_id == 441:
        return current_rebate_description(description, game_state.get_overvaluation_multiplier(), multiplier=True)
    if card_id == 445:
        return current_rebate_description(description, 1 + game_state.strategic_default_plays / 2, multiplier=True)
    return description


def windfall_tooltip_description():
    description = CARD_TOOLTIPS[game_state.WINDFALL_CARD_ID][1]
    return current_rebate_description(description, game_state.get_windfall_card_bonus_percent())


class SilverBlackPage(AdaptivePage):
    """Intermediate card-selection screen before a round starts."""

    TURN_EXTENSION_CARDS = frozenset({202, 203, 207, 209, 301, 402})

    show_current_card_bonuses = True

    def __init__(
        self,
        screen,
        font_path,
        silver_cards,
        black_cards=None,
        gold_cards=None,
        active_black_cards=None,
        active_gold_cards=None,
        active_lifecycle_card_order=None,
        is_boss_fight=False,
        round_number=None,
        lang_dict=None,
        profile_slot=None,
        difficulty=None,
        block_card_turn_extensions=False,
        lifecycle_slot_penalty=0,
    ):
        self.init_viewport(screen)
        self.profile_slot = profile_slot
        self.tutorial_hint = None
        self.clock = pygame.time.Clock()
        self.font_path = font_path
        self.silver_cards = list(silver_cards or [])[:CARD_ROW_SLOTS]
        self.black_cards = list(black_cards or [])[:CARD_ROW_SLOTS]
        self.gold_cards = list(gold_cards or [])[:CARD_ROW_SLOTS]
        self.is_boss_fight = bool(is_boss_fight)
        self.block_card_turn_extensions = block_card_turn_extensions
        self.round_number = round_number
        self.difficulty = difficulty
        self.lang = lang_dict or {}
        self.selected_entries = []
        self.general_slot_count = game_state.get_lifecycle_card_slot_limit(lifecycle_slot_penalty)
        self.dedicated_slot_kinds = (
            ["gold"] * game_state.get_gold_only_slot_count()
            + ["silver"] * game_state.get_silver_only_slot_count()
        )
        self.active_slot_count = self.general_slot_count + len(self.dedicated_slot_kinds)

        round_page_assets = load_round_page_static_assets()
        self.round_background = round_page_assets["background"]
        self.round_koordinates = round_page_assets["koordinates"]

        self.card_width = CARD_WIDTH
        self.card_height = int(self.card_width / CARD_ASPECT_RATIO)
        self.panel_rect = pygame.Rect(PANEL_POS, PANEL_SIZE)
        self.background = self._load_image(os.path.join("RoundPage", "SilverBlack.png"), PANEL_SIZE)
        self.placeholder = self._load_placeholder()
        self.negative_card_overlay = self._load_image(
            os.path.join("Cards", "Arts", "Negative.png"),
            (self.card_width, self.card_height),
        )
        self.card_images = {}
        self.tooltip_title_font = pygame.font.Font(self.font_path, 27)
        self.tooltip_text_font = pygame.font.Font(self.font_path, 22)
        self.row_label_font = pygame.font.Font(self.font_path, 23)
        self.continue_button_font = pygame.font.Font(self.font_path, 32)

        self.active_rects = self._build_row_rects(self.active_slot_count, y=ACTIVE_ROW_Y, gap=ACTIVE_ROW_GAP)
        for slot, rect in enumerate(self.active_rects):
            separators = max(0, slot - self.general_slot_count + 1)
            rect.x += 28 * separators - 14 * len(self.dedicated_slot_kinds)
        self.silver_rects = self._build_row_rects(CARD_ROW_SLOTS, y=SILVER_ROW_Y, gap=INVENTORY_ROW_GAP)
        self.black_rects = self._build_row_rects(CARD_ROW_SLOTS, y=BLACK_ROW_Y, gap=INVENTORY_ROW_GAP)
        self.gold_rects = self._build_row_rects(CARD_ROW_SLOTS, y=GOLD_ROW_Y, gap=INVENTORY_ROW_GAP)
        self.row_label_surfaces = self._build_row_label_surfaces()
        self.row_label_rects = {
            kind: surface.get_rect(midright=(rects[0].left - 24, rects[0].centery))
            for kind, surface, rects in (
                ("active", self.row_label_surfaces["active"], self.active_rects),
            )
            if rects
        }
        self.continue_button_rect = pygame.Rect(0, 0, 260, 54)
        start_image = pygame.image.load(os.path.join("GameplayPage", "Start.png")).convert_alpha()
        start_image = start_image.subsurface(start_image.get_bounding_rect()).copy()
        start_size = (130, max(1, round(start_image.get_height() * 130 / start_image.get_width())))
        self.continue_button_image = pygame.transform.smoothscale(start_image, start_size)
        self.continue_button_pressed_image = pygame.transform.smoothscale(
            self.continue_button_image, tuple(max(1, int(size * 0.96)) for size in start_size),
        )
        self.start_press_until = 0
        self.continue_button_rect.size = start_size
        self.continue_button_rect.midleft = (self.active_rects[-1].right + 40, self.active_rects[0].centery)
        self.selected_entries = self._build_initial_selected_entries(
            active_black_cards,
            active_gold_cards,
            active_lifecycle_card_order,
        )
        self.drag_source = None
        self.drag_entry = None
        self.drag_active_slot = None
        self.drag_card_id = None
        self.drag_offset = (0, 0)
        self.drag_pos = (0, 0)
        self.card_placing_sound = load_card_placing_sound()
        self.start_game_sound = load_sound(os.path.join("Sounds", "Click2.wav"))

    def _get_text(self, key, default):
        return self.lang.get(key, default)

    def _build_row_label_surfaces(self):
        labels = {
            "active": self._get_text("LifecycleSelected", "Выбрано"),
        }
        return {
            kind: self.row_label_font.render(_tr(label), True, PAPER_COLOR)
            for kind, label in labels.items()
        }

    def _load_image(self, path, size=None):
        if not os.path.exists(path):
            print(f"WARNING: SilverBlack asset not found: {path}")
            return None
        image = pygame.image.load(path).convert_alpha()
        if size:
            image = pygame.transform.smoothscale(image, size).convert_alpha()
        return image

    def _load_placeholder(self):
        path = os.path.join("GameplayPage", "Placeholder.png")
        image = self._load_image(path)
        if image is None:
            return None
        return pygame.transform.smoothscale(image, (self.card_width, self.card_height)).convert_alpha()

    def _build_row_rects(self, count, y, gap):
        total_width = count * self.card_width + (count - 1) * gap
        start_x = self.panel_rect.x + (self.panel_rect.width - total_width) // 2
        row_y = self.panel_rect.y + y
        return [
            pygame.Rect(start_x + idx * (self.card_width + gap), row_y, self.card_width, self.card_height)
            for idx in range(count)
        ]

    def _entry_for_card(self, kind, target, used_indices):
        inventory_cards = self._row_cards(kind)
        try:
            target = int(target)
        except (TypeError, ValueError):
            return None
        if self._is_card_disabled(target):
            return None
        for index, card_id in enumerate(inventory_cards):
            if index in used_indices:
                continue
            try:
                if int(card_id) != target:
                    continue
            except (TypeError, ValueError):
                continue
            used_indices.add(index)
            return kind, index
        return None

    def _build_initial_selected_entries(self, active_black_cards, active_gold_cards, active_lifecycle_card_order=None):
        entries = []
        general_slots = getattr(self, "general_slot_count", self.active_slot_count)
        dedicated_gold = None
        has_gold_slot = self._dedicated_slot_kind(general_slots) == "gold"
        used_by_kind = {"black": set(), "gold": set()}
        for order_entry in active_lifecycle_card_order or []:
            if isinstance(order_entry, dict):
                kind = str(order_entry.get("kind") or "").lower()
                card_id = order_entry.get("card_id", order_entry.get("id"))
            elif isinstance(order_entry, (list, tuple)) and len(order_entry) >= 2:
                kind = str(order_entry[0] or "").lower()
                card_id = order_entry[1]
            else:
                continue
            if kind not in used_by_kind:
                continue
            is_dedicated_gold = (has_gold_slot and dedicated_gold is None and kind == "gold"
                                 and isinstance(order_entry, dict) and order_entry.get("gold_only"))
            if len(entries) >= general_slots and not is_dedicated_gold:
                continue
            entry = self._entry_for_card(kind, card_id, used_by_kind[kind])
            if entry is not None:
                if is_dedicated_gold:
                    dedicated_gold = entry
                else:
                    entries.append(entry)

        for kind, active_cards in (
            ("black", active_black_cards),
            ("gold", active_gold_cards),
        ):
            used_indices = used_by_kind[kind]
            for active_card_id in active_cards or []:
                general_full = len(entries) >= general_slots
                use_gold_slot = general_full and kind == "gold" and has_gold_slot and dedicated_gold is None
                if general_full and not use_gold_slot:
                    break
                entry = self._entry_for_card(kind, active_card_id, used_indices)
                if entry is None or entry in entries:
                    continue
                if use_gold_slot:
                    dedicated_gold = entry
                else:
                    entries.append(entry)
        # Each index is a fixed board slot; empty slots must not compact the row.
        entries += [None] * (self.active_slot_count - len(entries))
        if has_gold_slot:
            entries[general_slots] = dedicated_gold
        return entries

    def _get_card_image(self, card_id):
        if card_id in self.card_images:
            return self.card_images[card_id]

        if card_id == REWARD_TOKEN_RANDOM_SILVER:
            path = os.path.join("RoundPage", "RandSilver.png")
            if not os.path.exists(path):
                path = os.path.join("Cards", "Card_201.png")
        else:
            base_card_id = get_card_image_base_id(card_id)
            path = os.path.join("Cards", f"Card_{int(base_card_id)}.png")
            if not os.path.exists(path) and 200 < int(card_id) < 300:
                path = os.path.join("RoundPage", "RandSilver.png")

        image = self._load_image(path, (self.card_width, self.card_height))
        self.card_images[card_id] = image
        return image

    def _row_cards(self, kind):
        if kind == "silver":
            return self.silver_cards
        if kind == "black":
            return self.black_cards
        if kind == "gold":
            return self.gold_cards
        return []

    def _card_id_for_entry(self, entry):
        if not entry:
            return None
        kind, index = entry
        cards = self._row_cards(kind)
        return cards[index] if 0 <= index < len(cards) else None

    def _selected_cards_by_kind(self, kind):
        return [
            self._card_id_for_entry(entry)
            for entry in self.selected_entries
            if (
                entry is not None
                and entry[0] == kind
                and self._card_id_for_entry(entry) is not None
                and not self._is_card_disabled(self._card_id_for_entry(entry))
            )
        ]

    def _selected_payload(self):
        payload = {
            "active_silver_cards": self._selected_cards_by_kind("silver"),
            "active_black_cards": self._selected_cards_by_kind("black"),
            "active_gold_cards": self._selected_cards_by_kind("gold"),
            "active_lifecycle_card_order": [
                {"kind": entry[0], "card_id": self._card_id_for_entry(entry)}
                for entry in self.selected_entries
                if (
                    self._card_id_for_entry(entry) is not None
                    and not self._is_card_disabled(self._card_id_for_entry(entry))
                )
            ],
        }
        if self.active_slot_count > getattr(self, "general_slot_count", self.active_slot_count):
            payload["active_lifecycle_card_order"] = [
                {"kind": entry[0], "card_id": self._card_id_for_entry(entry)}
                if entry and not self._is_card_disabled(self._card_id_for_entry(entry))
                else {"kind": "empty", "card_id": None}
                for entry in self.selected_entries
            ]
            for slot, entry in enumerate(payload["active_lifecycle_card_order"]):
                if kind := self._dedicated_slot_kind(slot):
                    entry[f"{kind}_only"] = True
        return payload

    def _dedicated_slot_kind(self, slot):
        general_slots = getattr(self, "general_slot_count", self.active_slot_count)
        index = slot - general_slots
        kinds = getattr(self, "dedicated_slot_kinds", ("silver",) * (self.active_slot_count - general_slots))
        return kinds[index] if 0 <= index < len(kinds) else None

    def _slot_accepts(self, slot, entry):
        kind = self._dedicated_slot_kind(slot)
        return entry is None or kind is None or entry[0] == kind

    def _handle_mouse_down(self, position):
        if self.continue_button_rect.collidepoint(position):
            return self._selected_payload()
        self._begin_drag(position)
        return None

    def _active_slot_at(self, pos):
        for active_slot, rect in enumerate(self.active_rects):
            if rect.collidepoint(pos):
                return active_slot
        return None

    def _inventory_entry_at(self, pos):
        for kind, rects in (
            ("silver", self.silver_rects),
            ("black", self.black_rects),
            ("gold", self.gold_rects),
        ):
            cards = self._row_cards(kind)
            for index, rect in enumerate(rects):
                if index < len(cards) and rect.collidepoint(pos):
                    return kind, index
        return None

    def _begin_drag(self, pos):
        active_slot = self._active_slot_at(pos)
        if active_slot is not None and active_slot < len(self.selected_entries):
            entry = self.selected_entries[active_slot]
            if entry is None or self._is_card_disabled(self._card_id_for_entry(entry)):
                return
            rect = self.active_rects[active_slot]
            self.drag_source = "active"
            self.drag_entry = entry
            self.drag_active_slot = active_slot
            self.drag_card_id = self._card_id_for_entry(entry)
            self.drag_offset = (pos[0] - rect.x, pos[1] - rect.y)
            self.drag_pos = pos
            return

        entry = self._inventory_entry_at(pos)
        if entry is None or entry in self.selected_entries:
            return

        kind, index = entry
        if self._is_card_disabled(self._card_id_for_entry(entry)):
            return
        rects = {"silver": self.silver_rects, "black": self.black_rects, "gold": self.gold_rects}[kind]
        rect = rects[index]
        self.drag_source = "inventory"
        self.drag_entry = entry
        self.drag_active_slot = None
        self.drag_card_id = self._card_id_for_entry(entry)
        self.drag_offset = (pos[0] - rect.x, pos[1] - rect.y)
        self.drag_pos = pos

    def _move_drag(self, pos):
        if self.drag_source is not None:
            self.drag_pos = pos

    def _finish_drag(self, pos):
        if self.drag_source is None:
            return

        target_slot = self._active_slot_at(pos)
        placed = False
        if self.drag_source == "inventory":
            if (
                target_slot is not None
                and self.drag_entry is not None
                and self.drag_entry not in self.selected_entries
                and self.selected_entries[target_slot] is None
                and self._slot_accepts(target_slot, self.drag_entry)
            ):
                self.selected_entries[target_slot] = self.drag_entry
                placed = True
            elif self._inventory_entry_at(pos) == self.drag_entry:
                # The card was deliberately put back onto its source placeholder.
                placed = True
        elif self.drag_source == "active":
            if self.drag_active_slot is not None and 0 <= self.drag_active_slot < len(self.selected_entries):
                moving_entry = self.selected_entries[self.drag_active_slot]
                if target_slot is not None:
                    if (self._slot_accepts(target_slot, moving_entry)
                            and self._slot_accepts(self.drag_active_slot, self.selected_entries[target_slot])):
                        self.selected_entries[self.drag_active_slot] = self.selected_entries[target_slot]
                        self.selected_entries[target_slot] = moving_entry
                        placed = True
                else:
                    self.selected_entries[self.drag_active_slot] = None
                    if self._inventory_entry_at(pos) == moving_entry:
                        placed = True

        if placed and self.card_placing_sound:
            self.card_placing_sound.play()
        self._clear_drag()

    def _clear_drag(self):
        self.drag_source = None
        self.drag_entry = None
        self.drag_active_slot = None
        self.drag_card_id = None
        self.drag_offset = (0, 0)
        self.drag_pos = (0, 0)

    def _draw_placeholder(self, rect, border_color=PAPER_COLOR):
        if self.placeholder:
            self.screen.blit(self.placeholder, rect.topleft)
        else:
            pygame.draw.rect(self.screen, (238, 228, 205), rect)
        pygame.draw.rect(self.screen, border_color, rect, 2)

    def _draw_card(self, card_id, rect):
        image = self._get_card_image(card_id)
        if image:
            self.screen.blit(image, rect.topleft)
            draw_bear_modifier_text(
                self.screen,
                card_id,
                rect.x,
                rect.y,
                (self.card_width, self.card_height),
                self.font_path,
                PAPER_COLOR,
                modifier_percent=game_state.get_bear_goal_discount_percent([card_id]),
            )
            if self._should_show_negative_overlay(card_id) and self.negative_card_overlay:
                self.screen.blit(self.negative_card_overlay, rect.topleft)

    def _should_show_negative_overlay(self, card_id):
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            return False
        if normalized == 302:
            return game_state.is_golden_stocks_triggered()
        if normalized == 422:
            return not is_markdown_effective_for_round(
                self.round_number,
                self.is_boss_fight,
            )
        return self._is_turn_extension_blocked(normalized)

    def _draw_tint(self, rect, color):
        key = (rect.size, tuple(color))
        cache = getattr(self, '_tint_cache', None)
        if cache is None:
            cache = self._tint_cache = {}
        tint = cache.get(key)
        if tint is None:
            tint = pygame.Surface(rect.size, pygame.SRCALPHA)
            tint.fill(color)
            if len(cache) >= 8:
                cache.clear()
            cache[key] = tint
        self.screen.blit(tint, rect.topleft)

    def _is_card_disabled(self, card_id):
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            return False
        return self._is_turn_extension_blocked(normalized) or (self.is_boss_fight and normalized in {211, 220})

    def _is_turn_extension_blocked(self, card_id):
        return getattr(self, "block_card_turn_extensions", False) and card_id in self.TURN_EXTENSION_CARDS

    def _draw_disabled_card(self, rect):
        self._draw_tint(rect, (45, 38, 35, 165))
        label = self.tooltip_text_font.render(_tr("Нельзя"), True, (244, 235, 211))
        label_rect = label.get_rect(center=rect.center)
        padding = 7
        background = label_rect.inflate(padding * 2, padding)
        pygame.draw.rect(self.screen, (83, 76, 70), background, border_radius=5)
        self.screen.blit(label, label_rect)

    def _active_border_color(self, entry):
        if not entry:
            return PAPER_COLOR
        kind = entry[0]
        if kind == "silver":
            return SILVER
        if kind == "gold":
            return GOLD
        return PAPER_COLOR

    def _draw_inventory_row(self, kind, rects, border_color, tint_color=None):
        cards = self._row_cards(kind)
        for index, rect in enumerate(rects):
            self._draw_placeholder(rect, border_color)
            if tint_color and index >= len(cards):
                self._draw_tint(rect, tint_color)
            entry = (kind, index)
            if (
                index < len(cards)
                and entry not in self.selected_entries
                and not (self.drag_source == "inventory" and self.drag_entry == entry)
            ):
                self._draw_card(cards[index], rect)
                if self._is_card_disabled(cards[index]):
                    self._draw_disabled_card(rect)

    def _hovered_card(self, pos):
        for slot, rect in enumerate(self.active_rects):
            if slot < len(self.selected_entries) and rect.collidepoint(pos):
                entry = self.selected_entries[slot]
                if entry is not None:
                    return self._card_id_for_entry(entry), entry[0]

        for kind, rects in (
            ("silver", self.silver_rects),
            ("black", self.black_rects),
            ("gold", self.gold_rects),
        ):
            cards = self._row_cards(kind)
            for index, rect in enumerate(rects):
                entry = (kind, index)
                if (
                    index < len(cards)
                    and entry not in self.selected_entries
                    and rect.collidepoint(pos)
                ):
                    return cards[index], kind
        return None, None

    def _tooltip_content(self, card_id, kind):
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            normalized = card_id

        if normalized == REWARD_TOKEN_RANDOM_SILVER:
            return "Случайная серебряная карта", "При получении превращается в случайную доступную серебряную карту."
        if normalized in CARD_TOOLTIPS:
            title, description = CARD_TOOLTIPS[normalized]
            if self.show_current_card_bonuses and normalized == game_state.WINDFALL_CARD_ID:
                description = windfall_tooltip_description()
            elif self.show_current_card_bonuses and normalized == 431:
                bonus = game_state.get_risk_premium_card_bonus_percent()
                if getattr(self, "difficulty", None) == "h" and not self.is_boss_fight:
                    bonus += game_state.RISK_PREMIUM_REBATE_BONUS_PER_H_ROUND
                description = current_rebate_description(description, bonus)
            elif self.show_current_card_bonuses:
                description = current_run_rebate_description(normalized, description)
            if self._is_turn_extension_blocked(normalized):
                description = f"Босс запрещает продлевать раунд картами. {description}"
            elif self._is_card_disabled(normalized):
                description = f"НЕДОСТУПНО ПЕРЕД БОССОМ. {description}"
            return title, description

        kind_names = {
            "silver": "Серебряная карта",
            "black": "Чёрная карта",
            "gold": "Золотая карта",
        }
        title = kind_names.get(kind, "Карта")
        return title, "Описание эффекта этой карты пока не задано."

    def _draw_card_tooltip(self):
        if not card_information_enabled():
            return
        if self.drag_source is not None:
            return

        mouse_pos = self.mouse_pos()
        card_id, kind = self._hovered_card(mouse_pos)
        if card_id is None:
            return

        title, description = self._tooltip_content(card_id, kind)
        width = 460
        padding = 16
        text_width = width - padding * 2
        description_lines = wrap_text(
            description,
            self.tooltip_text_font,
            text_width,
            color=PAPER_COLOR,
        )
        title_height = self.tooltip_title_font.get_height()
        line_height = self.tooltip_text_font.get_height() + 4
        height = padding * 2 + title_height + 10 + line_height * len(description_lines)

        x = mouse_pos[0] + 20
        y = mouse_pos[1] + 20
        x = max(8, min(x, SCREEN_WIDTH - width - 8))
        if y + height > SCREEN_HEIGHT - 8:
            y = mouse_pos[1] - height - 20
        y = max(8, min(y, SCREEN_HEIGHT - height - 8))

        tooltip = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(tooltip, (244, 235, 211, 248), tooltip.get_rect(), border_radius=10)
        pygame.draw.rect(tooltip, PAPER_COLOR, tooltip.get_rect(), 3, border_radius=10)

        title_surface = self.tooltip_title_font.render(_tr(str(title)), True, PAPER_COLOR)
        tooltip.blit(title_surface, (padding, padding))
        text_y = padding + title_height + 10
        for line in description_lines:
            line_surface = self.tooltip_text_font.render(_tr(line), True, PAPER_COLOR)
            tooltip.blit(line_surface, (padding, text_y))
            text_y += line_height

        self.screen.blit(tooltip, (x, y))

    @adaptive_draw
    def draw(self):
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))

        if self.background:
            self.screen.blit(self.background, self.panel_rect.topleft)
        else:
            pygame.draw.rect(self.screen, (235, 220, 190), self.panel_rect)
            pygame.draw.rect(self.screen, PAPER_COLOR, self.panel_rect, 3)

        for slot, rect in enumerate(self.active_rects):
            entry = self.selected_entries[slot] if slot < len(self.selected_entries) else None
            self._draw_placeholder(rect, self._active_border_color(entry))
            if kind := self._dedicated_slot_kind(slot):
                color, key, default = (
                    (GOLD, "LifecycleGoldOnly", "Только золото") if kind == "gold"
                    else (SILVER, "LifecycleSilverOnly", "Только серебро")
                )
                pygame.draw.rect(self.screen, color, rect, 3, border_radius=5)
                label = self.row_label_font.render(self._get_text(key, default), True, PAPER_COLOR)
                self.screen.blit(label, label.get_rect(midbottom=(rect.centerx, rect.top - 6)))
            if entry and not (self.drag_source == "active" and self.drag_active_slot == slot):
                card_id = self._card_id_for_entry(entry)
                if card_id is not None:
                    self._draw_card(card_id, rect)
                    if self._is_card_disabled(card_id):
                        self._draw_disabled_card(rect)

        self._draw_inventory_row("silver", self.silver_rects, SILVER)
        self._draw_inventory_row("black", self.black_rects, PAPER_COLOR, BLACK_CARD_TINT)
        self._draw_inventory_row("gold", self.gold_rects, GOLD, GOLD_CARD_TINT)

        for kind, surface in self.row_label_surfaces.items():
            rect = self.row_label_rects.get(kind)
            if rect:
                self.screen.blit(surface, rect)

        mouse_pos = self.mouse_pos()
        if pygame.time.get_ticks() < self.start_press_until:
            image = self.continue_button_pressed_image
            self.screen.blit(image, image.get_rect(center=self.continue_button_rect.center))
        else:
            self.screen.blit(self.continue_button_image, self.continue_button_rect)

        if self.drag_card_id is not None:
            draw_x = self.drag_pos[0] - self.drag_offset[0]
            draw_y = self.drag_pos[1] - self.drag_offset[1]
            self._draw_card(self.drag_card_id, pygame.Rect(draw_x, draw_y, self.card_width, self.card_height))

        self._draw_card_tooltip()
        if getattr(self, "tutorial_hint", None) is not None:
            self.tutorial_hint.draw(self.screen)
        self.present()

    def run(self):
        self._prepare_tutorial()
        pending_start = None
        while True:
            closing_hint = self.tutorial_hint is not None and self.tutorial_hint.ready_to_close()
            if closing_hint:
                if self.tutorial_hint.dont_show_again:
                    profile_manager.mark_tutorial_seen(self.profile_slot, self.tutorial_hint.hint_id)
                self.tutorial_hint = None
                self._show_next_tutorial()
            for event in self.events():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if closing_hint:
                    continue
                if self.tutorial_hint is not None:
                    if self.tutorial_hint.accepts(event):
                        self.tutorial_hint.start_press(load_button_sound())
                    continue
                if pending_start is not None:
                    continue
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return "back"
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        if self.start_game_sound:
                            self.start_game_sound.play()
                        pending_start = self._selected_payload()
                        self.start_press_until = pygame.time.get_ticks() + 110
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    result = self._handle_mouse_down(event.pos)
                    if result is not None:
                        if self.start_game_sound:
                            self.start_game_sound.play()
                        pending_start = result
                        self.start_press_until = pygame.time.get_ticks() + 110
                if event.type == pygame.MOUSEMOTION:
                    self._move_drag(event.pos)
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self._finish_drag(event.pos)

            self.draw()
            if pending_start is not None and pygame.time.get_ticks() >= self.start_press_until:
                return pending_start
            self.clock.tick(FPS)

    def _prepare_tutorial(self):
        self._tutorial_queue = [
            (hint_id, text) for cards, hint_id, text in (
                (self.gold_cards, STORAGE_HINT_ID, STORAGE_HINT_TEXT),
                (self.silver_cards, SILVER_STORAGE_HINT_ID, SILVER_STORAGE_HINT_TEXT),
                (self.black_cards, BLACK_STORAGE_HINT_ID, BLACK_STORAGE_HINT_TEXT),
            ) if cards and profile_manager.is_tutorial_pending(self.profile_slot, hint_id)
        ]
        self._show_next_tutorial()

    def _show_next_tutorial(self):
        if self._tutorial_queue:
            hint_id, text = self._tutorial_queue.pop(0)
            frame = load_scaled_image("GameplayPage/Frame.png", target_size=(378, 548))
            self.tutorial_hint = TutorialHint(
                self.screen.get_size(), frame, self.font_path,
                hint_id=hint_id, text=text,
            )


class PositioningPage(SilverBlackPage):
    """Choose cards that Positioning guarantees in the next starting hand."""

    def __init__(self, screen, font_path, deck_cards, selection_limit, lang_dict=None):
        super().__init__(
            screen,
            font_path,
            silver_cards=[],
            black_cards=[],
            gold_cards=[],
            lang_dict=lang_dict,
        )
        self.deck_cards = list(deck_cards or [])
        try:
            requested_limit = max(0, int(selection_limit or 0))
        except (TypeError, ValueError):
            requested_limit = 0
        self.selection_target = min(requested_limit, len(self.deck_cards))
        self.selected_card_indices = []
        self.positioning_page_index = 0
        self.prompt_font = pygame.font.Font(self.font_path, 27)
        self.selection_badge_font = pygame.font.Font(self.font_path, 21)
        self.positioning_action_font_cache = {}
        self.positioning_turns_font_cache = {}
        self.positioning_card_turns = dict(MARKET_CARD_TURNS)

        self.panel_rect = panel_rect(self.screen.get_size())
        self.background = self._load_image(os.path.join("RoundPage", "SilverBlack.png"), self.panel_rect.size)
        self.card_width, self.card_height = CARD_SIZE
        self.placeholder = self._load_placeholder()
        self.negative_card_overlay = self._load_image(os.path.join("Cards", "Arts", "Negative.png"), CARD_SIZE)
        self.title_font = pygame.font.Font(self.font_path, 32)
        self.positioning_content = pygame.Rect(self.panel_rect.x + 40, self.panel_rect.y + 170,
                                               self.panel_rect.width - 80, self.panel_rect.height - 270)
        _, slots, _ = deck_layout(self.positioning_content,
                                 [("", list(enumerate(range(POSITIONING_CARDS_PER_PAGE))))])
        self.positioning_card_rects = [rect for _, _, rect in slots]

        button_y = self.panel_rect.bottom - 82
        self.next_button, self.next_button_pressed = create_next_button(font_path)
        self.next_button_disabled = self.next_button.copy()
        self.next_button_disabled.set_alpha(110)
        self.next_button_sound = load_button_sound()
        self._next_pending = False
        self._next_press_until = None
        self.positioning_continue_button_rect = self.next_button.get_rect(
            center=(self.panel_rect.centerx, self.panel_rect.bottom - 120)
        )
        self.positioning_prev_button_rect = pygame.Rect(self.panel_rect.centerx - 190, button_y, 120, 54)
        self.positioning_next_button_rect = pygame.Rect(self.panel_rect.centerx + 70, button_y, 120, 54)

    @property
    def positioning_page_count(self):
        return max(
            1,
            (len(self.deck_cards) + POSITIONING_CARDS_PER_PAGE - 1)
            // POSITIONING_CARDS_PER_PAGE,
        )

    def _visible_positioning_entries(self):
        start = self.positioning_page_index * POSITIONING_CARDS_PER_PAGE
        visible_count = min(POSITIONING_CARDS_PER_PAGE, max(0, len(self.deck_cards) - start))
        entries = [(start + index, self.deck_cards[start + index], self.positioning_card_rects[index])
                   for index in range(visible_count)]
        return entries

    def _hovered_card(self, pos):
        for _deck_index, card_id, rect in self._visible_positioning_entries():
            if rect.collidepoint(pos):
                return card_id, "card"
        return None, None

    def _tooltip_content(self, card_id, kind):
        from gameplay_page import FIELD_CARD_TOOLTIPS

        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            normalized = card_id
        if normalized in FIELD_CARD_TOOLTIPS:
            return FIELD_CARD_TOOLTIPS[normalized]
        return super()._tooltip_content(card_id, kind)

    def _toggle_positioning_card(self, deck_index):
        if not 0 <= deck_index < len(self.deck_cards):
            return False
        if deck_index in self.selected_card_indices:
            self.selected_card_indices.remove(deck_index)
            return True
        if len(self.selected_card_indices) >= self.selection_target:
            return False
        self.selected_card_indices.append(deck_index)
        return True

    def _positioning_selection_complete(self):
        return len(self.selected_card_indices) == self.selection_target

    def _selected_positioning_cards(self):
        return [self.deck_cards[index] for index in self.selected_card_indices]

    def _draw_positioning_button(self, rect, label, enabled=True):
        hovered = enabled and rect.collidepoint(self.mouse_pos())
        color = BUTTON_HOVER_COLOR if hovered else BUTTON_COLOR
        if not enabled:
            color = (218, 210, 194)
        pygame.draw.rect(self.screen, color, rect, border_radius=4)
        pygame.draw.rect(self.screen, PAPER_COLOR, rect, 3, border_radius=4)
        text_color = PAPER_COLOR if enabled else (145, 138, 130)
        surface = self.continue_button_font.render(_tr(label), True, text_color)
        self.screen.blit(surface, surface.get_rect(center=rect.center))

    def _draw_positioning_background(self):
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))
        draw_panel(self.screen, self.panel_rect, self.background)

    def _draw_positioning_card_values(self, card_id, rect):
        try:
            normalized_id = int(card_id)
        except (TypeError, ValueError):
            return

        action_value = PRICE_CARD_ACTIONS.get(normalized_id)
        if action_value is not None:
            investment_bonus = get_card_investment_bonus(card_id)
            if investment_bonus > 0:
                action_value = (
                    action_value - investment_bonus
                    if action_value < 0
                    else action_value + investment_bonus
                )
            draw_card_action_text(
                self.screen,
                normalized_id,
                {normalized_id: action_value},
                rect.x,
                rect.y,
                rect.size,
                self.font_path,
                PAPER_COLOR,
                self.positioning_action_font_cache,
            )
        draw_card_turns_text(
            self.screen,
            normalized_id,
            self.positioning_card_turns,
            rect.x,
            rect.y,
            rect.size,
            self.font_path,
            PAPER_COLOR,
            self.positioning_turns_font_cache,
        )
        draw_bid_modifier_text(
            self.screen,
            normalized_id,
            rect.x,
            rect.y,
            rect.size,
            self.font_path,
        )

    @adaptive_draw
    def draw(self):
        self._draw_positioning_background()
        title = self.title_font.render(_tr("Positioning"), True, PAPER_COLOR)
        self.screen.blit(
            title,
            title.get_rect(center=(self.panel_rect.centerx, self.panel_rect.y + 72)),
        )
        prompt = (
            f"Выберите карты для стартовой руки: "
            f"{len(self.selected_card_indices)} / {self.selection_target}"
        )
        prompt_surface = self.prompt_font.render(_tr(prompt), True, PAPER_COLOR)
        self.screen.blit(
            prompt_surface,
            prompt_surface.get_rect(center=(self.panel_rect.centerx, self.panel_rect.y + 142)),
        )

        def draw_card(deck_index, card_id, rect):
            self._draw_placeholder(rect, PAPER_COLOR)
            self._draw_card(card_id, rect)
            self._draw_positioning_card_values(card_id, rect)
            if deck_index not in self.selected_card_indices:
                return
            pygame.draw.rect(self.screen, GOLD, rect, 4, border_radius=4)

        draw_grid(self.screen, self.positioning_content, [], self._visible_positioning_entries(),
                  0, self.prompt_font, draw_card)

        rect = self.positioning_continue_button_rect
        button = self.next_button
        if self._next_pending:
            if self._next_press_until is None:
                self._next_press_until = pygame.time.get_ticks() + 110
            button = self.next_button_pressed
            rect = button.get_rect(center=rect.move(0, 3).center)
        elif not self._positioning_selection_complete():
            button = self.next_button_disabled
        elif rect.collidepoint(self.mouse_pos()):
            button = button.copy()
            button.fill((230, 230, 230, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.screen.blit(button, rect)
        if self.positioning_page_count > 1:
            has_previous = self.positioning_page_index > 0
            has_next = self.positioning_page_index + 1 < self.positioning_page_count
            self._draw_positioning_button(self.positioning_prev_button_rect, "Пред.", has_previous)
            self._draw_positioning_button(self.positioning_next_button_rect, "След.", has_next)
            page_text = self.prompt_font.render(
                _tr(f"{self.positioning_page_index + 1} / {self.positioning_page_count}"),
                True,
                PAPER_COLOR,
            )
            self.screen.blit(
                page_text,
                page_text.get_rect(center=(self.panel_rect.centerx, self.positioning_prev_button_rect.centery)),
            )
        self._draw_card_tooltip()
        self.present()

    def _press_next(self):
        if self._positioning_selection_complete() and not self._next_pending:
            self._next_pending = True
            if self.next_button_sound:
                self.next_button_sound.play()

    def _handle_positioning_mouse_down(self, position):
        if self.positioning_continue_button_rect.collidepoint(position):
            self._press_next()
            return None
        if self.positioning_prev_button_rect.collidepoint(position):
            if self.positioning_page_index > 0:
                self.positioning_page_index -= 1
            return None
        if self.positioning_next_button_rect.collidepoint(position):
            if self.positioning_page_index + 1 < self.positioning_page_count:
                self.positioning_page_index += 1
            return None
        for deck_index, _card_id, rect in self._visible_positioning_entries():
            if rect.collidepoint(position):
                self._toggle_positioning_card(deck_index)
                break
        return None

    def run(self):
        while True:
            for event in self.events():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self._next_pending:
                    continue
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        self._press_next()
                    if event.key == pygame.K_LEFT and self.positioning_page_index > 0:
                        self.positioning_page_index -= 1
                    if (
                        event.key == pygame.K_RIGHT
                        and self.positioning_page_index + 1 < self.positioning_page_count
                    ):
                        self.positioning_page_index += 1
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._handle_positioning_mouse_down(event.pos)

            self.draw()
            if self._next_press_until is not None and pygame.time.get_ticks() >= self._next_press_until:
                return self._selected_positioning_cards()
            self.clock.tick(FPS)


class ReplicationSilverPage(SilverBlackPage):
    """Single-kind storage view used to choose a card for Replication."""

    show_current_card_bonuses = False

    def __init__(self, screen, font_path, silver_cards, lang_dict=None, card_kind="silver"):
        self.replication_kind = "gold" if card_kind == "gold" else "silver"
        stored_cards = list(silver_cards or [])
        super().__init__(
            screen,
            font_path,
            stored_cards if self.replication_kind == "silver" else [],
            black_cards=[],
            gold_cards=stored_cards if self.replication_kind == "gold" else [],
            lang_dict=lang_dict,
        )
        self.replication_cards = self.gold_cards if self.replication_kind == "gold" else self.silver_cards
        self.replication_color = GOLD if self.replication_kind == "gold" else SILVER
        self.replication_title = "Репликация Плюс" if self.replication_kind == "gold" else "Репликация"
        self.replication_prompt = (
            "Выберите золотую карту, которую хотите скопировать"
            if self.replication_kind == "gold"
            else "Выберите серебряную карту, которую хотите скопировать"
        )
        self.selected_index = None
        self.title_font = pygame.font.Font(self.font_path, 58)
        self.prompt_font = pygame.font.Font(self.font_path, 30)
        self.silver_rects = self._build_row_rects(
            CARD_ROW_SLOTS,
            y=335,
            gap=INVENTORY_ROW_GAP,
        )
        self.silver_label_surface = self.row_label_font.render(
            _tr(self._get_text("LifecycleGold", "Золотые карты")
            if self.replication_kind == "gold"
            else self._get_text("LifecycleSilver", "Серебряные карты")),
            True,
            PAPER_COLOR,
        )
        self.silver_label_rect = self.silver_label_surface.get_rect(
            midbottom=(self.panel_rect.centerx, self.silver_rects[0].top - 24)
        )
        self.confirm_button_rect = pygame.Rect(0, 0, 230, 70)
        self.confirm_button_rect.center = (
            self.panel_rect.centerx - 135,
            self.panel_rect.bottom - 125,
        )
        self.back_button_rect = pygame.Rect(0, 0, 230, 70)
        self.back_button_rect.center = (
            self.panel_rect.centerx + 135,
            self.panel_rect.bottom - 125,
        )

    def _silver_index_at(self, position):
        for index, rect in enumerate(self.silver_rects):
            if index < len(self.replication_cards) and rect.collidepoint(position):
                return index
        return None

    def _handle_mouse_down(self, position):
        if self.back_button_rect.collidepoint(position):
            return "back"
        if self.confirm_button_rect.collidepoint(position):
            if self.selected_index is not None:
                return self.replication_cards[self.selected_index]
            return None
        selected_index = self._silver_index_at(position)
        if selected_index is not None:
            self.selected_index = selected_index
        return None

    def _hovered_card(self, pos):
        index = self._silver_index_at(pos)
        if index is None:
            return None, None
        return self.replication_cards[index], self.replication_kind

    def _draw_background(self):
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))
        if self.background:
            self.screen.blit(self.background, self.panel_rect.topleft)
        else:
            pygame.draw.rect(self.screen, (235, 220, 190), self.panel_rect)
            pygame.draw.rect(self.screen, PAPER_COLOR, self.panel_rect, 3)

    def _draw_centered_text(self, text, font, center, color=PAPER_COLOR):
        surface = font.render(_tr(text), True, color)
        self.screen.blit(surface, surface.get_rect(center=center))

    def _draw_button(self, rect, label, enabled=True):
        draw_ornate_action(self, rect, label, enabled)

    @adaptive_draw
    def draw(self):
        self._draw_background()
        self._draw_centered_text(
            self.replication_title,
            self.title_font,
            (self.panel_rect.centerx, self.panel_rect.y + 125),
        )
        self._draw_centered_text(
            self.replication_prompt,
            self.prompt_font,
            (self.panel_rect.centerx, self.panel_rect.y + 190),
        )
        self.screen.blit(self.silver_label_surface, self.silver_label_rect)

        for index, rect in enumerate(self.silver_rects):
            self._draw_placeholder(rect, self.replication_color)
            if index < len(self.replication_cards):
                self._draw_card(self.replication_cards[index], rect)
            if index == self.selected_index:
                pygame.draw.rect(
                    self.screen,
                    GOLD,
                    rect.inflate(10, 10),
                    4,
                    border_radius=4,
                )

        self._draw_button(
            self.confirm_button_rect,
            "Выбрать",
            enabled=self.selected_index is not None,
        )
        self._draw_button(self.back_button_rect, "Назад")
        self._draw_card_tooltip()
        self.present()

    def run(self):
        while True:
            for event in self.events():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return None
                    if (
                        event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
                        and self.selected_index is not None
                    ):
                        return self.replication_cards[self.selected_index]
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    result = self._handle_mouse_down(event.pos)
                    if result == "back":
                        return None
                    if result is not None:
                        return result

            self.draw()
            self.clock.tick(FPS)


class ReplicationGoldPage(ReplicationSilverPage):
    """Gold-only storage view used to choose a card for Replication+."""

    def __init__(self, screen, font_path, gold_cards, lang_dict=None):
        super().__init__(
            screen,
            font_path,
            gold_cards,
            lang_dict=lang_dict,
            card_kind="gold",
        )
