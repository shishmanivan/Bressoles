import random
from pathlib import Path
from card_acquisition_stats import record_card_acquisitions

from card_catalog import RISK_CARD_ID, RISK_MIN_LEVEL, GOLDEN_STAKE_CARD_ID, MARKET_COPY_CARD_IDS, MARKET_COPY_MIN_LEVEL, PRICE_CARD_IDS, RED_REBATE_CARD_ID, get_price_card_spec
from game_data import REWARD_TOKEN_RANDOM_SILVER, load_cards_config


# Game progress tracking.
level_1_boss_defeated = False
level_2_boss_defeated = False
level_3_boss_defeated = False
level_4_boss_defeated = False
level_5_boss_defeated = False
level_6_boss_defeated = False

# Boss defeat tracking per level:
# {level_number: {"defeated": int, "last_rect": pygame.Rect or None, "lines": list}}
boss_progress = {}

# Persistent gameplay bonuses modified by boss rewards.
global_dobor = 1
global_start_money_bonus = 0
global_last_turn_bonus = 0
global_hand_bonus = 0
global_start_c_shares_bonus = 0

# Napoleondors are earned and spent inside the current level run.
napoleondors = 0
napoleondor_level = None
# Profile currency: kept across runs; future rewards and packs use add_shop_rerolls.
STARTING_SHOP_REROLLS = 0
MAX_SHOP_REROLLS = 10
MARKET_REFRESH_REROLLS = 5
shop_rerolls = STARTING_SHOP_REROLLS


def get_shop_rerolls():
    try:
        return max(0, min(MAX_SHOP_REROLLS, int(shop_rerolls)))
    except (TypeError, ValueError, OverflowError):
        return 0


def add_shop_rerolls(amount):
    global shop_rerolls
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValueError("Reroll grants must be non-negative integers")
    shop_rerolls = min(MAX_SHOP_REROLLS, get_shop_rerolls() + amount)
    return shop_rerolls


def are_shop_rerolls_available(level_number):
    return int(level_number or 0) >= 6


def unlock_level_six():
    """Grant the fifth-level completion bonus once per profile."""
    global level_5_boss_defeated
    if not level_5_boss_defeated:
        add_shop_rerolls(5)
        level_5_boss_defeated = True


def unlock_level_seven():
    """Commit the level-six milestone and its one-time shop rerolls."""
    global level_6_boss_defeated
    if not level_6_boss_defeated:
        add_shop_rerolls(5)
        level_6_boss_defeated = True


def is_market_refresh_offer_available(level_number):
    return (are_shop_rerolls_available(level_number)
            and get_shop_rerolls() <= MAX_SHOP_REROLLS - MARKET_REFRESH_REROLLS)


def buy_market_refresh(level_number):
    if not is_market_refresh_offer_available(level_number):
        return False
    add_shop_rerolls(MARKET_REFRESH_REROLLS)
    return True


def spend_shop_reroll():
    global shop_rerolls
    if get_shop_rerolls() <= 0:
        return False
    shop_rerolls = get_shop_rerolls() - 1
    return True


# Income earned between result screens (for the next financial report).
pending_finance_report_entries = []

# Reward cards earned by player: {level_number: [list of card_ids]}.
# These are persistent boss-round rewards.
earned_reward_cards = {}

# Temporary reward cards earned from regular rounds. They are cleared after a
# boss victory or when the level attempt is reset.
round_reward_cards = {}

# Non-gold cards bought in shops. They persist through boss victories and are
# cleared when the current run is lost or the level is completed.
shop_deck_cards = []

# Cards removed from the current level deck by shop offers.
removed_deck_cards_by_level = {}

# Permanent-until-defeat bonuses for Gain/Drop cards bought through Investment.
vanderbilt_dividend = False
investment_card_bonuses = {}
rothschild_drop_bonus = 0
INVESTMENT_EXCLUDED_CARD_IDS = frozenset({17, 18})
profit_reward_bonus = 0
updown_probability_bonus = 0
variance_offer_bought_count = 0
pending_shop_discount_percent = 0
correction_shop_cooldown = 0
bailout_rounds_remaining = 0
price_cut_purchases_by_level = {}
price_cut_assistance_shown_levels = set()
price_cut_assistance_milestones = {}
disclosure_rounds_remaining = 0
little_forecast = False
morse_shop_discount_active = False
morse_shareholder_rounds = set()
whitney_disclosure_active = False
active_price_support_rounds = []
protective_put_charges = 0
swap_ready = False
active_long_investments = []
golden_stocks_chance_percent = 15
golden_stocks_triggered = False
golden_stocks_trigger_count = 0
derivative_bought = False
issuer_bought_count = 0
flash_issue_slots = 0
boss_lifecycle_slot_bonus = 0
laffitte_gold_slot_active = False
boss_shop_offer_bonus = 0
boss_rare_card_pool_bonus_percent = 0
deal_flow_bonus_percent = 0
seen_gold_card_ids = set()
moratorium_expirations = {}
moratorium_run_number = 0
bank_bought = False
bank_interest_base = None
multibagger_bought = False
loan_boss_positions_by_level = {}
diversification_bought = False
expansion_bought = False
opportunity_bought = False
bill_of_exchange_offer_bought = False
compounding_bought = False
capital_preservation_bought = False
mirroring_bought_count = 0
mirrored_deck_cards = []
retention_active = False
retention_pending_level = None
retention_pending_cards = []

SHOP_SPECIAL_COSTS = {
    "market_refresh": 3,
    "delisting": 1,
    "trader": 0,
    "profit": 3,
    "underwriter": 3,
    "bailout": 4,
    "price_cut": 5,
    "long": 2,
    "derivative": 3,
    "junk_bond": 2,
    "issuer": 8,
    "flash_issue": 2,
    "bank": 1,
    "multibagger": 3,
    "variance": 1,
    "loan": 0,
    "correction": 2,
    "diversification": 4,
    "expansion": 3,
    "opportunity": 4,
    "bill_of_exchange": 4,
    "disclosure": 2,
    "price_support": 2,
    "protective_put": 1,
    "swap": 2,
    "compounding": 5,
    "replication": 2,
    "replication_plus": 6,
    "screening": 1,
    "capital_preservation": 5,
    "mirroring": 2,
    "retention": 1,
    "deal_flow": 4,
    "moratorium": 6,
}

DISCLOSURE_ROUNDS = 5
LONG_MAX_ACTIVE = 2
LONG_ROUNDS_TO_PAYOUT = 4
LONG_PAYOUT = 6
JUNK_BOND_SUCCESS_CHANCE = 60
JUNK_BOND_LOSS_CHANCE = 30
JUNK_BOND_REFUND = 2
JUNK_BOND_PAYOUT = 6
LIFECYCLE_CARD_BASE_SLOTS = 3
LEVEL_5_COMPLETION_LIFECYCLE_SLOT_BONUS = 1
ISSUER_MAX_PURCHASES = 2
BANK_INTEREST_PERCENT = 25
BANK_INTEREST_STEP = 0.5
BANK_MIN_INTEREST_BASE = 2.5
INVESTMENT_SECTION_COST = 3
BILL_OF_EXCHANGE_DISCOUNT_PERCENT = 25
MORSE_SHOP_DISCOUNT_PERCENT = 20
DEAL_FLOW_BONUS_PERCENT = 10
DEAL_FLOW_RARE_CHANCE_MAX = 20
SHOP_PRICE_STEP = 0.5
GOLDEN_STOCKS_CARD_ID = 302
GOLDEN_STOCKS_BASE_CHANCE = 15
GOLDEN_STOCKS_MISS_INCREASE = 2
GOLDEN_STOCKS_MAX_POOL_CHANCE = 10
GOLDEN_STOCKS_AUDIT_PATH = Path(__file__).resolve().with_name("GoldenStockChecks.log")
LOAN_PAYOUT = 5
LOAN_MAX_PER_RUN = 2
LOAN_GOAL_INCREASE_PERCENT = 20
CORRECTION_SILVER_SALE_VALUE = 2
CORRECTION_GOLD_SALE_VALUE = 4
CORRECTION_MAX_CARDS = 3
CORRECTION_SHOP_COOLDOWN = 2
MIRRORING_MAX_PURCHASES = 2
WINDFALL_CARD_ID = 426
WINDFALL_REBATE_BONUS_PER_BOSS = 50
RISK_PREMIUM_CARD_ID = 431
RISK_PREMIUM_REBATE_BONUS_PER_H_ROUND = 10
GOLD_CARD_MIN_LEVELS = {
    401: 4,
    402: 4,
    403: 4,
    407: 4,
    410: 5,
    413: 5,
    414: 5,
    418: 4,
    420: 4,
    422: 4,
    423: 5,
    WINDFALL_CARD_ID: 5,
    429: 5,
    RISK_PREMIUM_CARD_ID: 5,
    432: 3,
    433: 3,
    434: 3,
    435: 6,
    436: 5,
    437: 6,
    438: 6,
    439: 6,
    440: 5,
    441: 5,
    442: 6,
    443: 3,
    444: 5,
    445: 7,
    446: 7,
    447: 7,
}
SILVER_CARD_MIN_LEVELS = {213: 5, 221: 6, 225: 7}
RED_CARD_MIN_LEVELS = {126: 6}

SHOP_CARD_COSTS = {
    20: 4,
    21: 6,
    22: 4,
    23: 5,
    24: 5,
    RISK_CARD_ID: 4,
    17: 10,
    18: 15,
    117: 7,
    401: 9,
    402: 8,
    403: 7,
    404: 5,
    405: 5,
    406: 5,
    407: 8,
    408: 6,
    409: 5,
    410: 8,
    411: 3,
    412: 5,
    413: 7,
    414: 5,
    415: 5,
    416: 3,
    417: 4,
    418: 6,
    419: 4,
    420: 6,
    421: 4,
    422: 5,
    423: 6,
    424: 5,
    425: 6,
    426: 6,
    427: 3,
    428: 4,
    429: 7,
    430: 5,
    431: 5,
    432: 4,
    433: 4,
    434: 4,
    435: 5,
    436: 5,
    437: 5,
    438: 3,
    439: 5,
    440: 4,
    441: 6,
    442: 5,
    443: 4,
    444: 5,
    445: 5,
    446: 6,
    447: 4,
    448: 3,
}

DEFAULT_LICENSED_CARDS = {110, 111, 116, 201, 202, 206, 208, 222, 223, 224}
LICENSE_COSTS = {
    126: 3,
    221: 3,
    112: 3,
    113: 5,
    114: 5,
    115: 7,
    118: 5,
    119: 7,
    120: 7,
    121: 10,
    122: 12,
    123: 4,
    124: 7,
    125: 6,
    212: 4,
    213: 7,
    203: 5,
    204: 7,
    205: 5,
    207: 7,
    209: 5,
    210: 5,
    211: 5,
    214: 7,
    215: 7,
    216: 5,
    217: 7,
    218: 7,
    219: 8,
    220: 10,
    225: 5,
}
LICENSES_BY_LEVEL = {
    3: [112, 113, 114, 115, 123, 124, 125, 203, 204, 207, 209, 210, 212, 214, 215, 217, 218, 219, 220],
    4: [205, 211],
    5: [118, 119, 120, 121, 122, 213, 216],
    6: [126, 221],
    7: [225],
}
# Licenses normally remain available from their unlock level onward until bought.
LICENSE_LEVEL_RESTRICTIONS = {}
licensed_card_ids = set(DEFAULT_LICENSED_CARDS)

# Active per-level "red cards" deck rebuilt on level selection.
active_red_cards_level = None
active_red_cards_deck = []

# Active per-level silver reward pool rebuilt lazily per attempt.
active_silver_cards_level = None
active_silver_cards_deck = []

# Legacy save field. Older builds stored Adam Smith rewards here; those cards
# are migrated into earned_reward_cards and then dealt normally.
forced_start_hand_cards_by_level = {}

# Guaranteed starting-hand cards by level, used by Apper. These cards are not
# added to the deck; they are only forced if already present in the deck.
guaranteed_start_hand_cards_by_level = {}

# Permanent cards unlocked by completing levels.
LEVEL_COMPLETION_REWARD_CARDS = {
    1: [15],
    2: [13],
    3: [RED_REBATE_CARD_ID],
    6: [113],  # Level six: Bankruptcy A.
}
LEVEL_COMPLETION_BLACK_REWARD_CARDS = {
    3: [301],
    4: [302],
    5: [303, 304],
}

# Silver cards are kept outside the regular deck. They are spent after the
# round where they were selected.
MAX_CARD_SLOTS = 8
MAX_SILVER_CARDS = MAX_CARD_SLOTS
MAX_BLACK_CARDS = MAX_CARD_SLOTS
MAX_GOLD_CARDS = MAX_CARD_SLOTS
silver_cards = []

# Black cards are permanent profile unlocks and stay equipped until the player
# removes them. Gold cards last for the current level run and are cleared after
# a defeat or after completing the level.
black_cards = []
active_black_cards = []
gold_cards = []
active_gold_cards = []
active_lifecycle_card_order = []
bear_goal_reduction_steps = 0
windfall_boss_victories = 0
amplification_bonuses = {}
rebate_a_fall_bonus_percent = 0
efficiency_bonus_percent = 0
strategic_default_plays = 0
overvaluation_multiplier = 1
risk_premium_h_rounds = 0
golden_stake_shareholder_parity = 0
bankruptcy_condition_chance = 0
insurance_goal_debt = 0
# Unused turns banked by silver card 209 for the immediately following round.
Frugality = 0


def is_red_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return 100 < cid < 200


def is_silver_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return cid == REWARD_TOKEN_RANDOM_SILVER or 200 < cid < 300


def is_gold_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return 400 < cid < 500


def is_gold_card_available_for_level(card_id, level_number=None):
    """Return whether a gold card may enter pools at the given level."""
    normalized = _normalize_card_id(card_id)
    if normalized == 427 and whitney_disclosure_active:
        return False
    if normalized in get_active_moratoriums():
        return False
    if normalized is None or not is_gold_card(normalized):
        return False
    minimum_level = GOLD_CARD_MIN_LEVELS.get(normalized, 1)
    if level_number is None and normalized != WINDFALL_CARD_ID:
        return True
    if level_number is None:
        level_number = napoleondor_level or minimum_level
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level < minimum_level:
        return False
    return normalized != WINDFALL_CARD_ID or RED_REBATE_CARD_ID in build_permanent_level_deck(level)


def is_silver_card_available_for_level(card_id, level_number=None):
    """Return whether a silver card may enter pools at the given level."""
    normalized = _normalize_card_id(card_id)
    if normalized is None or not is_silver_card(normalized):
        return False
    minimum_level = SILVER_CARD_MIN_LEVELS.get(normalized, 1)
    if level_number is None:
        return True
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return level >= minimum_level


def _normalize_card_id(card_id, default=None):
    try:
        return int(card_id)
    except (TypeError, ValueError):
        return int(default) if default is not None else None


def _add_card_to_inventory(inventory, max_cards, card_id, label, allow_duplicates=True):
    if len(inventory) >= max_cards:
        print(f"WARNING: {label} card inventory is full; reward skipped.")
        return None
    normalized = _normalize_card_id(card_id)
    if normalized is None:
        print(f"WARNING: Invalid {label} card id {card_id!r}; reward skipped.")
        return None
    if not allow_duplicates and normalized in inventory:
        return normalized
    inventory.append(normalized)
    return normalized


def add_silver_card(card_id=REWARD_TOKEN_RANDOM_SILVER, level_num=None):
    """Add a silver card to the persistent silver inventory."""
    if len(silver_cards) >= MAX_SILVER_CARDS:
        print("WARNING: Silver card inventory is full; reward skipped.")
        return None
    if is_random_silver_token(card_id):
        card_id = draw_silver_card_for_level(level_num)
        if card_id is None:
            print("WARNING: Silver Card reward requested but no available silver cards pool.")
            return None
    return _add_card_to_inventory(silver_cards, MAX_SILVER_CARDS, card_id, "Silver")


def is_replication_offer_available():
    """Return whether an owned silver card can be copied into a free slot."""
    return bool(silver_cards) and len(silver_cards) < MAX_SILVER_CARDS


