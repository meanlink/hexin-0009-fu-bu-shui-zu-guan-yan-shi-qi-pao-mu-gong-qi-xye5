"""Deterministic additive Holt-Winters forecast helpers.

The original :func:`fit` is kept byte-for-byte compatible with the first
release.  The additional helpers estimate a non-negative recent over-prediction
amount and compare the original forecast with its downward-adjusted variant by
rolling 24-hour origin backtests.
"""
from math import floor, sqrt
from statistics import mean

from airlock.models import HORIZON, MIN_READINGS, PERIOD

ALPHA = .34
BETA = .07
GAMMA = .25

# Hourly series have a daily season; “recent” means the latest completed cycle.
RECENT_BIAS_WINDOW = PERIOD

ORIGINAL_METHOD = "holt_winters"
ADJUSTED_METHOD = "overprediction_trimmed"


def _clamp_index(value):
    return max(0, min(700, value))


def overprediction_amount(residuals, window=RECENT_BIAS_WINDOW):
    """Mean positive forecast error in the recent warm-up window.

    Residuals are ``prediction - actual``.  Under-predictions contribute zero
    rather than cancelling an over-prediction, because the correction is only
    allowed to move forecasts down.  The denominator includes every hour in
    the window so that frequent small over-predictions are not treated like
    rare large ones.
    """
    if window and window > 0:
        recent = residuals[-window:]
    else:
        recent = list(residuals)
    if not recent:
        return 0.0
    return mean(max(0.0, residual) for residual in recent)


def diagnose(values, bias_window=RECENT_BIAS_WINDOW):
    """Run Holt-Winters and retain signed warm-up residuals."""
    initial = values[:PERIOD]
    next_day = values[PERIOD:2 * PERIOD]
    first_mean, next_mean = mean(initial), mean(next_day)
    level = next_mean
    slope = (next_mean - first_mean) / PERIOD
    season = [(a - first_mean + b - next_mean) / 2 for a, b in zip(initial, next_day)]

    squared_errors = []
    residuals = []
    for step, observed in enumerate(values[2 * PERIOD:], 2 * PERIOD):
        position = step % PERIOD
        previous = level
        expected = level + slope + season[position]
        residual = expected - observed
        residuals.append(residual)
        squared_errors.append(residual ** 2)
        level = ALPHA * (observed - season[position]) + (1 - ALPHA) * (level + slope)
        slope = BETA * (level - previous) + (1 - BETA) * slope
        season[position] = GAMMA * (observed - level) + (1 - GAMMA) * season[position]

    raw_forecast = [
        level + slope * offset + season[(len(values) + offset - 1) % PERIOD]
        for offset in range(1, HORIZON + 1)
    ]
    forecast = [_clamp_index(floor(point)) for point in raw_forecast]
    adjustment = overprediction_amount(residuals, bias_window)
    adjusted_forecast = [
        _clamp_index(floor(point - adjustment)) for point in raw_forecast
    ]
    rmse = round(sqrt(mean(squared_errors)), 2) if squared_errors else None
    return {
        "forecast": forecast,
        "adjusted_forecast": adjusted_forecast,
        "raw_forecast": raw_forecast,
        "rmse": rmse,
        "residuals": residuals,
        "overprediction_adjustment_lpm": adjustment,
    }


def fit(values):
    detail = diagnose(values)
    return detail["forecast"], detail["rmse"]


def fit_adjusted(values, bias_window=RECENT_BIAS_WINDOW):
    """Return the conservative forecast and its downward adjustment."""
    detail = diagnose(values, bias_window=bias_window)
    return detail["adjusted_forecast"], detail["overprediction_adjustment_lpm"]


# Friendly aliases for callers/tests using the domain language.
def conservative_fit(values, bias_window=RECENT_BIAS_WINDOW):
    return fit_adjusted(values, bias_window)


def bias_adjusted_fit(values, bias_window=RECENT_BIAS_WINDOW):
    return fit_adjusted(values, bias_window)


def score_pairs(pairs):
    """Score ``(prediction, actual)`` pairs with integer published forecasts."""
    if not pairs:
        return {
            "mae": None,
            "mae_lpm": None,
            "mean_absolute_error": None,
            "overestimates": 0,
            "overestimate_count": 0,
            "overpredictions": 0,
            "observations": 0,
        }
    absolute_errors = [abs(prediction - actual) for prediction, actual in pairs]
    mae = mean(absolute_errors)
    overestimates = sum(prediction > actual for prediction, actual in pairs)
    return {
        "mae": mae,
        "mae_lpm": mae,
        "mean_absolute_error": mae,
        "overestimates": overestimates,
        "overestimate_count": overestimates,
        "overpredictions": overestimates,
        "observations": len(pairs),
    }


def _normalize_origins(values, origins):
    max_origin = len(values) - HORIZON
    if origins is None:
        return list(range(MIN_READINGS, max_origin + 1))
    normalized = list(origins)
    for origin in normalized:
        if not isinstance(origin, int) or isinstance(origin, bool):
            raise TypeError("起报点必须是整数下标")
        if origin < MIN_READINGS or origin > max_origin:
            raise ValueError("起报点前至少 48 个读数，且其后需有完整 24 个实测小时")
    return normalized


