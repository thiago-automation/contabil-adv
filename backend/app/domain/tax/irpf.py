"""Cálculo do IRPF pela tabela progressiva (mensal e anual) com a redução da Lei 15.270/2025."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from ..money import ZERO, D, pct, q2
from .rules import RegraNaoEncontrada, regra


@dataclass
class ResultadoIR:
    base: object
    aliquota: object
    imposto_tabela: object
    reducao: object
    imposto: object
    memoria: list[str] = field(default_factory=list)


def _tabela(faixas, base):
    base = D(base)
    for f in faixas:
        if f["ate"] is None or base <= D(f["ate"]):
            return D(f["aliquota"]), D(f["deducao"])
    raise ValueError("tabela sem faixa final")


def _reducao(cfg, rendimentos, imposto):
    """Redução da Lei 15.270/2025: zera até o limite de isenção e decresce linearmente até o teto da faixa gradual."""
    r = D(rendimentos)
    if r <= D(cfg["isencao_ate"]):
        red = min(D(cfg["reducao_maxima"]), imposto)
    elif r <= D(cfg["faixa_gradual_ate"]):
        red = D(cfg["gradual_constante"]) - D(cfg["gradual_coeficiente"]) * r
        red = max(ZERO, min(red, imposto))
    else:
        red = ZERO
    return q2(red)


def irpf_mensal(base_calculo, rendimentos_tributaveis, data: dt.date) -> ResultadoIR:
    """``base_calculo`` já com deduções; ``rendimentos_tributaveis`` (bruto) define a redução da Lei 15.270."""
    tab = regra("irpf_mensal", data)
    base = q2(max(ZERO, D(base_calculo)))
    aliq, ded = _tabela(tab["faixas"], base)
    imposto = q2(max(ZERO, base * pct(aliq) - ded))
    mem = [f"Base de cálculo R$ {base} → alíquota {aliq}% − parcela a deduzir R$ {ded} = R$ {imposto}"]
    red = ZERO
    try:
        cfg = regra("reducao_irpf", data)["mensal"]
        red = _reducao(cfg, rendimentos_tributaveis, imposto)
        if red:
            mem.append(f"Redução Lei 15.270/2025 (rendimentos R$ {q2(rendimentos_tributaveis)}): − R$ {red}")
    except RegraNaoEncontrada:
        pass
    return ResultadoIR(base, aliq, imposto, red, q2(imposto - red), mem)


def irpf_anual(base_calculo, rendimentos_tributaveis, ano: int) -> ResultadoIR:
    data = dt.date(ano, 12, 31)
    tab = regra("irpf_anual", data)
    base = q2(max(ZERO, D(base_calculo)))
    aliq, ded = _tabela(tab["faixas"], base)
    imposto = q2(max(ZERO, base * pct(aliq) - ded))
    mem = [f"Base anual R$ {base} → alíquota {aliq}% − dedução R$ {ded} = R$ {imposto}"]
    red = ZERO
    try:
        cfg = regra("reducao_irpf", data)["anual"]
        red = _reducao(cfg, rendimentos_tributaveis, imposto)
        if red:
            mem.append(f"Redução anual Lei 15.270/2025: − R$ {red}")
    except RegraNaoEncontrada:
        pass
    return ResultadoIR(base, aliq, imposto, red, q2(imposto - red), mem)
