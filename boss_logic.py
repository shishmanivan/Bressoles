import math
import random

import game_state
from gameplay_conditions import BOSS_TRADING, has_active_condition
from boss_effects import parse_boss_functionality_spec, parse_boss_reward_spec
from game_data import load_levels_config


# Boss difficulty tiers. Watt is the test/easy boss.
BOSS_LEVELS = {
    "1_Watt.png": 0,
    "2_AdamSmith.png": 1,
    "3_RobertFulton.png": 1,
    "4_NicolasApper.png": 1,
    "5_SamuelSlater.png": 1,
    "6_Arkwright.png": 1,
    "7_Kolbe.png": 2,
    "10_Stephenson.png": 1,
    "8_List.png": 2,
    "9_Laffitte.png": 2,
    "11_Malthus.png": 2,
    "12_Ricardo.png": 2,
    "13_Say.png": 2,
    "14_Peabody.png": 1,
    "15_Astor.png": 1,
    "16_Whitney.png": 1,
    "17_Rothschild.png": 2,
    "18_Morse.png": 1,
    "19_Vanderbilt.png": 2,
    "20_Little.png": 1,
    "21_Morgan.png": 1,
}

CATEGORY_TWO_BASE_B_SHARES = 4
LIST_BOSS_NUMBER = 8
LIST_STARTING_SHARES_MULTIPLIER = 3
SAY_REWARD_WEIGHTS = {
    "napoleondors_5": 30,
    "napoleondors_7": 15,
    "napoleondors_10": 15,
    "gold_card": 5,
    "rare_silver_cards": 10,
    "hand_slot": 15,
    "lifecycle_slot": 10,
}


def get_category_two_start_b_shares(boss_number):
    """Return the starting B shares for a category-two boss."""
    try:
        normalized_boss_number = int(boss_number)
    except (TypeError, ValueError):
        normalized_boss_number = 0
    if normalized_boss_number == LIST_BOSS_NUMBER:
        return CATEGORY_TWO_BASE_B_SHARES * LIST_STARTING_SHARES_MULTIPLIER
    return CATEGORY_TWO_BASE_B_SHARES


def get_bosses_for_boss_level(boss_level: int, *, campaign_level=None):
    """Return all boss filenames assigned to a boss difficulty tier."""
    try:
        normalized_level = int(boss_level)
    except (TypeError, ValueError):
        return []
    return [filename for filename, level in BOSS_LEVELS.items() if level == normalized_level
            and (filename != "20_Little.png" or campaign_level is None or campaign_level >= 4)
            and (filename != "21_Morgan.png" or campaign_level is None or campaign_level >= 6)
            and (filename not in ("17_Rothschild.png", "19_Vanderbilt.png") or campaign_level is None or campaign_level >= 6)]


def get_boss_level_from_number(boss_number, *, level_number=None, defeated_count=0):
    """Return the configured difficulty category for a numeric boss id."""
    try:
        normalized_boss_number = int(boss_number)
    except (TypeError, ValueError):
        return None
    prefix = f"{normalized_boss_number}_"
    for filename, boss_level in BOSS_LEVELS.items():
        if filename.startswith(prefix):
            return int(boss_level)
    return None


def _build_level5_default_roster():
    """Build a deterministic fallback for the four-step level-5 route."""
    level_one_bosses = get_bosses_for_boss_level(1, campaign_level=5)
    level_two_bosses = get_bosses_for_boss_level(2, campaign_level=5)
    return [
        level_one_bosses[:2],
        level_one_bosses[2:4],
        level_two_bosses[:2],
        level_two_bosses[2:4],
    ]


def _single_boss_default_roster(first_tier_count):
    bosses = get_bosses_for_boss_level(1)[:first_tier_count] + get_bosses_for_boss_level(2)[:2]
    return [[filename] for filename in bosses]


# Boss roster per level and boss rounds
LEVEL_BOSS_ROUNDS = {
    1: [["1_Watt.png"]],
    2: [["2_AdamSmith.png", "3_RobertFulton.png"],
        ["4_NicolasApper.png", "5_SamuelSlater.png"]],
    5: _build_level5_default_roster(),
    6: _single_boss_default_roster(2),
    7: _single_boss_default_roster(3),
}

# -------------------------------
# Level 3 dynamic boss roster
# -------------------------------
def _level3_boss_pool(level):
    candidates = [
        "2_AdamSmith.png",
        "3_RobertFulton.png",
        "4_NicolasApper.png",
        "5_SamuelSlater.png",
        "6_Arkwright.png",
        "18_Morse.png",
        "16_Whitney.png",
    ]
    if level >= 4:
        candidates.append("20_Little.png")
    return candidates


def _generate_level3_boss_roster(bosses_required: int, *, level=3, rng=random):
    """Pick distinct bosses for levels 3 and 4, with no player choice."""
    candidates = _level3_boss_pool(level)
    rng.shuffle(candidates)
    try:
        n = int(bosses_required or 0)
    except (TypeError, ValueError):
        n = 0
    n = max(1, min(n, len(candidates)))
    chosen = candidates[:n]
    return [[fn] for fn in chosen]


