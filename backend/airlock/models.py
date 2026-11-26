from enum import StrEnum

PERIOD = 24
HORIZON = 24
MIN_READINGS = 2 * PERIOD
MAX_READINGS = 14 * PERIOD


class DispatchState(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CANCELED = "canceled"


class BudgetState(StrEnum):
    AVAILABLE = "available"
    EXHAUSTED = "exhausted"
