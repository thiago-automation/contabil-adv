"""Simples Nacional - Anexo IV (advocacia)."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from ..money import ZERO, D, pct, q2
from .rules import regra

TRIBUTOS = ("IRPJ", "CSLL", "COFINS", "PIS", "ISS")


def rbt12(receitas_anteriores: list, receita_mes, meses_atividade_anteriores: int) -> tuple[Decimal, str]:
    """Receita bruta dos 12 meses anteriores, com a proporcionalização do art. 18 §2º da LC 123.

    ``receitas_anteriores``: receitas dos meses anteriores (até 12, mais recentes por último).
    ``meses_atividade_anteriores``: quantos meses a sociedade tinha antes da competência.
    """
    if meses_atividade_anteriores <= 0:
        v = q2(D(receita_mes) * 12)
        return v, f"Início de atividade: receita do mês × 12 = R$ {v}"
    ult = [D(x) for x in receitas_anteriores[-12:]]
    if meses_atividade_anteriores < 12:
        n = min(meses_atividade_anteriores, len(ult)) or 1
        media = sum(ult[-n:], ZERO) / n
        v = q2(media * 12)
        return v, f"Menos de 12 meses de atividade: média de {n} meses × 12 = R$ {v}"
    v = q2(sum(ult, ZERO))
    return v, f"Soma das receitas dos 12 meses anteriores = R$ {v}"


def calcular_das(receita_mes, rbt12_valor, data: dt.date, receita_com_iss_retido=0) -> dict:
    cfg = regra("simples_anexo_iv", data)
    receita = D(receita_mes)
    rbt = D(rbt12_valor)
    memoria: list[str] = []
    alertas: list[str] = []

    if rbt > D(cfg["limite_receita_anual"]):
        alertas.append("RBT12 acima de R$ 4,8 milhões: sociedade excluída do Simples Nacional.")
    faixa = next(f for f in cfg["faixas"] if rbt <= D(f["ate"]) or f is cfg["faixas"][-1])
    nominal, deducao = D(faixa["aliquota"]), D(faixa["deducao"])

    if rbt <= 0:
        efetiva = pct(nominal)
    else:
        efetiva = (rbt * pct(nominal) - deducao) / rbt
    memoria.append(
        f"Faixa {faixa['faixa']}: alíquota nominal {nominal}% e dedução R$ {deducao}. "
        f"Efetiva = (RBT12 × nominal − dedução) / RBT12 = {(efetiva * 100).quantize(Decimal('0.0001'))}%"
    )

    rep = {k: pct(v) for k, v in faixa["reparticao"].items()}
    efetivas = {k: efetiva * rep[k] for k in TRIBUTOS}
    teto_iss = pct(cfg["teto_iss_efetivo"])
    if efetivas["ISS"] > teto_iss:
        excesso = efetivas["ISS"] - teto_iss
        efetivas["ISS"] = teto_iss
        outros = [k for k in TRIBUTOS if k != "ISS"]
        soma = sum((rep[k] for k in outros), Decimal(0))
        for k in outros:
            efetivas[k] += excesso * rep[k] / soma
        memoria.append("ISS efetivo limitado a 5%; excedente redistribuído aos tributos federais.")
    if rbt > D(cfg["sublimite_iss"]):
        alertas.append("RBT12 acima do sublimite de R$ 3,6 milhões: ISS deve ser recolhido fora do DAS.")

    valores = {k: q2(receita * efetivas[k]) for k in TRIBUTOS}
    iss_ret = q2(D(receita_com_iss_retido) * efetivas["ISS"])
    if iss_ret:
        valores["ISS"] = q2(valores["ISS"] - iss_ret)
        memoria.append(f"ISS retido pelos tomadores (R$ {q2(receita_com_iss_retido)} de receita): − R$ {iss_ret} no DAS")
    total = q2(receita * efetiva - D(receita_com_iss_retido) * efetivas["ISS"])
    dif = total - sum(valores.values(), ZERO)
    if dif:  # ajuste de arredondamento no maior tributo
        maior = max(valores, key=lambda k: valores[k])
        valores[maior] = q2(valores[maior] + dif)
    memoria.append(f"DAS = receita do mês R$ {q2(receita)} × alíquota efetiva = R$ {total}")
    memoria.append("Atenção: no Anexo IV a CPP (INSS patronal 20% sobre pró-labore) é paga fora do DAS, via DCTFWeb.")

    return {
        "receita_mes": q2(receita),
        "rbt12": q2(rbt),
        "faixa": faixa["faixa"],
        "aliquota_nominal": nominal,
        "deducao": deducao,
        "aliquota_efetiva": (efetiva * 100).quantize(Decimal("0.0001")),
        "valor_das": total,
        "tributos": valores,
        "memoria": memoria,
        "alertas": alertas,
        "fonte_legal": cfg["_fonte_legal"],
    }


def lucro_presumido_isento(receita_bruta, irpj_pago, data: dt.date) -> Decimal:
    """Lucro distribuível isento sem escrituração completa (Res. CGSN 140/2018, art. 145)."""
    cfg = regra("simples_anexo_iv", data)
    return q2(max(ZERO, D(receita_bruta) * pct(cfg["presuncao_lucro_isento"]) - D(irpj_pago)))