def buy_replication_card(card_id):
    """Duplicate one currently owned silver card into the persistent inventory."""
    if not is_replication_offer_available():
        return None
    normalized = _normalize_card_id(card_id)
    if normalized is None or normalized not in silver_cards:
        return None
    return add_silver_card(normalized)


def is_replication_plus_offer_available():
    """Return whether an owned gold card can be copied into a free slot."""
    return bool(gold_cards) and len(gold_cards) < MAX_GOLD_CARDS


def buy_replication_plus_card(card_id):
    """Duplicate one currently owned gold card, bypassing shop uniqueness."""
    if not is_replication_plus_offer_available():
        return None
    normalized = _normalize_card_id(card_id)
    if normalized is None or normalized not in gold_cards:
        return None
    return _add_card_to_inventory(gold_cards, MAX_GOLD_CARDS, normalized, "Gold")


def is_retention_offer_available(defeated_count=None, bosses_required=None):
    if retention_active or retention_pending_cards:
        return False
    if bosses_required is None:
        return True
    try:
        position = max(0, int(defeated_count or 0))
        boss_count = max(1, int(bosses_required or 1))
    except (TypeError, ValueError):
        return True
    return position < boss_count - 1


def buy_retention(defeated_count=None, bosses_required=None):
    global retention_active
    if not is_retention_offer_available(defeated_count, bosses_required):
        return False
    retention_active = True
    return True


def prepare_retention_after_boss_victory(level_number, is_final_boss=False):
    """Capture temporary cards before boss-victory cleanup."""
    global retention_active, retention_pending_level, retention_pending_cards
    if not retention_active:
        return []
    retention_active = False
    retention_pending_level = None
    retention_pending_cards = []
    if is_final_boss:
        return []
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return []
    candidates = []
    for card_id in round_reward_cards.get(level, []) or []:
        normalized = _normalize_card_id(card_id)
        if normalized is not None:
            candidates.append(normalized)
    if candidates:
        retention_pending_level = level
        retention_pending_cards = candidates
    return list(retention_pending_cards)


def get_retention_pending_cards(level_number=None):
    if level_number is not None:
        try:
            if int(level_number or 0) != retention_pending_level:
                return []
        except (TypeError, ValueError):
            return []
    return list(retention_pending_cards)


def complete_retention_selection(level_number, card_id):
    global retention_pending_level, retention_pending_cards
    try:
        level = int(level_number or 0)
        selected = int(card_id)
    except (TypeError, ValueError):
        return None
    if level != retention_pending_level or selected not in retention_pending_cards:
        return None
    round_reward_cards[level] = [selected]
    retention_pending_level = None
    retention_pending_cards = []
    print(f"Retention carried temporary card {selected} to the next boss.")
    return selected


def clear_retention():
    global retention_active, retention_pending_level, retention_pending_cards
    retention_active = False
    retention_pending_level = None
    retention_pending_cards = []


def get_mirroring_bought_count():
    try:
        return max(0, min(MIRRORING_MAX_PURCHASES, int(mirroring_bought_count or 0)))
    except (TypeError, ValueError):
        return 0


def get_mirroring_shop_chance():
    return 25 if get_mirroring_bought_count() == 0 else 10


def is_mirroring_offer_available(level_number):
    if get_mirroring_bought_count() >= MIRRORING_MAX_PURCHASES:
        return False
    return bool(build_current_level_deck(level_number))


def buy_mirroring_card(level_number, card_id):
    """Add a persistent-for-the-run duplicate of a selected deck instance."""
    global mirroring_bought_count
    if not is_mirroring_offer_available(level_number):
        return None
    try:
        selected_id = int(card_id)
    except (TypeError, ValueError):
        return None
    if not any(int(existing) == selected_id for existing in build_current_level_deck(level_number)):
        return None

    from gameplay_deck import restore_card_instance, serialize_card_instance

    duplicate = restore_card_instance(serialize_card_instance(card_id))
    if duplicate is None:
        return None
    mirrored_deck_cards.append(duplicate)
    mirroring_bought_count = get_mirroring_bought_count() + 1
    print(f"Mirroring duplicated card {selected_id}; copies bought={mirroring_bought_count}.")
    return duplicate


def clear_mirroring_cards(reason="defeat"):
    global mirroring_bought_count
    if mirrored_deck_cards:
        print(f"Cleared mirrored cards after {reason}: {mirrored_deck_cards}")
    mirrored_deck_cards.clear()
    mirroring_bought_count = 0


def complete_percent_puzzle(level_number, red_card):
    """Replace the owned black quarter, consuming the other three played pieces."""
    if 304 not in black_cards or 221 not in silver_cards or 438 not in gold_cards:
        return False
    # Replacing in place works even when the black inventory is full.
    index = black_cards.index(304)
    if 305 in black_cards:
        black_cards.pop(index)
    else:
        black_cards[index] = 305
    silver_cards.remove(221)
    gold_cards.remove(438)
    if 304 in active_black_cards:
        active_black_cards.remove(304)
    if 438 in active_gold_cards:
        active_gold_cards.remove(438)
    _sync_active_lifecycle_card_order(active_lifecycle_card_order)
    level = int(level_number)
    origin = getattr(red_card, "deck_origin", None)
    sources = ([round_reward_cards.get(level, [])] if origin == "temporary" else [
        earned_reward_cards.get(level, []), shop_deck_cards, mirrored_deck_cards,
        round_reward_cards.get(level, []),
    ])
    for source in sources:
        if 126 in source:
            source.remove(126)
            break
    _remove_start_hand_guarantee(level, 126)
    return True


def add_black_card(card_id):
    """Unlock a permanent black card."""
    return _add_card_to_inventory(black_cards, MAX_BLACK_CARDS, card_id, "Black", allow_duplicates=False)


def add_gold_card(card_id, *, source="bonus"):
    """Add a gold card; count actual bonus grants separately from direct purchases."""
    normalized = _normalize_card_id(card_id)
    if normalized in get_active_moratoriums():
        return None
    if normalized is None or is_shop_card_already_bought(normalized):
        return None
    awarded = _add_card_to_inventory(gold_cards, MAX_GOLD_CARDS, normalized, "Gold")
    if awarded is not None:
        seen_gold_card_ids.add(awarded)
    if awarded is not None and source == "bonus":
        record_card_acquisitions("bonus", [awarded])
    return awarded


def add_random_gold_card(level_number=None):
    """Roll the probability pool, then award one available card from that pool."""
    unavailable = get_bought_shop_card_ids()
    rolled_pool = (
        build_gold_cards_pool()
        if level_number is None
        else build_gold_cards_pool(level_number)
    )
    probability_pool = [
        card_id
        for card_id in rolled_pool
        if card_id not in unavailable
    ]
    if not probability_pool:
        return None
    return add_gold_card(random.choice(probability_pool))


