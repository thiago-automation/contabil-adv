"""Agenda de obrigações fiscais da sociedade e do sócio, com ajuste de dias úteis (feriados nacionais)."""
from __future__ import annotations

import datetime as dt
from functools import lru_cache


def _pascoa(ano: int) -> dt.date:
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(ano, mes, dia)


@lru_cache(maxsize=None)
def feriados_nacionais(ano: int) -> frozenset[dt.date]:
    fixos = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)]
    p = _pascoa(ano)
    moveis = [p - dt.timedelta(days=48), p - dt.timedelta(days=47), p - dt.timedelta(days=2), p + dt.timedelta(days=60)]
    return frozenset([dt.date(ano, m, d) for m, d in fixos] + moveis)


def dia_util(d: dt.date) -> bool:
    return d.weekday() < 5 and d not in feriados_nacionais(d.year)


def ajustar_dia_util(d: dt.date, regra: str = "antecipa") -> dt.date:
    passo = dt.timedelta(days=-1 if regra == "antecipa" else 1)
    while not dia_util(d):
        d += passo
    return d


def _ultimo_dia(ano, mes) -> dt.date:
    prox = dt.date(ano + (mes == 12), 1 if mes == 12 else mes + 1, 1)
    return prox - dt.timedelta(days=1)


def _enesimo_dia_util(ano, mes, n) -> dt.date:
    d = dt.date(ano, mes, 1)
    cont = 0
    while True:
        if dia_util(d):
            cont += 1
            if cont == n:
                return d
        d += dt.timedelta(days=1)


def _mes_seguinte(ano, mes, k=1):
    t = ano * 12 + (mes - 1) + k
    return t // 12, t % 12 + 1


def gerar_agenda(ano: int, regime: str, dia_iss: int = 10, dia_anuidade_oab: tuple[int, int] = (1, 31)) -> list[dict]:
    """Gera as obrigações com vencimento no ano informado. Datas de referência — confirmar na legislação vigente."""
    ev: list[dict] = []

    def add(data, nome, tipo, comp=None, descricao=""):
        if data.year == ano:
            ev.append({"data": data.isoformat(), "obrigacao": nome, "tipo": tipo, "competencia": comp, "descricao": descricao})

    for ano_c, mes_c in [(ano - 1, 12)] + [(ano, m) for m in range(1, 12)]:
        a, m = _mes_seguinte(ano_c, mes_c)
        comp = f"{mes_c:02d}/{ano_c}"
        add(ajustar_dia_util(dt.date(a, m, 15), "antecipa"), "eSocial (S-1200/S-1210/S-1299) e DCTFWeb", "acessoria", comp, "Pró-labore do mês")
        add(ajustar_dia_util(dt.date(a, m, 20), "antecipa"), "DARF INSS (DCTFWeb) — segurado 11% + patronal 20%", "pagamento", comp)
        add(ajustar_dia_util(dt.date(a, m, 20), "antecipa"), "IRRF sobre pró-labore/dividendos (DARF 0561/código específico)", "pagamento", comp)
        add(ajustar_dia_util(_ultimo_dia(a, m), "antecipa"), "Carnê-Leão do sócio (DARF 0190), se houver rendimentos de PF", "pagamento", comp)
        add(ajustar_dia_util(dt.date(a, m, 15), "antecipa"), "EFD-Reinf (se houver retenções/pagamentos a PJ)", "acessoria", comp)
        if regime == "simples":
            add(ajustar_dia_util(dt.date(a, m, 20), "posterga"), "PGDAS-D e DAS (Simples Nacional)", "pagamento", comp)
        else:
            add(ajustar_dia_util(dt.date(a, m, 25), "antecipa"), "PIS (8109) e COFINS (2172)", "pagamento", comp)
            add(ajustar_dia_util(dt.date(a, m, min(dia_iss, 28)), "posterga"), "ISS municipal", "pagamento", comp)
            a2, m2 = _mes_seguinte(ano_c, mes_c, 2)
            add(_enesimo_dia_util(a2, m2, 15), "DCTF mensal", "acessoria", comp)
            add(_enesimo_dia_util(a2, m2, 10), "EFD-Contribuições", "acessoria", comp)
            if mes_c in (3, 6, 9, 12):
                add(ajustar_dia_util(_ultimo_dia(a, m), "antecipa"), "IRPJ (2089) e CSLL (2372) trimestrais", "pagamento", f"T{mes_c // 3}/{ano_c}")

    if regime == "simples":
        add(ajustar_dia_util(dt.date(ano, 3, 31), "antecipa"), "DEFIS (ano anterior)", "acessoria", str(ano - 1))
    else:
        add(ajustar_dia_util(_ultimo_dia(ano, 6), "antecipa"), "ECD (ano anterior)", "acessoria", str(ano - 1))
        add(ajustar_dia_util(_ultimo_dia(ano, 7), "antecipa"), "ECF (ano anterior)", "acessoria", str(ano - 1))
    add(ajustar_dia_util(_ultimo_dia(ano, 5), "antecipa"), "DIRPF do sócio (ano anterior)", "acessoria", str(ano - 1))
    mes_oab, dia_oab = dia_anuidade_oab
    add(ajustar_dia_util(dt.date(ano, mes_oab, dia_oab), "antecipa"), "Anuidade OAB (cota única)", "pagamento", str(ano))
    ev.sort(key=lambda e: e["data"])
    return ev
