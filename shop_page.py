from gameplay_pause import PauseMenuMixin
from adaptive_page import AdaptivePage, adaptive_draw
from app_settings import card_information_enabled
from next_button import create_next_button, draw_ornate_action
from localization import get_language, translate as _tr
import os
import sys
from gameplay_hand_hover import HAND_HOVER_SCALE

import native_render as pygame

import game_state
from game_stats import get_level_run_losses
from deck_view import CARD_SIZE, deck_layout, draw_grid, draw_panel, draw_scrollbar, panel_rect
import profile_manager
from asset_loaders import load_scaled_image
from sound_assets import load_button_sound, load_sound, load_card_hover_sound
from gameplay_tutorial import (GOLD_SHOP_HINT_ID, GOLD_SHOP_HINT_TEXT,
                               REROLL_SHOP_HINT_ID, REROLL_SHOP_HINT_TEXT,
                               FIRST_SHOP_HINT_ID, FIRST_SHOP_HINT_TEXT,
                               INVESTMENT_HINT_ID, INVESTMENT_HINT_TEXT, TutorialHint)
from card_catalog import CARD_IMAGE_BASE_IDS, MARKET_CARD_TURNS, PRICE_CARD_ACTIONS, get_card_image_base_id
from gameplay_card_rendering import (
    draw_bear_modifier_text,
    draw_bid_modifier_text,
    draw_preview_card_action,
    draw_preview_card_turns,
)
from round_page_assets import load_round_page_static_assets
from shared_utils import wrap_text
from shop_card_stats import record_shop_card_offers
from card_acquisition_stats import record_card_offers
from shop_purchases import buy_card_or_license
from silver_black_page import (
    CARD_TOOLTIPS,
    ReplicationGoldPage,
    ReplicationSilverPage,
    windfall_tooltip_description,
)


SCREEN_WIDTH = 1680
SCREEN_HEIGHT = 1050
FPS = 60