def _ensure_level3_roster(bp_state: dict, bosses_required: int, *, level=3, rng=random):
    """Ensure bp_state has a stable roster for the current Level 3 run (and matches bosses_required)."""
    roster = bp_state.get("roster")
    expected_len = max(1, int(bosses_required or 1))
    level3_pool = set(_level3_boss_pool(level))
    if isinstance(roster, list) and len(roster) == expected_len:
        roster_bosses = [step[0] for step in roster if isinstance(step, list) and len(step) == 1]
        if (
            len(roster_bosses) == expected_len
            and len(set(roster_bosses)) == expected_len
            and set(roster_bosses).issubset(level3_pool)
        ):
            return roster
    roster = _generate_level3_boss_roster(bosses_required, level=level, rng=rng)
    bp_state["roster"] = roster
    return roster


# -------------------------------
# Level 5 dynamic boss roster
# -------------------------------
def _generate_level5_boss_roster(bosses_required: int, *, rng=random):
    """Level 5: two category-one steps, then two category-two steps."""
    pools = {
        1: get_bosses_for_boss_level(1, campaign_level=5),
        2: get_bosses_for_boss_level(2, campaign_level=5),
    }
    rng.shuffle(pools[1])
    rng.shuffle(pools[2])
    try:
        n = max(1, int(bosses_required or 1))
    except (TypeError, ValueError):
        n = 1

    roster = []
    for position in range(n):
        category = 1 if position < 2 else 2
        pool = pools[category]
        if len(pool) < 2:
            break
        roster.append([pool.pop(), pool.pop()])
    return roster


def _ensure_level5_roster(bp_state: dict, bosses_required: int, *, rng=random):
    """Ensure level 5 has two category-one and two category-two choices."""
    roster = bp_state.get("roster")
    expected_len = max(1, int(bosses_required or 1))
    level_one_bosses = set(get_bosses_for_boss_level(1, campaign_level=5))
    level_two_bosses = set(get_bosses_for_boss_level(2, campaign_level=5))
    if isinstance(roster, list) and len(roster) == expected_len:
        first_category_steps = roster[: min(2, expected_len)]
        second_category_steps = roster[min(2, expected_len) :]
        first_choices = [
            boss_filename
            for step in first_category_steps
            if isinstance(step, list)
            for boss_filename in step
        ]
        second_choices = [
            boss_filename
            for step in second_category_steps
            if isinstance(step, list)
            for boss_filename in step
        ]
        first_steps_valid = (
            len(first_category_steps) == min(2, expected_len)
            and all(isinstance(step, list) and len(step) == 2 for step in first_category_steps)
            and len(first_choices) == len(set(first_choices))
            and set(first_choices).issubset(level_one_bosses)
        )
        second_steps_valid = (
            len(second_category_steps) == max(0, expected_len - 2)
            and all(isinstance(step, list) and len(step) == 2 for step in second_category_steps)
            and len(second_choices) == len(set(second_choices))
            and set(second_choices).issubset(level_two_bosses)
        )
        if first_steps_valid and second_steps_valid:
            return roster
    roster = _generate_level5_boss_roster(bosses_required, rng=rng)
    bp_state["roster"] = roster
    return roster


def _generate_single_boss_roster(bosses_required: int, *, first_tier_count=2, rng=random):
    """Assign one random boss per position."""
    pools = {
        1: get_bosses_for_boss_level(1, campaign_level=6),
        2: get_bosses_for_boss_level(2, campaign_level=6),
    }
    rng.shuffle(pools[1])
    rng.shuffle(pools[2])
    try:
        required = max(1, int(bosses_required or 1))
    except (TypeError, ValueError):
        required = 1

    roster = []
    for position in range(required):
        category = 1 if position < first_tier_count else 2
        pool = pools[category]
        if not pool:
            break
        roster.append([pool.pop()])
    return roster


def _ensure_level6_roster(bp_state: dict, bosses_required: int, *, first_tier_count=2, rng=random):
    """Keep the saved single-boss route when its tiers and length match."""
    roster = bp_state.get("roster")
    expected_len = max(1, int(bosses_required or 1))
    level_one_bosses = set(get_bosses_for_boss_level(1, campaign_level=6))
    level_two_bosses = set(get_bosses_for_boss_level(2, campaign_level=6))
    if isinstance(roster, list) and len(roster) == expected_len:
        first_steps = roster[: min(first_tier_count, expected_len)]
        second_steps = roster[min(first_tier_count, expected_len):]
        first_choices = [filename for step in first_steps if isinstance(step, list) for filename in step]
        second_choices = [filename for step in second_steps if isinstance(step, list) for filename in step]
        if (
            all(isinstance(step, list) and len(step) == 1 for step in roster)
            and len(first_choices) == len(set(first_choices))
            and len(second_choices) == len(set(second_choices))
            and set(first_choices).issubset(level_one_bosses)
            and set(second_choices).issubset(level_two_bosses)
        ):
            return roster
    roster = _generate_single_boss_roster(bosses_required, first_tier_count=first_tier_count, rng=rng)
    bp_state["roster"] = roster
    return roster


