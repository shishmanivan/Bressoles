import random

from card_catalog import BID_CARD_VALUES


BASE_MARKET_PROBABILITIES = {
    0: {"fall": 0.0, "flat": 15.0, "rise": 85.0},
    1: {"fall": 10.0, "flat": 20.0, "rise": 70.0},
    2: {"fall": 30.0, "flat": 20.0, "rise": 50.0},
}

UPSIDE_CARD_BONUSES = {
    1: 5.0,
    2: 10.0,
}

DOWNSIDE_CARD_BONUSES = {
    3: 5.0,
    4: 10.0,
}

GAMBLING_PROBABILITY_BONUS = 7.0


def get_card_type_from_config(card_types, card_id):
    """Return card Type from Cards.csv config, defaulting to 1."""
    if card_id is None:
        return 1
    try:
        return int(card_types.get(card_id, 1))
    except Exception:
        return 1


def _take_probability(probs, donors, amount):
    remaining = float(amount)
    positive_donors = [donor for donor in donors if probs.get(donor, 0.0) > 0.0]
    if not positive_donors or remaining <= 0.0:
        return 0.0

    preferred_take = remaining / len(positive_donors)
    taken = 0.0
    for donor in positive_donors:
        take = min(preferred_take, probs.get(donor, 0.0))
        probs[donor] -= take
        taken += take
        remaining -= take

    while remaining > 0.0001:
        donor = max(donors, key=lambda key: probs.get(key, 0.0))
        available = probs.get(donor, 0.0)
        if available <= 0.0:
            break
        take = min(remaining, available)
        probs[donor] -= take
        taken += take
        remaining -= take

    return taken


def _apply_probability_shift(probs, target, donors, amount):
    taken = _take_probability(probs, donors, amount)
    probs[target] += taken


def build_market_probabilities(
    market_cards=None,
    probability_card_bonus=0,
    force_flat=False,
    force_flat_markets=None,
    prevent_fall_markets=None,
    double_fall_markets=None,
    double_fall_bonus=0,
    double_fall_count=1,
    base_probabilities=None,
    copy_snapshots=None,
    price_support_markets=(),
    price_support_bonus=0,
    amplification=None,
):
    """Return per-market probabilities after applying Upside/Downside cards."""
    if force_flat:
        return {
            market: {"fall": 0.0, "flat": 100.0, "rise": 0.0}
            for market in BASE_MARKET_PROBABILITIES
        }

    probabilities = {
        market: dict((base_probabilities or {}).get(market, values))
        for market, values in BASE_MARKET_PROBABILITIES.items()
    }
    for market, snapshot in (copy_snapshots or {}).items():
        probabilities[market] = dict(snapshot["probabilities"])
    forced_flat = _normalize_market_set(force_flat_markets)
    prevented_fall = _normalize_market_set(prevent_fall_markets)
    doubled_fall = _normalize_market_set(double_fall_markets)
    try:
        probability_card_bonus = max(0.0, float(probability_card_bonus or 0))
    except (TypeError, ValueError):
        probability_card_bonus = 0.0
    try:
        double_fall_bonus = max(0.0, float(double_fall_bonus or 0))
    except (TypeError, ValueError):
        double_fall_bonus = 0.0
    try:
        double_fall_count = max(0, int(double_fall_count or 0))
    except (TypeError, ValueError):
        double_fall_count = 0

    for market, slots in (market_cards or {}).items():
        if market not in probabilities:
            continue
        if market in forced_flat:
            probabilities[market] = {"fall": 0.0, "flat": 100.0, "rise": 0.0}
            continue
        probs = probabilities[market]
        copied_through_slot = (copy_snapshots or {}).get(market, {}).get("through_slot", -1)
        for slot in sorted((slots or {}).keys()):
            if slot <= copied_through_slot:
                continue
            card_id = slots.get(slot)
            card_bonus = probability_card_bonus + (amplification or {}).get((market, slot), 0)
            if card_id in UPSIDE_CARD_BONUSES:
                _apply_probability_shift(
                    probs,
                    "rise",
                    ("flat", "fall"),
                    UPSIDE_CARD_BONUSES[card_id] + card_bonus,
                )
            elif card_id in DOWNSIDE_CARD_BONUSES:
                _apply_probability_shift(
                    probs,
                    "fall",
                    ("flat", "rise"),
                    DOWNSIDE_CARD_BONUSES[card_id] + card_bonus,
                )

    for market in doubled_fall:
        if market not in probabilities or market in forced_flat:
            continue
        probs = probabilities[market]
        # A one-shot copy replaces the destination's existing modifiers.
        # Only newly added Shakeout copies modify that saved distribution.
        copied_count = (copy_snapshots or {}).get(market, {}).get("shakeout_count", 0)
        for _ in range(max(0, double_fall_count - copied_count)):
            _apply_probability_shift(
                probs,
                "fall",
                ("flat", "rise"),
                probs["fall"] + double_fall_bonus,
            )

    for market in prevented_fall:
        if market not in probabilities or market in forced_flat:
            continue
        probs = probabilities[market]
        fall_probability = probs["fall"]
        flat_share = fall_probability / 2.0
        probs["fall"] = 0.0
        probs["flat"] += flat_share
        probs["rise"] += fall_probability - flat_share

    for market in _normalize_market_set(price_support_markets) - forced_flat:
        if market in probabilities:
            _apply_probability_shift(probabilities[market], "rise", ("fall", "flat"), price_support_bonus)

    return probabilities


def _normalize_market_set(markets):
    forced = set()
    for market in markets or []:
        try:
            forced.add(int(market))
        except (TypeError, ValueError):
            continue
    return forced