PAPER_COLOR = (83, 76, 70)
SHOP_BALANCE_INSET_X = 170
SHOP_BALANCE_OFFSET_Y = 138
SHOP_BALANCE_ICON_SIZE = 54
BUTTON_COLOR = (238, 228, 205)
BUTTON_HOVER_COLOR = (248, 239, 216)
SOLD_COLOR = (78, 112, 82)
DISABLED_OVERLAY = (238, 228, 205, 170)
PANEL_SIZE = (1440, 900)
PANEL_POS = ((SCREEN_WIDTH - PANEL_SIZE[0]) // 2, (SCREEN_HEIGHT - PANEL_SIZE[1]) // 2)
GAMEPLAY_CARD_SIZE = (142, 244)
OFFER_DROP_MS = 450
OFFER_DROP_STAGGER_MS = 200
OFFER_EXIT_MS = 220

SPECIAL_ASSETS = {
    "market_refresh": ("Market Refresh", os.path.join("Shop", "Market Refresh.png")),
    "moratorium": ("Мораторий", os.path.join("Shop", "Moratorium.png")),
    "delisting": ("Делистинг", os.path.join("Shop", "Delisting.png")),
    "trader": ("Трейдер", os.path.join("Shop", "Trader.png")),
    "profit": ("Прибыль", os.path.join("Shop", "Profit.png")),
    "underwriter": ("Андеррайтер", os.path.join("Shop", "Underwriter.png")),
    "bailout": ("Бейлаут", os.path.join("Shop", "Bailout.png")),
    "price_cut": ("PriceCut", os.path.join("Shop", "Price Cut.png")),
    "long": ("Лонг", os.path.join("Shop", "Long.png")),
    "derivative": ("Дериватив", os.path.join("Shop", "Derivative.png")),
    "junk_bond": ("Джанк-бонд", os.path.join("Shop", "Junk Bond.png")),
    "issuer": ("Эмитент", os.path.join("Shop", "Issuer.png")),
    "flash_issue": ("Flash Issue", os.path.join("Shop", "Flash Issue.png")),
    "bank": ("Банк", os.path.join("Shop", "Bank.png")),
    "multibagger": ("Мультбэггер", os.path.join("Shop", "Multibagger.png")),
    "variance": ("Дисперсия", os.path.join("Shop", "Variance.png")),
    "loan": ("Ссуда", os.path.join("Shop", "Loan.png")),
    "correction": ("Коррекция", os.path.join("Shop", "Correction.png")),
    "diversification": ("Диверсификация", os.path.join("Shop", "Diversification.png")),
    "expansion": ("Экспансия", os.path.join("Shop", "Expansion.png")),
    "opportunity": ("Opportunity", os.path.join("Shop", "Opportunity.png")),
    "bill_of_exchange": (
        "Вексель",
        os.path.join("Shop", "Bill of Exchange.png"),
    ),
    "disclosure": ("Disclousure", os.path.join("Shop", "Disclousure.png")),
    "price_support": ("Price Support", os.path.join("Shop", "Price Support.png")),
    "protective_put": ("Protective Put", os.path.join("Shop", "Protective Put.png")),
    "compounding": ("Compounding", os.path.join("Shop", "Compouding.png")),
    "replication": ("Репликация", os.path.join("Shop", "Replication.png")),
    "replication_plus": ("Репликация Плюс", os.path.join("Shop", "Replication+.png")),
    "screening": ("Скрининг", os.path.join("Shop", "Screening.png")),
    "capital_preservation": (
        "Сохранение капитала",
        os.path.join("Shop", "Capital Preservation.png"),
    ),
    "mirroring": ("Зеркалирование", os.path.join("Shop", "Mirroring.png")),
    "retention": ("Удержание", os.path.join("Shop", "Retention.png")),
    "deal_flow": ("Deal Flow", os.path.join("Shop", "Deal Flow.png")),
}

SPECIAL_DESCRIPTIONS = {
    "market_refresh": "Даёт 5 перебросов. Максимальный запас перебросов - 10",
    "flash_issue": "Добавляет одно место для серебряной, чёрной или золотой карты на один раунд. После раунда карта из исчезнувшего места возвращается в хранилище, а серебряная карта удаляется.",
    "moratorium": "Позволяет временно исключить одну золотую карту, которая вам не нравится. Она не будет попадаться в игре следующие 20 забегов",
    "delisting": "Удаляет одну выбранную карту из колоды.",
    "trader": "Позволяет продать одну карту из колоды.",
    "profit": "Увеличивает награду за каждую следующую победу на 1 наполеондор.",
    "underwriter": "Даёт две разные случайные редкие серебряные карты.",
    "bailout": "Снижает цель следующих 5 раундов на 20%. Пока действует, не появляется в магазине.",
    "price_cut": "Навсегда снижает цель этого уровня на 4%.",
    "long": "Вложите 2 наполеондора сейчас и получите 6 наполеондоров через 4 раунда.",
    "derivative": "Увеличивает руку на одну карту до конца забега.",
    "junk_bond": "Вложите 2 наполеондора: 60% получить 6, 30% потерять ставку, 10% вернуть 2.",
    "issuer": "Открывает новый слот для чёрных, серебряных и золотых карт.",
    "bank": "Начисляет 25% на остаток наполеондоров на старте раунда. Бонусы текущего раунда не учитываются. Проценты кратны 0.5.",
    "multibagger": "Добавляет случайную золотую карту в текущем забеге.",
    "variance": "Усиливает все карты Upside и Downside на 1 процентный пункт до конца забега.",
    "loan": "Сразу даёт 5 наполеондоров, но повышает цели текущего босса на 20%.",
    "correction": "Позволяет продать до трёх карт: серебряные по 2, золотые по 4 наполеондора. Чёрные карты продать нельзя.",
    "diversification": "Сразу добавляет одну карту на продажу в текущий и каждый следующий магазин до конца забега.",
    "expansion": "Сразу добавляет ещё одно предложение в текущий и каждый следующий магазин.",
    "opportunity": "До конца забега в серебряный слот можно ставить также чёрные и золотые карты.",
    "bill_of_exchange": "Сразу снижает цены в текущем магазине и до конца забега даёт скидку 25% на карты, предложения, лицензии и инвестиции. Цены округляются до 0,5 наполеондора.",
    "disclosure": "Показывает игровые вероятности в течение следующих 5 раундов.",
    "price_support": "Немного увеличивает вероятность роста тех акций, в которые вы вложились. Действует 5 раундов. Можно иметь не более трёх таких предложений одновременно",
    "protective_put": "Один раз спасёт ваши акции от падения. Одновременно можно купить не более трёх таких предложений",
    "compounding": "Увеличивает каждое следующее усиление в разделе инвестиций с 1 до 2.",
    "replication": "Позволяет выбрать и скопировать одну имеющуюся серебряную карту, если в хранилище есть свободное место.",
    "replication_plus": "Позволяет выбрать и скопировать одну имеющуюся золотую карту, если в хранилище есть свободное место.",
    "screening": "Показывает пять случайных доступных предложений. Одно из них можно выбрать бесплатно.",
    "capital_preservation": "После поражения сохраняет все золотые карты и переносит их в следующий забег.",
    "mirroring": "Дублирует любую выбранную карту текущей колоды. Дубликат сохраняется после победы над боссом.",
    "retention": "После победы над текущим боссом позволяет сохранить одну временную карту для следующего босса.",
    "deal_flow": "Добавляет 10 процентных пунктов к вероятности появления редких золотых карт и предложений.",
}

INVESTMENT_ASSET = ("Инвестиции", os.path.join("Shop", "Investment.png"))
INVESTMENT_DESCRIPTION = (
    "Усиливает одну постоянную карту роста, падения, взлёта или снижения на {amount} до конца забега. "
    "Доступно одно усиление за магазин."
)

CARD_DESCRIPTIONS = {
    225: "Перед банкротством или биржевым крахом продаёт затронутые акции по цене до падения.",
    222: "Снижает цель раунда на 10%.",
    223: "Снижает цель раунда на 20%.",
    224: "Снижает цель раунда на 40%.",
    304: "Никто не знает, что эта карта делает.",
    305: "В три раза увеличивает Rebate эффект",
    126: "Никто не знает, что эта карта делает.",
    221: "Никто не знает, что эта карта делает.",
    438: "Никто не знает, что эта карта делает.",
    439: "За каждую сыгранную карту Shareholder даёт сумму, равную текущей цене акции C.",
    440: "В начале раунда рынки B и C один раз копируют цену и вероятности рынка A. Затем каждый рынок изменяется независимо.",
    441: "Каждый раз, когда акция А достигла цены 100, добавляет множитель 1 к общему эффекту Rebate. Повысить множитель можно только один раз за раунд",
    442: "Удваивает полный эффект карт, усиленных инвестициями. Несколько копий умножают эффект повторно.",
    443: "Добавляет 2 к Gain/Drop картам",
    448: "Увеличивает добор на одну карту.",
    447: "Каждая сыгранная карта Upside или Downside усиливает собственный эффект на 1 процентный пункт до конца забега.",
    446: "За каждую карту Gain или Drop, усиленную инвестициями до +10 или −10 и выше по модулю, утраивает эффект Rebate.",
    445: "Каждая сыгранная карта Crash или Bankruptcy увеличивает множитель эффекта Rebate на 0,5.",
    444: "Добавляет 4 к Gain/Drop картам",
    437: "Начисляет 20% на остаток наличных денег.",
    205: "Отключает все Conditions уровня на время действия карты. Также блокирует попадание в колоду карт Shareholder",
    118: "Устанавливает цены всех акций на 10.",
    119: "Устанавливает цены всех акций на 20.",
    120: "Устанавливает цены всех акций на 30.",
    121: "Устанавливает цены всех акций на 50.",
    122: "Устанавливает цены всех акций на 100.",
    123: "Parity: устанавливает цены всех трёх акций на их среднее значение, округлённое до ближайшего целого.",
    124: "Accumulation: удваивает номинал и длительность следующей выложенной Gain/Drop-карты. Ожидание не ограничено по ходам, но усиление не переходит в следующий раунд.",
    125: "Breakout: можно сыграть только на последнем игровом ходу. С шансом 70% удваивает цены акций, которыми владеет игрок.",
    17: "Умножает цену выбранной акции на 2 на один ход.",
    18: "Умножает цену выбранной акции на 2 на два хода.",
    20: "Regulation: случайный рыночный бросок выбранной акции будет Flat 2 хода.",
    21: "Regulation: случайный рыночный бросок выбранной акции будет Flat 3 хода.",
    22: "Выбранные акции никогда не будут падать. Никакие карты не смогут опустить их цену. Всегда приходит в стартовой руке.",
    23: "После End Turn, в порядке очереди карт, один раз копирует цену, шаг роста/падения и вероятности падения, роста и флэта рынка слева. До конца хода можно перемещать. Играется на B или C.",
    24: "После End Turn, в порядке очереди карт, один раз копирует цену, шаг роста/падения и вероятности падения, роста и флэта рынка справа. До конца хода можно перемещать. Играется на A или B.",
    117: "Крах: после розыгрыша устанавливает цены всех акций на 2.",
    401: "Медведь: снижает цель на 2%. После каждой победы снижение увеличивается ещё на 2%.",
    402: "Форвардная торговля: каждый сыгранный Shareholder добавляет один ход.",
    403: "Грант: добавляет 8 к стартовым деньгам.",
    404: "Flat: отключает случайные падения и взлёты акций. Рыночный бросок всегда Flat.",
    405: "Insider: первые два хода акции C гарантированно растут.",
    406: "Gambling: усиливает карты Upside и Downside.",
    409: "Momentum: после случайного роста или падения акция повторяет то же движение ещё раз.",
}

CARD_NAMES = {
    225: "Stop-Loss",
    222: "Flash Sale −10%",
    223: "Flash Sale −20%",
    224: "Flash Sale −40%",
    304: "25%",
    305: "100%",
    126: "25%",
    221: "25%",
    118: "BID 10",
    119: "BID 20",
    120: "BID 30",
    121: "BID 50",
    122: "BID 100",
    123: "Parity",
    124: "Accumulation",
    125: "Breakout",
    212: "Манипуляция",
    213: "Concentration",
    110: "Рибейт",
    111: "Снижение долга",
    112: "Ролловер",
    113: "Банкротство A",
    114: "Банкротство B",
    115: "Банкротство C",
    116: "Продление",
    201: "Рибейт",
    202: "Фьючерс",
    203: "Фьючерс",
    204: "Контанго",
    205: "Controlling Stake",
    206: "Корзинная торговля",
    207: "Форвардная торговля",
    208: "Ролловер",
    209: "Frugality",
    210: "Catalyst",
    211: "Short Seller",
    214: "Грант",
    215: "Вексель",
    216: "Набоб",
    217: "Облигация",
    218: "Облигация",
    219: "Облигация",
    220: "Страхование",
    17: "Рост",
    18: "Рост",
    20: "Regulation",
    21: "Regulation",
    22: "Blue Chips",
    23: "Copy Left",
    24: "Copy Right",
    117: "Крах",
    401: "Медведь",
    402: "Форвардная торговля",
    403: "Грант",
    404: "Flat",
    405: "Insider",
    406: "Gambling",
}

CARD_DESCRIPTIONS.update(
    {
        407: "Продаёт акции за 130% от их стоимости. Каждый раз, когда акции A падают, это число увеличивается ещё на 2%.",
        408: "Hedger: один раз за раунд позволяет взять любую карту из колоды в руку, если есть место.",
        410: "Добавляет к эффекту Rebate по 2% за каждый имеющийся наполеондор.",
        411: "На четвёртом ходу акции, которыми владеет игрок, гарантированно растут.",
        412: "На четвёртом и восьмом ходах акции, которыми владеет игрок, гарантированно растут.",
        413: "Удваивает вероятность падения акций, которыми игрок не владеет.",
        414: "Усиливает числовые процентные эффекты карт на 15 процентных пунктов (не касается карт Upside и Downside).",
        415: "Если игрок четыре хода подряд ничего не покупает и не продаёт, в конце четвёртого такого хода цена акций A увеличивается в 3 раза.",
        416: "Даёт 5 наполеондоров, если ни один из трёх рынков не вырос (флэт или падение). Если все три рынка во флэте, даёт 8 наполеондоров вместо 5.",
        417: "Перед началом раунда позволяет выбрать 2 карты, которые гарантированно попадут в стартовую руку.",
        418: "Перед началом раунда позволяет выбрать 3 карты, которые гарантированно попадут в стартовую руку.",
        419: "После первого роста удерживаемой акции каждый следующий последовательный рост дополнительно умножает её цену на 1.2. Flat, падение или продажа акции прерывают её серию.",
        420: "С шансом 15% увеличивает в 1,5 раза цены всех акций, которыми владеет игрок.",
        421: "В начале раунда устанавливает стартовую цену акций A на 6 долларов.",
        422: "Снижает цель третьего и четвёртого обычных раундов на 30%. В остальных раундах и боях с боссами не действует.",
        423: "Каждый Shareholder в руке добавляет 20 процентных пунктов к итоговому эффекту Rebate.",
        424: "Увеличивает шаг роста и падения каждого рынка на 2.",
        425: "Увеличивает шаг роста и падения каждого рынка на 4.",
        game_state.WINDFALL_CARD_ID: CARD_TOOLTIPS[game_state.WINDFALL_CARD_ID][1],
        427: "Показывает игровые вероятности и немного усиливает все карты с вероятностями",
        428: "Даёт 7 наполеондоров при завершении хода, если все карты из колоды выложены на поле.",
        429: "Пока активна, убирает из игры все Upside и Downside, а также стартового Shareholder. Полученные позднее Shareholder остаются.",
        430: "С вероятностью 25% показывает следующий рыночный бросок и позволяет переиграть ход.",
        431: "Каждый раз, когда вы выбираете сложный раунд (H), вы добавляете 10% к итоговому эффекту Rebate",
        432: "Гарантирует, что за ход упадёт хотя бы одна акция.",
        433: "Гарантирует две Drop-карты в стартовой руке, если они есть в колоде.",
        436: "Отключает все Conditions уровня на время действия карты: раунд проходит по обычным правилам. Также блокирует попадание в колоду каждую вторую карту Shareholder",
        434: "В конце раунда даёт 1 наполеондор за каждого Shareholder в колоде.",
        435: "Добавляет 4% к итоговому эффекту Rebate если сыграна только одна карта за ход и 2% если сыграно только две карты",
    }
)
CARD_NAMES.update(
    {
        407: "Rebate",
        408: "Hedger",
        409: "Momentum",
        410: "Uptrend",
        411: "Spoofing",
        412: "Spoofing+",
        413: "Shakeout",
        414: "Catalyst",
        415: "Surge",
        416: "Sideway",
        417: "Positioning",
        418: "Positioning+",
        419: "Continuation",
        420: "Advance",
        421: "Issue Price",
        422: "Markdown",
        423: "Stewardship",
        424: "Volatility",
        425: "Volatility+",
        426: "Windfall",
        427: "Disclosure",
        428: "Full Deployment",
        429: "Concentration",
        430: "Waterloo",
        431: "Risk Premium",
        432: "Selling Pressure",
        433: "Downside Risk",
        434: "Shareholder Base",
        435: "Efficiency",
        436: "Golden Stake",
        437: "Cash Yield",
        438: "25%",
        439: "Shareholder Value",
        440: "Standardization",
        441: "Overvaluation",
        442: "Leverage",
        443: "Uplift",
        444: "Uplift+",
        445: "Strategic Default",
        446: "Dividend",
        448: "Allowance",
        447: "Amplification",
    }
)

LICENSE_EFFECT_DESCRIPTIONS = {
    225: "Перед банкротством или биржевым крахом продаёт затронутые акции по цене до падения.",
    126: "Никто не знает, что эта карта делает.",
    221: "Никто не знает, что эта карта делает.",
    123: "Устанавливает цены всех трёх акций на их среднее значение, округлённое до ближайшего целого.",
    124: "Удваивает номинал и количество ходов следующей выложенной Gain/Drop-карты. Действует, пока такая карта не будет выложена, но усиление не переходит в следующий раунд.",
    125: "Можно сыграть только на последнем игровом ходу. С шансом 70% удваивает цены акций, которыми владеет игрок.",
    212: "Если игрок владеет акциями C и цена C упала в этом ходу, сразу даёт 4 акции A.",
    213: "Пока активна, убирает из игры все Upside и Downside.",
    118: "Устанавливает цены всех акций на 10.",
    119: "Устанавливает цены всех акций на 20.",
    120: "Устанавливает цены всех акций на 30.",
    121: "Устанавливает цены всех акций на 50.",
    122: "Устанавливает цены всех акций на 100.",
    112: "Продлевает действие всех карт роста и падения на 1 ход, включая уже сыгранные.",
    113: "Устанавливает цену акций компании A на 2.",
    114: "Устанавливает цену акций компании B на 2.",
    115: "Устанавливает цену акций компании C на 2.",
    203: "Добавляет 2 хода к длительности раунда.",
    204: "Удваивает силу всех карт роста и падения. Несколько копий умножают эффект повторно.",
    205: "Отключает все Conditions уровня на время действия карты. Также блокирует попадание в колоду карт Shareholder",
    207: "За каждые две сыгранные карты акционера добавляет 1 ход к раунду.",
    209: "Переносит все неиспользованные ходы в следующий раунд.",
    210: "Усиливает числовые процентные эффекты карт на 10 процентных пунктов (не касается карт Upside и Downside).",
    211: "Если вы вложили все деньги в акции, которые упали 5 раз, вы сразу выигрываете. Не работает на боссах",
    214: "Добавляет 4 к стартовым деньгам в начале раунда.",
    215: "После победы снижает цены всех предложений в следующем магазине на 50%.",
    216: "Удваивает всю прибыль, полученную за раунд, после применения остальных бонусов.",
    217: "После победы приносит дополнительно 5 наполеондоров.",
    218: "После победы приносит дополнительно 10 наполеондоров.",
    219: "После победы приносит дополнительно 15 наполеондоров.",
    220: "В обычном раунде превращает поражение в победу. Недостающая сумма добавляется к цели следующего обычного раунда. Не работает против боссов.",
}

SHOP_CARD_ACTIONS = dict(PRICE_CARD_ACTIONS)
SHOP_CARD_TURNS = dict(MARKET_CARD_TURNS)
DECK_CARD_BASES = dict(CARD_IMAGE_BASE_IDS)
DECK_CARD_ACTIONS = dict(PRICE_CARD_ACTIONS)
DECK_CARD_TURNS = dict(MARKET_CARD_TURNS)


def format_napoleondors(value):
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0.0
    if amount.is_integer():
        return str(int(amount))
    return f"{amount:.1f}".rstrip("0").rstrip(".")


from runtime_diagnostics import game_action


class ShopPage(PauseMenuMixin, AdaptivePage):
    """Intermediate shop screen shown after a completed round."""

    def __init__(
        self,
        screen,
        font_path,
        level_number=1,
        napoleondors=0,
        lang_dict=None,
        discount_percent=0,
        stats_enabled=False,
        defeated_count=0,
        bosses_required=None,
        rounds_remaining=None,
        profile_slot=None,
        visit=None,
    ):
        self.init_viewport(screen)
        self.profile_slot = profile_slot
        self.visit = visit
        self.stats_enabled = stats_enabled
        self.tutorial_hint = None
        self.clock = pygame.time.Clock()
        self.init_pause_menu(font_path, lang_dict or {})
        self.font_path = font_path
        self.level_number = int(level_number or 1)
        self.defeated_count = max(0, int(defeated_count or 0))
        self.bosses_required = (
            max(1, int(bosses_required)) if bosses_required is not None else None
        )
        self.rounds_remaining = (
            max(0, int(rounds_remaining)) if rounds_remaining is not None else None
        )
        self.lang_dict = lang_dict or {}
        self.napoleondors = float(napoleondors or 0)
        self.discount_percent = max(0, min(100, int(discount_percent or 0)))
        self.first_level3_shop = bool(
            self.level_number == 3 and profile_slot
            and not profile_manager.load_profile(profile_slot).get("level3_shop_visited", False)
        )
        self.level_run_losses = (
            get_level_run_losses(self.level_number, profile_manager.get_stats_file(profile_slot))
            if profile_slot and game_state.is_price_cut_offer_available(self.level_number) else 0
        )
        run_state = game_state.boss_progress.setdefault(self.level_number, game_state.new_boss_progress_state())
        self._shop_history = run_state.setdefault("shop_history", [])
        if visit is not None and "offers" in visit:
            self._restore_visit_offers(visit)
            pending = visit.get("pending_assortment")
            self._pending_assortment = (0, pending) if pending else None
        else:
            self.offers = game_state.generate_shop_offers(
                level_number=self.level_number, discount_percent=self.discount_percent,
                defeated_count=self.defeated_count, bosses_required=self.bosses_required,
                rounds_remaining=self.rounds_remaining, guarantee_gold=self.first_level3_shop,
            )
            self.sold_offer_indexes = set()
            self._pending_assortment = None
            self._price_cut_assistance_pending = False
            self._ensure_price_cut_assistance()
            self._remember_shop()
            self._save_visit()
            if stats_enabled:
                record_card_offers(self.offers)
                record_shop_card_offers(self.level_number, self.offers, CARD_NAMES)
        self.message = ""
        self.offer_image_cache = {}

        assets = load_round_page_static_assets()
        self.round_background = assets["background"]
        self.round_koordinates = assets["koordinates"]
        self.panel_rect = pygame.Rect(PANEL_POS, PANEL_SIZE)
        self.background = self._load_image(os.path.join("RoundPage", "SilverBlack.png"), PANEL_SIZE)
        self.coin_image = self._load_image(
            os.path.join("Shop", "Other", "Napoleondor.png"), (SHOP_BALANCE_ICON_SIZE,) * 2
        )
        self.category_signs = self._load_category_signs()
        self._category_sign_cache = {}
        self._coin_image_cache = {}
        if self.coin_image:
            self._coin_image_cache[self.coin_image.get_size()] = self.coin_image
        self._coin_text_cache = {}

        self.title_font = pygame.font.Font(font_path, 72)
        self.balance_font = pygame.font.Font(font_path, 48)
        self.small_font = pygame.font.Font(font_path, 30)
        self.next_button, self.next_button_pressed = create_next_button(font_path)
        self._next_pending = False
        self._next_press_until = None
        self.button_rect = self.next_button.get_rect()
        self.button_rect.center = (self.panel_rect.centerx, self.panel_rect.bottom - 120)
        self.next_button_sound = load_button_sound()
        artwork = self._load_image(os.path.join("Shop", "Other", "Reroll.png"))
        artwork = artwork.subsurface(artwork.get_bounding_rect(min_alpha=10))
        reroll_width = SHOP_BALANCE_ICON_SIZE
        self.reroll_button = pygame.transform.smoothscale(
            artwork, (reroll_width, round(reroll_width * artwork.get_height() / artwork.get_width()))
        )
        pressed_artwork = pygame.transform.rotate(artwork, -30)
        press_scale = 0.96 * reroll_width / artwork.get_width()
        self.reroll_button_pressed = pygame.transform.smoothscale(
            pressed_artwork, tuple(round(size * press_scale) for size in pressed_artwork.get_size())
        )
        self.reroll_rect = self.reroll_button.get_rect()
        self._reroll_pending = False
        self._reroll_press_until = None
        self.offer_image_box = (200, 296)
        self.card_offer_size = GAMEPLAY_CARD_SIZE
        self._offer_label_surface_cache = {}
        self.offer_rects = self._build_offer_rects()
        self.offer_drop_sound = load_sound(os.path.join("Sounds", "Drop Var.wav"))
        self.sold_stamp = self._load_image(os.path.join("Shop", "Other", "SoldStamp.png"))
        self.purchase_stamp_sound = load_sound(os.path.join("Sounds", "Stamp.wav"))
        self._purchase_stamps = {}
        self.card_hover_sound = load_card_hover_sound()
        self._hovered_offer = None
        self._offer_animation = {
            "started": None, "outgoing": [],
            "incoming": list(range(len(self.offers))), "sounded": set(),
        }

    def _save_visit(self):
        if not getattr(self, "profile_slot", None):
            return
        if getattr(self, "visit", None) is not None:
            self.visit.update(
                discount_percent=self.discount_percent,
                offers=[dict(offer) for offer in self.offers],
                sold_offer_indexes=sorted(self.sold_offer_indexes),
                pending_assortment=self._pending_assortment[1] if self._pending_assortment else None,
                price_cut_assistance_pending=self._price_cut_assistance_pending,
            )
        profile_manager.save_progress_from_game_state(self.profile_slot)

    def _restore_visit_offers(self, visit):
        price_cut_available = game_state.is_price_cut_offer_available(self.level_number)
        self._price_cut_assistance_pending = price_cut_available and visit.get("price_cut_assistance_pending", False)
        self.offers = []
        self.sold_offer_indexes = set()
        sold = set(visit["sold_offer_indexes"])
        for old_index, offer in enumerate(visit["offers"]):
            if not price_cut_available and offer.get("special_id") == "price_cut":
                continue
            if old_index in sold:
                self.sold_offer_indexes.add(len(self.offers))
            self.offers.append(dict(offer))

    def _can_reroll(self):
        return (game_state.are_shop_rerolls_available(self.level_number)
                and game_state.get_shop_rerolls() > 0
                and not self._next_pending and not self._reroll_pending
                and not self._pending_assortment and self._offer_animation is None)

    def _start_reroll(self):
        if not self._can_reroll():
            return False
        self._reroll_pending = True
        self._reroll_press_until = None
        if self.next_button_sound:
            self.next_button_sound.play()
        return True

    def _remember_shop(self):
        keys = sorted({game_state.shop_offer_key(offer) for offer in self.offers
                       if game_state.shop_offer_key(offer) is not None})
        self._shop_history.append(keys)
        del self._shop_history[:-3]

    def _reroll_shop(self):
        if (not game_state.are_shop_rerolls_available(self.level_number)
                or game_state.get_shop_rerolls() <= 0):
            return False
        history = getattr(self, "_shop_history", [])
        excluded = {key for shop in history[-3:] for key in shop}
        # Include offers added by Expansion/Diversification since the last draw.
        excluded.update(game_state.shop_offer_key(offer) for offer in getattr(self, "offers", [])
                        if game_state.shop_offer_key(offer) is not None)
        recent_history = [list(shop) for shop in history[-3:]]
        current_keys = {game_state.shop_offer_key(offer) for offer in getattr(self, "offers", [])
                        if game_state.shop_offer_key(offer) is not None}
        if recent_history:
            recent_history[-1] = sorted(set(recent_history[-1]) | current_keys)
        elif current_keys:
            recent_history.append(sorted(current_keys))
        # A free shop reward covers the first assortment only.
        reroll_discount = 0 if self.discount_percent == 100 else self.discount_percent
        offers = game_state.generate_shop_offers(
            level_number=self.level_number, discount_percent=reroll_discount,
            defeated_count=self.defeated_count, bosses_required=self.bosses_required,
            rounds_remaining=self.rounds_remaining, advance_shop_cooldown=False,
            excluded_offer_keys=excluded,
            recent_shop_history=recent_history,
        )
        if not any(offer.get("kind") != "investment" for offer in offers):
            return False
        if not game_state.spend_shop_reroll():
            return False
        self.discount_percent = reroll_discount
        previous = self._capture_offer_layout()
        if history:
            history[-1] = sorted(set(history[-1]) | {
                game_state.shop_offer_key(offer) for offer in self.offers
                if game_state.shop_offer_key(offer) is not None})
        game_action("shop.reroll", offers=offers, remaining=game_state.get_shop_rerolls())
        self.offers = offers
        self._shop_history = history
        self._remember_shop()
        self.sold_offer_indexes.clear()
        self._purchase_stamps.clear()
        self._hovered_offer = None
        self.offer_image_cache.clear()
        self._offer_label_surface_cache.clear()
        self.message = ""
        self._ensure_price_cut_assistance()
        self.offer_rects = self._build_offer_rects()
        self._offer_animation = {
            "started": None,
            "outgoing": [tile[:2] for tile in (previous or {}).values()],
            "incoming": list(range(len(self.offers))), "sounded": set(),
        }
        self._save_visit()
        if self.stats_enabled:
            record_card_offers(self.offers)
            record_shop_card_offers(self.level_number, self.offers, CARD_NAMES)
        return True

    def _draw_reroll_button(self):
        if not game_state.are_shop_rerolls_available(self.level_number):
            return
        button = self.reroll_button
        amount = self.balance_font.render(str(game_state.get_shop_rerolls()), True, PAPER_COLOR)
        gap = 12
        width = button.get_width() + gap + amount.get_width()
        self.reroll_rect.midleft = (
            self.panel_rect.left + SHOP_BALANCE_INSET_X - width // 2,
            self.panel_rect.top + SHOP_BALANCE_OFFSET_Y,
        )
        center = self.reroll_rect.center
        if self._reroll_pending:
            if self._reroll_press_until is None:
                self._reroll_press_until = pygame.time.get_ticks() + 110
            button = self.reroll_button_pressed
            center = (center[0], center[1] + 3)
        elif not self._can_reroll() or self.reroll_rect.collidepoint(self.mouse_pos()):
            button = button.copy()
            color = 170 if not self._can_reroll() else 230
            button.fill((color, color, color, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.screen.blit(button, button.get_rect(center=center))
        self.screen.blit(amount, amount.get_rect(
            midleft=(self.reroll_rect.right + gap, self.reroll_rect.centery)
        ))

    def _load_image(self, path, size=None):
        if not os.path.exists(path):
            print(f"WARNING: Shop asset not found: {path}")
            return None
        image = pygame.image.load(path).convert_alpha()
        if size:
            image = pygame.transform.smoothscale(image, size).convert_alpha()
        return image

    def _draw_centered_text(self, text, font, center, color=PAPER_COLOR):
        surface = font.render(_tr(str(text)), True, color)
        rect = surface.get_rect(center=center)
        self.screen.blit(surface, rect)

    def _load_category_signs(self):
        sheet = self._load_image(os.path.join(
            "Shop", "Other", "Винтажные гравированные вывески@endsection.png"))
        if sheet is None:
            return {}
        signs = {}
        width, height = sheet.get_size()
        for kind, column, row in (("card", 0, 0), ("special", 1, 0),
                                  ("license", 0, 1), ("investment", 1, 1)):
            left, top = column * width // 2, row * height // 2
            right, bottom = (column + 1) * width // 2, (row + 1) * height // 2
            sign = sheet.subsurface((left, top, right - left, bottom - top)).copy()
            # Remove only the connected pale backdrop, preserving light engraving
            # inside each frame. Keep the supplied sheet as the source artwork.
            background = pygame.mask.from_threshold(
                sign, (255, 255, 255, 255), (35, 35, 35, 255)
            ).connected_component((0, 0))
            alpha = background.to_surface(
                setcolor=(255, 255, 255, 0), unsetcolor=(255, 255, 255, 255))
            sign.blit(alpha, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            # Soften the dark category plaques without changing their alpha mask.
            sign.fill((18, 18, 18), special_flags=pygame.BLEND_RGB_ADD)
            # Retain the masked RGBA pixels when rendering at native resolution.
            sign.invalidate_pixels()
            signs[kind] = sign.subsurface(sign.get_bounding_rect()).copy()
        return signs

    def _category_sign(self, kind, rect):
        source = self.category_signs.get(kind)
        if source is None:
            return None
        key = (kind, rect.width, rect.height)
        if key not in self._category_sign_cache:
            scale = min((rect.width + 24) / source.get_width(),
                        rect.height / source.get_height())
            size = (max(1, round(source.get_width() * scale)),
                    max(1, round(source.get_height() * scale)))
            self._category_sign_cache[key] = pygame.transform.smoothscale(source, size)
        return self._category_sign_cache[key]

    def _build_offer_rects(self):
        # Every layout starts from the full-size artwork, including after a
        # previous assortment change reduced the available width.
        self.offer_image_box = (200, 296)
        self.card_offer_size = GAMEPLAY_CARD_SIZE
        width = 176
        height = 380
        y = self.panel_rect.y + 265
        slot_gap = 22
        group_gap = 120
        groups = [
            ("card", [offer for offer in self.offers if offer.get("kind") == "card"]),
            ("special", [offer for offer in self.offers if offer.get("kind") == "special"]),
            ("license", [offer for offer in self.offers if offer.get("kind") == "license"]),
            ("investment", [offer for offer in self.offers if offer.get("kind") == "investment"]),
        ]
        groups = [(kind, offers) for kind, offers in groups if offers]
        offer_count = sum(len(offers) for _kind, offers in groups)
        if offer_count >= 8:
            width = 142
            slot_gap = 12
            group_gap = 50
            self.offer_image_box = (136, 296)
        elif offer_count >= 7:
            width = 158
            slot_gap = 16
            group_gap = 60
            self.offer_image_box = (150, 296)
        elif offer_count >= 6:
            group_gap = 80
        total_width = sum(len(offers) * width + max(0, len(offers) - 1) * slot_gap for _kind, offers in groups)
        total_width += max(0, len(groups) - 1) * group_gap
        available_width = self.panel_rect.right - self.panel_rect.left - 40
        if offer_count and total_width > available_width:
            spacing_width = total_width - offer_count * width
            width = max(1, (available_width - spacing_width) // offer_count)
            total_width = offer_count * width + spacing_width
            self.offer_image_box = (min(self.offer_image_box[0], width - 6), 296)
            card_width = min(GAMEPLAY_CARD_SIZE[0], width)
            self.card_offer_size = (card_width, round(card_width * GAMEPLAY_CARD_SIZE[1] / GAMEPLAY_CARD_SIZE[0]))
        x = self.panel_rect.centerx - total_width // 2
        rects = []
        self.category_rects = []
        for kind, offers in groups:
            group_width = len(offers) * width + max(0, len(offers) - 1) * slot_gap
            self.category_rects.append((kind, pygame.Rect(x, y - 84, group_width, 74)))
            for _offer in offers:
                rects.append(pygame.Rect(x, y, width, height))
                x += width + slot_gap
            x += group_gap - slot_gap
        return rects

    def _offer_label_surface(self, text, max_width):
        cache_key = (get_language(), str(text), int(max_width))
        cached = self._offer_label_surface_cache.get(cache_key)
        if cached is not None:
            return cached
        for size in range(30, 11, -2):
            font = self.small_font if size == 30 else pygame.font.Font(self.font_path, size)
            surface = font.render(_tr(str(text)), True, PAPER_COLOR)
            if size == 12 and surface.get_width() > max_width:
                ratio = max_width / surface.get_width()
                surface = pygame.transform.smoothscale(surface, (max(1, int(max_width)), max(1, round(surface.get_height() * ratio))))
            if surface.get_width() <= max_width or size == 12:
                self._offer_label_surface_cache[cache_key] = surface
                return surface

    def _offer_label(self, offer):
        if offer.get("kind") in ("card", "license"):
            card_id = int(offer.get("card_id", 0) or 0)
            name = CARD_NAMES.get(card_id, f"Карта {card_id}")
            if offer.get("kind") == "license":
                return name
            return name
        if offer.get("kind") == "investment":
            return INVESTMENT_ASSET[0]
        return SPECIAL_ASSETS.get(offer.get("special_id"), (str(offer.get("special_id")), None))[0]

    def _offer_image(self, offer):
        card_id = None
        if offer.get("kind") in ("card", "license"):
            card_id = int(offer.get("card_id", 0) or 0)
            path = os.path.join("Cards", f"Card_{get_card_image_base_id(card_id)}.png")
        elif offer.get("kind") == "investment":
            _label, path = INVESTMENT_ASSET
        else:
            _label, path = SPECIAL_ASSETS.get(offer.get("special_id"), ("", None))
            if not path:
                return None

        cache_key = (offer.get("kind"), card_id) if card_id is not None else ("special", path)
        if cache_key in self.offer_image_cache:
            return self.offer_image_cache[cache_key]
        image = self._load_image(path)
        if image:
            if card_id is not None:
                size = self.card_offer_size
            else:
                box_width, box_height = self.offer_image_box
                scale = min(box_width / image.get_width(), box_height / image.get_height())
                size = (
                    max(1, round(image.get_width() * scale)),
                    max(1, round(image.get_height() * scale)),
                )
            image = pygame.transform.smoothscale(image, size).convert_alpha()
            if card_id in SHOP_CARD_ACTIONS:
                draw_preview_card_action(
                    image,
                    SHOP_CARD_ACTIONS[card_id],
                    card_id,
                    size[0],
                    size[1],
                    self.font_path,
                    PAPER_COLOR,
                    adjust_mode="shop",
                )
            if card_id in SHOP_CARD_TURNS:
                draw_preview_card_turns(
                    image,
                    SHOP_CARD_TURNS[card_id],
                    card_id,
                    size[0],
                    size[1],
                    self.font_path,
                    PAPER_COLOR,
                )
            draw_bid_modifier_text(image, card_id, 0, 0, size, self.font_path)
            draw_bear_modifier_text(
                image,
                card_id,
                0,
                0,
                size,
                self.font_path,
                PAPER_COLOR,
                adjust_mode="shop",
            )
        self.offer_image_cache[cache_key] = image
        return image

    def _offer_description(self, offer):
        if offer.get("kind") == "license":
            card_id = int(offer.get("card_id", 0) or 0)
            card_name = CARD_NAMES.get(card_id, f"Карта {card_id}")
            effect_text = LICENSE_EFFECT_DESCRIPTIONS.get(
                card_id,
                "Добавляет эту карту в пул будущих забегов.",
            )
            return (
                f"Открывает карту {card_name}: теперь она может появляться "
                f"в следующих забегах. {effect_text}"
            )
        if offer.get("kind") == "card":
            card_id = int(offer.get("card_id", 0) or 0)
            if card_id == game_state.WINDFALL_CARD_ID:
                return windfall_tooltip_description()
            description = CARD_DESCRIPTIONS.get(card_id, f"Добавляет карту {card_id} в вашу колоду.")
            if card_id == 431:
                description = (
                    f"{description} Текущий бонус карты: "
                    f"+{game_state.get_risk_premium_card_bonus_percent()}%."
                )
            return description
        if offer.get("kind") == "investment":
            return INVESTMENT_DESCRIPTION.format(
                amount=game_state.get_investment_upgrade_amount()
            )
        return SPECIAL_DESCRIPTIONS.get(offer.get("special_id"), "")

    def _draw_hover_description(self):
        offer_index = self._offer_at(self.mouse_pos())
        text = ""
        if offer_index is not None and offer_index not in self.sold_offer_indexes:
            text = self._offer_description(self.offers[offer_index])
        elif self.message:
            text = self.message
        if not text:
            return

        lines = wrap_text(text, self.small_font, 1080, color=PAPER_COLOR)
        line_height = self.small_font.get_linesize()
        center_y = self.panel_rect.bottom - 202
        start_y = center_y - ((len(lines) - 1) * line_height) // 2
        for line_index, line in enumerate(lines):
            self._draw_centered_text(
                line,
                self.small_font,
                (self.panel_rect.centerx, start_y + line_index * line_height),
            )

    def _draw_coin_amount(self, amount, center, font):
        amount_text = format_napoleondors(amount)
        text_key = (id(font), amount_text)
        text = self._coin_text_cache.get(text_key)
        if text is None:
            text = font.render(_tr(amount_text), True, PAPER_COLOR)
            self._coin_text_cache[text_key] = text
        coin_width = 0
        if self.coin_image:
            coin_width = SHOP_BALANCE_ICON_SIZE if font is self.balance_font else 30
        total_width = text.get_width() + (coin_width + 12 if coin_width else 0)
        start_x = center[0] - total_width // 2
        if self.coin_image:
            coin_size = (coin_width, coin_width)
            coin = self._coin_image_cache.get(coin_size)
            if coin is None:
                coin = pygame.transform.smoothscale(self.coin_image, coin_size).convert_alpha()
                self._coin_image_cache[coin_size] = coin
            coin_rect = coin.get_rect(midleft=(start_x, center[1]))
            self.screen.blit(coin, coin_rect.topleft)
            start_x = coin_rect.right + 12
        self.screen.blit(text, text.get_rect(midleft=(start_x, center[1])))

    def _draw_offer(self, index, offer, rect, *, image_offset_y=0, show_details=True):
        image = self._offer_image(offer)
        stamp_age = self._purchase_stamp_age(offer, start=show_details)
        if image is not None and show_details and index not in self.sold_offer_indexes and self._offer_at(self.mouse_pos()) == index:
            image = pygame.transform.smoothscale(image, tuple(round(v * HAND_HOVER_SCALE) for v in image.get_size()))
        image_rect = image.get_rect() if image else pygame.Rect(0, 0, *self.offer_image_box)
        image_rect.center = (rect.centerx, rect.y + 148 + image_offset_y)
        if 170 <= stamp_age < 350:
            from gameplay_page import GameplayPage
            image_rect.move_ip(*GameplayPage._get_finance_report_shake("flying", stamp_age - 170))
        if image:
            self.screen.blit(image, image_rect.topleft)

        if show_details and get_language() != "ENG":
            label = self._offer_label_surface(self._offer_label(offer), rect.width + 12)
            self.screen.blit(label, label.get_rect(center=(rect.centerx, rect.y + 318)))
        if show_details:
            self._draw_coin_amount(offer.get("cost", 0), (rect.centerx, rect.y + 360), self.small_font)

        if index in self.sold_offer_indexes:
            self._draw_sold_stamp(image_rect, stamp_age)
        elif stamp_age < 500:
            self._draw_sold_stamp(image_rect, stamp_age)

    def _purchase_stamp_age(self, offer, *, start=True):
        stamps = getattr(self, "_purchase_stamps", {})
        key = id(offer)
        if key not in stamps:
            return 10000
        now = pygame.time.get_ticks()
        if stamps[key] is None:
            if not start:
                return 0
            stamps[key] = now
            if self.purchase_stamp_sound:
                self.purchase_stamp_sound.play()
        return now - stamps[key]

    def _draw_sold_stamp(self, rect, age):
        stamp = getattr(self, "sold_stamp", None)
        if stamp is None:
            return
        scale = 1 + 1.4 * (1 - min(1, max(0, age) / 170)) ** 2
        width = max(1, round(rect.width * .88 * scale))
        mark = pygame.transform.smoothscale(stamp, (width, max(1, round(width * stamp.get_height() / stamp.get_width()))))
        self.screen.blit(mark, mark.get_rect(center=rect.center))

    def _offer_at(self, pos):
        if getattr(self, "_offer_animation", None) is not None:
            return None
        for index, rect in enumerate(self.offer_rects):
            if index < len(self.offers) and rect.collidepoint(pos):
                return index
        return None

    def _update_offer_hover_sound(self):
        index = self._offer_at(self.mouse_pos())
        offer = (self.offers[index] if index is not None
                 and index not in self.sold_offer_indexes else None)
        if offer is not None and offer is not getattr(self, "_hovered_offer", None):
            sound = getattr(self, "card_hover_sound", None)
            if sound is not None:
                sound.play()
        self._hovered_offer = offer

    def _capture_offer_layout(self):
        if not hasattr(self, "_offer_animation"):
            return None
        layout = {}
        screen = self.screen
        try:
            for index, (offer, rect) in enumerate(zip(self.offers, self.offer_rects)):
                tile = pygame.Surface((rect.width + 12, rect.height), pygame.SRCALPHA)
                self.screen = tile
                self._draw_offer(index, offer, pygame.Rect(6, 0, rect.width, rect.height), show_details=False)
                image = self._offer_image(offer)
                layout[id(offer)] = (tile, rect.copy(), image.get_size() if image is not None else None)
        finally:
            self.screen = screen
        return layout

    def _animate_offer_layout(self, previous):
        if previous is None:
            return
        outgoing, incoming = [], []
        for index, (offer, rect) in enumerate(zip(self.offers, self.offer_rects)):
            old = previous.get(id(offer))
            image = self._offer_image(offer)
            size = image.get_size() if image is not None else None
            if old is None or old[1] != rect or old[2] != size:
                incoming.append(index)
                if old is not None:
                    outgoing.append(old[:2])
        self._offer_animation = ({
            "started": None, "outgoing": outgoing,
            "incoming": incoming, "sounded": set(),
        } if incoming or outgoing else None)

    def _draw_animated_offers(self):
        animation = getattr(self, "_offer_animation", None)
        now = pygame.time.get_ticks()
        if animation is not None and animation["started"] is None:
            animation["started"] = now
        elapsed = now - animation["started"] if animation is not None else 0
        exit_ms = OFFER_EXIT_MS if animation is not None and animation["outgoing"] else 0
        incoming = {index: order for order, index in enumerate(animation["incoming"])} if animation else {}
        clip = self.screen.get_clip()
        inner = self.panel_rect.inflate(-64, -76)
        self.screen.set_clip(clip.clip(inner))
        try:
            if animation is not None and elapsed < exit_ms:
                progress = elapsed / exit_ms
                for tile, rect in animation["outgoing"]:
                    # The whole old tile leaves before its smaller replacements
                    # enter, so a layout change never snaps between scales.
                    y = round(rect.y + (inner.top - rect.height - rect.y) * progress ** 2)
                    self.screen.blit(tile, (rect.x - 6, y))
            for index, (offer, rect) in enumerate(zip(self.offers, self.offer_rects)):
                if index not in incoming:
                    self._draw_offer(index, offer, rect)
                    continue
                age = elapsed - exit_ms - incoming[index] * OFFER_DROP_STAGGER_MS
                if age < 0:
                    continue
                progress = min(1.0, age / OFFER_DROP_MS)
                if progress < .75:
                    image = self._offer_image(offer)
                    height = image.get_height() if image is not None else self.offer_image_box[1]
                    start_y = inner.top - 148 - (height + 1) // 2
                    y = round(start_y + (rect.y - start_y) * (progress / .75) ** 2)
                else:
                    bounce = (progress - .75) / .25
                    y = rect.y - round(6 * 4 * bounce * (1 - bounce))
                self._draw_offer(index, offer, rect, image_offset_y=y - rect.y,
                                 show_details=progress >= .75)
                if age >= OFFER_DROP_MS * .75 and index not in animation["sounded"]:
                    animation["sounded"].add(index)
                    if self.offer_drop_sound is not None:
                        self.offer_drop_sound.play()
        finally:
            self.screen.set_clip(clip)
        if animation is not None:
            duration = exit_ms + max(0, len(incoming) - 1) * OFFER_DROP_STAGGER_MS + OFFER_DROP_MS
            if elapsed >= duration:
                self._offer_animation = None

    def _sync_balance(self):
        self.napoleondors = float(game_state.napoleondors or 0)

    def _refresh_current_shop_prices(self):
        temporary_discount = getattr(self, "discount_percent", 0)
        for index, offer in enumerate(self.offers):
            if index in self.sold_offer_indexes:
                continue
            base_cost = game_state.get_shop_offer_base_cost(offer, self.level_number)
            offer["cost"] = game_state.get_discounted_shop_price(
                base_cost,
                temporary_discount,
            )

    def _add_diversification_card(self):
        existing = {offer.get("card_id") for offer in self.offers if offer.get("kind") == "card"}
        pool = [card for card in game_state.build_shop_card_offer_pool(self.level_number)
                if card not in existing]
        if not pool:
            pool = [card for card in game_state.build_all_available_shop_cards(self.level_number)
                    if card not in existing]
        if not pool:
            return
        previous_layout = self._capture_offer_layout()
        card_id = int(game_state.random.choice(pool))
        index = next((i for i, offer in enumerate(self.offers) if offer.get("kind") != "card"),
                     len(self.offers))
        self.offers.insert(index, {
            "kind": "card", "card_id": card_id,
            "cost": game_state.get_discounted_shop_price(
                game_state.SHOP_CARD_COSTS.get(card_id, 1), self.discount_percent),
        })
        if game_state.is_gold_card(card_id):
            game_state.seen_gold_card_ids.add(card_id)
        self.sold_offer_indexes = {i + 1 if i >= index else i for i in self.sold_offer_indexes}
        self.offer_image_cache.clear()
        self.offer_rects = self._build_offer_rects()
        self._animate_offer_layout(previous_layout)

    def _add_expansion_offer(self):
        special_ids = game_state.build_shop_special_offer_pool(
            self.level_number,
            max_offers=1,
            defeated_count=getattr(self, "defeated_count", 0),
            bosses_required=getattr(self, "bosses_required", None),
            rounds_remaining=getattr(self, "rounds_remaining", None),
            excluded_offer_ids={
                offer.get("special_id") for offer in self.offers
                if offer.get("kind") == "special"
            },
        )
        if not special_ids:
            return
        previous_layout = self._capture_offer_layout()
        special_id = special_ids[0]
        if special_id == "correction":
            game_state.correction_shop_cooldown = game_state.CORRECTION_SHOP_COOLDOWN
        index = next(
            (i for i, offer in enumerate(self.offers)
             if offer.get("kind") in ("license", "investment")),
            len(self.offers),
        )
        self.offers.insert(index, {
            "kind": "special",
            "special_id": special_id,
            "cost": game_state.get_discounted_shop_price(
                game_state.get_shop_special_cost(special_id, self.level_number),
                self.discount_percent,
            ),
        })
        self.sold_offer_indexes = {
            i + 1 if i >= index else i for i in self.sold_offer_indexes
        }
        self.offer_image_cache.clear()
        self.offer_rects = self._build_offer_rects()
        self._animate_offer_layout(previous_layout)

    def _activate_free_special_offer(self, special_id):
        temporary_index = len(self.offers)
        self.offers.append(
            {"kind": "special", "special_id": special_id, "cost": 0}
        )
        try:
            self._perform_buy_offer(temporary_index, refresh_assortment=False, temporary=True)
            purchased = temporary_index in self.sold_offer_indexes
        finally:
            self.sold_offer_indexes.discard(temporary_index)
            self.offers.pop()
        if purchased and special_id == "expansion":
            self._add_expansion_offer()
        if purchased and special_id == "diversification":
            self._add_diversification_card()
        return purchased

    def _buy_offer(self, index):
        if not hasattr(self, "_purchase_stamps"):
            return self._perform_buy_offer(index)
        if self._pending_assortment or index in self.sold_offer_indexes or index >= len(self.offers):
            return
        offer = self.offers[index]
        self._purchase_paid = False
        self._perform_buy_offer(index, refresh_assortment=False)
        game_action("shop.purchase", offer=offer, paid=self._purchase_paid, balance=game_state.napoleondors,
                    protective_put_charges=game_state.get_protective_put_charges())
        if self._purchase_paid:
            now = pygame.time.get_ticks()
            self._purchase_stamps[id(offer)] = None
            special = offer.get("special_id")
            if special in ("expansion", "diversification"):
                self._pending_assortment = (now + 500, special)
        if self._purchase_paid or index in self.sold_offer_indexes:
            self._save_visit()

    def _charge_offer(self, cost):
        game_state.spend_napoleondors(cost)
        self._purchase_paid = True

    def _perform_buy_offer(self, index, *, refresh_assortment=True, temporary=False):
        if index in self.sold_offer_indexes or index >= len(self.offers):
            return
        offer = self.offers[index]
        if offer.get("kind") in ("card", "license"):
            purchase = buy_card_or_license(self.level_number, offer)
            if purchase.purchased:
                self._purchase_paid = True
                self._sync_balance()
            if purchase.offer_exhausted:
                self.sold_offer_indexes.add(index)
            if purchase.status == "insufficient_funds":
                self.message = "Недостаточно монет"
            elif purchase.status == "no_space":
                self.message = "Нет места для карты"
            elif purchase.status == "unavailable":
                self.message = "Карта недоступна"
            elif offer["kind"] == "card":
                self.message = "Карта куплена" if purchase.purchased else "Карта уже куплена"
            elif purchase.purchased:
                card_id = purchase.card_id
                self.message = f"Лицензия куплена: {CARD_NAMES.get(card_id, f'Карта {card_id}')}"
            else:
                self.message = "Лицензия уже куплена"
            return

        cost = float(offer.get("cost", 0) or 0)
        if game_state.napoleondors < cost:
            self.message = "Недостаточно монет"
            return

        if offer.get("kind") == "investment":
            selected_card = InvestmentDeckPage(getattr(self, "viewport", self.screen), self.font_path, self.level_number).run()
            if selected_card is None:
                self.message = ""
                return
            if game_state.invest_gain_drop_card(selected_card, self.level_number):
                self._charge_offer(cost)
                self._sync_balance()
                self.sold_offer_indexes.add(index)
                amount = game_state.get_investment_upgrade_amount()
                self.message = "Карта усилена" if amount == 1 else f"Карта усилена на {amount}"
            return

        special_id = offer.get("special_id")
        if special_id == "market_refresh":
            if not game_state.buy_market_refresh(self.level_number):
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["market_refresh"]
            return
        if special_id == "moratorium":
            if not game_state.is_moratorium_offer_available(self.level_number):
                self.message = "Мораторий недоступен"
                return
            if "candidates" not in offer:
                available = game_state.get_moratorium_candidates()
                offer["candidates"] = game_state.random.sample(available, min(10, len(available)))
                if not temporary:
                    self._save_visit()
            candidates = offer["candidates"]
            selected_card = MoratoriumDeckPage(
                getattr(self, "viewport", self.screen), self.font_path, self.level_number, deck=candidates,
            ).run()
            if selected_card is None:
                return
            if selected_card not in candidates or not game_state.buy_moratorium(selected_card, self.level_number):
                self.message = "Мораторий недоступен"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = f"Мораторий: {CARD_NAMES.get(selected_card, selected_card)}. Осталось: 20 забегов."
            return
        if special_id == "delisting":
            selected_card = DelistingDeckPage(getattr(self, "viewport", self.screen), self.font_path, self.level_number).run()
            if selected_card is None:
                self.message = ""
                return
            if game_state.remove_card_from_level_deck(self.level_number, selected_card):
                self._charge_offer(cost)
                self._sync_balance()
                self.sold_offer_indexes.add(index)
                self.message = "Карта удалена"
            return

        if special_id == "trader":
            selected_card = TraderDeckPage(getattr(self, "viewport", self.screen), self.font_path, self.level_number).run()
            if selected_card is None:
                self.message = ""
                return
            total_value, sold_cards = game_state.sell_cards_from_level_deck(
                self.level_number,
                [selected_card],
            )
            if sold_cards:
                self._purchase_paid = True
                self._sync_balance()
                self.sold_offer_indexes.add(index)
                self.message = f"Продано: {format_napoleondors(total_value)}"
            return

        if special_id == "profit":
            self._charge_offer(cost)
            game_state.buy_profit_bonus()
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Премия увеличена"
            return

        if special_id == "underwriter":
            received_cards = game_state.buy_underwriter_cards(level_number=self.level_number)
            if not received_cards:
                self.message = "Нужно два свободных места"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            cards_text = ", ".join(str(card_id) for card_id in received_cards)
            self.message = f"Получены карты: {cards_text}"
            return

        if special_id == "bailout":
            if not game_state.buy_bailout():
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Bailout активирован на 5 раундов"
            return

        if special_id == "flash_issue":
            if not game_state.buy_flash_issue(self.level_number):
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["flash_issue"]
            return

        if special_id == "price_cut":
            if not game_state.buy_price_cut(self.level_number):
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["price_cut"]
            return

        if special_id == "long":
            rounds_remaining = getattr(self, "rounds_remaining", None)
            if not game_state.is_long_offer_available(rounds_remaining):
                self.message = (
                    "До конца забега осталось слишком мало раундов"
                    if rounds_remaining is not None and rounds_remaining <= 2
                    else "Уже активны два Long"
                )
                self.sold_offer_indexes.add(index)
                return
            if not game_state.buy_long_investment(rounds_remaining=rounds_remaining):
                self.message = "Уже активны два Long"
                self.sold_offer_indexes.add(index)
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Long активирован"
            return

        if special_id == "junk_bond":
            self._charge_offer(cost)
            outcome = game_state.resolve_junk_bond(self.level_number)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = {
                "win": "Ваша ставка сыграла",
                "refund": "Ставка возвращена",
            }.get(outcome, "Не повезло")
            return

        if special_id == "issuer":
            new_slot_limit = game_state.buy_issuer_slot()
            if new_slot_limit is None:
                self.sold_offer_indexes.add(index)
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = f"Открыто слотов: {new_slot_limit}"
            return

        if special_id == "bank":
            if not game_state.buy_bank_offer():
                self.sold_offer_indexes.add(index)
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Банк открыт"
            return

        if special_id == "multibagger":
            displayed_card_ids = {
                offer["card_id"] for offer_index, offer in enumerate(self.offers)
                if offer.get("kind") == "card" and offer_index not in self.sold_offer_indexes
            }
            awarded_card = game_state.buy_multibagger_gold_card(
                self.level_number, excluded_card_ids=displayed_card_ids,
            )
            if awarded_card is None:
                self.message = "Нет доступных золотых карт"
                self.sold_offer_indexes.add(index)
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Карта добавлена"
            return

        if special_id == "variance":
            self._charge_offer(cost)
            game_state.buy_variance_offer(1)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Все карты усилены на 1%"
            return

        if special_id == "deal_flow":
            self._charge_offer(cost)
            bonus = game_state.buy_deal_flow()
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = f"Шанс редких карт и предложений увеличен на {bonus}%"
            return

        if special_id == "diversification":
            if not game_state.buy_diversification():
                self.sold_offer_indexes.add(index)
                self.message = "Диверсификация уже куплена"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            card_count = game_state.get_shop_card_offer_slots(self.level_number)
            count_text = "три" if card_count == 3 else "две"
            self.message = f"В магазине теперь предлагаются {count_text} карты"
            if refresh_assortment:
                self._add_diversification_card()
            return

        if special_id == "expansion":
            if not game_state.buy_expansion():
                self.sold_offer_indexes.add(index)
                self.message = "Экспансия уже куплена"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "В магазине теперь больше предложений"
            if refresh_assortment:
                self._add_expansion_offer()
            return

        if special_id == "opportunity":
            if not game_state.buy_opportunity(self.level_number):
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["opportunity"]
            return

        if special_id == "bill_of_exchange":
            if not game_state.buy_bill_of_exchange_offer():
                self.sold_offer_indexes.add(index)
                self.message = "Вексель уже куплен"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self._refresh_current_shop_prices()
            self.message = "Цены снижены на 25%"
            return

        if special_id == "disclosure":
            if not game_state.buy_disclosure():
                self.sold_offer_indexes.add(index)
                self.message = "Disclousure уже действует"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Вероятности открыты на 5 раундов"
            return

        if special_id == "price_support":
            if not game_state.buy_price_support():
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["price_support"]
            return

        if special_id == "protective_put":
            if not game_state.buy_protective_put(self.level_number):
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = SPECIAL_DESCRIPTIONS["protective_put"]
            return

        if special_id == "compounding":
            if not game_state.buy_compounding(self.level_number):
                self.sold_offer_indexes.add(index)
                self.message = "Compounding уже куплен"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Инвестиции теперь усиливают карты на 2"
            return

        if special_id == "replication":
            if not game_state.is_replication_offer_available():
                self.sold_offer_indexes.add(index)
                self.message = "Нет серебряной карты или свободного места"
                return
            selected_card = ReplicationSilverPage(
                getattr(self, "viewport", self.screen),
                self.font_path,
                game_state.silver_cards,
                lang_dict=getattr(self, "lang_dict", None),
            ).run()
            if selected_card is None:
                self.message = ""
                return
            if game_state.buy_replication_card(selected_card) is None:
                self.message = "Карта недоступна"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Серебряная карта добавлена"
            return

        if special_id == "replication_plus":
            if not game_state.is_replication_plus_offer_available():
                self.sold_offer_indexes.add(index)
                self.message = "Нет золотой карты или свободного места"
                return
            selected_card = ReplicationGoldPage(
                getattr(self, "viewport", self.screen),
                self.font_path,
                game_state.gold_cards,
                lang_dict=getattr(self, "lang_dict", None),
            ).run()
            if selected_card is None:
                self.message = ""
                return
            if game_state.buy_replication_plus_card(selected_card) is None:
                self.message = "Карта недоступна"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Золотая карта добавлена"
            return

        if special_id == "mirroring":
            if not game_state.is_mirroring_offer_available(self.level_number):
                self.sold_offer_indexes.add(index)
                self.message = "Зеркалирование больше недоступно"
                return
            selected_card = MirroringDeckPage(
                getattr(self, "viewport", self.screen),
                self.font_path,
                self.level_number,
            ).run()
            if selected_card is None:
                self.message = ""
                return
            if game_state.buy_mirroring_card(self.level_number, selected_card) is None:
                self.message = "Карта недоступна"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Карта продублирована"
            return

        if special_id == "retention":
            if not game_state.buy_retention(
                getattr(self, "defeated_count", 0),
                getattr(self, "bosses_required", None),
            ):
                self.sold_offer_indexes.add(index)
                self.message = "Удержание недоступно"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Удержание активно до победы над боссом"
            return

        if special_id == "screening":
            choices = game_state.build_screening_offer_pool(
                self.level_number,
                offer_count=5,
                excluded_offer_ids={
                    item.get("special_id") for item in self.offers
                    if item.get("kind") == "special"
                    and item.get("special_id") in game_state.SINGLE_ACTIVE_SHOP_OFFERS
                },
                defeated_count=getattr(self, "defeated_count", 0),
                bosses_required=getattr(self, "bosses_required", None),
                rounds_remaining=getattr(self, "rounds_remaining", None),
            )
            if len(choices) < 5:
                self.sold_offer_indexes.add(index)
                self.message = "Недостаточно доступных предложений"
                return
            selected_offer = ScreeningOfferPage(
                getattr(self, "viewport", self.screen),
                self.font_path,
                self.level_number,
                choices,
            ).run()
            if selected_offer is None:
                self.message = ""
                return
            if not self._activate_free_special_offer(selected_offer):
                return
            self._charge_offer(cost)
            self._sync_balance()
            # The free offer can insert another card ahead of Screening.
            self.sold_offer_indexes.add(next(i for i, item in enumerate(self.offers) if item is offer))
            return

        if special_id == "capital_preservation":
            if not game_state.buy_capital_preservation():
                self.sold_offer_indexes.add(index)
                self.message = "Сохранение капитала уже куплено"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Золотые карты защищены"
            return

        if special_id == "loan":
            if not game_state.buy_loan(self.level_number):
                self.sold_offer_indexes.add(index)
                self.message = "Ссуда недоступна"
                return
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Получено 5 наполеондоров"
            return

        if special_id == "correction":
            selected_cards = CorrectionDeckPage(getattr(self, "viewport", self.screen), self.font_path, self.level_number).run()
            if not selected_cards:
                self.message = ""
                return
            sale_value, sold_cards = game_state.sell_correction_cards(
                self.level_number,
                selected_cards,
            )
            if not sold_cards:
                self.message = "Карта недоступна"
                return
            self._charge_offer(cost)
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = (
                f"Продано карт: {len(sold_cards)} на сумму "
                f"{format_napoleondors(sale_value)}"
            )
            return

        if special_id == "derivative":
            if not game_state.is_derivative_offer_available():
                self.sold_offer_indexes.add(index)
                return
            self._charge_offer(cost)
            if game_state.buy_derivative_hand_bonus() is None:
                self._sync_balance()
                self.sold_offer_indexes.add(index)
                return
            self._sync_balance()
            self.sold_offer_indexes.add(index)
            self.message = "Дериватив увеличил руку"
            return

        self.message = "Скоро"

    @adaptive_draw
    def draw(self):
        pending = getattr(self, "_pending_assortment", None)
        if pending and not self.pause_menu_active and pygame.time.get_ticks() >= pending[0]:
            self._pending_assortment = None
            if pending[1] == "expansion":
                self._add_expansion_offer()
            else:
                self._add_diversification_card()
            self._save_visit()
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))

        if self.background:
            self.screen.blit(self.background, self.panel_rect.topleft)
        else:
            pygame.draw.rect(self.screen, (235, 220, 190), self.panel_rect)
            pygame.draw.rect(self.screen, PAPER_COLOR, self.panel_rect, 3)

        self._draw_coin_amount(
            self.napoleondors,
            (self.panel_rect.right - SHOP_BALANCE_INSET_X, self.panel_rect.top + SHOP_BALANCE_OFFSET_Y),
            self.balance_font,
        )

        category_labels = {
            "card": "Карты",
            "special": "Предложения",
            "license": "Лицензии",
            "investment": "Инвестиции",
        }
        self._update_offer_hover_sound()
        self._draw_animated_offers()
        for kind, rect in getattr(self, "category_rects", []):
            sign = self._category_sign(kind, rect)
            if sign is not None:
                self.screen.blit(sign, sign.get_rect(center=rect.center))
            else:
                self._draw_centered_text(category_labels.get(kind, kind.title()), self.small_font, rect.center)

        self._draw_hover_description()

        mouse_pos = self.mouse_pos()
        button = self.next_button
        button_rect = self.button_rect
        if self._next_pending:
            # Start timing at the first drawn press, as on the level Back button.
            if self._next_press_until is None:
                self._next_press_until = pygame.time.get_ticks() + 110
            button = self.next_button_pressed
            button_rect = button.get_rect(center=self.button_rect.move(0, 3).center)
        elif self.button_rect.collidepoint(mouse_pos):
            button = button.copy()
            button.fill((230, 230, 230, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.screen.blit(button, button_rect)

        self._draw_reroll_button()

        if getattr(self, "tutorial_hint", None) is not None:
            self.tutorial_hint.draw(self.screen)
        if self.pause_menu_active:
            self._draw_pause_menu()
        self.present()

    def _prepare_tutorial(self):
        self._tutorial_queue = [
            (hint_id, text) for available, hint_id, text in (
                (True, FIRST_SHOP_HINT_ID, FIRST_SHOP_HINT_TEXT),
                (self.first_level3_shop, GOLD_SHOP_HINT_ID, GOLD_SHOP_HINT_TEXT),
                (game_state.are_shop_rerolls_available(getattr(self, "level_number", 0)),
                 REROLL_SHOP_HINT_ID, REROLL_SHOP_HINT_TEXT),
                (any(offer.get("kind") == "investment" for offer in self.offers),
                 INVESTMENT_HINT_ID, INVESTMENT_HINT_TEXT),
            ) if available and profile_manager.is_tutorial_pending(self.profile_slot, hint_id)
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

    def _ensure_price_cut_assistance(self):
        if (not self.profile_slot
                or not game_state.is_price_cut_offer_available(self.level_number)
                or game_state.get_price_cut_assistance_milestone(self.level_run_losses)
                <= game_state.price_cut_assistance_milestones.get(
                    self.level_number,
                    int(self.level_number in game_state.price_cut_assistance_shown_levels),
                )
                or self._price_cut_assistance_pending):
            return
        cost = game_state.get_discounted_shop_price(
            game_state.get_shop_special_cost("price_cut", self.level_number), self.discount_percent,
        )
        if self.napoleondors < cost:
            return
        available = [(index, offer) for index, offer in enumerate(self.offers)
                     if index not in self.sold_offer_indexes and offer.get("kind") == "special"]
        if not any(offer.get("special_id") == "price_cut" for _, offer in available):
            offer = {"kind": "special", "special_id": "price_cut", "cost": cost}
            if available:
                self.offers[available[0][0]] = offer
            else:
                self.offers.append(offer)
        self._price_cut_assistance_pending = True

    def _record_price_cut_assistance_shown(self):
        if not self._price_cut_assistance_pending:
            return
        game_state.price_cut_assistance_shown_levels.add(self.level_number)
        game_state.price_cut_assistance_milestones[self.level_number] = (
            game_state.get_price_cut_assistance_milestone(self.level_run_losses)
        )
        self._price_cut_assistance_pending = False
        self._save_visit()

    def run(self):
        self._prepare_tutorial()
        visit_recorded = not self.first_level3_shop
        while True:
            closing_hint = (not self.pause_menu_active and self.tutorial_hint is not None
                            and self.tutorial_hint.ready_to_close())
            if closing_hint:
                if (self.tutorial_hint.dont_show_again
                        or self.tutorial_hint.hint_id == REROLL_SHOP_HINT_ID):
                    profile_manager.mark_tutorial_seen(self.profile_slot, self.tutorial_hint.hint_id)
                self.tutorial_hint = None
                self._show_next_tutorial()
            for event in self.events():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self.pause_menu_active:
                    result = self._handle_pause_menu_event(event)
                    if result:
                        return result
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._next_pending = False
                    self._next_press_until = None
                    self.pause_menu_active = True
                    break
                if closing_hint or self._next_pending or self._reroll_pending:
                    continue
                if self.tutorial_hint is not None:
                    if self.tutorial_hint.accepts(event):
                        self.tutorial_hint.start_press(load_button_sound())
                    continue
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        if self.next_button_sound:
                            self.next_button_sound.play()
                        self._next_pending = True
                        continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if (game_state.are_shop_rerolls_available(self.level_number)
                            and self.reroll_rect.collidepoint(event.pos)):
                        self._start_reroll()
                        continue
                    if self.button_rect.collidepoint(event.pos):
                        if self.next_button_sound:
                            self.next_button_sound.play()
                        self._next_pending = True
                        continue
                    offer_index = self._offer_at(event.pos)
                    if offer_index is not None:
                        self._buy_offer(offer_index)

            if self.pause_menu_active:
                self.draw()
                self.clock.tick(FPS)
                continue
            if (self._reroll_pending and self._reroll_press_until is not None
                    and pygame.time.get_ticks() >= self._reroll_press_until):
                self._reroll_shop()
                self._reroll_pending = False
                self._reroll_press_until = None
            if (self._next_pending and self._next_press_until is not None
                    and pygame.time.get_ticks() >= self._next_press_until):
                return "next"
            self._ensure_price_cut_assistance()
            self.draw()
            self._record_price_cut_assistance_shown()
            if not visit_recorded:
                profile = profile_manager.load_profile(self.profile_slot)
                profile["level3_shop_visited"] = True
                profile_manager.save_profile(profile)
                visit_recorded = True
            self.clock.tick(FPS)


class ScreeningOfferPage(ShopPage):
    """Five-offer choice screen opened after buying Screening."""

    def __init__(self, screen, font_path, level_number, special_ids):
        self.init_viewport(screen)
        self.clock = pygame.time.Clock()
        self.font_path = font_path
        self.level_number = int(level_number or 1)
        self.offers = [
            {
                "kind": "special",
                "special_id": special_id,
                "cost": 0,
            }
            for special_id in list(special_ids or [])[:5]
        ]
        self.selected_index = None
        self.offer_image_cache = {}
        self._offer_label_surface_cache = {}
        self.offer_image_box = (176, 296)
        self.card_offer_size = GAMEPLAY_CARD_SIZE

        assets = load_round_page_static_assets()
        self.round_background = assets["background"]
        self.round_koordinates = assets["koordinates"]
        self.panel_rect = pygame.Rect(PANEL_POS, PANEL_SIZE)
        self.background = self._load_image(
            os.path.join("RoundPage", "SilverBlack.png"),
            PANEL_SIZE,
        )
        self.title_font = pygame.font.Font(font_path, 58)
        self.small_font = pygame.font.Font(font_path, 27)
        self.button_font = pygame.font.Font(font_path, 34)

        width = 176
        gap = 34
        total_width = len(self.offers) * width + max(0, len(self.offers) - 1) * gap
        start_x = self.panel_rect.centerx - total_width // 2
        y = self.panel_rect.y + 235
        self.offer_rects = [
            pygame.Rect(start_x + index * (width + gap), y, width, 380)
            for index in range(len(self.offers))
        ]
        self.confirm_rect = pygame.Rect(0, 0, 230, 70)
        self.confirm_rect.center = (
            self.panel_rect.centerx - 135,
            self.panel_rect.bottom - 90,
        )
        self.back_rect = pygame.Rect(0, 0, 230, 70)
        self.back_rect.center = (
            self.panel_rect.centerx + 135,
            self.panel_rect.bottom - 90,
        )

    def _draw_background(self):
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))
        if self.background:
            self.screen.blit(self.background, self.panel_rect.topleft)
        else:
            pygame.draw.rect(self.screen, (235, 220, 190), self.panel_rect)
            pygame.draw.rect(self.screen, PAPER_COLOR, self.panel_rect, 3)

    def _draw_button(self, rect, label, enabled=True):
        draw_ornate_action(self, rect, label, enabled)

    def _draw_choice(self, index, offer, rect):
        image = self._offer_image(offer)
        image_rect = image.get_rect() if image else pygame.Rect(0, 0, *self.offer_image_box)
        image_rect.center = (rect.centerx, rect.y + 148)
        if image:
            self.screen.blit(image, image_rect.topleft)
        if get_language() != "ENG":
            label = self._offer_label_surface(self._offer_label(offer), rect.width + 12)
            self.screen.blit(label, label.get_rect(center=(rect.centerx, rect.y + 318)))
        self._draw_centered_text("Бесплатно", self.small_font, (rect.centerx, rect.y + 360))
        if index == self.selected_index:
            pygame.draw.rect(
                self.screen,
                (184, 134, 11),
                image_rect.inflate(10, 10),
                4,
                border_radius=4,
            )

    def _handle_mouse_down(self, position):
        if self.back_rect.collidepoint(position):
            return "back"
        if self.confirm_rect.collidepoint(position):
            if self.selected_index is not None:
                return self.offers[self.selected_index]["special_id"]
            return None
        selected_index = self._offer_at(position)
        if selected_index is not None:
            self.selected_index = selected_index
        return None

    @adaptive_draw
    def draw(self):
        self._draw_background()
        self._draw_centered_text(
            "Скрининг",
            self.title_font,
            (self.panel_rect.centerx, self.panel_rect.y + 100),
        )
        self._draw_centered_text(
            "Выберите одно бесплатное предложение",
            self.small_font,
            (self.panel_rect.centerx, self.panel_rect.y + 165),
        )
        for index, offer in enumerate(self.offers):
            self._draw_choice(index, offer, self.offer_rects[index])

        hover_index = self._offer_at(self.mouse_pos())
        description_index = hover_index if hover_index is not None else self.selected_index
        if description_index is not None:
            description = self._offer_description(self.offers[description_index])
            lines = wrap_text(description, self.small_font, 1080, color=PAPER_COLOR)
            line_height = self.small_font.get_linesize()
            center_y = self.panel_rect.bottom - 185
            start_y = center_y - ((len(lines) - 1) * line_height) // 2
            for line_index, line in enumerate(lines):
                self._draw_centered_text(
                    line,
                    self.small_font,
                    (self.panel_rect.centerx, start_y + line_index * line_height),
                )

        self._draw_button(
            self.confirm_rect,
            "Выбрать",
            enabled=self.selected_index is not None,
        )
        self._draw_button(self.back_rect, "Назад")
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
                        return self.offers[self.selected_index]["special_id"]
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    result = self._handle_mouse_down(event.pos)
                    if result == "back":
                        return None
                    if result is not None:
                        return result

            self.draw()
            self.clock.tick(FPS)


class DeckCardPage(AdaptivePage):
    title = ""
    prompt = ""
    empty_text = ""
    confirm_text = ""
    cancel_text = "Отмена"
    back_text = "Назад"
    allow_back = True

    def __init__(self, screen, font_path, level_number, deck=None):
        self.init_viewport(screen)
        self.clock = pygame.time.Clock()
        self.font_path = font_path
        self.level_number = int(level_number or 1)
        self.deck = list(deck if deck is not None else game_state.build_permanent_level_deck(self.level_number))
        assets = load_round_page_static_assets()
        self.round_background = assets["background"]
        self.round_koordinates = assets["koordinates"]
        self.panel_rect = panel_rect(self.screen.get_size())
        self.background = self._load_image(os.path.join("RoundPage", "SilverBlack.png"), self.panel_rect.size)
        self.title_font = pygame.font.Font(font_path, 32)
        self.button_font = pygame.font.Font(font_path, 26)
        self.small_font = pygame.font.Font(font_path, 26)
        self.card_size = CARD_SIZE
        self.card_image_cache = {}
        self.selected_index = None
        self.confirming = False
        self.scroll_y = 0
        self.scroll_max = 0
        self.drag_start = None
        self.dragged = False
        self.content_rect = pygame.Rect(self.panel_rect.x + 40, self.panel_rect.y + 125,
                                        self.panel_rect.width - 80, self.panel_rect.height - 315)
        self.close_rect = pygame.Rect(self.panel_rect.right - 64, self.panel_rect.top + 34, 40, 40)
        self.card_rects = self._build_card_rects()
        self.confirm_rect = pygame.Rect(self.panel_rect.centerx - 220, self.panel_rect.bottom - 130, 190, 70)
        self.cancel_rect = pygame.Rect(self.panel_rect.centerx + 30, self.panel_rect.bottom - 130, 190, 70)
        self._pressed_action = None
        self._action_press_until = None
        self.button_sound = load_button_sound()

    def _load_image(self, path, size=None):
        if not os.path.exists(path):
            print(f"WARNING: Shop asset not found: {path}")
            return None
        image = pygame.image.load(path).convert_alpha()
        if size:
            image = pygame.transform.smoothscale(image, size).convert_alpha()
        return image

    def _build_card_rects(self):
        sections = [("", list(enumerate(self.deck)))]
        self.grid_headers, self.grid_entries, height = deck_layout(
            self.content_rect, sections, self.card_size, getattr(self, "sale_label_height", 0))
        self.scroll_max = max(0, height - self.content_rect.height)
        self.scroll_y = min(self.scroll_y, self.scroll_max)
        return [rect.move(0, -self.scroll_y) for _, _, rect in self.grid_entries]

    def _scroll(self, amount):
        self.scroll_y = max(0, min(self.scroll_max, self.scroll_y + amount))
        self.card_rects = [rect.move(0, -self.scroll_y) for _, _, rect in self.grid_entries]

    def _draw_centered_text(self, text, font, center, color=PAPER_COLOR):
        surface = font.render(_tr(str(text)), True, color)
        self.screen.blit(surface, surface.get_rect(center=center))

    def _draw_button(self, rect, text):
        draw_ornate_action(self, rect, text, pressed=self._pressed_action is rect)

    def _card_image(self, card_id):
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            return None
        investment_bonus = game_state.get_investment_bonus(normalized)
        cache_key = (normalized, investment_bonus)
        if cache_key in self.card_image_cache:
            return self.card_image_cache[cache_key]

        base_card_id = DECK_CARD_BASES.get(normalized, normalized)
        image = self._load_image(os.path.join("Cards", f"Card_{base_card_id}.png"), self.card_size)
        if image:
            draw_bid_modifier_text(image, normalized, 0, 0, self.card_size, self.font_path)
        if image and normalized in DECK_CARD_ACTIONS:
            action_value = DECK_CARD_ACTIONS[normalized]
            if investment_bonus > 0:
                action_value = (
                    action_value - investment_bonus
                    if action_value < 0
                    else action_value + investment_bonus
                )
            draw_preview_card_action(
                image,
                action_value,
                normalized,
                self.card_size[0],
                self.card_size[1],
                self.font_path,
                PAPER_COLOR,
            )
        if image and normalized in DECK_CARD_TURNS:
            draw_preview_card_turns(
                image,
                DECK_CARD_TURNS[normalized],
                normalized,
                self.card_size[0],
                self.card_size[1],
                self.font_path,
                PAPER_COLOR,
            )

        self.card_image_cache[cache_key] = image
        return image

    def _card_at(self, pos):
        if not self.content_rect.collidepoint(pos):
            return None
        for index, rect in enumerate(self.card_rects):
            hit_rect = rect.copy()
            hit_rect.height += getattr(self, "sale_label_height", 0) + 2
            if hit_rect.collidepoint(pos):
                return index
        return None

    @staticmethod
    def _tooltip_card_id(card_entry):
        if isinstance(card_entry, (tuple, list)) and len(card_entry) >= 2:
            return card_entry[1]
        return card_entry

    def _card_tooltip_content(self, card_entry):
        card_id = self._tooltip_card_id(card_entry)
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            normalized = card_id
        if normalized in CARD_TOOLTIPS:
            return CARD_TOOLTIPS[normalized]
        return (
            CARD_NAMES.get(normalized, f"Карта {normalized}"),
            CARD_DESCRIPTIONS.get(normalized, "Описание эффекта этой карты пока не задано."),
        )

    def _draw_card_tooltip(self):
        if not card_information_enabled():
            return
        card_index = self._card_at(self.mouse_pos())
        if card_index is None:
            return

        title, description = self._card_tooltip_content(self.deck[card_index])
        width = 460
        padding = 16
        text_width = width - padding * 2
        lines = wrap_text(description, self.small_font, text_width, color=PAPER_COLOR)
        title_height = self.button_font.get_height()
        line_height = self.small_font.get_height() + 4
        height = padding * 2 + title_height + 8 + len(lines) * line_height
        mouse_x, mouse_y = self.mouse_pos()
        x = max(8, min(mouse_x + 20, SCREEN_WIDTH - width - 8))
        y = mouse_y + 20
        if y + height > SCREEN_HEIGHT - 8:
            y = mouse_y - height - 20
        y = max(8, min(y, SCREEN_HEIGHT - height - 8))

        tooltip = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(tooltip, (244, 235, 211, 248), tooltip.get_rect(), border_radius=8)
        pygame.draw.rect(tooltip, PAPER_COLOR, tooltip.get_rect(), 3, border_radius=8)
        tooltip.blit(self.button_font.render(_tr(str(title)), True, PAPER_COLOR), (padding, padding))
        text_y = padding + title_height + 8
        for line in lines:
            tooltip.blit(self.small_font.render(_tr(line), True, PAPER_COLOR), (padding, text_y))
            text_y += line_height
        self.screen.blit(tooltip, (x, y))

    def _draw_background(self):
        if self.round_koordinates:
            self.screen.blit(self.round_koordinates, (0, 0))
        draw_panel(self.screen, self.panel_rect, self.background)

    def _draw_grid_card(self, index, card_id, rect):
        image = self._card_image(card_id)
        if image:
            self.screen.blit(image, rect)
        else:
            pygame.draw.rect(self.screen, BUTTON_COLOR, rect)
            pygame.draw.rect(self.screen, PAPER_COLOR, rect, 2)
        self._draw_card_decoration(card_id, rect)
        selected = index in self.selected_indices if hasattr(self, "selected_indices") else index == self.selected_index
        if selected:
            pygame.draw.rect(self.screen, (170, 130, 66), rect, 3, border_radius=4)

    def _draw_card_decoration(self, card_id, rect):
        pass

    def _selection_message(self):
        if self.confirming and self.selected_index is not None:
            return self.confirm_message(self.deck[self.selected_index])
        return None

    @adaptive_draw
    def draw(self):
        self._draw_background()
        self._draw_centered_text(self.title, self.title_font, (self.panel_rect.centerx, self.panel_rect.y + 52))
        self._draw_centered_text(self.prompt, self.small_font, (self.panel_rect.centerx, self.panel_rect.y + 93))
        if self.allow_back:
            close = self.close_rect
            if self._pressed_action is close:
                close = close.inflate(-2, -2).move(0, 3)
            pygame.draw.line(self.screen, PAPER_COLOR, (close.x + 12, close.y + 12), (close.right - 12, close.bottom - 12), 2)
            pygame.draw.line(self.screen, PAPER_COLOR, (close.right - 12, close.y + 12), (close.x + 12, close.bottom - 12), 2)
        if not self.deck:
            self._draw_centered_text(self.empty_text, self.button_font, self.content_rect.center)
        draw_grid(self.screen, self.content_rect, self.grid_headers, self.grid_entries,
                  self.scroll_y, self.small_font, self._draw_grid_card,
                  extra_height=getattr(self, "sale_label_height", 0) + 2)
        draw_scrollbar(self.screen, self.panel_rect, self.content_rect, self.scroll_y, self.scroll_max)
        message = self._selection_message()
        if message:
            self._draw_centered_text(message, self.button_font,
                                     (self.panel_rect.centerx, self.panel_rect.bottom - 165))
            self._draw_button(self.confirm_rect, self.confirm_text)
            self._draw_button(self.cancel_rect, self.cancel_text)
        elif self.allow_back:
            self._draw_button(self.cancel_rect, self.back_text)
        self._draw_card_tooltip()
        self.present()

    def confirm_message(self, card_id):
        return f"Карта {card_id}?"

    def _is_selectable(self, card):
        return True

    def _handle_click(self, pos):
        if self.allow_back and self.close_rect.collidepoint(pos):
            return "back"
        if self.confirming:
            if self.confirm_rect.collidepoint(pos) and self.selected_index is not None:
                return self.deck[self.selected_index]
            if self.cancel_rect.collidepoint(pos):
                self.selected_index = None
                self.confirming = False
                return None
        elif self.allow_back and self.cancel_rect.collidepoint(pos):
            return "back"
        index = self._card_at(pos)
        if index is not None and self._is_selectable(self.deck[index]):
            self.selected_index = index
            self.confirming = True
        return None

    def _handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and self.allow_back:
            return "back"
        if event.type == pygame.MOUSEWHEEL:
            self._scroll(-event.y * 60)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
            self._scroll(-60 if event.button == 4 else 60)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.content_rect.collidepoint(event.pos):
                self.drag_start = event.pos
                self.drag_scroll_start = self.scroll_y
                self.dragged = False
            else:
                return self._handle_click(event.pos)
        elif event.type == pygame.MOUSEMOTION and self.drag_start is not None:
            delta = event.pos[1] - self.drag_start[1]
            if abs(delta) > 7:
                self.dragged = True
            if self.dragged:
                self._scroll(self.drag_scroll_start - delta - self.scroll_y)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.drag_start is not None:
            self.drag_start = None
            if not self.dragged:
                return self._handle_click(event.pos)
        return None

    def _action_button_at(self, pos):
        if self.allow_back and self.close_rect.collidepoint(pos):
            return self.close_rect
        selecting = self._selection_message() is not None
        if selecting and self.confirm_rect.collidepoint(pos):
            return self.confirm_rect
        if (selecting or self.allow_back) and self.cancel_rect.collidepoint(pos):
            return self.cancel_rect
        return None

    def run(self):
        while True:
            for event in self.events():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self._pressed_action is not None:
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._pressed_action = self._action_button_at(event.pos)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and self.allow_back:
                    self._pressed_action = self.close_rect
                if self._pressed_action is not None:
                    if self.button_sound:
                        self.button_sound.play()
                else:
                    result = self._handle_event(event)
                    if result is not None:
                        return None if result == "back" else result
            if self._action_press_until is not None and pygame.time.get_ticks() >= self._action_press_until:
                button = self._pressed_action
                self._pressed_action = None
                self._action_press_until = None
                result = self._handle_click(button.center)
                if result is not None:
                    return None if result == "back" else result
            self.draw()
            if self._pressed_action is not None and self._action_press_until is None:
                self._action_press_until = pygame.time.get_ticks() + 110
            self.clock.tick(FPS)


class DelistingDeckPage(DeckCardPage):
    title = "Делистинг"
    prompt = "Выберите карту для удаления"
    empty_text = "В колоде нет карт"
    confirm_text = "Удалить"

    def _is_selectable(self, card):
        return not game_state.is_rebate_protected_by_windfall(card)

    def confirm_message(self, card_id):
        return f"Удалить карту {card_id}?"


class MoratoriumDeckPage(DeckCardPage):
    title = "Мораторий"
    prompt = "Выберите золотую карту"
    empty_text = "Нет доступных карт"
    confirm_text = "Выбрать"
    def confirm_message(self, card_id):
        return f"Исключить {CARD_NAMES.get(card_id, card_id)} на 20 забегов?"


class MirroringDeckPage(DeckCardPage):
    title = "Зеркалирование"
    prompt = "Выберите карту для дублирования"
    empty_text = "В колоде нет доступных карт"
    confirm_text = "Дублировать"

    def __init__(self, screen, font_path, level_number):
        super().__init__(
            screen,
            font_path,
            level_number,
            deck=game_state.build_current_level_deck(level_number),
        )

    def confirm_message(self, card_id):
        return f"Дублировать карту {int(card_id)}?"


class RetentionDeckPage(DeckCardPage):
    title = "Удержание"
    prompt = "Выберите временную карту для следующего босса"
    empty_text = "Нет временных карт"
    confirm_text = "Сохранить"
    cancel_text = "Выбрать другую"
    allow_back = False

    def __init__(self, screen, font_path, cards):
        super().__init__(screen, font_path, level_number=1, deck=cards)

    def confirm_message(self, card_id):
        return f"Сохранить карту {int(card_id)}?"


class InvestmentDeckPage(DeckCardPage):
    title = "Инвестиции"
    prompt = "Выберите карту роста, падения, взлёта или снижения"
    empty_text = "В постоянной колоде нет доступных карт"
    confirm_text = "Усилить"

    def __init__(self, screen, font_path, level_number):
        super().__init__(
            screen,
            font_path,
            level_number,
            deck=game_state.get_current_gain_drop_deck_cards(level_number),
        )

    def confirm_message(self, card_id):
        return f"Усилить карту {card_id}?"


class TraderDeckPage(DeckCardPage):
    title = "Трейдер"
    sale_label_height = 30
    prompt = "Выберите одну карту для продажи"
    empty_text = "В колоде нет карт для продажи"
    confirm_text = "Продать"

    def _sale_value(self, card_id):
        return game_state.get_card_sale_value(card_id)

    def _is_sellable(self, card_id):
        return self._sale_value(card_id) is not None

    def _is_selectable(self, card):
        return self._is_sellable(card)

    def _draw_card_decoration(self, card_id, rect):
        sale_value = self._sale_value(card_id)
        if sale_value is None:
            overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
            overlay.fill(DISABLED_OVERLAY)
            self.screen.blit(overlay, rect)
            self._draw_centered_text("Нельзя", self.small_font, rect.center)
        else:
            label = pygame.Rect(rect.x, rect.bottom + 2, rect.width, self.sale_label_height)
            pygame.draw.rect(self.screen, BUTTON_COLOR, label)
            self._draw_centered_text(format_napoleondors(sale_value), self.small_font, label.center)

    def confirm_message(self, card_id):
        return f"Продать карту за {format_napoleondors(self._sale_value(card_id))}?"


class CorrectionDeckPage(TraderDeckPage):
    title = "Коррекция"
    prompt = "Выберите до трёх серебряных или золотых карт"
    empty_text = "Нет серебряных или золотых карт для продажи"

    def __init__(self, screen, font_path, level_number):
        deck = (
            [("silver", card_id) for card_id in game_state.silver_cards]
            + [("gold", card_id) for card_id in game_state.gold_cards]
        )
        super().__init__(screen, font_path, level_number, deck=deck)
        self.selected_indices = []

    def _card_image(self, entry):
        return super()._card_image(entry[1])

    def _sale_value(self, entry):
        kind = entry[0]
        if kind == "silver":
            return game_state.CORRECTION_SILVER_SALE_VALUE
        if kind == "gold":
            return game_state.CORRECTION_GOLD_SALE_VALUE
        return None

    def _selected_sale_value(self):
        return sum(self._sale_value(self.deck[index]) or 0 for index in self.selected_indices)

    def _selection_message(self):
        if self.selected_indices:
            count = len(self.selected_indices)
            total = format_napoleondors(self._selected_sale_value())
            return f"Выбрано: {count} из {game_state.CORRECTION_MAX_CARDS}. Получите: {total}"
        return None

    def _handle_click(self, pos):
        if self.close_rect.collidepoint(pos):
            return "back"
        if self.selected_indices and self.confirm_rect.collidepoint(pos):
            return [self.deck[index] for index in self.selected_indices]
        if self.cancel_rect.collidepoint(pos):
            if self.selected_indices:
                self.selected_indices.clear()
            else:
                return "back"
            return None
        index = self._card_at(pos)
        if index is not None:
            if index in self.selected_indices:
                self.selected_indices.remove(index)
            elif len(self.selected_indices) < game_state.CORRECTION_MAX_CARDS:
                self.selected_indices.append(index)
        return None
