"""Explicit numeric parsing and reported-precision comparison."""

from decimal import Decimal, InvalidOperation

import numpy as np


def finite_number(value, label="value"):
    if isinstance(value, (bool, np.bool_)):
        raise TypeError(f"{label} cannot be boolean")
    try:
        result = float(str(value).strip())
    except (ValueError, TypeError):
        raise ValueError(
            f"{label} must be a single finite number; composite text is unsupported"
        ) from None
    if not np.isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def compare_reported(computed, reported, *, decimals=2, operator="="):
    """Equality accepts half the last declared decimal place plus float roundoff.

    Inequalities use their exact declared boundary. Decimal precision is explicit,
    including for XLSX values whose display formatting is not used.
    """
    computed = finite_number(computed, "computed")
    value = finite_number(reported, "reported")
    try:
        d = Decimal(str(decimals))
    except InvalidOperation:
        raise ValueError("decimals must be an integer 0..12") from None
    if not d.is_finite() or d != int(d) or not 0 <= d <= 12:
        raise ValueError("decimals must be an integer 0..12")
    half = 0.5 * 10 ** (-int(d))
    if operator == "=":
        match = abs(computed - value) <= half + 8 * np.finfo(float).eps * max(
            1, abs(computed), abs(value)
        )
    elif operator == "<":
        match = computed < value
    elif operator == "<=":
        match = computed <= value
    elif operator == ">":
        match = computed > value
    elif operator == ">=":
        match = computed >= value
    else:
        raise ValueError("operator must be =, <, <=, > or >=")
    return {
        "matches": bool(match),
        "reported_number": value,
        "operator": operator,
        "decimals": int(d),
        "rounding_half_width": half if operator == "=" else 0.0,
    }
