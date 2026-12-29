import random

from card_catalog import RISK_CARD_ID, RISK_MIN_LEVEL, BLUE_CHIPS_CARD_ID, DROP_CARD_IDS, RED_REBATE_CARD_ID
from game_data import REWARD_TOKEN_RANDOM_SILVER


BASE_STARTING_DECK = [100, 1, 1, 2, 3, 4, 11]
CONCENTRATION_REMOVED_CARD_IDS = frozenset({1, 2, 3, 4})


class InvestedCard(int):
    """A single deck card carrying an instance-specific Investment bonus."""

    def __new__(cls, card_id, investment_bonus=0, deck_origin=None, shop_purchase=None):
        instance = int.__new__(cls, int(card_id))
        instance.investment_bonus = max(0, int(investment_bonus or 0))
        instance.deck_origin = deck_origin or getattr(card_id, "deck_origin", None)
        instance.shop_purchase = bool(getattr(card_id, "shop_purchase", False) if shop_purchase is None else shop_purchase)
        instance.amplification_key = getattr(card_id, "amplification_key", None)
        instance.amplification_bonus = getattr(card_id, "amplification_bonus", 0)
        return instance


def get_card_investment_bonus(card_id):
    try:
        return max(0, int(getattr(card_id, "investment_bonus", 0) or 0))
    except (TypeError, ValueError):
        return 0


def serialize_card_instance(card_id):
    if card_id is None:
        return None
    bonus = get_card_investment_bonus(card_id)
    origin = getattr(card_id, "deck_origin", None)
    shop_purchase = getattr(card_id, "shop_purchase", False)
    if bonus <= 0 and not origin and not shop_purchase and not getattr(card_id, "amplification_bonus", 0) and not getattr(card_id, "amplification_key", None):
        return int(card_id)
    result = {
        "card_id": int(card_id),
        "investment_bonus": bonus,
    }
    if getattr(card_id, "amplification_key", None):
        result["amplification_key"] = card_id.amplification_key
    if getattr(card_id, "amplification_bonus", 0):
        result["amplification_bonus"] = card_id.amplification_bonus
    if origin:
        result["deck_origin"] = origin
    if shop_purchase:
        result["shop_purchase"] = True
    return result


def restore_card_instance(value):
    if isinstance(value, dict):
        try:
            card_id = int(value.get("card_id"))
            bonus = max(0, int(value.get("investment_bonus", 0) or 0))
        except (TypeError, ValueError):
            return None
        origin = value.get("deck_origin")
        if origin not in ("permanent", "temporary", "purchased"):
            origin = None
        shop_purchase = bool(value.get("shop_purchase", False))
        card = InvestedCard(normalize_card_id(card_id), bonus, origin, shop_purchase)
        card.amplification_key = value.get("amplification_key")
        card.amplification_bonus = max(0, int(value.get("amplification_bonus", 0)))
        return card
    if value is None:
        return None
    try:
        return normalize_card_id(int(value))
    except (TypeError, ValueError):
        return None


def normalize_card_id(card_id):
    """Map legacy card 0 references to card 100."""
    return 100 if card_id == 0 else card_id


def restore_legacy_deck_origins(zones, template):
    """Assign old saves' untagged instances from the available source pool.

    Old saves did not distinguish equal copies; consume each source at most once.
    New saves preserve the exact origin and require no inference.
    """
    pool = list(template)
    for zone in zones:
        for card in zone.values() if isinstance(zone, dict) else zone:
            if card is None or not getattr(card, "deck_origin", None):
                continue
            for index, source in enumerate(pool):
                if source == card and source.deck_origin == card.deck_origin:
                    if not getattr(card, "amplification_key", None):
                        card.amplification_key = getattr(source, "amplification_key", None)
                    pool.pop(index)
                    break
    for zone in zones:
        for key in list(zone) if isinstance(zone, dict) else range(len(zone)):
            card = zone[key]
            if card is None or getattr(card, "deck_origin", None):
                continue
            origin = "permanent"
            instance_key = None
            for index, source in enumerate(pool):
                if source == card:
                    instance_key = getattr(source, "amplification_key", None)
                    origin = pool.pop(index).deck_origin
                    break
            zone[key] = InvestedCard(card, get_card_investment_bonus(card), origin)
            zone[key].amplification_key = instance_key


def is_red_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return 100 < cid < 200


