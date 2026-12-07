"""Regras do razão de partidas dobradas."""
from __future__ import annotations

from ..domain.money import ZERO, D, q2


class LancamentoInvalido(ValueError):
    pass


def validar_partidas(partidas: list[dict]) -> None:
    """Cada partida tem ``conta_id`` e exatamente um de ``debito``/``credito`` > 0; total de débitos = créditos."""
    if len(partidas) < 2:
        raise LancamentoInvalido("Um lançamento precisa de pelo menos duas partidas.")
    td = tc = ZERO
    for p in partidas:
        d, c = q2(p.get("debito") or 0), q2(p.get("credito") or 0)
        if d < 0 or c < 0 or (d > 0) == (c > 0):
            raise LancamentoInvalido("Cada partida deve ter valor positivo em débito OU em crédito.")
        td += d
        tc += c
    if td != tc:
        raise LancamentoInvalido(f"Lançamento desbalanceado: débitos R$ {td} ≠ créditos R$ {tc}.")


def saldo(natureza: str, debitos, creditos):
    """Saldo positivo na natureza da conta (devedora: D − C; credora: C − D)."""
    d, c = D(debitos), D(creditos)
    return q2(d - c if natureza == "D" else c - d)
