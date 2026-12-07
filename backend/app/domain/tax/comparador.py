"""Comparador anual de regimes: Simples Nacional (Anexo IV) × Lucro Presumido."""
from __future__ import annotations

import datetime as dt

from ..money import ZERO, D, q2
from .presumido import apurar_pis_cofins, apurar_trimestre, calcular_iss
from .prolabore import calcular_prolabore
from .simples import calcular_das


def comparar(ano: int, receita_mensal, prolabore_mensal, socios: int = 1, aliquota_iss=5,
             iss_fixo_por_profissional=None) -> dict:
    receita_mensal, prolabore_mensal = D(receita_mensal), D(prolabore_mensal)
    receita_anual = q2(receita_mensal * 12)
    pl = calcular_prolabore(prolabore_mensal, dt.date(ano, 1, 1))
    patronal_ano = q2(pl["inss_patronal"] * 12 * socios)

    das_ano = ZERO
    for m in range(1, 13):
        das_ano += calcular_das(receita_mensal, receita_anual, dt.date(ano, m, 1))["valor_das"]
    simples_total = q2(das_ano + patronal_ano)

    trimestres = sum((apurar_trimestre([receita_mensal] * 3, dt.date(ano, 3 * t, 1))["total"] for t in range(1, 5)), ZERO)
    pc = apurar_pis_cofins(receita_mensal, dt.date(ano, 1, 1))
    pis_cofins = q2((pc["pis"] + pc["cofins"]) * 12)
    iss = calcular_iss(receita_mensal, aliquota_iss, iss_fixo_por_profissional, socios)["valor"] * 12
    presumido_total = q2(trimestres + pis_cofins + iss + patronal_ano)

    def _carga(v):
        return q2(v / receita_anual * 100) if receita_anual else ZERO

    return {
        "ano": ano,
        "receita_anual": receita_anual,
        "simples": {"das": q2(das_ano), "inss_patronal": patronal_ano, "total": simples_total, "carga_percentual": _carga(simples_total)},
        "presumido": {"irpj_csll": q2(trimestres), "pis_cofins": pis_cofins, "iss": q2(iss),
                      "inss_patronal": patronal_ano, "total": presumido_total, "carga_percentual": _carga(presumido_total)},
        "recomendado": "simples" if simples_total <= presumido_total else "presumido",
        "economia_anual": q2(abs(simples_total - presumido_total)),
        "observacao": "Estimativa com receita constante. Não considera retenções, ISS fixo municipal específico nem mudanças de faixa ao longo do ano.",
    }