def get_level_boss_roster(level, bp_state, bosses_required, *, rng=random):
    """Use the saved lineup when available, or build this level's starting route."""
    if level in (3, 4):
        return _ensure_level3_roster(bp_state, bosses_required, level=level, rng=rng)
    if level == 5:
        return _ensure_level5_roster(bp_state, bosses_required, rng=rng)
    if level in (6, 7):
        return _ensure_level6_roster(bp_state, bosses_required, first_tier_count=3 if level == 7 else 2, rng=rng)
    return LEVEL_BOSS_ROUNDS.get(level, [])


def apper_goal_boost(goal_value, multiplier=1.3):
    """Boost goal by multiplier and round UP to tens.

    Example: 50 -> 65 -> 70
    """
    if goal_value is None:
        return None
    try:
        g = float(goal_value)
    except (TypeError, ValueError):
        return goal_value
    boosted = g * float(multiplier)
    return int(math.ceil(boosted / 10.0) * 10)


def get_bosses_required(level_num, rounds_config):
    """Return bosses required for a level (PRIMARY: LevelsData.csv).

    Fallback order:
    1) LevelsData.csv
    2) RoundsData.csv (legacy)
    3) roster length (LEVEL_BOSS_ROUNDS)
    4) default 1
    """
    levels_config = load_levels_config()
    cfg_val = (levels_config.get(level_num, {}) or {}).get("Bosses")
    if cfg_val and cfg_val > 0:
        return cfg_val

    cfg_val = rounds_config.get(level_num, {}).get("Bosses") if rounds_config else None
    if cfg_val and cfg_val > 0:
        return cfg_val
    roster = LEVEL_BOSS_ROUNDS.get(level_num)
    if roster:
        return max(1, len(roster))
    return 1


def _append_last_earned_card(gameplay_instance, card_id):
    earned_cards = getattr(gameplay_instance, "last_earned_cards", None)
    if isinstance(earned_cards, list):
        earned_cards.append(card_id)


def _set_random_boss_reward_text(gameplay_instance, key, fallback):
    text = fallback
    get_text = getattr(gameplay_instance, "_get_text", None)
    if callable(get_text):
        text = get_text(key, fallback)
    setattr(gameplay_instance, "random_boss_reward_text", text)


def apply_say_random_reward(gameplay_instance):
    """Roll and apply Jean-Baptiste Say's weighted boss reward."""
    outcomes = list(SAY_REWARD_WEIGHTS)
    weights = [SAY_REWARD_WEIGHTS[outcome] for outcome in outcomes]
    outcome = random.choices(outcomes, weights=weights, k=1)[0]
    level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)

    if outcome == "napoleondors_5":
        game_state.add_napoleondors(level_num, 5)
        _set_random_boss_reward_text(gameplay_instance, "Boss13PrizeNapoleondors5", "Random prize: 5 Napoleondors.")
    elif outcome == "napoleondors_7":
        game_state.add_napoleondors(level_num, 7)
        _set_random_boss_reward_text(gameplay_instance, "Boss13PrizeNapoleondors7", "Random prize: 7 Napoleondors.")
    elif outcome == "napoleondors_10":
        game_state.add_napoleondors(level_num, 10)
        _set_random_boss_reward_text(gameplay_instance, "Boss13PrizeNapoleondors10", "Random prize: 10 Napoleondors.")
    elif outcome == "gold_card":
        card_id = game_state.add_random_gold_card(getattr(gameplay_instance, "level_number", None))
        if card_id is not None:
            _append_last_earned_card(gameplay_instance, card_id)
        _set_random_boss_reward_text(
            gameplay_instance,
            "Boss13PrizeGoldCard" if card_id is not None else "Boss13PrizeGoldCardEmpty",
            "Random prize: a gold card." if card_id is not None else "The gold-card pool was empty.",
        )
    elif outcome == "rare_silver_cards":
        card_ids = game_state.buy_underwriter_cards(2)
        for card_id in card_ids:
            _append_last_earned_card(gameplay_instance, card_id)
        _set_random_boss_reward_text(
            gameplay_instance,
            "Boss13PrizeRareSilver" if len(card_ids) == 2 else "Boss13PrizeRareSilverEmpty",
            "Random prize: two rare silver cards."
            if len(card_ids) == 2
            else "Two rare silver cards could not be awarded.",
        )
    elif outcome == "hand_slot":
        game_state.global_hand_bonus += 1
        if hasattr(gameplay_instance, "hand"):
            gameplay_instance.hand += 1
        _set_random_boss_reward_text(
            gameplay_instance,
            "Boss13PrizeHandSlot",
            "Random prize: +1 hand slot until the end of the run.",
        )
    else:
        game_state.add_boss_lifecycle_card_slot_bonus(1)
        _set_random_boss_reward_text(
            gameplay_instance,
            "Boss13PrizeLifecycleSlot",
            "Random prize: +1 shared black, silver, and gold card slot until the end of the run.",
        )

    print(f"Applied Jean-Baptiste Say random reward: {outcome}")
    return outcome


