"""Simulação da declaração anual (DIRPF): modelo completo × simplificado."""
from __future__ import annotations

import datetime as dt

from ..money import ZERO, D, pct, q2
from .irpf import irpf_anual
from .rules import regra


def simular(ano: int, rendimentos_tributaveis, previdencia_oficial=0, dependentes: int = 0,
            despesas_saude=0, despesas_educacao_por_pessoa: list | None = None, pgbl=0,
            pensao=0, livro_caixa=0, imposto_retido=0, carne_leao_pago=0) -> dict:
    cfg = regra("irpf_anual", dt.date(ano, 12, 31))
    rt = D(rendimentos_tributaveis)
    educ = sum((min(D(e), D(cfg["limite_educacao"])) for e in (despesas_educacao_por_pessoa or [])), ZERO)
    pgbl_lim = min(D(pgbl), rt * pct(cfg["limite_pgbl_percentual"]))
    ded_comp = {
        "previdencia_oficial": q2(previdencia_oficial),
        "dependentes": q2(D(cfg["deducao_dependente"]) * dependentes),
        "saude": q2(despesas_saude),
        "educacao": q2(educ),
        "previdencia_privada_pgbl": q2(pgbl_lim),
        "pensao_alimenticia": q2(pensao),
        "livro_caixa": q2(min(D(livro_caixa), rt)),
    }
    total_comp = q2(sum(ded_comp.values(), ZERO))
    ir_comp = irpf_anual(rt - total_comp, rt, ano)

    desc_simpl = q2(min(rt * pct(cfg["desconto_simplificado_percentual"]), D(cfg["desconto_simplificado_limite"])))
    ir_simpl = irpf_anual(rt - desc_simpl, rt, ano)

    pago = q2(D(imposto_retido) + D(carne_leao_pago))

    def _saldo(imp):
        s = q2(imp - pago)
        return {"a_pagar": s if s > 0 else ZERO, "a_restituir": -s if s < 0 else ZERO}

    completo = {"deducoes": ded_comp, "total_deducoes": total_comp, "base": ir_comp.base,
                "imposto_devido": ir_comp.imposto, "memoria": ir_comp.memoria, **_saldo(ir_comp.imposto)}
    simplificado = {"desconto": desc_simpl, "base": ir_simpl.base, "imposto_devido": ir_simpl.imposto,
                    "memoria": ir_simpl.memoria, **_saldo(ir_simpl.imposto)}
    melhor = "completo" if ir_comp.imposto <= ir_simpl.imposto else "simplificado"
    return {"ano_calendario": ano, "imposto_pago_antecipado": pago, "completo": completo,
            "simplificado": simplificado, "recomendado": melhor, "observacao": cfg.get("observacao")}
