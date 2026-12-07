"""Utilitários monetários. Todo valor financeiro do sistema é Decimal com 2 casas."""
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if x is None:
        return ZERO
    return Decimal(str(x))


def q2(x) -> Decimal:
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


def pct(x) -> Decimal:
    """Converte 4.5 (por cento) em Decimal('0.045')."""
    return D(x) / Decimal(100)