def apply_boss_reward(reward_string, gameplay_instance):
    """Apply boss reward from reward string.
    Example: "Dobor=Dobor+1" -> global_dobor += 1 and gameplay_instance.Dobor += 1
    For Money rewards (e.g., "Money=Money+4"), this function updates both the current
    GameplayPage.Money and the global_start_money_bonus so that future rounds start
    with the increased amount.
    
    Args:
        reward_string: Reward string from BossRewards.csv (e.g., "Dobor=Dobor+1")
        gameplay_instance: GameplayPage instance to apply the reward to
    """
    if not reward_string or not gameplay_instance:
        return
    
    try:
        parsed_effects = parse_boss_reward_spec(reward_string)
        if len(parsed_effects) > 1:
            for effect in parsed_effects:
                apply_boss_reward(effect.raw, gameplay_instance)
            return
        if not parsed_effects:
            return

        # Special reward: RedCard (pick a random available red card for the level deck)
        if str(reward_string).strip().lower() == "redcard":
            level_num = getattr(gameplay_instance, "level_number", None)
            level = int(level_num or 0)
            game_state.ensure_red_reward_capacity(level)
            red_card = game_state.draw_red_card_for_level(level)
            if red_card is None:
                gameplay_instance.red_reward_exhausted = True
                print(f"WARNING: RedCard reward requested but no available red cards pool for level {level_num}.")
                return

            earned = game_state.earned_reward_cards.setdefault(level, [])
            if red_card not in earned:
                earned.append(red_card)

            _append_last_earned_card(gameplay_instance, red_card)

            print(f"Applied boss reward RedCard: added card to level {level_num} deck: {red_card}")
            return

        normalized_reward = str(reward_string).strip().replace(" ", "").replace("_", "").replace("-", "").lower()
        if normalized_reward == "earlyvictorydividend":
            game_state.vanderbilt_dividend = True
            return
        if normalized_reward == "firstturnwaterloo":
            game_state.little_forecast = True
            return
        if normalized_reward == "morseshopdiscount":
            game_state.morse_shop_discount_active = True
            return
        if normalized_reward == "dropplus4":
            game_state.rothschild_drop_bonus += 4
            return
        if normalized_reward == "disclosureuntilrunend":
            game_state.whitney_disclosure_active = True
            return

        if normalized_reward == "disclosure5rounds":
            game_state.grant_disclosure_rounds(5)
            return

        if normalized_reward.startswith("guaranteeredstart"):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            count = 2
            if "=" in str(reward_string):
                try:
                    count = int(str(reward_string).split("=", 1)[1].strip())
                except (TypeError, ValueError):
                    count = 2
            selected = game_state.guarantee_existing_red_start_cards(level_num, count)
            print(
                f"Applied boss reward GuaranteeRedStart={count}: "
                f"guaranteed existing red cards for level {level_num}: {selected}"
            )
            return

        if normalized_reward in ("freeshop", "nextshopfree", "shopfree", "shopdiscount100"):
            game_state.set_pending_shop_discount(100)
            print("Applied boss reward FreeShop: next shop is free")
            return

        if normalized_reward in (
            "updownplus4",
            "updownsideplus4",
            "upsideanddownsideplus4",
            "upsidedownsideplus4",
            "upside/downside+4",
            "probabilitycardsplus4",
        ):
            game_state.add_updown_probability_bonus(4)
            print("Applied boss reward UpDownPlus4: Upside/Downside bonus increased by 4")
            return

        if normalized_reward in (
            "startcsharesplus2",
            "startcplus2",
            "csharesplus2",
            "cshares=cshares+2",
            "cquantity=cquantity+2",
        ):
            game_state.add_start_c_shares_bonus(2)
            print("Applied boss reward StartCPlus2: future rounds start with +2 C shares")
            return

        # Fulton's fixed reward: one Drop -2 card lasting one turn.
        if normalized_reward in ("dropcard", "fixeddropcard"):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            drop_card = 15
            game_state.earned_reward_cards.setdefault(level_num, []).append(drop_card)
            _append_last_earned_card(gameplay_instance, drop_card)
            print(f"Applied boss reward DropCard: card {drop_card} for level {level_num}")
            return

        # Legacy reward: pick a random available Gain/Drop card for the level deck.
        if normalized_reward in (
            "gaindropcard",
            "randomgaindrop",
            "randomgaindropcard",
        ):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            gain_drop_card = game_state.pick_random_gain_drop_card(excluded_card_ids={13, 14})
            if gain_drop_card is None:
                print("WARNING: GainDropCard reward requested but no available Gain/Drop cards pool.")
                return

            game_state.earned_reward_cards.setdefault(level_num, []).append(gain_drop_card)

            _append_last_earned_card(gameplay_instance, gain_drop_card)

            print(f"Applied boss reward GainDropCard: card for level {level_num}: {gain_drop_card}")
            return

        if normalized_reward == "slaterraresilvercard":
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            pool = game_state.build_rare_silver_cards_pool(level_num, probability_limit=10)
            if pool:
                silver_card = game_state.add_silver_card(random.choice(pool))
                if silver_card is not None:
                    _append_last_earned_card(gameplay_instance, silver_card)
            return

        # Special reward: SilverCard (pick a random available silver card for the persistent inventory)
        if normalized_reward in (
            "silvercard",
            "randomsilver",
            "randomsilvercard",
            "randsilver",
        ):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            silver_card = game_state.add_silver_card(level_num=level_num)
            if silver_card is None:
                print("WARNING: SilverCard reward requested but no available silver cards pool.")
                return

            _append_last_earned_card(gameplay_instance, silver_card)

            print(f"Applied boss reward SilverCard: card {silver_card}")
            return

        if normalized_reward in ("arkwrightsilvercards", "arkwrightsilver3"):
            silver_cards = game_state.award_arkwright_silver_cards(3)
            for silver_card in silver_cards:
                _append_last_earned_card(gameplay_instance, silver_card)
            if len(silver_cards) < 3:
                print(f"WARNING: Arkwright awarded only {len(silver_cards)} silver card(s).")
            return

        if parsed_effects[0].kind in ("lifecycle_slot_plus1", "lifecycle_slot_plus2"):
            slots = 2 if parsed_effects[0].kind == "lifecycle_slot_plus2" else 1
            slot_limit = game_state.add_boss_lifecycle_card_slot_bonus(slots)
            print(f"Applied boss reward {reward_string}: lifecycle card slots={slot_limit}")
            return

        if normalized_reward in ("randomgoldcard", "goldcard"):
            pool = game_state.build_golden_stocks_reward_pool(getattr(gameplay_instance, "level_number", None))
            gold_card = game_state.add_gold_card(random.choice(pool)) if pool else None
            if gold_card is None:
                print("WARNING: Random Gold Card reward found no available card in its rolled pool.")
                return
            _append_last_earned_card(gameplay_instance, gold_card)
            print(f"Applied boss reward RandomGoldCard: card {gold_card}")
            return

        if normalized_reward in ("sayrandomreward", "randomprize"):
            apply_say_random_reward(gameplay_instance)
            return

        if normalized_reward == "laffittehandandgoldslot":
            game_state.global_hand_bonus += 1
            game_state.laffitte_gold_slot_active = True
            return

        if normalized_reward in ("shopofferplus1", "extrashopoffer"):
            offer_count = game_state.add_boss_shop_offer_bonus(1)
            print(f"Applied boss reward ShopOfferPlus1: special shop offers={offer_count}")
            return

        if normalized_reward in ("rarecardpoolplus10", "astorrarecardplus10"):
            bonus = game_state.add_boss_rare_card_pool_bonus(10)
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            if level_num > 0:
                game_state.start_silver_cards_deck_for_level(level_num)
            print(
                "Applied boss reward RareCardPoolPlus10: rare-card pool chance "
                f"bonus={bonus}%"
            )
            return

        if normalized_reward == "napoleondors20":
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            game_state.add_napoleondors(level_num, 20)
            print("Applied boss reward Napoleondors20: awarded 20 Napoleondors")
            return

        # Parse format: "VariableName=VariableName+1" or "VariableName=VariableName-1"
        if '=' in reward_string:
            left, right = reward_string.split('=', 1)
            var_name = left.strip()
            
            # Check if right side matches pattern: "VariableName+number" or "VariableName-number"
            if right.strip().startswith(var_name):
                operation = right.strip()[len(var_name):]
                
                if operation.startswith('+'):
                    # Addition: "Dobor+1" -> Dobor += 1
                    try:
                        amount = int(operation[1:].strip())
                        if hasattr(gameplay_instance, var_name):
                            current_value = getattr(gameplay_instance, var_name)
                            new_value = current_value + amount
                            setattr(gameplay_instance, var_name, new_value)
                            # Update global variables for special cases
                            if var_name == "Dobor":
                                # Persist Dobor across future rounds
                                game_state.global_dobor = new_value
                            elif var_name == "Money":
                                # Persist bonus to starting Money across future rounds
                                # Add the amount to the existing bonus, don't replace it
                                game_state.global_start_money_bonus += amount
                            elif var_name == "LastTurn":
                                game_state.global_last_turn_bonus += amount
                            elif var_name == "hand":
                                game_state.global_hand_bonus += amount
                            print(f"Applied boss reward: {var_name} = {current_value} + {amount} = {new_value}")
                        else:
                            print(f"WARNING: Variable {var_name} not found in gameplay instance")
                    except (TypeError, ValueError):
                        print(f"WARNING: Invalid reward format: {reward_string}")
                elif operation.startswith('-'):
                    # Subtraction: "Dobor-1" -> Dobor -= 1
                    try:
                        amount = int(operation[1:].strip())
                        if hasattr(gameplay_instance, var_name):
                            current_value = getattr(gameplay_instance, var_name)
                            new_value = current_value - amount
                            setattr(gameplay_instance, var_name, new_value)
                            # Update global variables for special cases
                            if var_name == "Dobor":
                                game_state.global_dobor = new_value
                            elif var_name == "Money":
                                # Subtract the amount from the existing bonus
                                game_state.global_start_money_bonus -= amount
                            elif var_name == "LastTurn":
                                game_state.global_last_turn_bonus -= amount
                            elif var_name == "hand":
                                game_state.global_hand_bonus -= amount
                            print(f"Applied boss reward: {var_name} = {current_value} - {amount} = {new_value}")
                        else:
                            print(f"WARNING: Variable {var_name} not found in gameplay instance")
                    except (TypeError, ValueError):
                        print(f"WARNING: Invalid reward format: {reward_string}")
                else:
                    print(f"WARNING: Unsupported reward operation: {reward_string}")
            else:
                # Direct assignment: "VariableName=value"
                try:
                    value = int(right.strip())
                    if hasattr(gameplay_instance, var_name):
                        setattr(gameplay_instance, var_name, value)
                        # Update global variables for special cases
                        if var_name == "Dobor":
                            game_state.global_dobor = value
                        elif var_name == "Money":
                            game_state.global_start_money_bonus = value
                        elif var_name == "hand":
                            game_state.global_hand_bonus = value - 7
                        print(f"Applied boss reward: {var_name} = {value}")
                    else:
                        print(f"WARNING: Variable {var_name} not found in gameplay instance")
                except (TypeError, ValueError):
                    print(f"WARNING: Invalid reward format: {reward_string}")
        else:
            print(f"WARNING: Invalid reward format (no '=' found): {reward_string}")
    except Exception as e:
        print(f"ERROR applying boss reward '{reward_string}': {e}")