def get_multibagger_shop_chance(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return 70 if level == 3 else 10


def get_multibagger_shop_cost(level_number):
    return SHOP_SPECIAL_COSTS["multibagger"]


def build_multibagger_gold_fallback_pool(level_number=None):
    unavailable = get_bought_shop_card_ids()
    return [
        card_id
        for card_id in build_open_gold_cards_pool(level_number)
        if card_id not in unavailable
    ]


def is_multibagger_offer_available(level_number=None):
    if level_number is not None:
        try:
            level = int(level_number or 0)
        except (TypeError, ValueError):
            level = 0
        if level < 3:
            return False
    if multibagger_bought or len(gold_cards) >= MAX_GOLD_CARDS:
        return False
    return bool(build_multibagger_gold_fallback_pool(level_number))


def buy_multibagger_gold_card(level_number=None, excluded_card_ids=()):
    global multibagger_bought
    if not is_multibagger_offer_available(level_number):
        return None

    unavailable = get_bought_shop_card_ids() | set(excluded_card_ids)
    probability_pool = [
        card_id
        for card_id in build_gold_cards_pool(level_number)
        if card_id not in unavailable
    ]
    pool = probability_pool or [
        card_id for card_id in build_multibagger_gold_fallback_pool(level_number)
        if card_id not in unavailable
    ]
    if not pool:
        return None

    selected_card = random.choice(pool)
    awarded = add_gold_card(selected_card)
    if awarded is None:
        return None
    multibagger_bought = True
    print(f"Multibagger awarded gold card {awarded}.")
    return awarded


def is_diversification_offer_available():
    return not bool(diversification_bought)


def buy_diversification():
    global diversification_bought
    if not is_diversification_offer_available():
        return False
    diversification_bought = True
    print("Diversification activated: shops can now offer one additional card.")
    return True


def get_shop_card_offer_slots(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level < 3:
        return 0
    base_slots = 2 if level == 6 else 1
    return base_slots + int(bool(diversification_bought))


def is_expansion_offer_available(level_number=None):
    if level_number is not None:
        try:
            level = int(level_number or 0)
        except (TypeError, ValueError):
            level = 0
        if level < 4:
            return False
    return not bool(expansion_bought)


def buy_expansion():
    global expansion_bought
    if not is_expansion_offer_available():
        return False
    expansion_bought = True
    print("Expansion activated: shops can now offer one additional special offer.")
    return True


def is_bill_of_exchange_offer_available(level_number=None):
    if level_number is not None:
        try:
            level = int(level_number or 0)
        except (TypeError, ValueError):
            level = 0
        if level < 3:
            return False
    return not bool(bill_of_exchange_offer_bought)


def buy_bill_of_exchange_offer():
    global bill_of_exchange_offer_bought
    if not is_bill_of_exchange_offer_available():
        return False
    bill_of_exchange_offer_bought = True
    print("Bill of Exchange activated: current and future shop prices reduced by 25%.")
    return True


def get_permanent_shop_discount_percent():
    bill_discount = BILL_OF_EXCHANGE_DISCOUNT_PERCENT if bill_of_exchange_offer_bought else 0
    morse_discount = MORSE_SHOP_DISCOUNT_PERCENT if morse_shop_discount_active else 0
    return bill_discount + morse_discount


def _contains_card(cards, target_card_id):
    try:
        target = int(target_card_id)
    except (TypeError, ValueError):
        return False
    for card_id in cards or []:
        try:
            if int(card_id) == target:
                return True
        except (TypeError, ValueError):
            continue
    return False


def get_bought_shop_card_ids():
    bought = set()
    for card_id in list(shop_deck_cards or []) + list(gold_cards or []):
        normalized = _normalize_card_id(card_id)
        if normalized is not None:
            bought.add(normalized)
    return bought


def is_shop_card_already_bought(card_id):
    normalized = _normalize_card_id(card_id)
    return normalized is not None and normalized in get_bought_shop_card_ids()


def normalize_license_ids(card_ids=None):
    result = set(DEFAULT_LICENSED_CARDS)
    for card_id in card_ids or []:
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            continue
        # Manipulation moved from 126 to 212, but 126 is now the red 25%
        # card. Keep both entitlements: unversioned saves cannot distinguish
        # the old purchase from the new one. Never remove a bought license.
        result.add(normalized)
        if normalized == 126:
            result.add(212)
    return result


def get_legacy_open_license_ids():
    cfg = load_cards_config() or {}
    result = set(DEFAULT_LICENSED_CARDS)
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if not is_red_card(cid) and not is_silver_card(cid):
            continue
        try:
            is_open = int(row.get("Open") if isinstance(row, dict) else 0) == 1
        except (TypeError, ValueError):
            is_open = False
        if is_open:
            result.add(cid)
    return result


def is_card_licensed(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return cid in licensed_card_ids


def unlock_card_license(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    if cid in licensed_card_ids:
        return False
    licensed_card_ids.add(cid)
    if active_red_cards_level and is_red_card(cid):
        eligible = build_red_cards_deck_for_level(active_red_cards_level, roll_probabilities=False)
        if (cid in eligible
                and cid not in get_unavailable_red_cards(active_red_cards_level)
                and cid not in active_red_cards_deck):
            active_red_cards_deck.insert(random.randint(0, len(active_red_cards_deck)), cid)
    return True


def get_license_cost(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return None
    return LICENSE_COSTS.get(cid)


def build_license_offer_pool(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if is_level_completed(level):
        return []
    pool = []
    eligible_levels = [unlock_level for unlock_level in sorted(LICENSES_BY_LEVEL) if level >= int(unlock_level)]
    ordered_levels = []
    if level in eligible_levels:
        ordered_levels.append(level)
    ordered_levels.extend(unlock_level for unlock_level in eligible_levels if unlock_level != level)
    for unlock_level in ordered_levels:
        for card_id in LICENSES_BY_LEVEL.get(unlock_level, []):
            allowed_levels = LICENSE_LEVEL_RESTRICTIONS.get(card_id)
            if allowed_levels is not None and level not in allowed_levels:
                continue
            if not is_card_licensed(card_id):
                pool.append(int(card_id))
    random.shuffle(pool)
    return pool


def is_level_completed(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return False
    if level == 1:
        return bool(level_1_boss_defeated)
    if level == 2:
        return bool(level_2_boss_defeated)
    if level == 3:
        return bool(level_3_boss_defeated)
    if level == 4:
        return bool(level_4_boss_defeated)
    if level == 5:
        return bool(level_5_boss_defeated)
    if level == 6:
        return bool(level_6_boss_defeated)
    return False


def is_level_unlocked(level_number):
    """Return whether a campaign content level is available in linear progression."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return False
    if level == 1:
        return True
    if level == 2:
        return bool(level_1_boss_defeated)
    if level == 3:
        return bool(level_2_boss_defeated)
    if level == 4:
        return bool(level_3_boss_defeated)
    if level == 5:
        return bool(level_4_boss_defeated)
    if level == 6:
        return bool(level_5_boss_defeated)
    if level == 7:
        return bool(level_6_boss_defeated)
    return False


def add_shop_card_to_level(level_number, card_id):
    """Buy a card from the shop: gold cards go to inventory, regular cards persist for the run."""
    normalized = _normalize_card_id(card_id)
    if normalized is None:
        return None
    if is_shop_card_already_bought(normalized):
        print(f"WARNING: Shop card {normalized} was already bought this run; duplicate skipped.")
        return None
    if is_gold_card(normalized):
        return add_gold_card(normalized, source="shop")
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level <= 0:
        return None
    if normalized in MARKET_COPY_CARD_IDS and level < MARKET_COPY_MIN_LEVEL:
        return None
    if normalized == RISK_CARD_ID and level < RISK_MIN_LEVEL:
        return None
    shop_deck_cards.append(normalized)
    print(f"Bought shop card {normalized}; persistent shop deck={shop_deck_cards}")
    return normalized


def clear_shop_deck_cards(reason="defeat"):
    if shop_deck_cards:
        print(f"Cleared shop-bought cards after {reason}: {shop_deck_cards}")
    shop_deck_cards.clear()


def is_random_silver_token(card_id):
    try:
        return int(card_id) == REWARD_TOKEN_RANDOM_SILVER
    except (TypeError, ValueError):
        return False


def has_selectable_lifecycle_cards():
    return bool(silver_cards or black_cards or gold_cards)


def clear_gold_cards(reason="defeat"):
    amplification_bonuses.clear()
    global strategic_default_plays, efficiency_bonus_percent, rebate_a_fall_bonus_percent
    rebate_a_fall_bonus_percent = 0
    efficiency_bonus_percent = 0
    strategic_default_plays = 0
    global overvaluation_multiplier
    overvaluation_multiplier = 1
    global bear_goal_reduction_steps, windfall_boss_victories, risk_premium_h_rounds
    global golden_stake_shareholder_parity
    if gold_cards:
        cleared = list(gold_cards)
        gold_cards.clear()
        print(f"Cleared gold cards after {reason}: {cleared}")
    if active_gold_cards:
        active_gold_cards.clear()
        print(f"Cleared active gold cards after {reason}.")
    _sync_active_lifecycle_card_order()
    bear_goal_reduction_steps = 0
    windfall_boss_victories = 0
    risk_premium_h_rounds = 0
    golden_stake_shareholder_parity = 0


def is_capital_preservation_offer_available(level_number=None):
    if level_number is not None:
        try:
            level = int(level_number or 0)
        except (TypeError, ValueError):
            level = 0
        if level < 4:
            return False
    return not capital_preservation_bought


def buy_capital_preservation():
    global capital_preservation_bought
    if not is_capital_preservation_offer_available():
        return False
    capital_preservation_bought = True
    return True


def consume_capital_preservation():
    """Consume defeat protection while keeping gold-card inventory and loadout."""
    global capital_preservation_bought, bear_goal_reduction_steps, windfall_boss_victories, risk_premium_h_rounds
    global golden_stake_shareholder_parity
    if not capital_preservation_bought:
        return False
    amplification_bonuses.clear()
    global strategic_default_plays, efficiency_bonus_percent, rebate_a_fall_bonus_percent
    rebate_a_fall_bonus_percent = 0
    efficiency_bonus_percent = 0
    strategic_default_plays = 0
    global overvaluation_multiplier
    overvaluation_multiplier = 1
    capital_preservation_bought = False
    bear_goal_reduction_steps = 0
    windfall_boss_victories = 0
    risk_premium_h_rounds = 0
    golden_stake_shareholder_parity = 0
    _sync_active_lifecycle_card_order()
    print(f"Capital Preservation kept gold cards after defeat: {gold_cards}")
    return True


def set_active_black_cards(selected_cards):
    """Persist equipped black cards until the player removes them."""
    active_black_cards.clear()
    available = list(black_cards or [])
    slot_limit = get_lifecycle_card_slot_limit()
    if slot_limit <= 0:
        return list(active_black_cards)
    for card_id in selected_cards or []:
        normalized = _normalize_card_id(card_id)
        if normalized is None:
            continue
        try:
            available.remove(normalized)
        except ValueError:
            continue
        active_black_cards.append(normalized)
        if len(active_black_cards) >= slot_limit:
            break
    return list(active_black_cards)


def set_active_gold_cards(selected_cards):
    """Persist equipped gold cards, preserving duplicate-card inventory counts."""
    active_gold_cards.clear()
    available = list(gold_cards or [])
    slot_limit = max(0, get_lifecycle_card_slot_limit() - len(active_black_cards)) + get_gold_only_slot_count()
    if slot_limit <= 0:
        return list(active_gold_cards)
    for card_id in selected_cards or []:
        normalized = _normalize_card_id(card_id)
        if normalized is None:
            continue
        try:
            available.remove(normalized)
        except ValueError:
            continue
        active_gold_cards.append(normalized)
        if len(active_gold_cards) >= slot_limit:
            break
    return list(active_gold_cards)


def _normalize_lifecycle_order_entry(entry):
    if isinstance(entry, dict):
        kind = entry.get("kind")
        card_id = entry.get("card_id", entry.get("id"))
    elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
        kind, card_id = entry[0], entry[1]
    else:
        return None
    kind = str(kind or "").lower()
    if kind not in ("black", "gold"):
        return None
    normalized = _normalize_card_id(card_id)
    if normalized is None:
        return None
    return kind, normalized


def _sync_active_lifecycle_card_order(preferred_order=None):
    if preferred_order is None and get_gold_only_slot_count():
        preferred_order = active_lifecycle_card_order
    preferred_order = list(preferred_order or [])
    active_lifecycle_card_order.clear()
    dedicated_gold = None
    available = {
        "black": list(active_black_cards or []),
        "gold": list(active_gold_cards or []),
    }
    for entry in preferred_order or []:
        normalized = _normalize_lifecycle_order_entry(entry)
        if normalized is None:
            continue
        kind, card_id = normalized
        try:
            available[kind].remove(card_id)
        except ValueError:
            continue
        normalized_entry = {"kind": kind, "card_id": card_id}
        if (kind == "gold" and isinstance(entry, dict) and entry.get("gold_only")
                and get_gold_only_slot_count() and dedicated_gold is None):
            dedicated_gold = {**normalized_entry, "gold_only": True}
        else:
            active_lifecycle_card_order.append(normalized_entry)

    for kind in ("black", "gold"):
        for card_id in available[kind]:
            active_lifecycle_card_order.append({"kind": kind, "card_id": card_id})

    limit = get_lifecycle_card_slot_limit()
    if get_gold_only_slot_count() and dedicated_gold is None:
        overflow_gold = next((entry for entry in active_lifecycle_card_order[limit:]
                              if entry["kind"] == "gold"), None)
        if overflow_gold is not None:
            dedicated_gold = {**overflow_gold, "gold_only": True}
    del active_lifecycle_card_order[limit:]
    if dedicated_gold is not None:
        active_lifecycle_card_order.append(dedicated_gold)
    return list(active_lifecycle_card_order)


def set_active_lifecycle_card_order(selected_order):
    """Remember mixed black/gold active-card positions between rounds."""
    return _sync_active_lifecycle_card_order(selected_order)


def is_correction_offer_available():
    return get_correction_shop_cooldown() <= 0 and bool(silver_cards or gold_cards)


def get_correction_shop_cooldown():
    try:
        return max(0, int(correction_shop_cooldown or 0))
    except (TypeError, ValueError):
        return 0


def clear_correction_shop_cooldown():
    global correction_shop_cooldown
    correction_shop_cooldown = 0


def sell_correction_cards(level_number, selected_cards):
    entries = list(selected_cards or [])
    if not entries or len(entries) > CORRECTION_MAX_CARDS:
        return 0, []

    available = {
        "silver": list(silver_cards),
        "gold": list(gold_cards),
    }
    sale_values = {
        "silver": CORRECTION_SILVER_SALE_VALUE,
        "gold": CORRECTION_GOLD_SALE_VALUE,
    }
    normalized_entries = []
    total_value = 0
    for entry in entries:
        if not isinstance(entry, (list, tuple)) or len(entry) < 2:
            return 0, []
        kind = str(entry[0] or "").lower()
        normalized = _normalize_card_id(entry[1])
        if kind not in available or normalized is None:
            return 0, []
        try:
            available[kind].remove(normalized)
        except ValueError:
            return 0, []
        normalized_entries.append((kind, normalized))
        total_value += sale_values[kind]

    silver_cards[:] = available["silver"]
    gold_cards[:] = available["gold"]
    for kind, card_id in normalized_entries:
        if kind != "gold":
            continue
        while _count_card_instances(active_gold_cards, card_id) > _count_card_instances(gold_cards, card_id):
            active_gold_cards.remove(card_id)
    _sync_active_lifecycle_card_order(active_lifecycle_card_order)

    add_napoleondors(level_number, total_value)
    print(f"Correction sold cards {normalized_entries} for {total_value} napoleondor(s).")
    return total_value, normalized_entries


def sell_correction_card(level_number, card_kind, card_id):
    total_value, sold_cards = sell_correction_cards(level_number, [(card_kind, card_id)])
    return total_value if sold_cards else None


def _count_card_instances(cards, target_card_id):
    count = 0
    for card_id in cards or []:
        try:
            if int(card_id) == int(target_card_id):
                count += 1
        except (TypeError, ValueError):
            continue
    return count


def get_bear_goal_discount_percent(active_cards=None):
    bear_count = _count_card_instances(active_gold_cards if active_cards is None else active_cards, 401)
    if bear_count <= 0:
        return 0
    try:
        completed_steps = max(0, int(bear_goal_reduction_steps or 0))
    except (TypeError, ValueError):
        completed_steps = 0
    return min(100, 2 * (completed_steps + 1) * bear_count)


def record_bear_victory(active_cards=None):
    global bear_goal_reduction_steps
    if _count_card_instances(active_gold_cards if active_cards is None else active_cards, 401) <= 0:
        return False
    bear_goal_reduction_steps += 1
    print(f"Bear victory progress increased: next reduction step={bear_goal_reduction_steps + 1}")
    return True


def get_overvaluation_multiplier():
    try:
        return max(1, int(overvaluation_multiplier or 1))
    except (TypeError, ValueError):
        return 1


def get_windfall_boss_victories():
    try:
        return max(0, int(windfall_boss_victories or 0))
    except (TypeError, ValueError):
        return 0


def get_windfall_card_bonus_percent():
    return get_windfall_boss_victories() * WINDFALL_REBATE_BONUS_PER_BOSS


def record_windfall_boss_victory(active_cards=None):
    global windfall_boss_victories
    cards = active_gold_cards if active_cards is None else active_cards
    if _count_card_instances(cards, WINDFALL_CARD_ID) <= 0:
        return False
    windfall_boss_victories = get_windfall_boss_victories() + 1
    print(f"Windfall boss victory progress increased: victories={windfall_boss_victories}")
    return True


def set_bankruptcy_condition_chance(value):
    """Store the accumulated chance for the current run."""
    global bankruptcy_condition_chance
    try:
        bankruptcy_condition_chance = max(0, min(100, int(value or 0)))
    except (TypeError, ValueError):
        bankruptcy_condition_chance = 0
    return bankruptcy_condition_chance


def get_golden_stake_shareholder_parity():
    try:
        return max(0, int(golden_stake_shareholder_parity or 0)) % 2
    except (TypeError, ValueError):
        return 0


def should_block_golden_stake_shareholder(active_cards=None):
    """Accept the first new Shareholder, block the next, across equipped rounds."""
    global golden_stake_shareholder_parity
    cards = active_gold_cards if active_cards is None else active_cards
    if not _contains_card(cards, GOLDEN_STAKE_CARD_ID):
        return False
    blocked = get_golden_stake_shareholder_parity() == 1
    golden_stake_shareholder_parity = 0 if blocked else 1
    return blocked


def get_risk_premium_h_rounds():
    try:
        return max(0, int(risk_premium_h_rounds or 0))
    except (TypeError, ValueError):
        return 0


def get_risk_premium_card_bonus_percent():
    return get_risk_premium_h_rounds() * RISK_PREMIUM_REBATE_BONUS_PER_H_ROUND


def get_risk_premium_rebate_bonus_percent(active_cards=None):
    cards = active_gold_cards if active_cards is None else active_cards
    return _count_card_instances(cards, RISK_PREMIUM_CARD_ID) * get_risk_premium_card_bonus_percent()


def record_risk_premium_h_round(difficulty=None):
    global risk_premium_h_rounds
    if str(difficulty or "").strip().lower() != "h":
        return False
    risk_premium_h_rounds = get_risk_premium_h_rounds() + 1
    print(
        "Risk Premium H-round progress increased: "
        f"rounds={risk_premium_h_rounds}, bonus_per_card={get_risk_premium_card_bonus_percent()}%"
    )
    return True


def get_insurance_goal_debt():
    try:
        return max(0, int(insurance_goal_debt or 0))
    except (TypeError, ValueError):
        return 0


def add_insurance_goal_debt(amount):
    global insurance_goal_debt
    try:
        shortfall = max(0, int(amount or 0))
    except (TypeError, ValueError):
        shortfall = 0
    if shortfall <= 0:
        return get_insurance_goal_debt()
    insurance_goal_debt = get_insurance_goal_debt() + shortfall
    print(f"Insurance carried {shortfall} goal debt forward: total={insurance_goal_debt}")
    return insurance_goal_debt


def consume_insurance_goal_debt():
    global insurance_goal_debt
    debt = get_insurance_goal_debt()
    insurance_goal_debt = 0
    if debt:
        print(f"Insurance goal debt applied to the next regular round: {debt}")
    return debt


def clear_insurance_goal_debt():
    global insurance_goal_debt
    if get_insurance_goal_debt():
        print(f"Cleared Insurance goal debt after defeat: {insurance_goal_debt}")
    insurance_goal_debt = 0


def set_frugality(remaining_turns):
    """Bank unused turns for the next round."""
    global Frugality
    try:
        Frugality = max(0, int(remaining_turns or 0))
    except (TypeError, ValueError):
        Frugality = 0
    if Frugality:
        print(f"Frugality banked {Frugality} unused turn(s) for the next round.")
    return Frugality


def get_frugality():
    try:
        return max(0, int(Frugality or 0))
    except (TypeError, ValueError):
        return 0


def consume_frugality():
    """Consume and return the turns banked by Frugality."""
    global Frugality
    bonus = get_frugality()
    Frugality = 0
    return bonus


def clear_frugality():
    global Frugality
    Frugality = 0


def is_price_cut_offer_available(level_number):
    return 1 <= int(level_number or 0) <= 5


def is_price_cut_random_offer_available(level_number):
    """PriceCut is offered only by the loss-milestone assistance system."""
    return False


def get_price_cut_assistance_milestone(losses):
    """Number of reached guarantees: losses 4, 9, 13, 18, ... ."""
    losses = max(0, int(losses))
    return (losses // 9) * 2 + int(losses % 9 >= 4)


def get_price_cut_purchases(level_number):
    # Older versions sold permanent discounts on level 6.
    if not 1 <= int(level_number or 0) <= 6:
        return 0
    return max(0, int(price_cut_purchases_by_level.get(int(level_number), 0)))


def buy_price_cut(level_number):
    if not is_price_cut_offer_available(level_number):
        return False
    price_cut_purchases_by_level[int(level_number)] = get_price_cut_purchases(level_number) + 1
    return True


def apply_price_cut_goal_modifier(goal_value, level_number):
    count = get_price_cut_purchases(level_number)
    if goal_value is None or not count:
        return goal_value
    return max(1, int(float(goal_value) * (0.96 ** count)))


def get_bailout_rounds_remaining():
    try:
        return max(0, int(bailout_rounds_remaining or 0))
    except (TypeError, ValueError):
        return 0


def is_bailout_active():
    return get_bailout_rounds_remaining() > 0


def buy_bailout(rounds=5):
    global bailout_rounds_remaining
    if is_bailout_active():
        return 0
    try:
        duration = max(0, int(rounds or 0))
    except (TypeError, ValueError):
        duration = 0
    if duration <= 0:
        return 0
    bailout_rounds_remaining = duration
    print(f"Bailout activated for {bailout_rounds_remaining} round(s).")
    return bailout_rounds_remaining


def get_bailout_goal_discount_percent():
    return 20 if is_bailout_active() else 0


def apply_bailout_goal_modifier(goal_value):
    discount_percent = get_bailout_goal_discount_percent()
    if discount_percent <= 0 or goal_value is None:
        return goal_value
    try:
        base_goal = float(goal_value)
    except (TypeError, ValueError):
        return goal_value
    if base_goal <= 0:
        return goal_value
    return max(1, int(base_goal * (100 - discount_percent) / 100))


def advance_bailout_round():
    global bailout_rounds_remaining
    remaining = get_bailout_rounds_remaining()
    if remaining <= 0:
        bailout_rounds_remaining = 0
        return 0
    bailout_rounds_remaining = remaining - 1
    print(f"Bailout round consumed: remaining={bailout_rounds_remaining}")
    return bailout_rounds_remaining


def clear_bailout_bonus():
    global bailout_rounds_remaining
    if get_bailout_rounds_remaining():
        print(f"Cleared Bailout bonus: {bailout_rounds_remaining}")
    bailout_rounds_remaining = 0


def get_active_price_support_rounds():
    active = []
    for value in active_price_support_rounds or []:
        try:
            remaining = min(5, int(value))
        except (TypeError, ValueError):
            continue
        if remaining > 0:
            active.append(remaining)
    return active[:3]


def is_swap_available(level_number):
    return int(level_number or 0) >= 7 and not swap_ready


def clear_swap():
    global swap_ready
    swap_ready = False


def get_protective_put_charges():
    return max(0, min(3, int(protective_put_charges or 0)))


def is_protective_put_offer_available(level_number):
    return int(level_number or 0) >= 3 and get_protective_put_charges() < 3


def buy_protective_put(level_number):
    global protective_put_charges
    if not is_protective_put_offer_available(level_number):
        return False
    protective_put_charges = get_protective_put_charges() + 1
    return True


def consume_protective_put():
    global protective_put_charges
    if not get_protective_put_charges():
        return False
    protective_put_charges -= 1
    return True


def clear_protective_put():
    global protective_put_charges
    protective_put_charges = 0


def is_price_support_offer_available():
    return len(get_active_price_support_rounds()) < 3


def buy_price_support():
    if not is_price_support_offer_available():
        return False
    active_price_support_rounds[:] = get_active_price_support_rounds() + [5]
    return True


def advance_price_support_round():
    active_price_support_rounds[:] = [value - 1 for value in get_active_price_support_rounds() if value > 1]


def get_disclosure_rounds_remaining():
    try:
        return max(0, int(disclosure_rounds_remaining or 0))
    except (TypeError, ValueError):
        return 0


def is_disclosure_active():
    return whitney_disclosure_active or get_disclosure_rounds_remaining() > 0 or _contains_card(active_gold_cards, 427)


def is_disclosure_offer_available():
    return not is_disclosure_active()


def buy_disclosure(rounds=DISCLOSURE_ROUNDS):
    global disclosure_rounds_remaining
    if not is_disclosure_offer_available():
        return 0
    try:
        duration = max(0, int(rounds or 0))
    except (TypeError, ValueError):
        duration = 0
    if duration <= 0:
        return 0
    disclosure_rounds_remaining = duration
    print(f"Disclosure activated for {disclosure_rounds_remaining} round(s).")
    return disclosure_rounds_remaining


def grant_disclosure_rounds(rounds=DISCLOSURE_ROUNDS):
    """Guarantee at least this many upcoming rounds of probability visibility."""
    global disclosure_rounds_remaining
    disclosure_rounds_remaining = max(get_disclosure_rounds_remaining(), max(0, int(rounds)))
    return disclosure_rounds_remaining


def advance_disclosure_round():
    global disclosure_rounds_remaining
    remaining = get_disclosure_rounds_remaining()
    if remaining <= 0:
        disclosure_rounds_remaining = 0
        return 0
    disclosure_rounds_remaining = remaining - 1
    print(f"Disclosure round consumed: remaining={disclosure_rounds_remaining}")
    return disclosure_rounds_remaining


def clear_disclosure():
    global little_forecast
    little_forecast = False
    global disclosure_rounds_remaining, whitney_disclosure_active
    whitney_disclosure_active = False
    if get_disclosure_rounds_remaining():
        print(f"Cleared Disclosure: {disclosure_rounds_remaining}")
    disclosure_rounds_remaining = 0


def get_current_boss_position(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    state = boss_progress.get(level) or {}
    current_boss = state.get("current_boss")
    if isinstance(current_boss, dict):
        position = current_boss.get("defeated_count", state.get("defeated", 0))
    else:
        position = state.get("defeated", 0)
    try:
        return max(0, int(position or 0))
    except (TypeError, ValueError):
        return 0


def get_loan_purchase_count():
    purchased_positions = set()
    for level, positions in (loan_boss_positions_by_level or {}).items():
        try:
            normalized_level = int(level)
        except (TypeError, ValueError):
            continue
        for position in positions or []:
            try:
                purchased_positions.add((normalized_level, max(0, int(position))))
            except (TypeError, ValueError):
                continue
    return len(purchased_positions)


def is_loan_active_for_boss(level_number, defeated_count=None):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if defeated_count is None:
        position = get_current_boss_position(level)
    else:
        try:
            position = max(0, int(defeated_count or 0))
        except (TypeError, ValueError):
            position = 0
    positions = set()
    for value in loan_boss_positions_by_level.get(level) or []:
        try:
            positions.add(max(0, int(value)))
        except (TypeError, ValueError):
            continue
    return position in positions


def is_loan_offer_available(level_number):
    return (
        get_loan_purchase_count() < LOAN_MAX_PER_RUN
        and not is_loan_active_for_boss(level_number)
    )


def buy_loan(level_number):
    if not is_loan_offer_available(level_number):
        return False
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    position = get_current_boss_position(level)
    positions = loan_boss_positions_by_level.setdefault(level, [])
    positions.append(position)
    add_napoleondors(level, LOAN_PAYOUT)
    print(f"Loan activated for level {level}, boss position {position}.")
    return True


def apply_loan_goal_modifier(goal_value, level_number, defeated_count=None):
    if goal_value is None or not is_loan_active_for_boss(level_number, defeated_count):
        return goal_value
    try:
        base_goal = float(goal_value)
    except (TypeError, ValueError):
        return goal_value
    if base_goal <= 0:
        return goal_value
    return max(1, int(base_goal * (100 + LOAN_GOAL_INCREASE_PERCENT) / 100))


def clear_loan_offers():
    if get_loan_purchase_count():
        print(f"Cleared Loan offers: {loan_boss_positions_by_level}")
    loan_boss_positions_by_level.clear()


def get_active_long_investments():
    active = []
    for rounds_remaining in active_long_investments or []:
        try:
            remaining = int(rounds_remaining)
        except (TypeError, ValueError):
            continue
        if remaining > 0:
            active.append(remaining)
    return active[:LONG_MAX_ACTIVE]


def is_long_offer_available(rounds_remaining=None):
    if len(get_active_long_investments()) >= LONG_MAX_ACTIVE:
        return False
    if rounds_remaining is None:
        return True
    try:
        return int(rounds_remaining) > 2
    except (TypeError, ValueError):
        return True


def buy_long_investment(rounds=LONG_ROUNDS_TO_PAYOUT, rounds_remaining=None):
    active_long_investments[:] = get_active_long_investments()
    if not is_long_offer_available(rounds_remaining):
        return False
    try:
        duration = max(1, int(rounds or 0))
    except (TypeError, ValueError):
        duration = LONG_ROUNDS_TO_PAYOUT
    active_long_investments.append(duration)
    print(f"Long investment activated: active={active_long_investments}")
    return True


def advance_long_investments(level_number):
    active = get_active_long_investments()
    if not active:
        active_long_investments[:] = []
        return 0

    remaining_active = []
    matured_count = 0
    for rounds_remaining in active:
        next_remaining = int(rounds_remaining) - 1
        if next_remaining <= 0:
            matured_count += 1
        else:
            remaining_active.append(next_remaining)

    active_long_investments[:] = remaining_active
    if matured_count <= 0:
        print(f"Long investments advanced: active={active_long_investments}")
        return 0

    payout = matured_count * LONG_PAYOUT
    add_napoleondors(level_number, payout)
    print(
        f"Long investment payout: count={matured_count}, payout={payout}, "
        f"active={active_long_investments}"
    )
    return payout


def clear_long_investments():
    if get_active_long_investments():
        print(f"Cleared Long investments: {active_long_investments}")
    active_long_investments.clear()


def get_golden_stocks_chance_percent():
    try:
        return max(
            GOLDEN_STOCKS_BASE_CHANCE,
            min(100, int(golden_stocks_chance_percent or 0)),
        )
    except (TypeError, ValueError):
        return GOLDEN_STOCKS_BASE_CHANCE


def is_golden_stocks_triggered():
    return bool(golden_stocks_triggered)


def get_golden_stocks_trigger_count():
    try:
        return max(0, int(golden_stocks_trigger_count or 0))
    except (TypeError, ValueError):
        return 0


def reset_golden_stocks_for_run():
    """Reset Golden Stocks eligibility and pity chance for a new level run."""
    global golden_stocks_chance_percent, golden_stocks_triggered
    golden_stocks_chance_percent = GOLDEN_STOCKS_BASE_CHANCE
    golden_stocks_triggered = False


def build_open_gold_cards_pool(level_number=None, *, max_pool_chance=None):
    """Return open gold cards without rolling for inclusion, optionally filtered by base chance."""
    cfg = load_cards_config() or {}
    pool = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if not is_gold_card(cid):
            continue
        if not is_gold_card_available_for_level(cid, level_number):
            continue
        try:
            is_open = int(row.get("Open") if isinstance(row, dict) else 0) == 1
        except (TypeError, ValueError):
            is_open = False
        if not is_open:
            continue
        if max_pool_chance is not None:
            try:
                pool_chance = int(row.get("Variable"))
            except (TypeError, ValueError):
                continue
            if not 0 < pool_chance <= max_pool_chance:
                continue
        pool.append(cid)
    return sorted(set(pool))


def build_golden_stocks_reward_pool(level_number=None):
    """Return rare open gold cards not already bought or awarded this run."""
    unavailable = get_bought_shop_card_ids()
    return [
        card_id
        for card_id in build_open_gold_cards_pool(
            level_number, max_pool_chance=GOLDEN_STOCKS_MAX_POOL_CHANCE
        )
        if card_id not in unavailable
    ]


def _write_golden_stocks_roll(roll, chance):
    """Append one actual Golden Stocks roll as: roll (current chance)."""
    try:
        with GOLDEN_STOCKS_AUDIT_PATH.open("a", encoding="utf-8") as log_file:
            log_file.write(f"{int(roll)} ({int(chance)})\n")
    except OSError as exc:
        print(f"WARNING: Could not write Golden Stocks roll log: {exc}")


def resolve_golden_stocks_round(
    active_cards,
    chance_bonus=0,
    level_number=None,
    record_roll=False,
):
    """Roll Golden Stocks once at round end and return the awarded gold card, if any."""
    global golden_stocks_chance_percent, golden_stocks_triggered, golden_stocks_trigger_count
    if golden_stocks_triggered:
        return None
    if not _contains_card(active_cards, GOLDEN_STOCKS_CARD_ID):
        return None

    pool = build_golden_stocks_reward_pool(level_number)
    if not pool:
        print("Golden Stocks skipped: no available rare gold cards.")
        return None

    base_chance = get_golden_stocks_chance_percent()
    try:
        chance = min(100, base_chance + max(0, int(chance_bonus or 0)))
    except (TypeError, ValueError):
        chance = base_chance
    roll = random.randint(1, 100)
    if record_roll:
        _write_golden_stocks_roll(roll, chance)
    if roll <= chance:
        selected_card = random.choice(pool)
        awarded = add_gold_card(selected_card)
        if awarded is None:
            print(f"Golden Stocks selected {selected_card}, but it could not be added.")
            return None
        golden_stocks_triggered = True
        golden_stocks_trigger_count = get_golden_stocks_trigger_count() + 1
        print(
            f"Golden Stocks triggered at {chance}%: awarded gold card {awarded}; "
            f"total triggers={golden_stocks_trigger_count}"
        )
        return awarded

    golden_stocks_chance_percent = min(100, base_chance + GOLDEN_STOCKS_MISS_INCREASE)
    print(f"Golden Stocks missed at {chance}%; next chance={golden_stocks_chance_percent}%")
    return None


def resolve_junk_bond(level_number):
    roll = random.randint(1, 100)
    if roll <= JUNK_BOND_SUCCESS_CHANCE:
        add_napoleondors(level_number, JUNK_BOND_PAYOUT)
        return "win"
    if roll <= JUNK_BOND_SUCCESS_CHANCE + JUNK_BOND_LOSS_CHANCE:
        return "loss"
    add_napoleondors(level_number, JUNK_BOND_REFUND)
    return "refund"


def clear_silver_cards_deck():
    global active_silver_cards_level, active_silver_cards_deck
    if active_silver_cards_deck:
        print(f"Cleared silver card pool after defeat: {active_silver_cards_deck}")
    active_silver_cards_level = None
    active_silver_cards_deck = []


def ensure_napoleondor_level(level_number):
    global napoleondors, napoleondor_level, pending_finance_report_entries
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = None
    if napoleondor_level != level:
        napoleondor_level = level
        napoleondors = get_starting_napoleondors_for_level(level)
        pending_finance_report_entries = [
            {"source": "starting_bonus", "amount": float(napoleondors or 0)}
        ]
    return napoleondors


def record_finance_report_income(source, amount):
    """Accumulate a positive income item for the next completed-round report."""
    try:
        earned = float(amount or 0)
    except (TypeError, ValueError):
        return
    key = str(source or "other_income").strip() or "other_income"
    if earned <= 0:
        return
    for entry in pending_finance_report_entries:
        if entry.get("source") == key:
            entry["amount"] = float(entry.get("amount", 0) or 0) + earned
            return
    pending_finance_report_entries.append({"source": key, "amount": earned})


def consume_finance_report_income():
    entries = [dict(entry) for entry in pending_finance_report_entries]
    pending_finance_report_entries.clear()
    return entries


def get_starting_napoleondors_for_level(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return 0
    starting_amount = 0
    if level >= 3 and level_2_boss_defeated:
        starting_amount += 2
    if level >= 4 and level_3_boss_defeated:
        starting_amount += 3
    if level >= 5 and level_4_boss_defeated:
        starting_amount += 2
    if level >= 6 and level_5_boss_defeated:
        starting_amount += 2
    if level >= 7 and level_6_boss_defeated:
        starting_amount += 2
    return starting_amount


def add_napoleondors(level_number, amount):
    global napoleondors
    ensure_napoleondor_level(level_number)
    try:
        earned = float(amount or 0)
    except (TypeError, ValueError):
        earned = 0.0
    if earned <= 0:
        return napoleondors
    napoleondors += earned
    print(f"Earned {earned} napoleondor(s) on level {level_number}: balance={napoleondors}")
    return napoleondors


def spend_napoleondors(amount):
    global napoleondors
    try:
        cost = float(amount or 0)
    except (TypeError, ValueError):
        return False
    if cost <= 0 or cost > napoleondors:
        return False
    napoleondors -= cost
    return True


def reset_napoleondors(level_number=None):
    global napoleondors, napoleondor_level, pending_finance_report_entries
    if level_number is not None:
        try:
            napoleondor_level = int(level_number or 0)
        except (TypeError, ValueError):
            napoleondor_level = None
    napoleondors = get_starting_napoleondors_for_level(napoleondor_level)
    pending_finance_report_entries = [
        {"source": "starting_bonus", "amount": float(napoleondors or 0)}
    ]
    print(f"Reset napoleondors for level {napoleondor_level}")


def spend_silver_cards(selected_cards):
    """Consume selected silver cards after a played round ends."""
    spent = []
    for card_id in selected_cards or []:
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            continue
        try:
            silver_cards.remove(normalized)
            spent.append(normalized)
        except ValueError:
            print(f"WARNING: Silver card {normalized} was selected but is no longer available.")
    if spent:
        print(f"Spent active silver cards after round: {spent}")
    return spent


def get_unavailable_red_cards(level_num):
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0
    migrate_legacy_forced_start_hand_cards(level)
    unavailable = set()
    for card_id in get_completed_level_reward_cards():
        if is_red_card(card_id):
            unavailable.add(int(card_id))
    for card_id in earned_reward_cards.get(level, []) or []:
        if is_red_card(card_id):
            unavailable.add(int(card_id))
    for card_id in round_reward_cards.get(level, []) or []:
        if is_red_card(card_id):
            unavailable.add(int(card_id))
    return unavailable


def remove_unavailable_red_cards_from_active_deck(level_num):
    global active_red_cards_deck
    unavailable = get_unavailable_red_cards(level_num)
    if unavailable:
        active_red_cards_deck = [card_id for card_id in active_red_cards_deck if int(card_id) not in unavailable]


def new_boss_progress_state():
    from player_market_stats import empty_stats
    return {
        "market_roll_stats": empty_stats(),
        "defeated": 0,
        "last_rect": None,
        "lines": [],
        "defeated_bosses": [],
        "roster": None,
        "round_progress": {},
        "current_boss": None,
        "run_stats_started": False,
        "run_stats_finished": False,
    }


def reset_run_bonuses():
    """Reset temporary bonus values and their purchase flags together."""
    global morse_shop_discount_active, laffitte_gold_slot_active
    laffitte_gold_slot_active = False
    morse_shop_discount_active = False
    morse_shareholder_rounds.clear()
    global opportunity_bought
    global global_dobor, global_start_money_bonus, global_last_turn_bonus
    global global_hand_bonus, global_start_c_shares_bonus, profit_reward_bonus
    global updown_probability_bonus, variance_offer_bought_count, derivative_bought
    global issuer_bought_count, boss_lifecycle_slot_bonus, boss_shop_offer_bonus
    global flash_issue_slots
    global boss_rare_card_pool_bonus_percent, deal_flow_bonus_percent, multibagger_bought
    global diversification_bought, expansion_bought, bill_of_exchange_offer_bought, compounding_bought
    global_dobor = 1
    global_start_money_bonus = 0
    global_last_turn_bonus = 0
    global_hand_bonus = 0
    global_start_c_shares_bonus = 0
    profit_reward_bonus = 0
    updown_probability_bonus = 0
    variance_offer_bought_count = 0
    derivative_bought = False
    issuer_bought_count = 0
    flash_issue_slots = 0
    boss_lifecycle_slot_bonus = 0
    boss_shop_offer_bonus = 0
    boss_rare_card_pool_bonus_percent = 0
    deal_flow_bonus_percent = 0
    multibagger_bought = False
    diversification_bought = False
    expansion_bought = False
    opportunity_bought = False
    bill_of_exchange_offer_bought = False
    compounding_bought = False


def reset_level_attempt(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    reset_run_bonuses()
    set_bankruptcy_condition_chance(0)
    reset_napoleondors(level_number)
    clear_round_reward_cards(level_number)
    clear_removed_deck_cards(level_number)
    global vanderbilt_dividend
    vanderbilt_dividend = False
    global rothschild_drop_bonus
    rothschild_drop_bonus = 0
    clear_investment_card_bonuses()
    clear_pending_shop_discount()
    clear_correction_shop_cooldown()
    clear_shop_deck_cards()
    clear_mirroring_cards()
    clear_retention()
    if not consume_capital_preservation():
        clear_gold_cards()
    clear_silver_cards_deck()
    clear_insurance_goal_debt()
    clear_frugality()
    clear_bailout_bonus()
    clear_disclosure()
    active_price_support_rounds.clear()
    clear_protective_put()
    clear_swap()
    clear_loan_offers()
    clear_long_investments()
    clear_bank_offer()
    reset_golden_stocks_for_run()
    active_black_cards[:] = active_black_cards[:get_lifecycle_card_slot_limit()]
    active_gold_cards[:] = active_gold_cards[:max(0, get_lifecycle_card_slot_limit() - len(active_black_cards))]
    _sync_active_lifecycle_card_order(active_lifecycle_card_order)
    for level_cards in (
        earned_reward_cards,
        forced_start_hand_cards_by_level,
        guaranteed_start_hand_cards_by_level,
    ):
        if level in level_cards:
            level_cards[level] = []
    state = new_boss_progress_state()
    boss_progress[level] = state
    return state


def complete_level_run(level_number):
    """Clear temporary run state after defeating the last boss of a level."""
    global capital_preservation_bought
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0

    reset_run_bonuses()
    set_bankruptcy_condition_chance(0)
    capital_preservation_bought = False

    if level in earned_reward_cards:
        cleared = list(earned_reward_cards.get(level) or [])
        earned_reward_cards[level] = []
        if cleared:
            print(f"Cleared boss reward cards after level completion: {cleared}")
    if level in forced_start_hand_cards_by_level:
        cleared = list(forced_start_hand_cards_by_level.get(level) or [])
        forced_start_hand_cards_by_level[level] = []
        if cleared:
            print(f"Cleared forced starting-hand cards after level completion: {cleared}")
    if level in guaranteed_start_hand_cards_by_level:
        cleared = list(guaranteed_start_hand_cards_by_level.get(level) or [])
        guaranteed_start_hand_cards_by_level[level] = []
        if cleared:
            print(f"Cleared guaranteed starting-hand cards after level completion: {cleared}")

    reset_napoleondors(level)
    clear_round_reward_cards(level)
    clear_removed_deck_cards(level)
    global vanderbilt_dividend
    vanderbilt_dividend = False
    global rothschild_drop_bonus
    rothschild_drop_bonus = 0
    clear_investment_card_bonuses()
    clear_pending_shop_discount()
    clear_correction_shop_cooldown()
    clear_shop_deck_cards(reason="level completion")
    clear_mirroring_cards(reason="level completion")
    clear_retention()
    clear_gold_cards(reason="level completion")
    clear_silver_cards_deck()
    clear_insurance_goal_debt()
    clear_frugality()
    clear_bailout_bonus()
    clear_disclosure()
    active_price_support_rounds.clear()
    clear_protective_put()
    clear_swap()
    clear_loan_offers()
    clear_long_investments()
    clear_bank_offer()
    reset_golden_stocks_for_run()
    active_black_cards[:] = active_black_cards[:get_lifecycle_card_slot_limit()]
    active_gold_cards[:] = active_gold_cards[:max(0, get_lifecycle_card_slot_limit() - len(active_black_cards))]
    _sync_active_lifecycle_card_order(active_lifecycle_card_order)


def get_progress_flags():
    """Return unlock flags for the level selection screen."""
    return {
        "level_1_boss_defeated": level_1_boss_defeated,
        "level_2_boss_defeated": level_2_boss_defeated,
        "level_3_boss_defeated": level_3_boss_defeated,
        "level_4_boss_defeated": level_4_boss_defeated,
        "level_5_boss_defeated": level_5_boss_defeated,
        "level_6_boss_defeated": level_6_boss_defeated,
        "level_6_unlocked": bool(level_5_boss_defeated),
        "level_7_unlocked": bool(level_6_boss_defeated),
    }


def get_level_completion_reward_cards(level_number):
    """Return the permanent deck reward for completing a specific level."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return list(LEVEL_COMPLETION_REWARD_CARDS.get(level, []) or [])


def get_level_completion_black_reward_cards(level_number):
    """Return permanent black-card rewards for completing a specific level."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return [card for card in LEVEL_COMPLETION_BLACK_REWARD_CARDS.get(level, [])
            if card != 304 or 305 not in black_cards]


def get_completed_level_reward_cards():
    """Return permanent deck rewards from all completed levels."""
    cards = []
    if level_1_boss_defeated:
        cards.extend(get_level_completion_reward_cards(1))
    if level_2_boss_defeated:
        cards.extend(get_level_completion_reward_cards(2))
    if level_3_boss_defeated:
        cards.extend(get_level_completion_reward_cards(3))
    if level_6_boss_defeated:
        cards.extend(get_level_completion_reward_cards(6))
    return cards


def migrate_legacy_forced_start_hand_cards(level_number=None):
    """Move old Adam Smith rewards into the normal random-deal deck pool."""
    if level_number is None:
        levels = list(forced_start_hand_cards_by_level)
    else:
        try:
            levels = [int(level_number or 0)]
        except (TypeError, ValueError):
            return {}

    migrated = {}
    for level in levels:
        legacy_cards = list(forced_start_hand_cards_by_level.get(level, []) or [])
        if not legacy_cards:
            continue
        earned = earned_reward_cards.setdefault(level, [])
        added = []
        for card_id in legacy_cards:
            try:
                normalized = int(card_id)
            except (TypeError, ValueError):
                continue
            if is_silver_card(normalized) or normalized in earned:
                continue
            earned.append(normalized)
            added.append(normalized)
        forced_start_hand_cards_by_level[level] = []
        if added:
            migrated[level] = added
            print(f"Migrated legacy forced cards into level {level} deck: {added}")
    return migrated


def build_current_level_deck(level_number):
    from gameplay_deck import build_initial_deck

    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    migrate_legacy_forced_start_hand_cards(level)
    return build_initial_deck(
        level,
        earned_reward_cards,
        get_completed_level_reward_cards(),
        removed_deck_cards_by_level,
        shop_deck_cards,
        round_reward_cards.get(level, []),
        get_active_investment_card_bonuses(),
        mirrored_deck_cards,
    )


def build_permanent_level_deck(level_number):
    from gameplay_deck import build_initial_deck

    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    migrate_legacy_forced_start_hand_cards(level)
    return build_initial_deck(
        level,
        earned_reward_cards,
        get_completed_level_reward_cards(),
        removed_deck_cards_by_level,
        shop_deck_cards,
        [],
        get_active_investment_card_bonuses(),
    )


def guarantee_existing_red_start_cards(level_number, count=2):
    try:
        level = int(level_number or 0)
        target_count = max(0, int(count or 0))
    except (TypeError, ValueError):
        return []
    if not level or target_count <= 0:
        return []

    migrate_legacy_forced_start_hand_cards(level)

    deck_red_cards = []
    seen = set()
    for card_id in build_current_level_deck(level):
        if not is_red_card(card_id):
            continue
        normalized = int(card_id)
        if normalized in seen:
            continue
        seen.add(normalized)
        deck_red_cards.append(normalized)

    if not deck_red_cards:
        guaranteed_start_hand_cards_by_level[level] = []
        print(f"Apper reward found no red cards in level {level} deck.")
        return []

    deck_red_set = set(deck_red_cards)
    guaranteed_cards = guaranteed_start_hand_cards_by_level.setdefault(level, [])
    guaranteed_cards[:] = [
        int(card_id)
        for card_id in guaranteed_cards
        if is_red_card(card_id) and int(card_id) in deck_red_set
    ]

    already_guaranteed = {
        int(card_id)
        for card_id in guaranteed_cards
        if is_red_card(card_id) and int(card_id) in deck_red_set
    }
    needed = max(0, target_count - len(already_guaranteed))
    if needed <= 0:
        return []

    candidates = [card_id for card_id in deck_red_cards if card_id not in already_guaranteed]
    random.shuffle(candidates)
    selected = candidates[:needed]
    guaranteed_cards.extend(card_id for card_id in selected if card_id not in guaranteed_cards)
    print(f"Apper guaranteed existing red start cards for level {level}: {selected}")
    return selected


def clear_round_reward_cards(level_number=None):
    if level_number is None:
        if round_reward_cards:
            print(f"Cleared all temporary round reward cards: {round_reward_cards}")
        round_reward_cards.clear()
        return
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return
    cards = round_reward_cards.pop(level, [])
    if cards:
        print(f"Cleared temporary round reward cards for level {level}: {cards}")


def is_gain_drop_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return cid in PRICE_CARD_IDS


def is_investment_eligible_card(card_id):
    try:
        normalized = int(card_id)
    except (TypeError, ValueError):
        return False
    return is_gain_drop_card(normalized) and normalized not in INVESTMENT_EXCLUDED_CARD_IDS


def get_active_investment_card_bonuses():
    return {
        int(card_id): int(bonus)
        for card_id, bonus in (investment_card_bonuses or {}).items()
        if is_investment_eligible_card(card_id) and int(bonus or 0) > 0
    }


def get_current_gain_drop_deck_cards(level_number):
    seen = set()
    result = []
    for card_id in build_permanent_level_deck(level_number):
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            continue
        if not is_investment_eligible_card(normalized) or normalized in seen:
            continue
        seen.add(normalized)
        result.append(card_id)
    return result


def is_investment_section_available(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return False
    return level >= 5 and bool(level_4_boss_defeated)


def is_compounding_offer_available(level_number):
    return is_investment_section_available(level_number) and not bool(compounding_bought)


def buy_compounding(level_number):
    global compounding_bought
    if not is_compounding_offer_available(level_number):
        return False
    compounding_bought = True
    print("Compounding activated: Investment upgrades now add 2.")
    return True


def get_investment_upgrade_amount():
    return 2 if compounding_bought else 1


def invest_gain_drop_card(card_id, level_number=None):
    try:
        normalized = int(card_id)
    except (TypeError, ValueError):
        return False
    if not is_investment_eligible_card(normalized):
        return False
    if level_number is not None and normalized not in get_current_gain_drop_deck_cards(level_number):
        print(f"WARNING: Gain/Drop card {normalized} is not permanent in level {level_number} deck.")
        return False
    investment_card_bonuses[normalized] = (
        int(investment_card_bonuses.get(normalized, 0) or 0)
        + get_investment_upgrade_amount()
    )
    print(f"Investment upgraded Gain/Drop card {normalized}: +{investment_card_bonuses[normalized]}")
    return True


def get_investment_bonus(card_id):
    try:
        normalized = int(card_id)
    except (TypeError, ValueError):
        return 0
    if not is_investment_eligible_card(normalized):
        return 0
    return int(investment_card_bonuses.get(normalized, 0) or 0)


def clear_investment_card_bonuses():
    if investment_card_bonuses:
        print(f"Cleared Investment upgrades after defeat: {investment_card_bonuses}")
    investment_card_bonuses.clear()


def buy_profit_bonus():
    global profit_reward_bonus
    profit_reward_bonus += 1
    print(f"Profit increased victory rewards by {profit_reward_bonus}.")
    return profit_reward_bonus


def buy_derivative_hand_bonus():
    global global_hand_bonus, derivative_bought
    if derivative_bought:
        print("Derivative hand bonus already bought this run.")
        return None
    global_hand_bonus += 1
    derivative_bought = True
    print(f"Derivative increased hand size bonus to {global_hand_bonus}.")
    return global_hand_bonus


def is_derivative_offer_available():
    return not bool(derivative_bought)


def get_issuer_bought_count():
    try:
        return max(0, min(ISSUER_MAX_PURCHASES, int(issuer_bought_count or 0)))
    except (TypeError, ValueError):
        return 0


def get_lifecycle_card_slot_limit(slot_penalty=0):
    try:
        boss_bonus = max(0, int(boss_lifecycle_slot_bonus or 0))
    except (TypeError, ValueError):
        boss_bonus = 0
    completion_bonus = LEVEL_5_COMPLETION_LIFECYCLE_SLOT_BONUS if level_5_boss_defeated else 0
    upgraded_slot = int(bool(level_6_boss_defeated and opportunity_bought))
    general_slots = (LIFECYCLE_CARD_BASE_SLOTS + completion_bonus + get_issuer_bought_count()
                     + boss_bonus + flash_issue_slots + upgraded_slot)
    return max(0, general_slots - slot_penalty)


def get_silver_only_slot_count():
    return int(bool(level_6_boss_defeated and not opportunity_bought))


def get_gold_only_slot_count():
    return int(laffitte_gold_slot_active)


def get_total_lifecycle_slot_count(slot_penalty=0):
    return get_lifecycle_card_slot_limit(slot_penalty) + get_gold_only_slot_count() + get_silver_only_slot_count()


def is_opportunity_offer_available(level_number):
    return level_number >= 7 and get_silver_only_slot_count() > 0


def buy_opportunity(level_number):
    global opportunity_bought
    if not is_opportunity_offer_available(level_number):
        return False
    opportunity_bought = True
    return True


def buy_flash_issue(level_number):
    global flash_issue_slots
    if int(level_number or 0) < 4:
        return False
    flash_issue_slots += 1
    return True


def expire_flash_issue(selected_order, silver_already_spent=False, slot_penalty=0):
    """Remove temporary rightmost slots, not cards of a preferred colour."""
    global flash_issue_slots
    if not flash_issue_slots:
        return None
    flash_issue_slots = 0
    limit = get_lifecycle_card_slot_limit(slot_penalty)
    order = list(selected_order or [])
    general = [entry for entry in order if not (entry.get("gold_only") or entry.get("silver_only"))]
    retained = general[:limit]
    dedicated = []
    for kind, count in (("gold", get_gold_only_slot_count()), ("silver", get_silver_only_slot_count())):
        matches = [entry for entry in order if entry.get(f"{kind}_only")
                   and entry.get("kind") in (kind, "empty")]
        dedicated.extend(matches[:count])
    if dedicated:
        retained += [{"kind": "empty", "card_id": None}] * max(0, limit - len(retained))
        retained += dedicated
    if not silver_already_spent:
        spend_silver_cards([entry["card_id"] for entry in general[limit:]
                           if entry.get("kind") == "silver"])
    set_active_black_cards([entry["card_id"] for entry in retained if entry.get("kind") == "black"])
    set_active_gold_cards([entry["card_id"] for entry in retained if entry.get("kind") == "gold"])
    set_active_lifecycle_card_order(retained)
    return retained


def add_boss_lifecycle_card_slot_bonus(amount=1):
    global boss_lifecycle_slot_bonus
    try:
        bonus = max(0, int(amount or 0))
    except (TypeError, ValueError):
        bonus = 0
    boss_lifecycle_slot_bonus = max(0, int(boss_lifecycle_slot_bonus or 0)) + bonus
    return get_lifecycle_card_slot_limit()


def get_issuer_offer_cost():
    bought_count = get_issuer_bought_count()
    if bought_count <= 0:
        return 8
    if bought_count == 1:
        return 15
    return None


def is_issuer_offer_available():
    return get_issuer_bought_count() < ISSUER_MAX_PURCHASES


def buy_issuer_slot():
    global issuer_bought_count
    if not is_issuer_offer_available():
        return None
    issuer_bought_count = get_issuer_bought_count() + 1
    print(f"Issuer increased lifecycle card slots to {get_lifecycle_card_slot_limit()}.")
    return get_lifecycle_card_slot_limit()


def is_bank_offer_available():
    return not bool(bank_bought)


def buy_bank_offer():
    global bank_bought
    if bank_bought:
        return False
    bank_bought = True
    print("Bank interest activated.")
    return True


def _round_bank_interest(amount):
    try:
        value = float(amount or 0)
    except (TypeError, ValueError):
        return 0.0
    if value <= 0:
        return 0.0
    steps = int(value / BANK_INTEREST_STEP)
    return steps * BANK_INTEREST_STEP


def update_bank_interest_base():
    global bank_interest_base
    if not bank_bought:
        bank_interest_base = None
        return None
    bank_interest_base = max(0.0, float(napoleondors or 0))
    print(f"Bank interest base updated: {bank_interest_base}")
    return bank_interest_base


def apply_bank_interest(level_number, base_amount=None):
    global bank_interest_base
    if not bank_bought or bank_interest_base is None:
        return 0.0
    try:
        base = float(
            bank_interest_base
            if base_amount is None
            else base_amount
        )
    except (TypeError, ValueError):
        base = 0.0
    bank_interest_base = None
    if base < BANK_MIN_INTEREST_BASE:
        return 0.0
    interest = _round_bank_interest(base * BANK_INTEREST_PERCENT / 100)
    if interest <= 0:
        return 0.0
    add_napoleondors(level_number, interest)
    print(f"Bank interest applied: base={base}, interest={interest}")
    return interest


def clear_bank_offer():
    global bank_bought, bank_interest_base
    if bank_bought or bank_interest_base is not None:
        print(f"Cleared Bank offer: bought={bank_bought}, base={bank_interest_base}")
    bank_bought = False
    bank_interest_base = None


def add_updown_probability_bonus(amount):
    global updown_probability_bonus
    try:
        bonus = int(amount or 0)
    except (TypeError, ValueError):
        bonus = 0
    if bonus <= 0:
        return updown_probability_bonus
    updown_probability_bonus += bonus
    print(f"Upside/Downside probability bonus increased to {updown_probability_bonus}.")
    return updown_probability_bonus


def buy_variance_offer(amount=1):
    global variance_offer_bought_count
    previous_bonus = get_updown_probability_bonus()
    updated_bonus = add_updown_probability_bonus(amount)
    if updated_bonus > previous_bonus:
        variance_offer_bought_count = max(0, int(variance_offer_bought_count or 0)) + 1
    return updated_bonus


def get_updown_probability_bonus():
    return max(0, int(updown_probability_bonus or 0))


def clear_updown_probability_bonus():
    global updown_probability_bonus, variance_offer_bought_count
    if updown_probability_bonus:
        print(f"Cleared Upside/Downside probability bonus: {updown_probability_bonus}")
    updown_probability_bonus = 0
    variance_offer_bought_count = 0


def add_start_c_shares_bonus(amount):
    global global_start_c_shares_bonus
    try:
        bonus = int(amount or 0)
    except (TypeError, ValueError):
        bonus = 0
    if bonus <= 0:
        return global_start_c_shares_bonus
    global_start_c_shares_bonus += bonus
    print(f"Start C shares bonus increased to {global_start_c_shares_bonus}.")
    return global_start_c_shares_bonus


def clear_start_c_shares_bonus():
    global global_start_c_shares_bonus
    if global_start_c_shares_bonus:
        print(f"Cleared start C shares bonus: {global_start_c_shares_bonus}")
    global_start_c_shares_bonus = 0


def get_victory_napoleondor_reward(base_amount):
    try:
        base = float(base_amount or 0)
    except (TypeError, ValueError):
        base = 0.0
    return base + int(profit_reward_bonus or 0)


def get_round_victory_napoleondor_reward(level_number, difficulty, boss_number=None):
    """Return the regular-round payout for the selected difficulty."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level < 2:
        return 0

    base_rewards = {"e": 1, "m": 2, "h": 3}
    base_amount = base_rewards.get(str(difficulty or "").strip().lower(), 0)
    return get_regular_round_napoleondor_reward(base_amount, boss_number)


def get_boss_victory_napoleondor_reward(level_number):
    """Return the unified boss payout; Napoleondors start on level 2."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return 5 if level >= 2 else 0


def get_regular_round_napoleondor_reward(base_amount, boss_number=None):
    """Apply the active boss modifier to the level's base regular-round reward."""
    try:
        reward = float(base_amount or 0)
    except (TypeError, ValueError):
        reward = 0.0
    try:
        normalized_boss_number = int(boss_number or 0)
    except (TypeError, ValueError):
        normalized_boss_number = 0
    if normalized_boss_number == 14:
        reward /= 2
    return reward


def get_boss_shop_offer_bonus():
    try:
        return max(0, int(boss_shop_offer_bonus or 0))
    except (TypeError, ValueError):
        return 0


def add_boss_shop_offer_bonus(amount=1):
    global boss_shop_offer_bonus
    try:
        bonus = max(0, int(amount or 0))
    except (TypeError, ValueError):
        bonus = 0
    boss_shop_offer_bonus = min(1, get_boss_shop_offer_bonus() + bonus)
    return get_shop_special_offer_slots()


def get_boss_rare_card_pool_bonus():
    try:
        return max(0, min(10, int(boss_rare_card_pool_bonus_percent or 0)))
    except (TypeError, ValueError):
        return 0


def add_boss_rare_card_pool_bonus(amount=10):
    global boss_rare_card_pool_bonus_percent
    try:
        bonus = max(0, int(amount or 0))
    except (TypeError, ValueError):
        bonus = 0
    boss_rare_card_pool_bonus_percent = min(
        10,
        get_boss_rare_card_pool_bonus() + bonus,
    )
    return get_boss_rare_card_pool_bonus()


def get_rare_card_pool_chance(base_chance):
    """Add Astor's percentage-point bonus to non-guaranteed pool entries."""
    try:
        chance = max(0, min(100, int(base_chance or 0)))
    except (TypeError, ValueError):
        chance = 0
    if 0 < chance < 100:
        chance = min(100, chance + get_boss_rare_card_pool_bonus())
    return chance


def get_deal_flow_bonus():
    try:
        return max(0, int(deal_flow_bonus_percent or 0))
    except (TypeError, ValueError):
        return 0


def buy_deal_flow():
    global deal_flow_bonus_percent
    deal_flow_bonus_percent = min(
        100,
        get_deal_flow_bonus() + DEAL_FLOW_BONUS_PERCENT,
    )
    print(f"Deal Flow activated: rare pool bonus={deal_flow_bonus_percent}%.")
    return deal_flow_bonus_percent


def _apply_deal_flow_to_rare_chance(base_chance, chance):
    try:
        base = max(0, min(100, int(base_chance or 0)))
        boosted = max(0, min(100, int(chance or 0)))
    except (TypeError, ValueError):
        return 0
    if 0 < base <= DEAL_FLOW_RARE_CHANCE_MAX:
        boosted = min(100, boosted + get_deal_flow_bonus())
    return boosted


def get_gold_card_pool_chance(base_chance):
    """Apply Astor and Deal Flow bonuses to one gold-card pool chance."""
    return _apply_deal_flow_to_rare_chance(
        base_chance,
        get_rare_card_pool_chance(base_chance),
    )


def get_shop_special_offer_chance(base_chance):
    """Apply Deal Flow to an offer whose original pool chance is at most 20%."""
    try:
        chance = max(0, min(100, int(base_chance or 0)))
    except (TypeError, ValueError):
        chance = 0
    return _apply_deal_flow_to_rare_chance(base_chance, chance)


def get_shop_special_offer_slots():
    return (
        2
        + get_boss_shop_offer_bonus()
        + (1 if expansion_bought else 0)
    )


def get_shop_special_cost(offer_id, level_number=None):
    if offer_id == "profit" and int(profit_reward_bonus or 0) > 0:
        return 5 if int(profit_reward_bonus) == 1 else 10
    if offer_id == "issuer":
        cost = get_issuer_offer_cost()
        return cost if cost is not None else SHOP_SPECIAL_COSTS.get(offer_id, 1)
    if offer_id == "multibagger":
        return get_multibagger_shop_cost(level_number)
    return SHOP_SPECIAL_COSTS.get(offer_id, 1)


def get_active_shop_offer_effects(level_number=None, defeated_count=None):
    """Return shop offers whose effects are still active in the current run."""
    entries = []

    def add(special_id, remaining=None, remaining_kind=None, purchased_count=None):
        entry = {"special_id": special_id, "remaining": remaining}
        if purchased_count is not None:
            entry["purchased_count"] = purchased_count
        if remaining_kind:
            entry["remaining_kind"] = remaining_kind
        entries.append(entry)

    bailout_remaining = get_bailout_rounds_remaining()
    if get_price_cut_purchases(level_number or napoleondor_level):
        add("price_cut", remaining_kind="level_permanent",
            purchased_count=get_price_cut_purchases(level_number or napoleondor_level))
    if bailout_remaining > 0:
        add("bailout", bailout_remaining, "rounds")

    for remaining in get_active_price_support_rounds():
        add("price_support", remaining, "rounds")
    for _ in range(get_protective_put_charges()):
        add("protective_put")
    if swap_ready:
        add("swap")

    disclosure_remaining = get_disclosure_rounds_remaining()
    if disclosure_remaining > 0:
        add("disclosure", disclosure_remaining, "rounds")

    for rounds_remaining in get_active_long_investments():
        add("long", rounds_remaining, "rounds")

    if level_number is not None and is_loan_active_for_boss(level_number, defeated_count):
        add("loan", 1, "bosses")
    if retention_active:
        add("retention", 1, "bosses")

    if int(profit_reward_bonus or 0) > 0:
        add("profit")
    if derivative_bought:
        add("derivative")
    if get_issuer_bought_count() > 0:
        add("issuer", purchased_count=get_issuer_bought_count())
    for _ in range(flash_issue_slots):
        add("flash_issue", 1, "rounds")
    if bank_bought:
        add("bank")
    if int(variance_offer_bought_count or 0) > 0:
        add("variance", purchased_count=int(variance_offer_bought_count))
    if diversification_bought:
        add("diversification")
    if expansion_bought:
        add("expansion")
    if opportunity_bought:
        add("opportunity")
    if bill_of_exchange_offer_bought:
        add("bill_of_exchange")
    if compounding_bought:
        add("compounding")
    if capital_preservation_bought:
        add("capital_preservation")
    if get_deal_flow_bonus() > 0:
        add("deal_flow")
    for card_id, remaining in get_active_moratoriums().items():
        entries.append({
            "special_id": "moratorium", "card_id": card_id,
            "remaining": remaining, "remaining_kind": "runs",
        })

    return entries


def set_pending_shop_discount(percent):
    global pending_shop_discount_percent
    try:
        discount = max(0, min(100, int(percent or 0)))
    except (TypeError, ValueError):
        discount = 0
    pending_shop_discount_percent = max(int(pending_shop_discount_percent or 0), discount)
    if discount:
        print(f"Next shop prices reduced by {pending_shop_discount_percent}%.")
    return pending_shop_discount_percent


def consume_pending_shop_discount():
    global pending_shop_discount_percent
    try:
        discount = max(0, min(100, int(pending_shop_discount_percent or 0)))
    except (TypeError, ValueError):
        discount = 0
    pending_shop_discount_percent = 0
    return discount


def clear_pending_shop_discount():
    global pending_shop_discount_percent
    pending_shop_discount_percent = 0


def get_effective_shop_discount_percent(temporary_discount_percent=0):
    try:
        temporary = max(0, min(100, int(temporary_discount_percent or 0)))
    except (TypeError, ValueError):
        temporary = 0
    return min(100, get_permanent_shop_discount_percent() + temporary)


def round_shop_price_to_step(price, step=SHOP_PRICE_STEP):
    try:
        value = max(0.0, float(price or 0))
        normalized_step = float(step or 0)
    except (TypeError, ValueError):
        return 0.0
    if normalized_step <= 0:
        return value
    return int(value / normalized_step + 0.5) * normalized_step


def get_shop_offer_base_cost(offer, level_number=None):
    kind = (offer or {}).get("kind")
    if kind == "card":
        try:
            card_id = int(offer.get("card_id", 0) or 0)
        except (TypeError, ValueError):
            card_id = 0
        return float(SHOP_CARD_COSTS.get(card_id, 1))
    if kind == "special":
        return float(get_shop_special_cost(offer.get("special_id"), level_number))
    if kind == "license":
        return float(get_license_cost(offer.get("card_id")))
    if kind == "investment":
        return float(INVESTMENT_SECTION_COST)
    try:
        return max(0.0, float(offer.get("cost", 0) or 0))
    except (TypeError, ValueError):
        return 0.0


def get_discounted_shop_price(base_cost, temporary_discount_percent=0):
    try:
        cost = max(0.0, float(base_cost or 0))
    except (TypeError, ValueError):
        cost = 0.0
    discount = get_effective_shop_discount_percent(temporary_discount_percent)
    discounted_cost = cost * (100 - discount) / 100
    if get_permanent_shop_discount_percent():
        discounted_cost = round_shop_price_to_step(discounted_cost)
    return discounted_cost


def is_rebate_protected_by_windfall(card_id):
    return card_id == RED_REBATE_CARD_ID and WINDFALL_CARD_ID in gold_cards


def remove_card_from_level_deck(level_number, card_id):
    try:
        level = int(level_number or 0)
        normalized = int(card_id)
    except (TypeError, ValueError):
        return False
    if is_rebate_protected_by_windfall(normalized):
        return False
    current_deck = build_permanent_level_deck(level)
    if normalized not in current_deck:
        print(f"WARNING: Card {normalized} is not permanent in level {level} deck.")
        return False
    removed_deck_cards_by_level.setdefault(level, []).append(normalized)
    _remove_start_hand_guarantee(level, normalized)
    print(f"Delisted card {normalized} from level {level} deck.")
    return True


def _remove_start_hand_guarantee(level_number, card_id):
    try:
        level = int(level_number or 0)
        normalized = int(card_id)
    except (TypeError, ValueError):
        return False
    removed = False
    guaranteed_cards = guaranteed_start_hand_cards_by_level.get(level)
    if guaranteed_cards:
        try:
            guaranteed_cards.remove(normalized)
            removed = True
            print(f"Removed guaranteed starting-hand card {normalized} from level {level}.")
        except ValueError:
            pass
    return removed


def get_card_sale_value(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return None
    if getattr(card_id, "shop_purchase", False) or (
        not getattr(card_id, "deck_origin", None) and cid in shop_deck_cards
    ):
        return 3
    if cid == 100:
        return None
    if 1 <= cid <= 4:
        return 0.5
    price_card_spec = get_price_card_spec(cid)
    if price_card_spec:
        return 3 if price_card_spec.operation == "multiply" else 2
    if is_red_card(cid):
        return 3
    return None


def sell_cards_from_level_deck(level_number, card_ids):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return 0.0, []

    available_deck = build_permanent_level_deck(level)
    sold_cards = []
    total_value = 0.0
    for card_id in card_ids or []:
        try:
            normalized = int(card_id)
        except (TypeError, ValueError):
            continue
        # Resolve the selected instance before pricing it: equal IDs can come
        # from the starting deck, a reward, or a shop purchase.
        origin = getattr(card_id, "deck_origin", None)
        selected = next((card for card in available_deck
                         if int(card) == normalized
                         and (not origin or (card.deck_origin == origin
                              and card.shop_purchase == getattr(card_id, "shop_purchase", False)))), None)
        if selected is None:
            continue
        value = get_card_sale_value(selected)
        if value is None:
            continue
        if selected.shop_purchase:
            # Remove the purchased copy from its source, so a base copy with
            # the same ID is preserved and the sold card cannot return later.
            shop_deck_cards.remove(normalized)
        else:
            removed_deck_cards_by_level.setdefault(level, []).append(normalized)
        _remove_start_hand_guarantee(level, normalized)
        sold_cards.append(normalized)
        total_value += float(value)
        break

    if total_value > 0:
        add_napoleondors(level, total_value)
        print(f"Sold cards from level {level} deck: {sold_cards}; value={total_value}")
    return total_value, sold_cards


def clear_removed_deck_cards(level_number=None):
    if level_number is None:
        removed_deck_cards_by_level.clear()
        return
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        return
    removed_deck_cards_by_level.pop(level, None)


def build_shop_card_offer_pool(level_number=1):
    """Return shop cards whose individual inclusion rolls succeeded."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level < 3:
        return []

    bought_cards = get_bought_shop_card_ids()
    pool = []
    for card_id, chance in ((17, 5), (18, 5), (20, 35), (21, 30), (22, 18), (117, 40)):
        boosted_chance = get_rare_card_pool_chance(chance)
        if card_id not in bought_cards and random.randint(1, 100) <= boosted_chance:
            pool.append(card_id)

    eligible = {}
    if level >= MARKET_COPY_MIN_LEVEL:
        eligible.update(dict.fromkeys(sorted(MARKET_COPY_CARD_IDS), 10))
    if level >= RISK_MIN_LEVEL:
        eligible[RISK_CARD_ID] = 20
    if eligible:
        config = load_cards_config() or {}
        for card_id, default in eligible.items():
            chance = int(config.get(card_id, {}).get("Variable", default))
            if card_id not in bought_cards and random.randint(1, 100) <= get_rare_card_pool_chance(chance):
                pool.append(card_id)

    for card_id in build_gold_cards_pool(level):
        if card_id not in bought_cards and card_id not in pool:
            pool.append(card_id)
    return pool


def build_all_available_shop_cards(level_number=1):
    """Return every currently eligible, not-yet-bought shop card."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if level < 3:
        return []

    bought_cards = get_bought_shop_card_ids()
    cards = [17, 18, 20, 21, 22, 117]
    if level >= MARKET_COPY_MIN_LEVEL:
        cards.extend(sorted(MARKET_COPY_CARD_IDS))
    if level >= RISK_MIN_LEVEL:
        cards.append(RISK_CARD_ID)
    cfg = load_cards_config() or {}
    for card_id, row in cfg.items():
        try:
            normalized = int(card_id)
            is_open = int(row.get("Open") if isinstance(row, dict) else 0) == 1
        except (TypeError, ValueError):
            continue
        if is_open and is_gold_card(normalized):
            if is_gold_card_available_for_level(normalized, level):
                cards.append(normalized)
    return sorted({card_id for card_id in cards if card_id not in bought_cards})


def is_underwriter_offer_available(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return level >= 3 and len(build_rare_silver_cards_pool(level)) >= 2


def get_active_moratoriums():
    return {
        int(card_id): min(20, int(expires) - moratorium_run_number)
        for card_id, expires in moratorium_expirations.items()
        if int(expires) > moratorium_run_number
    }


def advance_moratorium_run():
    global moratorium_run_number
    moratorium_run_number += 1
    for card_id in list(moratorium_expirations):
        if moratorium_expirations[card_id] <= moratorium_run_number:
            del moratorium_expirations[card_id]


def get_moratorium_candidates():
    configured = load_cards_config() or {}
    blocked = get_active_moratoriums()
    return sorted(
        card_id for card_id in seen_gold_card_ids
        if is_gold_card(card_id) and card_id in configured and card_id not in blocked
    )


def is_moratorium_offer_available(level_number):
    return (
        int(level_number or 0) >= 5
        and len(get_active_moratoriums()) < 5
        and bool(get_moratorium_candidates())
    )


def buy_moratorium(card_id, level_number):
    card_id = _normalize_card_id(card_id)
    if not is_moratorium_offer_available(level_number) or card_id not in get_moratorium_candidates():
        return False
    # The purchase run is extra: block all twenty subsequent runs as well.
    moratorium_expirations[card_id] = moratorium_run_number + 21
    return True


def is_deal_flow_offer_available(level_number):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return level >= 4


def get_remaining_run_rounds(level_number, bosses_required, rounds_per_boss):
    """Estimate remaining regular rounds and boss fights in the current level run."""
    try:
        level = int(level_number or 0)
        required_bosses = max(0, int(bosses_required or 0))
        default_rounds = max(0, int(rounds_per_boss or 0))
    except (TypeError, ValueError):
        return None

    state = boss_progress.get(level) or {}
    defeated = max(0, int(state.get("defeated", 0) or 0))
    bosses_remaining = max(0, required_bosses - defeated)
    if bosses_remaining <= 0:
        return 0

    current_boss = state.get("current_boss")
    if not isinstance(current_boss, dict) or int(
        current_boss.get("defeated_count", -1) or 0
    ) != defeated:
        return bosses_remaining * (default_rounds + 1)

    progress_key = (
        f"{defeated}:"
        f"{current_boss.get('boss_index') if current_boss.get('boss_index') is not None else ''}:"
        f"{current_boss.get('boss_filename') or ''}"
    )
    progress = (state.get("round_progress") or {}).get(progress_key) or {}
    try:
        current_rounds = max(0, int(progress.get("rounds_required", default_rounds)))
    except (TypeError, ValueError):
        current_rounds = default_rounds
    completed_rounds = {
        int(value)
        for value in (progress.get("completed_rounds") or [])
        if str(value).isdigit() and 1 <= int(value) <= current_rounds
    }
    current_boss_remaining = max(0, current_rounds - len(completed_rounds)) + 1
    future_bosses_remaining = max(0, bosses_remaining - 1) * (default_rounds + 1)
    return current_boss_remaining + future_bosses_remaining


def _available_screening_offer_ids(
    level_number,
    defeated_count=None,
    bosses_required=None,
    rounds_remaining=None,
):
    """Return currently usable special offers, excluding Screening itself."""
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0

    availability = {
        "delisting": True,
        "trader": True,
        "profit": True,
        "underwriter": is_underwriter_offer_available(level),
        "bailout": not is_bailout_active(),
        "price_cut": is_price_cut_random_offer_available(level),
        "long": is_long_offer_available(rounds_remaining),
        "junk_bond": True,
        "issuer": is_issuer_offer_available(),
        "flash_issue": level >= 4,
        "bank": is_bank_offer_available(),
        "derivative": is_derivative_offer_available(),
        "multibagger": is_multibagger_offer_available(level),
        "variance": True,
        "loan": is_loan_offer_available(level),
        "correction": is_correction_offer_available(),
        "diversification": level >= 3 and is_diversification_offer_available(),
        "expansion": is_expansion_offer_available(level),
        "opportunity": is_opportunity_offer_available(level),
        "bill_of_exchange": is_bill_of_exchange_offer_available(level),
        "disclosure": is_disclosure_offer_available(),
        "price_support": is_price_support_offer_available(),
        "protective_put": is_protective_put_offer_available(level),
        "swap": is_swap_available(level),
        "compounding": is_compounding_offer_available(level),
        "replication": is_replication_offer_available(),
        "replication_plus": is_replication_plus_offer_available(),
        "capital_preservation": is_capital_preservation_offer_available(level),
        "mirroring": is_mirroring_offer_available(level),
        "retention": is_retention_offer_available(defeated_count, bosses_required),
        "deal_flow": is_deal_flow_offer_available(level),
        "market_refresh": is_market_refresh_offer_available(level),
        "moratorium": is_moratorium_offer_available(level),
    }
    if level < 3:
        level_offers = {
            "price_cut",
            "price_support",
            "bailout",
            "junk_bond",
            "trader",
            "variance",
            "loan",
            "correction",
            "disclosure",
            "replication",
            "replication_plus",
            "mirroring",
            "retention",
        }
    else:
        level_offers = set(availability)
    return [
        offer_id
        for offer_id, is_available in availability.items()
        if is_available and offer_id in level_offers
    ]


def is_screening_offer_available(
    level_number,
    defeated_count=None,
    bosses_required=None,
    rounds_remaining=None,
):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    return level >= 4 and len(
        _available_screening_offer_ids(
            level,
            defeated_count,
            bosses_required,
            rounds_remaining,
        )
    ) >= 5


def build_shop_special_offer_pool(
    level_number=1,
    max_offers=2,
    defeated_count=None,
    bosses_required=None,
    rounds_remaining=None,
    excluded_offer_ids=(),
):
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0

    # Level 2 is deliberately short, so only its immediately useful offers
    # are available. The rest of the special shop assortment starts at level 3.
    if level < 3:
        allowed_offers = {
            "price_cut",
            "price_support",
            "bailout",
            "junk_bond",
            "trader",
            "variance",
            "loan",
            "correction",
            "disclosure",
            "replication",
            "replication_plus",
            "mirroring",
            "retention",
        }
        fallback_offers = ("trader", "bailout", "junk_bond")
    else:
        allowed_offers = set(SHOP_SPECIAL_COSTS)
        fallback_offers = ("delisting", "trader", "profit")

    rolled = []
    delisting_hit = random.randint(1, 100) <= get_shop_special_offer_chance(80)
    trader_hit = random.randint(1, 100) <= get_shop_special_offer_chance(80)
    underwriter_hit = (
        is_underwriter_offer_available(level_number)
        and random.randint(1, 100) <= get_shop_special_offer_chance(15)
    )
    bailout_hit = (
        not is_bailout_active()
        and random.randint(1, 100) <= get_shop_special_offer_chance(50)
    )
    long_hit = (
        is_long_offer_available(rounds_remaining)
        and random.randint(1, 100) <= get_shop_special_offer_chance(50)
    )
    junk_bond_hit = random.randint(1, 100) <= get_shop_special_offer_chance(40)
    issuer_hit = (
        is_issuer_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(25)
    )
    bank_hit = (
        is_bank_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(50)
    )
    derivative_hit = (
        is_derivative_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(45)
    )
    multibagger_hit = (
        is_multibagger_offer_available(level)
        and random.randint(1, 100)
        <= get_shop_special_offer_chance(get_multibagger_shop_chance(level))
    )
    variance_hit = random.randint(1, 100) <= get_shop_special_offer_chance(30)
    loan_hit = (
        is_loan_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(30)
    )
    correction_hit = (
        is_correction_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(25)
    )
    diversification_hit = (
        level >= 3
        and is_diversification_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(30)
    )
    expansion_hit = (
        is_expansion_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(20)
    )
    bill_of_exchange_hit = (
        is_bill_of_exchange_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(18)
    )
    disclosure_hit = (
        is_disclosure_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(35)
    )
    compounding_hit = (
        is_compounding_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(10)
    )
    replication_hit = (
        is_replication_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(20)
    )
    replication_plus_hit = (
        is_replication_plus_offer_available()
        and random.randint(1, 100) <= get_shop_special_offer_chance(2)
    )
    screening_hit = (
        is_screening_offer_available(
            level,
            defeated_count,
            bosses_required,
            rounds_remaining,
        )
        and random.randint(1, 100) <= get_shop_special_offer_chance(10)
    )
    capital_preservation_hit = (
        is_capital_preservation_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(5)
    )
    mirroring_hit = (
        is_mirroring_offer_available(level)
        and random.randint(1, 100)
        <= get_shop_special_offer_chance(get_mirroring_shop_chance())
    )
    retention_hit = (
        is_retention_offer_available(defeated_count, bosses_required)
        and random.randint(1, 100) <= get_shop_special_offer_chance(20)
    )
    profit_hit = random.randint(1, 100) <= get_shop_special_offer_chance(20)
    deal_flow_hit = (
        is_deal_flow_offer_available(level)
        and random.randint(1, 100) <= get_shop_special_offer_chance(21)
    )

    if multibagger_hit:
        rolled.append("multibagger")
    if is_price_support_offer_available() and random.randint(1, 100) <= get_shop_special_offer_chance(20):
        rolled.append("price_support")
    if is_protective_put_offer_available(level) and random.randint(1, 100) <= get_shop_special_offer_chance(20):
        rolled.append("protective_put")
    if is_swap_available(level) and random.randint(1, 100) <= get_shop_special_offer_chance(20):
        rolled.append("swap")
    if variance_hit:
        rolled.append("variance")
    if loan_hit:
        rolled.append("loan")
    if correction_hit:
        rolled.append("correction")
    if diversification_hit:
        rolled.append("diversification")
    if expansion_hit:
        rolled.append("expansion")
    if bill_of_exchange_hit:
        rolled.append("bill_of_exchange")
    if disclosure_hit:
        rolled.append("disclosure")
    if compounding_hit:
        rolled.append("compounding")
    if replication_hit:
        rolled.append("replication")
    if replication_plus_hit:
        rolled.append("replication_plus")
    if underwriter_hit:
        rolled.append("underwriter")
    if bailout_hit:
        rolled.append("bailout")
    if bank_hit:
        rolled.append("bank")
    if long_hit:
        rolled.append("long")
    if junk_bond_hit:
        rolled.append("junk_bond")
    if issuer_hit:
        rolled.append("issuer")
    if level >= 4 and random.randint(1, 100) <= get_shop_special_offer_chance(20):
        rolled.append("flash_issue")
    if derivative_hit:
        rolled.append("derivative")
    if trader_hit:
        rolled.append("trader")
    if profit_hit:
        rolled.append("profit")
    if delisting_hit:
        rolled.append("delisting")
    if screening_hit:
        rolled.append("screening")
    if capital_preservation_hit:
        rolled.append("capital_preservation")
    if mirroring_hit:
        rolled.append("mirroring")
    if retention_hit:
        rolled.append("retention")
    if deal_flow_hit:
        rolled.append("deal_flow")
    if (is_market_refresh_offer_available(level)
            and random.randint(1, 100) <= get_shop_special_offer_chance(20)):
        rolled.append("market_refresh")
    if is_moratorium_offer_available(level) and random.randint(1, 100) <= get_shop_special_offer_chance(10):
        rolled.append("moratorium")
    if is_opportunity_offer_available(level) and random.randint(1, 100) <= get_shop_special_offer_chance(10):
        rolled.append("opportunity")

    try:
        offer_limit = max(0, int(max_offers or 0))
    except (TypeError, ValueError):
        offer_limit = 2
    if offer_limit <= 0:
        return []
    excluded_offer_ids = set(excluded_offer_ids)
    offer_pool = [
        offer_id for offer_id in rolled
        if offer_id in allowed_offers and offer_id not in excluded_offer_ids
    ]
    for offer_id in fallback_offers:
        if len(offer_pool) >= offer_limit:
            break
        if offer_id not in offer_pool and offer_id not in excluded_offer_ids:
            offer_pool.append(offer_id)
    if not offer_pool and excluded_offer_ids:
        offer_pool = [
            offer_id for offer_id in _available_screening_offer_ids(
                level, defeated_count, bosses_required, rounds_remaining,
            ) if offer_id not in excluded_offer_ids
        ]
    if len(offer_pool) <= offer_limit:
        return offer_pool

    # Correction is an economy valve: its 25% availability roll is meant to
    # be the actual chance to see it, not merely a chance to enter a crowded
    # pool and then be discarded by the two-offer display limit.
    if "correction" in offer_pool:
        remaining_pool = [offer_id for offer_id in offer_pool if offer_id != "correction"]
        return ["correction"] + random.sample(remaining_pool, offer_limit - 1)
    return random.sample(offer_pool, offer_limit)


SINGLE_ACTIVE_SHOP_OFFERS = frozenset({
    "bailout", "bank", "derivative", "multibagger", "diversification",
    "expansion", "bill_of_exchange", "disclosure", "compounding",
    "capital_preservation", "retention", "loan", "opportunity",
})


def build_screening_offer_pool(
    level_number=1,
    offer_count=5,
    defeated_count=None,
    bosses_required=None,
    rounds_remaining=None,
    excluded_offer_ids=None,
):
    """Build a unique set of free choices using the regular special-offer rolls."""
    try:
        count = max(0, int(offer_count or 0))
    except (TypeError, ValueError):
        count = 5
    excluded = set(excluded_offer_ids or ())
    available = [
        offer_id
        for offer_id in _available_screening_offer_ids(
            level_number,
            defeated_count,
            bosses_required,
            rounds_remaining,
        )
        if offer_id != "screening" and offer_id not in excluded
    ]
    if len(available) < count:
        return []

    available_set = set(available)
    choices = []
    for _attempt in range(20):
        rolled = build_shop_special_offer_pool(
            level_number,
            max_offers=len(SHOP_SPECIAL_COSTS),
            defeated_count=defeated_count,
            bosses_required=bosses_required,
            rounds_remaining=rounds_remaining,
        )
        for offer_id in rolled:
            if offer_id in available_set and offer_id not in choices:
                choices.append(offer_id)
                if len(choices) >= count:
                    return choices[:count]

    remaining = [offer_id for offer_id in available if offer_id not in choices]
    random.shuffle(remaining)
    choices.extend(remaining[: count - len(choices)])
    return choices[:count]


def shop_offer_key(offer):
    kind = offer.get("kind")
    if kind in ("card", "license"):
        return f"{kind}:{int(offer['card_id'])}"
    if kind == "special":
        return f"special:{offer['special_id']}"
    return None


def _fill_shop_history_shortage(pool, available, kind, slots, history):
    """Keep fresh choices; fill missing slots by oldest last appearance first."""
    result = list(pool)
    if history is None or len(result) >= slots:
        return result
    last_seen = {key: index for index, shop in enumerate(history) for key in shop}
    candidates = [item for item in available if item not in result
                  and f"{kind}:{item}" in last_seen]
    for age in sorted(set(last_seen[f"{kind}:{item}"] for item in candidates)):
        group = [item for item in candidates if last_seen[f"{kind}:{item}"] == age]
        result.extend(random.sample(group, min(slots - len(result), len(group))))
        if len(result) >= slots:
            break
    return result


def generate_shop_offers(
    level_number=1,
    card_slots=None,
    special_slots=None,
    license_slots=1,
    discount_percent=0,
    defeated_count=None,
    bosses_required=None,
    rounds_remaining=None,
    guarantee_gold=False,
    advance_shop_cooldown=True,
    excluded_offer_keys=(),
    recent_shop_history=None,
):
    global correction_shop_cooldown
    try:
        level = int(level_number or 0)
    except (TypeError, ValueError):
        level = 0
    if card_slots is None:
        card_slots = get_shop_card_offer_slots(level)
    if special_slots is None:
        special_slots = get_shop_special_offer_slots()

    excluded = set(excluded_offer_keys)
    card_pool = [card for card in build_shop_card_offer_pool(level)
                 if f"card:{int(card)}" not in excluded]
    if not card_pool:
        card_pool = [card for card in build_all_available_shop_cards(level)
                     if f"card:{int(card)}" not in excluded]
    if level == 6 and len(card_pool) < card_slots:
        fallback_pool = [card for card in build_all_available_shop_cards(level)
                         if card not in card_pool and f"card:{int(card)}" not in excluded]
        card_pool.extend(random.sample(fallback_pool, min(card_slots - len(card_pool), len(fallback_pool))))

    if recent_shop_history is not None and len(card_pool) < card_slots:
        card_pool = _fill_shop_history_shortage(
            card_pool, build_all_available_shop_cards(level), "card", card_slots, recent_shop_history)
    card_offers = []
    selected_card_ids = random.sample(card_pool, min(card_slots, len(card_pool)))
    if guarantee_gold and level == 3 and card_slots > 0 and not any(is_gold_card(card) for card in selected_card_ids):
        gold_pool = [card for card in build_all_available_shop_cards(level)
                     if is_gold_card(card) and f"card:{int(card)}" not in excluded]
        if gold_pool:
            gold = random.choice(gold_pool)
            if selected_card_ids:
                selected_card_ids[0] = gold
            else:
                selected_card_ids.append(gold)
    for card_id in selected_card_ids:
        normalized = int(card_id)
        card_offers.append({"kind": "card", "card_id": normalized, "cost": SHOP_CARD_COSTS.get(normalized, 1)})

    special_pool_kwargs = {"max_offers": special_slots}
    if excluded:
        special_pool_kwargs["excluded_offer_ids"] = {
            key.split(":", 1)[1] for key in excluded if key.startswith("special:")
        }
    if defeated_count is not None:
        special_pool_kwargs["defeated_count"] = defeated_count
    if bosses_required is not None:
        special_pool_kwargs["bosses_required"] = bosses_required
    if rounds_remaining is not None:
        special_pool_kwargs["rounds_remaining"] = rounds_remaining
    special_pool = build_shop_special_offer_pool(level, **special_pool_kwargs)
    if recent_shop_history is not None and len(special_pool) < special_slots:
        available_specials = _available_screening_offer_ids(
            level, defeated_count, bosses_required, rounds_remaining)
        if is_screening_offer_available(level, defeated_count, bosses_required, rounds_remaining):
            available_specials = list(available_specials) + ["screening"]
        special_pool = _fill_shop_history_shortage(
            special_pool, available_specials, "special", special_slots, recent_shop_history)
    if "correction" in special_pool:
        correction_shop_cooldown = CORRECTION_SHOP_COOLDOWN
    elif advance_shop_cooldown:
        # Count only actual shops opened after a displayed Correction. Internal
        # pool builds must not consume either of its two blocked shops.
        cooldown = get_correction_shop_cooldown()
        if cooldown > 0:
            correction_shop_cooldown = cooldown - 1
    special_offers = [
        {"kind": "special", "special_id": offer_id, "cost": get_shop_special_cost(offer_id, level)}
        for offer_id in special_pool[:special_slots]
    ]
    available_licenses = build_license_offer_pool(level)
    license_pool = [card for card in available_licenses
                    if f"license:{int(card)}" not in excluded]
    if license_slots is None:
        license_slots = len(available_licenses)
    license_pool = _fill_shop_history_shortage(
        license_pool, available_licenses, "license", license_slots, recent_shop_history)
    license_offers = [
        {"kind": "license", "card_id": int(card_id), "cost": get_license_cost(card_id)}
        for card_id in license_pool[:license_slots]
    ]
    investment_offers = []
    if is_investment_section_available(level):
        investment_offers.append({"kind": "investment", "cost": INVESTMENT_SECTION_COST})
    offers = card_offers + special_offers + license_offers + investment_offers
    seen_gold_card_ids.update(
        offer["card_id"] for offer in card_offers if is_gold_card(offer["card_id"])
    )
    if get_effective_shop_discount_percent(discount_percent):
        for offer in offers:
            offer["cost"] = get_discounted_shop_price(offer.get("cost", 0), discount_percent)
    return offers


def start_red_cards_deck_for_level(level_num):
    """Build and store a fresh no-repeat red-card deck for the current boss attempt."""
    global active_red_cards_level, active_red_cards_deck
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0
    active_red_cards_level = level
    unavailable = get_unavailable_red_cards(level)
    active_red_cards_deck = [
        card_id for card_id in build_red_cards_deck_for_level(level) if int(card_id) not in unavailable
    ]
    random.shuffle(active_red_cards_deck)
    return list(active_red_cards_deck)


def ensure_red_reward_capacity(level_num, count=1):
    """Fill reward shortages from unowned licensed cards that missed the pool roll."""
    level = int(level_num or 0)
    if not level or count <= 0:
        return
    if active_red_cards_level != level:
        start_red_cards_deck_for_level(level)
    remove_unavailable_red_cards_from_active_deck(level)
    missing = count - len(active_red_cards_deck)
    if missing <= 0:
        return
    excluded = get_unavailable_red_cards(level) | set(active_red_cards_deck)
    remaining = [
        cid for cid in build_red_cards_deck_for_level(level, roll_probabilities=False)
        if cid not in excluded
    ]
    active_red_cards_deck.extend(random.sample(remaining, min(missing, len(remaining))))


def draw_red_card_for_level(level_num):
    """Draw one red card without replacement for the current boss attempt."""
    global active_red_cards_level, active_red_cards_deck
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0

    if not level:
        return None
    if active_red_cards_level != level:
        start_red_cards_deck_for_level(level)
    else:
        remove_unavailable_red_cards_from_active_deck(level)
    if not active_red_cards_deck:
        return None
    return active_red_cards_deck.pop(0)


def pick_random_red_card_for_level(level_num):
    """Return and consume a random available red card for the level."""
    return draw_red_card_for_level(level_num)


def pick_random_gain_drop_card(excluded_card_ids=None):
    """Return a random currently available Gain/Drop card."""
    pool = build_gain_drop_cards_pool(excluded_card_ids=excluded_card_ids)
    if not pool:
        return None
    return random.choice(pool)


def start_silver_cards_deck_for_level(level_num):
    """Build and store the available silver-card pool for the current attempt."""
    global active_silver_cards_level, active_silver_cards_deck
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0
    active_silver_cards_level = level
    active_silver_cards_deck = build_silver_cards_pool(level)
    random.shuffle(active_silver_cards_deck)
    return list(active_silver_cards_deck)


def ensure_silver_cards_deck_for_level(level_num):
    """Keep the per-attempt silver pool compatible with current Cards.csv data."""
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0

    if active_silver_cards_level != level or not active_silver_cards_deck:
        return start_silver_cards_deck_for_level(level)

    open_cards = set(build_open_silver_cards_pool(level))
    required_cards = set(build_guaranteed_silver_cards_pool(level))
    current_cards = set()
    for card_id in active_silver_cards_deck or []:
        try:
            current_cards.add(int(card_id))
        except (TypeError, ValueError):
            continue

    if not current_cards.issubset(open_cards) or not required_cards.issubset(current_cards):
        return start_silver_cards_deck_for_level(level)
    return list(active_silver_cards_deck)


def draw_silver_card_for_level(level_num):
    """Pick one silver card from the current attempt's available pool."""
    global active_silver_cards_level, active_silver_cards_deck
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0
    ensure_silver_cards_deck_for_level(level)
    if not active_silver_cards_deck:
        return None
    return random.choice(active_silver_cards_deck)


def build_open_silver_cards_pool(level_number=None):
    """Return all open silver cards, without applying per-attempt probability."""
    cfg = load_cards_config() or {}
    silver_pool = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid <= 200 or cid >= 300:
            continue
        if not is_silver_card_available_for_level(cid, level_number):
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if is_open:
            silver_pool.append(cid)
    silver_pool = [cid for cid in silver_pool if is_card_licensed(cid)]

    return sorted(set(silver_pool))


def build_rare_silver_cards_pool(level_number=None, probability_limit=40):
    """Return open silver cards below the exclusive pool-probability limit."""
    cfg = load_cards_config() or {}
    rare_cards = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid <= 200 or cid >= 300:
            continue
        if not is_silver_card_available_for_level(cid, level_number):
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        probability_raw = row.get("Variable") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
            probability = int(probability_raw)
        except (TypeError, ValueError):
            continue
        if is_open and is_card_licensed(cid) and 0 < probability < probability_limit:
            rare_cards.append(cid)

    return sorted(set(rare_cards))


def award_arkwright_silver_cards(count=3):
    """Award silver cards, one rare, one medium, and one common card when available."""
    try:
        card_count = max(0, int(count or 0))
    except (TypeError, ValueError):
        return []
    card_count = min(card_count, MAX_SILVER_CARDS - len(silver_cards))
    available_cards = build_open_silver_cards_pool()
    if card_count <= 0 or not available_cards:
        return []

    cfg = load_cards_config() or {}
    rare_cards = []
    medium_cards = []
    common_cards = []
    for card_id in available_cards:
        row = cfg.get(card_id) or {}
        try:
            probability = int(row.get("Variable"))
        except (TypeError, ValueError):
            continue
        if 0 < probability < 10:
            rare_cards.append(card_id)
        elif 10 <= probability < 40:
            medium_cards.append(card_id)
        elif probability >= 40:
            common_cards.append(card_id)

    selected_cards = []
    for pool in (rare_cards, medium_cards, common_cards):
        if len(selected_cards) >= card_count:
            break
        selected_cards.append(random.choice(pool or available_cards))
    while len(selected_cards) < card_count:
        selected_cards.append(random.choice(available_cards))

    silver_cards.extend(selected_cards)
    print(f"Arkwright awarded silver cards: {selected_cards}")
    return selected_cards


def buy_underwriter_cards(count=2, level_number=None):
    """Add distinct random rare silver cards without using the current attempt pool."""
    try:
        card_count = int(count)
    except (TypeError, ValueError):
        return []
    if card_count <= 0 or len(silver_cards) + card_count > MAX_SILVER_CARDS:
        return []

    rare_cards = build_rare_silver_cards_pool(level_number)
    if len(rare_cards) < card_count:
        return []

    selected_cards = random.sample(rare_cards, card_count)
    silver_cards.extend(selected_cards)
    print(f"Underwriter awarded rare silver cards: {selected_cards}")
    return selected_cards


def build_guaranteed_silver_cards_pool(level_number=None):
    """Return open silver cards that must always be present in the per-attempt pool."""
    cfg = load_cards_config() or {}
    silver_pool = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid <= 200 or cid >= 300:
            continue
        if not is_silver_card_available_for_level(cid, level_number):
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if not is_open:
            continue
        if not is_card_licensed(cid):
            continue

        probability_raw = row.get("Variable") if isinstance(row, dict) else None
        try:
            probability = int(probability_raw) if probability_raw is not None else 100
        except (TypeError, ValueError):
            probability = 100
        if probability >= 100:
            silver_pool.append(cid)

    return sorted(set(silver_pool))


def build_silver_cards_pool(level_number=None):
    """Build the open silver-card pool using Variable as inclusion chance."""
    cfg = load_cards_config() or {}
    silver_pool = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid <= 200 or cid >= 300:
            continue
        if not is_silver_card_available_for_level(cid, level_number):
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if not is_open:
            continue
        if not is_card_licensed(cid):
            continue

        probability_raw = row.get("Variable") if isinstance(row, dict) else None
        try:
            probability = int(probability_raw) if probability_raw is not None else 100
        except (TypeError, ValueError):
            probability = 100
        probability = get_rare_card_pool_chance(probability)

        if probability >= 100:
            silver_pool.append(cid)
        elif probability <= 0:
            continue
        else:
            roll = random.randint(1, 100)
            if roll <= probability:
                silver_pool.append(cid)

    return sorted(set(silver_pool))


def build_gold_cards_pool(level_number=None):
    """Build the open gold-card pool using Variable as inclusion chance."""
    cfg = load_cards_config() or {}
    gold_pool = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if not is_gold_card(cid):
            continue
        if not is_gold_card_available_for_level(cid, level_number):
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if not is_open:
            continue

        probability_raw = row.get("Variable") if isinstance(row, dict) else None
        try:
            probability = int(probability_raw) if probability_raw is not None else 100
        except (TypeError, ValueError):
            probability = 100
        probability = get_gold_card_pool_chance(probability)

        if probability >= 100:
            gold_pool.append(cid)
        elif probability <= 0:
            continue
        else:
            roll = random.randint(1, 100)
            if roll <= probability:
                gold_pool.append(cid)

    return sorted(set(gold_pool))


def build_gain_drop_cards_pool(excluded_card_ids=None):
    """Build the pool of open Gain/Drop cards."""
    cfg = load_cards_config() or {}
    excluded = set()
    for card_id in excluded_card_ids or []:
        try:
            excluded.add(int(card_id))
        except (TypeError, ValueError):
            continue

    gain_drop_cards = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid not in PRICE_CARD_IDS:
            continue
        if cid in excluded:
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if is_open:
            gain_drop_cards.append(cid)

    return sorted(set(gain_drop_cards))


def build_red_cards_deck_for_level(level_num, *, roll_probabilities=True):
    """Build the per-run deck of available red cards when a level is selected."""
    try:
        level = int(level_num or 0)
    except (TypeError, ValueError):
        level = 0
    cfg = load_cards_config() or {}
    red_cards = []
    for card_id, row in cfg.items():
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        if cid <= 100 or cid >= 200:
            continue
        if cid in RED_CARD_MIN_LEVELS and level < RED_CARD_MIN_LEVELS[cid]:
            continue

        open_val = row.get("Open") if isinstance(row, dict) else None
        try:
            is_open = int(open_val) == 1
        except (TypeError, ValueError):
            is_open = False
        if not is_open:
            continue
        if not is_card_licensed(cid):
            continue

        if not roll_probabilities:
            red_cards.append(cid)
            continue

        prob_raw = row.get("Variable") if isinstance(row, dict) else None
        try:
            probability = int(prob_raw) if prob_raw is not None else 100
        except (TypeError, ValueError):
            probability = 100
        probability = max(0, min(100, probability))

        if probability >= 100:
            red_cards.append(cid)
        elif probability <= 0:
            continue
        else:
            roll = random.randint(1, 100)
            if roll <= probability:
                red_cards.append(cid)

    return sorted(set(red_cards))
