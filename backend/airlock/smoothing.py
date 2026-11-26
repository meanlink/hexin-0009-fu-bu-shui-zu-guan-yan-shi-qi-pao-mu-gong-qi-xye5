"""Deterministic additive Holt-Winters for an hourly header budget."""
from math import floor, sqrt
from statistics import mean

from airlock.models import HORIZON, PERIOD

ALPHA = .34
BETA = .07
GAMMA = .25


def fit(values):
    initial = values[:PERIOD]
    next_day = values[PERIOD:2 * PERIOD]
    first_mean, next_mean = mean(initial), mean(next_day)
    level = next_mean
    slope = (next_mean - first_mean) / PERIOD
    season = [(a - first_mean + b - next_mean) / 2 for a, b in zip(initial, next_day)]
    errors = []
    for step, observed in enumerate(values[2 * PERIOD:], 2 * PERIOD):
        position = step % PERIOD
        previous = level
        expected = level + slope + season[position]
        errors.append((observed - expected) ** 2)
        level = ALPHA * (observed - season[position]) + (1 - ALPHA) * (level + slope)
        slope = BETA * (level - previous) + (1 - BETA) * slope
        season[position] = GAMMA * (observed - level) + (1 - GAMMA) * season[position]
    model = [
        max(0, min(700, floor(level + slope * offset + season[(len(values) + offset - 1) % PERIOD])))
        for offset in range(1, HORIZON + 1)
    ]
    return model, round(sqrt(mean(errors)), 2) if errors else None