def apply_boss_functionality(func_string, gameplay_instance):
    """Apply boss functionality from functionality string.
    Example: "Self.hand=Self.hand-1" -> gameplay_instance.hand -= 1
    Example: "LastTurn=LastTurn-1" -> gameplay_instance.LastTurn -= 1
    
    Args:
        func_string: Functionality string from BossRewards.csv (e.g., "Self.hand=Self.hand-1")
        gameplay_instance: GameplayPage instance to apply the functionality to
    """
    if not func_string or not gameplay_instance:
        return
    
    try:
        parsed_effects = parse_boss_functionality_spec(func_string)
        if len(parsed_effects) > 1:
            for effect in parsed_effects:
                apply_boss_functionality(effect.raw, gameplay_instance)
            return
        if not parsed_effects:
            return

        parsed_effect = parsed_effects[0]
        if parsed_effect.kind == "lifecycle_slot_minus1":
            gameplay_instance.boss_lifecycle_slot_penalty = 1
            return
        if parsed_effect.kind == "hard_rounds_only":
            return  # The round selection screen enforces this restriction.
        if parsed_effect.kind == "assignment" and parsed_effect.target == "LevelRounds":
            print("Applied boss functionality: LevelRounds modifier is handled by RoundPage")
            return

        normalized_func = str(func_string).strip().replace(" ", "").replace("_", "").replace("-", "").lower()
        if normalized_func in ("arkwrightstealshares", "stealshares", "sharesteal"):
            setattr(gameplay_instance, "boss_steals_shares", True)
            print("Applied boss functionality: Arkwright share theft enabled")
            return

        if normalized_func in ("oddturntradingonly", "kolbeoddturntrading", "tradingoddturnsonly"):
            setattr(gameplay_instance, "boss_odd_turn_trading_only", True)
            print("Applied boss functionality: odd-turn trading only enabled")
            return

        if normalized_func == "randommarketodds":
            saved = (getattr(gameplay_instance, "_initial_saved_state", None) or {}).get("vanderbilt_probabilities")
            if saved:
                gameplay_instance.vanderbilt_probabilities = {int(k): dict(v) for k, v in saved.items()}
            else:
                gameplay_instance.vanderbilt_probabilities = {}
                for market in range(3):
                    # Two separators among 100 points yield uniform integer triples, including zeros.
                    left, right = sorted(random.sample(range(102), 2))
                    gameplay_instance.vanderbilt_probabilities[market] = {
                        "fall": left, "flat": right - left - 1, "rise": 101 - right,
                    }
            return
        if normalized_func == "rotateholdings":
            gameplay_instance.little_rotation = True
            return
        if normalized_func == "morseshareholder":
            if getattr(gameplay_instance, "_initial_saved_state", None) is None:
                level = gameplay_instance.level_number
                stage = gameplay_instance.defeated_count
                round_id = "boss" if gameplay_instance.is_boss_fight else gameplay_instance.round_num
                if round_id not in (1, 2, 3, "boss"):
                    return
                key = f"{level}:{stage}:{round_id}"
                if key not in game_state.morse_shareholder_rounds:
                    game_state.earned_reward_cards.setdefault(level, []).append(100)
                    game_state.morse_shareholder_rounds.add(key)
            return
        if normalized_func == "blockdropcards":
            gameplay_instance.boss_blocks_drop = True
            return
        if normalized_func == "nofirstturntrading":
            setattr(gameplay_instance, "boss_no_first_turn_trading", True)
            return

        if normalized_func in (
            "noprice2buys",
            "nobuyprice2",
            "cannotbuyprice2",
            "forbidprice2buys",
            "blockprice2buys",
        ):
            setattr(gameplay_instance, "boss_forbid_price_2_buys", True)
            print("Applied boss functionality: buying stocks priced at 2 is disabled")
            return

        if normalized_func in (
            "oneredonegaindropperturn",
            "one_red_one_gain_drop_per_turn",
            "limitredgaindrop",
            "stephensoncardlimit",
        ):
            setattr(gameplay_instance, "boss_limit_red_gain_drop_per_turn", True)
            print(
                "Applied boss functionality: one red/blue card and one "
                "Gain/Drop/Regulation card per turn"
            )
            return

        if normalized_func in ("blockcardturnextensions", "malthusnoturncards"):
            setattr(gameplay_instance, "boss_block_card_turn_extensions", True)
            print("Applied boss functionality: card-based turn extensions are disabled")
            return

        if normalized_func in ("twomarketslots", "ricardomarketslots"):
            setattr(gameplay_instance, "boss_market_slots_per_market", 2)
            print("Applied boss functionality: each market is limited to two card slots")
            return

        if normalized_func in ("seventurnseconds", "sayturntimer"):
            enable_timer = getattr(gameplay_instance, "_enable_boss_turn_timer", None)
            if callable(enable_timer):
                enable_timer(7)
            else:
                setattr(gameplay_instance, "boss_turn_time_limit_seconds", 7)
            print("Applied boss functionality: turn timer set to seven seconds")
            return

        if normalized_func in ("halfroundnapoleondors", "peabodyhalfroundreward"):
            setattr(gameplay_instance, "boss_round_napoleondor_multiplier", 0.5)
            print("Applied boss functionality: regular-round Napoleondor reward halved")
            return

        if normalized_func in ("burncashendturn", "astorburncash"):
            setattr(gameplay_instance, "boss_burns_cash_end_turn", True)
            print("Applied boss functionality: remaining cash burns at end of turn")
            return

        if normalized_func in ("simplestockbot", "stockbot", "bot"):
            setattr(gameplay_instance, "stock_bot_enabled", False)
            print("Skipped Simple stock bot functionality: stock bot is only enabled for Friedrich List")
            return

        if normalized_func in ("liststockbot", "friedrichliststockbot", "listbot"):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            boss_number = None
            try:
                if hasattr(gameplay_instance, "_get_active_boss_number"):
                    boss_number = gameplay_instance._get_active_boss_number()
            except Exception:
                boss_number = None
            if has_active_condition(gameplay_instance, BOSS_TRADING) and boss_number == 8:
                setattr(gameplay_instance, "stock_bot_enabled", True)
                setattr(gameplay_instance, "stock_bot_type", "simple")
                setattr(
                    gameplay_instance,
                    "stock_bot_start_quantities",
                    {
                        "Aquantity": 0,
                        "Bquantity": get_category_two_start_b_shares(boss_number),
                        "Cquantity": 0,
                    },
                )
                print("Applied boss functionality: Friedrich List stock bot enabled")
            else:
                setattr(gameplay_instance, "stock_bot_enabled", False)
                print(f"Skipped Friedrich List stock bot functionality on level {level_num}, boss {boss_number}")
            return

        if normalized_func in (
            "bot2",
            "bot2percent",
            "bot2percentage",
            "bot2procent",
            "bot2procentny",
            "bot2procentnyi",
            "bot2percentbot",
            "bot2percentagebot",
            "advancedstockbot",
            "probabilitystockbot",
            "advancedliststockbot",
            "probabilityliststockbot",
            "listprobabilitybot",
            "laffittebot",
            "laffittepercentbot",
        ):
            level_num = int(getattr(gameplay_instance, "level_number", 0) or 0)
            boss_number = None
            try:
                if hasattr(gameplay_instance, "_get_active_boss_number"):
                    boss_number = gameplay_instance._get_active_boss_number()
            except Exception:
                boss_number = None
            if has_active_condition(gameplay_instance, BOSS_TRADING):
                setattr(gameplay_instance, "stock_bot_enabled", True)
                setattr(gameplay_instance, "stock_bot_type", "advanced")
                start_quantities = {
                    "Aquantity": 0,
                    "Bquantity": get_category_two_start_b_shares(boss_number),
                    "Cquantity": 0,
                }
                if boss_number == 9:
                    setattr(gameplay_instance, "boss_forbid_price_2_buys", True)
                    setattr(gameplay_instance, "stock_bot_blocked_buy_prices", {2})
                setattr(gameplay_instance, "stock_bot_start_quantities", start_quantities)
                print(f"Applied boss functionality: advanced stock bot enabled for boss {boss_number}")
            else:
                setattr(gameplay_instance, "stock_bot_enabled", False)
                print(
                    f"Skipped advanced stock bot functionality on level {level_num}, "
                    f"category-{get_boss_level_from_number(boss_number) or 0} boss {boss_number}"
                )
            return

        if normalized_func == "goal=goal*1.3":
            print("Applied boss functionality: Apper goal multiplier is handled by goal resolution")
            return

        if '=' not in func_string:
            print(f"WARNING: Invalid functionality format (no '=' found): {func_string}")
            return
        
        left, right = func_string.split('=', 1)
        var_name = left.strip()
        right = right.strip()
        
        # Handle "Self." prefix - remove it to get the actual variable name
        if var_name.startswith("Self."):
            var_name = var_name[5:]  # Remove "Self." prefix
        
        # Check if it's an operation (e.g., "hand-1") or direct assignment
        if '+' in right or '-' in right:
            # Operation: "VariableName+1" or "VariableName-1"
            if '+' in right:
                parts = right.split('+')
                operation = '+'
            else:
                parts = right.split('-')
                operation = '-'
            
            if len(parts) != 2:
                print(f"WARNING: Invalid functionality format: {func_string}")
                return
            
            var_ref = parts[0].strip()
            # Remove "Self." prefix if present
            if var_ref.startswith("Self."):
                var_ref = var_ref[5:]
            
            try:
                amount = int(parts[1].strip())
                if hasattr(gameplay_instance, var_name):
                    current_value = getattr(gameplay_instance, var_name)
                    if operation == '+':
                        new_value = current_value + amount
                    else:  # operation == '-'
                        new_value = current_value - amount
                        # Ensure hand doesn't go below 1
                        if var_name == "hand" and new_value < 1:
                            new_value = 1
                            print(f"WARNING: Hand size cannot be less than 1, clamping to 1")
                    setattr(gameplay_instance, var_name, new_value)
                    print(f"Applied boss functionality: {var_name} = {current_value} {operation} {amount} = {new_value}")
                else:
                    print(f"WARNING: Variable {var_name} not found in gameplay instance")
            except (TypeError, ValueError):
                print(f"WARNING: Invalid functionality format: {func_string}")
        else:
            # Direct assignment: "VariableName=value"
            try:
                value = int(right.strip())
                if hasattr(gameplay_instance, var_name):
                    setattr(gameplay_instance, var_name, value)
                    print(f"Applied boss functionality: {var_name} = {value}")
                else:
                    print(f"WARNING: Variable {var_name} not found in gameplay instance")
            except (TypeError, ValueError):
                print(f"WARNING: Invalid functionality format: {func_string}")
    except Exception as e:
        print(f"ERROR applying boss functionality '{func_string}': {e}")