def backtest(values, origins=None, bias_window=RECENT_BIAS_WINDOW):
    """Backtest both methods over the same forecast origins.

    An origin is the number of readings available before the forecast: the
    first forecast value is ``values[origin]``.  Every forecast therefore sees
    only ``values[:origin]``; ``values[origin:origin + 24]`` is used solely for
    scoring.
    """
    values = [float(value) for value in values]
    origin_indexes = _normalize_origins(values, origins)
    old_pairs = []
    new_pairs = []
    per_origin = []

    for origin in origin_indexes:
        prefix = values[:origin]
        old_forecast, _ = fit(prefix)
        new_forecast, adjustment = fit_adjusted(prefix, bias_window)
        actual = values[origin:origin + HORIZON]
        old_origin_pairs = list(zip(old_forecast, actual))
        new_origin_pairs = list(zip(new_forecast, actual))
        old_pairs.extend(old_origin_pairs)
        new_pairs.extend(new_origin_pairs)
        per_origin.append({
            "origin": origin,
            "adjustment_lpm": adjustment,
            "old": score_pairs(old_origin_pairs),
            "new": score_pairs(new_origin_pairs),
        })

    old_score = score_pairs(old_pairs)
    new_score = score_pairs(new_pairs)
    selected_method = choose_method(old_score, new_score) if origin_indexes else ORIGINAL_METHOD
    use_new = selected_method == ADJUSTED_METHOD
    return {
        "origins": origin_indexes,
        "origin_count": len(origin_indexes),
        "points_per_origin": HORIZON,
        "observations": old_score["observations"],
        "old": old_score,
        "new": new_score,
        "baseline": old_score,
        "adjusted": new_score,
        "old_overestimates": old_score["overestimates"],
        "new_overestimates": new_score["overestimates"],
        "old_overestimate_count": old_score["overestimates"],
        "new_overestimate_count": new_score["overestimates"],
        "old_mae": old_score["mae"],
        "new_mae": new_score["mae"],
        "mae_old": old_score["mae"],
        "mae_new": new_score["mae"],
        "use_new_method": use_new,
        "selected": "new" if use_new else "old",
        "winner": "new" if use_new else "old",
        "selected_method": selected_method,
        "reason": (
            "新高估次数更少且平均绝对误差未上升"
            if use_new else "未同时满足高估次数更少和平均绝对误差不上升，沿用原法"
        ),
        "per_origin": per_origin,
    }


def evaluate_methods(values, origins=None, bias_window=RECENT_BIAS_WINDOW):
    """Backtest, choose the method, and attach the final full-series forecast."""
    values = [float(value) for value in values]
    report = backtest(values, origins=origins, bias_window=bias_window)
    detail = diagnose(values, bias_window=bias_window)
    report.update({
        "baseline_forecast": detail["forecast"],
        "original_forecast": detail["forecast"],
        "adjusted_forecast": detail["adjusted_forecast"],
        "overprediction_adjustment_lpm": detail["overprediction_adjustment_lpm"],
        "holdover_rmse": detail["rmse"],
        "forecast": (
            detail["adjusted_forecast"] if report["use_new_method"]
            else detail["forecast"]
        ),
    })
    return report


# A short domain-language alias.
compare_methods = evaluate_methods
select_forecast = evaluate_methods


def choose_method(old, new):
    """Choose the adjusted method using the two acceptance conditions."""
    old_mae = old.get("mae", old.get("mean_absolute_error"))
    new_mae = new.get("mae", new.get("mean_absolute_error"))
    fewer_overpredictions = (
        new["overestimates"] < old["overestimates"]
    )
    mae_not_worse = (
        old_mae is not None and new_mae is not None and new_mae <= old_mae
    )
    use_new = fewer_overpredictions and mae_not_worse
    return ADJUSTED_METHOD if use_new else ORIGINAL_METHOD


def meets_selection_rule(old_overestimates, new_overestimates, old_mae, new_mae):
    """Scalar form of “fewer over-predictions and MAE does not increase”."""
    return (
        new_overestimates < old_overestimates
        and new_mae is not None
        and old_mae is not None
        and new_mae <= old_mae
    )


should_use_new_method = meets_selection_rule


def fit_conservative(values, bias_window=RECENT_BIAS_WINDOW):
    return fit_adjusted(values, bias_window)


def conservative_forecast(values, bias_window=RECENT_BIAS_WINDOW):
    forecast, _ = fit_adjusted(values, bias_window)
    return forecast


adjusted_forecast = conservative_forecast


def adjust_for_overprediction(values, bias_window=RECENT_BIAS_WINDOW):
    forecast, _adjustment = fit_adjusted(values, bias_window)
    return forecast


def backtest_methods(values, origins=None, bias_window=RECENT_BIAS_WINDOW):
    return backtest(values, origins=origins, bias_window=bias_window)
