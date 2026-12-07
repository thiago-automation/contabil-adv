"""Pró-labore do sócio: INSS (11% até o teto), IRRF e cota patronal (20%)."""
from __future__ import annotations

import datetime as dt

from ..money import ZERO, D, pct, q2
from .irpf import irpf_mensal
from .rules import regra


def calcular_prolabore(bruto, data: dt.date, dependentes: int = 0, pensao_alimenticia=0) -> dict:
    inss_cfg = regra("inss", data)
    ir_cfg = regra("irpf_mensal", data)
    bruto = D(bruto)
    alertas = []
    if bruto < D(inss_cfg["salario_minimo"]):
        alertas.append(f"Pró-labore abaixo do salário mínimo (R$ {inss_cfg['salario_minimo']}): a contribuição mínima do INSS incide sobre o mínimo.")
    base_inss = min(max(bruto, D(inss_cfg["salario_minimo"])) if bruto > 0 else ZERO, D(inss_cfg["teto"]))
    inss = q2(base_inss * pct(inss_cfg["aliquota_segurado"]))
    patronal = q2(bruto * pct(inss_cfg["aliquota_patronal"]))

    deducoes_legais = q2(inss + D(ir_cfg["deducao_dependente"]) * dependentes + D(pensao_alimenticia))
    simplificado = D(ir_cfg["desconto_simplificado"])
    usa_simplificado = simplificado > deducoes_legais
    deducao = simplificado if usa_simplificado else deducoes_legais
    base_ir = q2(max(ZERO, bruto - deducao))
    ir = irpf_mensal(base_ir, bruto, data)

    liquido = q2(bruto - inss - ir.imposto)
    memoria = [
        f"INSS segurado {inss_cfg['aliquota_segurado']}% sobre R$ {q2(base_inss)} (teto R$ {inss_cfg['teto']}) = R$ {inss}",
        f"Dedução IRRF: {'desconto simplificado' if usa_simplificado else 'deduções legais (INSS + dependentes + pensão)'} = R$ {q2(deducao)}",
        *ir.memoria,
        f"INSS patronal (CPP) {inss_cfg['aliquota_patronal']}% = R$ {patronal} — recolhido pela sociedade via DCTFWeb",
    ]
    return {
        "bruto": q2(bruto),
        "inss_segurado": inss,
        "base_irrf": base_ir,
        "irrf": ir.imposto,
        "reducao_lei_15270": ir.reducao,
        "liquido": liquido,
        "inss_patronal": patronal,
        "custo_total": q2(bruto + patronal),
        "usa_desconto_simplificado": usa_simplificado,
        "memoria": memoria,
        "alertas": alertas,
    }
