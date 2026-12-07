"""Distribuição de lucros: IRRF de 10% (Lei 15.270/2025) e limites de isenção sem escrituração."""
from __future__ import annotations

import datetime as dt

from ..money import ZERO, D, pct, q2
from .rules import regra


def irrf_dividendos_mes(pagamentos_mes_sujeitos: list, data: dt.date) -> dict:
    """``pagamentos_mes_sujeitos``: valores pagos no mês pela mesma PJ ao mesmo sócio, excluídos os
    lucros de transição (apurados até 2025 e aprovados até 31/12/2025)."""
    cfg = regra("dividendos", data)
    total = q2(sum((D(v) for v in pagamentos_mes_sujeitos), ZERO))
    limite = cfg.get("limite_mensal_isento")
    if limite is None or total <= D(limite):
        return {"total_mes": total, "irrf": ZERO, "excedeu_limite": False,
                "memoria": [f"Total do mês R$ {total} dentro do limite — sem retenção."]}
    irrf = q2(total * pct(cfg["aliquota_irrf"]))
    return {
        "total_mes": total,
        "irrf": irrf,
        "excedeu_limite": True,
        "memoria": [f"Total do mês R$ {total} > R$ {q2(limite)}: IRRF {cfg['aliquota_irrf']}% sobre o total = R$ {irrf}"],
    }


def irpfm_estimado(renda_total_anual, ir_pago_tabela, irrf_dividendos, ano: int) -> dict:
    """Estimativa do IRPF Mínimo (Lei 15.270/2025). Simplificada: sem redutor da PJ e sem todas as exclusões."""
    cfg = regra("irpfm", dt.date(ano, 12, 31))
    renda = D(renda_total_anual)
    minimo = D(cfg["renda_minima"])
    if renda <= minimo:
        return {"aplica": False, "aliquota": ZERO, "imposto_minimo": ZERO, "complemento": ZERO,
                "memoria": [f"Renda anual R$ {q2(renda)} ≤ R$ {q2(minimo)}: IRPFM não se aplica."]}
    teto = D(cfg["renda_aliquota_maxima"])
    aliq_max = D(cfg["aliquota_maxima"])
    aliq = aliq_max if renda >= teto else (renda - minimo) / (teto - minimo) * aliq_max
    devido = q2(renda * pct(aliq))
    complemento = q2(max(ZERO, devido - D(ir_pago_tabela) - D(irrf_dividendos)))
    return {
        "aplica": True,
        "aliquota": q2(aliq),
        "imposto_minimo": devido,
        "complemento": complemento,
        "memoria": [
            f"Alíquota IRPFM = {q2(aliq)}% sobre renda R$ {q2(renda)} = R$ {devido}",
            f"(−) IR da tabela R$ {q2(ir_pago_tabela)} (−) IRRF dividendos R$ {q2(irrf_dividendos)} = complemento R$ {complemento}",
            cfg["observacao"],
        ],
    }