def dedupe_red_cards(cards):
    result = []
    seen_red_cards = set()
    for card_id in cards or []:
        normalized = normalize_card_id(card_id)
        if is_red_card(normalized):
            if normalized in seen_red_cards:
                continue
            seen_red_cards.add(normalized)
        result.append(normalized)
    return result


def is_silver_reward_card(card_id):
    try:
        cid = int(card_id)
    except (TypeError, ValueError):
        return False
    return cid == REWARD_TOKEN_RANDOM_SILVER or 200 < cid < 300


def apply_removed_cards(deck, removed_cards):
    result = list(deck or [])
    for card_id in removed_cards or []:
        normalized = normalize_card_id(card_id)
        try:
            result.remove(normalized)
        except ValueError:
            pass
    return result


def build_initial_deck(
    level_number,
    earned_reward_cards,
    level_completion_reward_cards=None,
    removed_cards_by_level=None,
    shop_deck_cards=None,
    temporary_reward_cards=None,
    investment_card_bonuses=None,
    mirrored_cards=None,
    concentration_active=False,
    concentration_removes_starting_shareholder=True,
):
    """Build initial deck composition for a given level."""
    def tagged(cards, origin, shop_purchase=False, source=None):
        instances = []
        counts = {}
        for card in cards:
            instance = InvestedCard(card, get_card_investment_bonus(card), origin, shop_purchase)
            if card in (1, 2, 3, 4):
                counts[card] = counts.get(card, 0) + 1
                instance.amplification_key = (
                    f"{source}:{int(card)}:{counts[card]}" if source else None
                )
            instances.append(instance)
        return instances

    base_deck = tagged(BASE_STARTING_DECK, "permanent", source="base")
    if concentration_active and concentration_removes_starting_shareholder:
        base_deck.remove(100)

    completion_cards = dedupe_red_cards(level_completion_reward_cards or [])
    if completion_cards:
        base_deck.extend(tagged(completion_cards, "permanent", source="completion"))
        print(f"Added {len(completion_cards)} completed-level reward card(s) to starting deck: {completion_cards}")

    earned_cards = dedupe_red_cards(
        card_id for card_id in earned_reward_cards.get(level_number, []) if not is_silver_reward_card(card_id)
    )
    if earned_cards:
        base_deck.extend(tagged(earned_cards, "purchased", source=f"reward-{level_number}"))
        print(f"Added {len(earned_cards)} earned reward card(s) to level {level_number} deck: {earned_cards}")

    bought_cards = dedupe_red_cards(
        card_id for card_id in (shop_deck_cards or []) if not is_silver_reward_card(card_id)
        and (int(card_id) != RISK_CARD_ID or level_number >= RISK_MIN_LEVEL)
    )
    if bought_cards:
        base_deck.extend(tagged(bought_cards, "purchased", shop_purchase=True, source="shop"))
        print(f"Added {len(bought_cards)} shop-bought card(s) to the run deck: {bought_cards}")

    # Delisting and Investment operate only on permanent cards. Apply both
    # before temporary round rewards are appended so a new reward with the
    # same card id cannot inherit either operation.
    deck = dedupe_red_cards(base_deck)
    removed_cards = (removed_cards_by_level or {}).get(level_number, [])
    if removed_cards:
        deck = apply_removed_cards(deck, removed_cards)
        print(f"Removed {len(removed_cards)} card(s) from level {level_number} deck: {removed_cards}")

    for raw_card_id, raw_bonus in (investment_card_bonuses or {}).items():
        try:
            invested_id = normalize_card_id(int(raw_card_id))
            bonus = max(0, int(raw_bonus or 0))
        except (TypeError, ValueError):
            continue
        if bonus <= 0:
            continue
        for index, card_id in enumerate(deck):
            if card_id == invested_id:
                deck[index] = InvestedCard(card_id, bonus)
                break

    temporary_cards = dedupe_red_cards(
        card_id for card_id in (temporary_reward_cards or []) if not is_silver_reward_card(card_id)
    )
    if temporary_cards:
        deck.extend(tagged(temporary_cards, "temporary"))
        deck = dedupe_red_cards(deck)
        print(f"Added {len(temporary_cards)} temporary reward card(s) to level {level_number} deck: {temporary_cards}")

    # Mirroring creates real additional instances, including red cards. Append
    # them after regular deduplication so those copies remain in the deck.
    mirrored_instances = [
        restore_card_instance(serialize_card_instance(card_id))
        for card_id in (mirrored_cards or [])
    ]
    mirrored_instances = [card_id for card_id in mirrored_instances if card_id is not None]
    if mirrored_instances:
        deck.extend(tagged(mirrored_instances, "purchased", source="mirror"))
        print(f"Added {len(mirrored_instances)} mirrored card(s) to the run deck: {mirrored_instances}")

    if concentration_active:
        deck = [
            card_id
            for card_id in deck
            if int(card_id) not in CONCENTRATION_REMOVED_CARD_IDS
        ]

    return deck