def get_boss_number_from_filename(boss_filename):
    """Extract boss number from boss filename.
    Examples: "1_Watt.png" -> 1, "2_AdamSmith.png" -> 2, "4_NicolasApper.png" -> 4
    
    Args:
        boss_filename: Boss filename (e.g., "2_AdamSmith.png")
    
    Returns:
        Boss number (int) or None if not found
    """
    if not boss_filename:
        return None
    try:
        # Extract number from filename (format: "X_Name.png")
        parts = boss_filename.split("_")
        if parts and parts[0].isdigit():
            return int(parts[0])
    except (TypeError, ValueError, AttributeError):
        pass
    return None


def get_boss_number_from_index(level_number, boss_index, defeated_count=0):
    """Get boss number from level and boss index for BossRewards.csv lookup.
    
    Args:
        level_number: Level number
        boss_index: Boss index (0-based) in current boss step
        defeated_count: Number of bosses already defeated on this level (determines which boss step we're in)
    
    Returns:
        Boss number for BossRewards.csv or None
    """
    try:
        round_index = int(defeated_count or 0)
    except (TypeError, ValueError):
        round_index = 0
    if round_index < 0:
        round_index = 0

    bosses_for_level = LEVEL_BOSS_ROUNDS.get(level_number, [])
    if round_index < len(bosses_for_level):
        boss_list = bosses_for_level[round_index] or []
        if 0 <= boss_index < len(boss_list):
            boss_filename = boss_list[boss_index]
            return get_boss_number_from_filename(boss_filename)
    return None


def resolve_boss_number(level_number, boss_index=None, defeated_count=0, boss_filename=None):
    """Resolve a boss by saved filename first, then by the static roster position."""
    boss_number = get_boss_number_from_filename(boss_filename)
    if boss_number:
        return boss_number
    if boss_index is None:
        return None
    return get_boss_number_from_index(level_number, boss_index, defeated_count)
