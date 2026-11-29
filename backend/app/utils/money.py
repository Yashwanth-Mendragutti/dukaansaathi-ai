import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


UNIT_CONVERSIONS: dict[tuple[str, str], int] = {
    ("gram", "gram"): 1,
    ("gram", "g"): 1,
    ("gram", "kg"): 1000,
    ("gram", "kilogram"): 1000,
    ("gram", "kilo"): 1000,
    ("millilitre", "millilitre"): 1,
    ("millilitre", "ml"): 1,
    ("millilitre", "litre"): 1000,
    ("millilitre", "liter"): 1000,
    ("millilitre", "l"): 1000,
    ("piece", "piece"): 1,
    ("piece", "pcs"): 1,
    ("piece", "packet"): 1,
    ("piece", "packets"): 1,
}


def convert_to_base_units(quantity: int | float | Decimal, unit: str | None, base_unit: str) -> int | None:
    """
    Convert a quantity in a given unit to integer base units.
    Returns None if the unit is unsupported for the product's base_unit or non-integer result.
    """
    if unit is None:
        unit_norm = base_unit
    else:
        unit_norm = unit.strip().lower()

    factor = UNIT_CONVERSIONS.get((base_unit, unit_norm))
    if factor is None:
        return None

    dec_qty = Decimal(str(quantity)) * Decimal(factor)
    if dec_qty != dec_qty.to_integral_value():
        return None
    return int(dec_qty)


def calculate_line_total_paise(
    quantity_base: int,
    unit_price_paise: int,
    pricing_unit_quantity_base: int,
) -> int:
    """
    Calculate line total in integer paise using Decimal ROUND_HALF_UP:
    quantity_base * unit_price_paise / pricing_unit_quantity_base
    """
    if pricing_unit_quantity_base <= 0:
        raise ValueError("pricing_unit_quantity_base must be positive")
    numerator = Decimal(quantity_base) * Decimal(unit_price_paise)
    denominator = Decimal(pricing_unit_quantity_base)
    result = (numerator / denominator).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(result)


def canonical_hash(payload: Any) -> str:
    """Compute a deterministic SHA-256 hash of a JSON-serializable payload."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