def deal_starting_hand(deck, hand_size, guaranteed_cards):
    """Deal a starting hand and return the remaining deck plus fixed-slot hand."""
    deck = [normalize_card_id(card_id) for card_id in deck]
    random.shuffle(deck)

    try:
        hand_size = max(0, int(hand_size or 0))
    except (TypeError, ValueError):
        hand_size = 0

    guaranteed_cards = [
        normalize_card_id(card_id)
        for card_id in (guaranteed_cards or [])
        if card_id is not None
    ]
    available_guaranteed_cards = []

    # Guaranteed cards that do not fit remain in the shuffled deck.
    for card_id in guaranteed_cards[:hand_size]:
        try:
            available_guaranteed_cards.append(deck.pop(deck.index(card_id)))
        except ValueError:
            pass

    hand_cards = [None] * hand_size
    for slot, card_id in enumerate(available_guaranteed_cards):
        hand_cards[slot] = card_id

    fill_idx = len(available_guaranteed_cards)
    draw_count = max(0, hand_size - fill_idx)
    drawn = deck[:draw_count] if draw_count > 0 else []
    for offset, card_id in enumerate(drawn):
        slot_idx = fill_idx + offset
        if slot_idx < hand_size:
            hand_cards[slot_idx] = normalize_card_id(card_id)

    remaining_deck = deck[draw_count:] if len(deck) > draw_count else []
    return remaining_deck, hand_cards


def setup_starting_deck_and_hand(
    level_number,
    hand_size,
    earned_reward_cards,
    level_completion_reward_cards=None,
    removed_cards_by_level=None,
    shop_deck_cards=None,
    temporary_reward_cards_by_level=None,
    guaranteed_cards_by_level=None,
    investment_card_bonuses=None,
    round_guaranteed_cards=None,
    mirrored_cards=None,
    concentration_active=False,
    concentration_removes_starting_shareholder=True,
    guaranteed_drop_count=0,
    windfall_active=False,
):
    """Build, shuffle, and deal the starting deck/hand for GameplayPage."""
    deck = build_initial_deck(
        level_number,
        earned_reward_cards,
        level_completion_reward_cards,
        removed_cards_by_level,
        shop_deck_cards,
        (temporary_reward_cards_by_level or {}).get(level_number, []),
        investment_card_bonuses,
        mirrored_cards,
        concentration_active,
        concentration_removes_starting_shareholder,
    )
    guaranteed_cards = []
    if any(int(card_id) == BLUE_CHIPS_CARD_ID for card_id in (shop_deck_cards or [])):
        guaranteed_cards.append(BLUE_CHIPS_CARD_ID)
    try:
        guaranteed_drop_count = max(0, int(guaranteed_drop_count or 0))
    except (TypeError, ValueError):
        guaranteed_drop_count = 0
    guaranteed_cards.extend(
        [card_id for card_id in deck if int(card_id) in DROP_CARD_IDS][
            :guaranteed_drop_count
        ]
    )
    guaranteed_cards.extend(round_guaranteed_cards or [])
    guaranteed_cards.extend((guaranteed_cards_by_level or {}).get(level_number, []) or [])
    if windfall_active and any(
        card == RED_REBATE_CARD_ID and card.deck_origin != "temporary" for card in deck
    ):
        if RED_REBATE_CARD_ID in guaranteed_cards:
            guaranteed_cards.remove(RED_REBATE_CARD_ID)
        guaranteed_cards.insert(0, RED_REBATE_CARD_ID)
    if RISK_CARD_ID in deck and RISK_CARD_ID in (shop_deck_cards or []):
        guaranteed_cards.insert(0, RISK_CARD_ID)
    return deal_starting_hand(deck, hand_size, guaranteed_cards)