def _roll_market_animation(
    market,
    step,
    probabilities,
    forced_rise_markets,
    forced_fall_markets,
    random_rolls=None,
):
    # Every market gets one random sample per turn. Card effects may override
    # the visible movement, but the underlying sample remains auditable.
    rand_value = random.random() * 100
    probs = probabilities[market]
    if probs["fall"] > 0.0 and rand_value <= probs["fall"]:
        sampled_outcome = "fall"
    elif rand_value <= probs["fall"] + probs["flat"]:
        sampled_outcome = "flat"
    else:
        sampled_outcome = "rise"
    if random_rolls is not None:
        random_rolls.append({
            "market": market,
            "outcome": sampled_outcome,
            "probabilities": dict(probs),
            "random_value": rand_value,
        })
    if market in forced_fall_markets:
        return {"market": market, "type": "fall", "price_change": -step}
    if market in forced_rise_markets:
        return {"market": market, "type": "rise", "price_change": step}

    outcome = sampled_outcome
    change = {"fall": -step, "flat": 0, "rise": step}[outcome]
    return {"market": market, "type": "unchanged" if outcome == "flat" else outcome, "price_change": change}


def build_stock_price_animation_queue(
    step_a,
    step_b,
    step_c,
    market_cards=None,
    forced_rise_markets=None,
    forced_fall_markets=None,
    probability_card_bonus=0,
    force_flat=False,
    force_flat_markets=None,
    prevent_fall_markets=None,
    double_fall_markets=None,
    double_fall_bonus=0,
    double_fall_count=1,
    random_rolls=None,
    base_probabilities=None,
    copy_snapshots=None,
    price_support_markets=(),
    price_support_bonus=0,
    amplification=None,
    exclude_forced_rolls=True,
):
    """Build price animation queue from the stock probability rules."""
    forced_rise_markets = _normalize_market_set(forced_rise_markets)
    forced_fall_markets = _normalize_market_set(forced_fall_markets)
    prevent_fall_markets = _normalize_market_set(prevent_fall_markets)
    forced_fall_markets -= prevent_fall_markets
    if force_flat:
        steps = {0: step_a, 1: step_b, 2: step_c}
        return [
            (
                {"market": market, "type": "fall", "price_change": -steps[market]}
                if market in forced_fall_markets
                else {"market": market, "type": "rise", "price_change": steps[market]}
                if market in forced_rise_markets
                else {"market": market, "type": "unchanged", "price_change": 0}
            )
            for market in (0, 1, 2)
        ]

    probabilities = build_market_probabilities(
        market_cards,
        probability_card_bonus=probability_card_bonus,
        amplification=amplification,
        force_flat_markets=force_flat_markets,
        prevent_fall_markets=prevent_fall_markets,
        double_fall_markets=double_fall_markets,
        double_fall_bonus=double_fall_bonus,
        double_fall_count=double_fall_count,
        base_probabilities=base_probabilities,
        copy_snapshots=copy_snapshots,
        price_support_markets=price_support_markets,
        price_support_bonus=price_support_bonus,
    )

    # Keep sampling in the same order. Only suppress the statistics sink
    # for effective overrides, after Blue Chips has cancelled forced falls.
    overridden = forced_rise_markets | forced_fall_markets | _normalize_market_set(force_flat_markets)
    return [
        _roll_market_animation(
            market, step, probabilities, forced_rise_markets, forced_fall_markets,
            random_rolls=None if exclude_forced_rolls and market in overridden else random_rolls,
        )
        for market, step in enumerate((step_a, step_b, step_c))
    ]


def protect_market_prices(previous_prices, proposed_prices, protected_markets):
    """Keep protected markets unchanged when an effect proposes a lower price."""
    return tuple(
        previous if market in protected_markets and proposed < previous else proposed
        for market, (previous, proposed) in enumerate(zip(previous_prices, proposed_prices))
    )


def calculate_price_setting_card_prices(previous_prices, card_id, protected_markets=()):
    """Return A/B/C prices for one Bid or Parity card without mutating inputs."""
    card_id = int(card_id)
    if card_id == 123:
        # Integer prices divided by three: nearest-integer rounding stays exact.
        target_price = (sum(previous_prices) + 1) // 3
    elif card_id in BID_CARD_VALUES:
        target_price = BID_CARD_VALUES[card_id]
    else:
        raise ValueError(f"Not a Bid or Parity card: {card_id}")
    # Protected prices participate in Parity's mean before falls are blocked.
    return protect_market_prices(
        previous_prices,
        (target_price, target_price, target_price),
        protected_markets,
    )


def apply_market_price_change(prices, market, price_change, minimum_price=2):
    """Return updated prices after applying a market price change."""
    updated = dict(prices)
    if market == 0:
        updated["Aprice"] = max(minimum_price, updated["Aprice"] + price_change)
    elif market == 1:
        updated["BPrice"] = max(minimum_price, updated["BPrice"] + price_change)
    elif market == 2:
        updated["CPrice"] = max(minimum_price, updated["CPrice"] + price_change)
    return updated


def update_arrow_animation_entries(arrow_entries, arrow_anim_sequence, arrow_anim_interval, now):
    """Advance active arrow animation entries in place."""
    if not arrow_entries:
        return
    for entry in arrow_entries:
        if not entry["animating"]:
            continue
        if now - entry["last"] >= arrow_anim_interval:
            steps = int((now - entry["last"]) / max(1, arrow_anim_interval))
            entry["last"] += steps * max(1, arrow_anim_interval)
            entry["idx"] += steps
            if entry["idx"] >= len(arrow_anim_sequence):
                entry["animating"] = False
                entry["idx"] = 0


def compute_slide_position(current_y, target_y, speed_pps, dt, move_towards):
    """Compute a dt-based slide animation position."""
    max_delta = float(speed_pps) * dt
    return move_towards(float(current_y), float(target_y), max_delta)
