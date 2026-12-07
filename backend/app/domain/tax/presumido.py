"""Lucro Presumido - IRPJ/CSLL trimestrais, PIS/COFINS mensais, ISS."""
from __future__ import annotations

import datetime as dt

from ..money import ZERO, D, pct, q2
from .rules import regra


def apurar_trimestre(receitas_meses: list, data: dt.date, irrf_retido=0, csll_retida=0) -> dict:
    cfg = regra("presumido", data)
    receita = q2(sum((D(r) for r in receitas_meses), ZERO))
    meses = len(receitas_meses) or 3
    base_irpj = q2(receita * pct(cfg["presuncao_irpj"]))
    base_csll = q2(receita * pct(cfg["presuncao_csll"]))
    irpj = q2(base_irpj * pct(cfg["aliquota_irpj"]))
    limite_adic = q2(D(cfg["limite_adicional_mensal"]) * meses)
    adicional = q2(max(ZERO, base_irpj - limite_adic) * pct(cfg["adicional_irpj"]))
    csll = q2(base_csll * pct(cfg["aliquota_csll"]))
    irpj_devido = q2(max(ZERO, irpj + adicional - D(irrf_retido)))
    csll_devida = q2(max(ZERO, csll - D(csll_retida)))
    memoria = [
        f"Receita bruta do trimestre R$ {receita}",
        f"Base IRPJ = {cfg['presuncao_irpj']}% = R$ {base_irpj}; IRPJ 15% = R$ {irpj}",
        f"Adicional 10% sobre base acima de R$ {limite_adic} = R$ {adicional}",
        f"Base CSLL = {cfg['presuncao_csll']}% = R$ {base_csll}; CSLL 9% = R$ {csll}",
    ]
    if D(irrf_retido) or D(csll_retida):
        memoria.append(f"Compensação de retenções: IRRF R$ {q2(irrf_retido)}, CSLL R$ {q2(csll_retida)}")
    return {
        "receita_trimestre": receita,
        "base_irpj": base_irpj,
        "irpj": irpj,
        "adicional_irpj": adicional,
        "irpj_devido": irpj_devido,
        "base_csll": base_csll,
        "csll": csll,
        "csll_devida": csll_devida,
        "total": q2(irpj_devido + csll_devida),
        "memoria": memoria,
        "fonte_legal": cfg["_fonte_legal"],
    }


def apurar_pis_cofins(receita_mes, data: dt.date, pis_retido=0, cofins_retida=0) -> dict:
    cfg = regra("presumido", data)
    r = D(receita_mes)
    pis = q2(r * pct(cfg["aliquota_pis"]))
    cofins = q2(r * pct(cfg["aliquota_cofins"]))
    return {
        "receita_mes": q2(r),
        "pis": pis,
        "cofins": cofins,
        "pis_devido": q2(max(ZERO, pis - D(pis_retido))),
        "cofins_devida": q2(max(ZERO, cofins - D(cofins_retida))),
        "memoria": [f"PIS {cfg['aliquota_pis']}% = R$ {pis}; COFINS {cfg['aliquota_cofins']}% = R$ {cofins} (regime cumulativo)"],
    }


def calcular_iss(receita_mes, aliquota_municipal=None, iss_fixo_por_profissional=None, profissionais=1, iss_retido=0) -> dict:
    """ISS: alíquota sobre a receita ou ISS fixo por profissional habilitado (DL 406/68, art. 9º §3º)."""
    if iss_fixo_por_profissional:
        v = q2(D(iss_fixo_por_profissional) * int(profissionais))
        return {"modalidade": "fixo", "valor": v, "memoria": [f"ISS fixo: R$ {q2(iss_fixo_por_profissional)} × {profissionais} profissional(is)"]}
    aliq = D(aliquota_municipal or 0)
    v = q2(max(ZERO, D(receita_mes) * pct(aliq) - D(iss_retido)))
    return {"modalidade": "aliquota", "valor": v, "memoria": [f"ISS {aliq}% sobre R$ {q2(receita_mes)} − retido R$ {q2(iss_retido)}"]}


def lucro_presumido_isento(receita_bruta, irpj, csll, pis, cofins, data: dt.date):
    """Lucro distribuível isento sem escrituração completa (IN RFB 1.700/2017, art. 238 §2º)."""
    cfg = regra("presumido", data)
    base = D(receita_bruta) * pct(cfg["presuncao_irpj"])
    return q2(max(ZERO, base - D(irpj) - D(csll) - D(pis) - D(cofins)))
