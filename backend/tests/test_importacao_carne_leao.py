import datetime as dt
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.domain.importers.classificador import Regra, classificar, hash_transacao
from app.domain.importers.csv_extrato import PRESETS, MapeamentoCSV, parse_csv
from app.domain.importers.ofx import parse_ofx
from app.domain.ledger import LancamentoInvalido, validar_partidas
from app.domain.obrigacoes import ajustar_dia_util, feriados_nacionais, gerar_agenda
from app.domain.tax import carne_leao as CL

FIX = Path(__file__).parent / "fixtures"


def test_ofx_sgml():
    t = parse_ofx((FIX / "extrato.ofx").read_bytes())
    assert len(t) == 3
    assert t[0].valor == D("5000.00") and t[0].data == dt.date(2026, 3, 2)
    assert t[1].valor == D("-1500.00")
    assert "ALUGUEL" in t[1].descricao
    assert t[2].id_externo == "3"


def test_csv_nubank():
    raw = "Data,Valor,Identificador,Descrição\n02/03/2026,5000.00,abc,Transferência recebida - CLIENTE X\n05/03/2026,-89.90,def,Pagamento OAB\n".encode()
    t = parse_csv(raw, PRESETS["nubank"])
    assert [x.valor for x in t] == [D("5000.00"), D("-89.90")]


def test_csv_debito_credito_separados():
    raw = "Data;Histórico;Crédito;Débito\n01/04/2026;TED;1.234,56;\n02/04/2026;Tarifa;;12,90\n".encode("cp1252")
    m = MapeamentoCSV("Data", "Histórico", coluna_credito="Crédito", coluna_debito="Débito")
    t = parse_csv(raw, m)
    assert [x.valor for x in t] == [D("1234.56"), D("-12.90")]


def test_classificador_e_hash():
    regras = [Regra(1, "tarifa", 10, "saida"), Regra(2, "re:PIX.*CLIENTE", 20, "entrada", prioridade=5)]
    assert classificar("TARIFA PACOTE", D("-10"), regras).conta_id == 10
    assert classificar("Tarifa estornada", D("10"), regras) is None
    assert classificar("PIX RECEBIDO CLIENTE ABC", D("100"), regras).conta_id == 20
    assert hash_transacao(1, "2026-01-01", 1, "a", "X") == hash_transacao(1, "2026-02-01", 2, "b", "X")


def test_partidas_dobradas():
    validar_partidas([{"conta_id": 1, "debito": 10}, {"conta_id": 2, "credito": 10}])
    with pytest.raises(LancamentoInvalido):
        validar_partidas([{"conta_id": 1, "debito": 10}, {"conta_id": 2, "credito": 9}])
    with pytest.raises(LancamentoInvalido):
        validar_partidas([{"conta_id": 1, "debito": 10, "credito": 10}, {"conta_id": 2, "credito": 0}])


def test_feriados_e_dia_util():
    assert dt.date(2026, 4, 3) in feriados_nacionais(2026)  # Sexta-feira Santa 2026
    assert dt.date(2026, 2, 17) in feriados_nacionais(2026)  # Carnaval
    assert ajustar_dia_util(dt.date(2026, 2, 21), "posterga") == dt.date(2026, 2, 23)


def test_agenda_simples():
    ev = gerar_agenda(2026, "simples")
    nomes = {e["obrigacao"] for e in ev}
    assert "PGDAS-D e DAS (Simples Nacional)" in nomes and "DEFIS (ano anterior)" in nomes
    assert all(e["data"].startswith("2026") for e in ev)


# ----------------------------------------------------------------- Carnê-Leão (leiaute oficial RFB)
def test_linha_rendimento_pf():
    r = CL.Rendimento(dt.date(2026, 3, 10), "trabalho_nao_assalariado", D("1500"), "PF", "Honorários; consulta",
                      "123.456.789-09", "98765432100")
    assert CL.linha_rendimento(r, "241") == "10/03/2026;R01.001.001;241;1500,00;;Honorários consulta;PF;12345678909;98765432100"


def test_linha_rendimento_pf_sem_beneficiario():
    r = CL.Rendimento(dt.date(2026, 3, 10), "trabalho_nao_assalariado", D("1500"), "PF", "x", "12345678909")
    assert CL.linha_rendimento(r, "241").endswith(";PF;12345678909;;S")


def test_linha_rendimento_pj_com_irrf_e_aluguel():
    r = CL.Rendimento(dt.date(2026, 3, 10), "trabalho_nao_assalariado", D("1000"), "PJ", "Parecer", cnpj="12.345.678/0001-90", irrf=D("15"))
    assert CL.linha_rendimento(r, "241") == "10/03/2026;R01.001.001;241;1000,00;;Parecer;PJ;;;;12345678000190;S;15,00"
    a = CL.Rendimento(dt.date(2026, 3, 5), "aluguel", D("2000"), "PF", "Aluguel sala", deducao=D("150"))
    assert CL.linha_rendimento(a, "") == "05/03/2026;R01.003.001;;2000,00;150,00;Aluguel sala;PF"


def test_linha_pagamento():
    assert CL.linha_pagamento(CL.Pagamento(dt.date(2026, 1, 31), "P10.01.00004", D("1100"), "Anuidade OAB")) == \
        "31/01/2026;P10.01.00004;1100,00;Anuidade OAB"
    assert CL.linha_pagamento(CL.Pagamento(dt.date(2026, 2, 15), "P20.01.00001", D("178.31"), "GPS", "01/2026")) == \
        "15/02/2026;P20.01.00001;178,31;GPS;;;01/2026"


def test_exige_codigo_ocupacao():
    r = CL.Rendimento(dt.date(2026, 3, 10), "trabalho_nao_assalariado", D("1"), "EX")
    with pytest.raises(ValueError):
        CL.linha_rendimento(r, "")


def test_calculo_carne_leao_livro_caixa():
    rend = [CL.Rendimento(dt.date(2026, 3, 1), "trabalho_nao_assalariado", D("10000"), "PF")]
    pags = [CL.Pagamento(dt.date(2026, 3, 1), "P10.01.00002", D("3000"))]
    r = CL.calcular_mes(rend, pags, dt.date(2026, 3, 1))
    assert r["livro_caixa_deduzido"] == D("3000.00")
    assert r["base_calculo"] == D("7000.00")
    assert r["imposto"] == D("1016.27")  # 7000×27,5% − 908,73 = 1016,27 (sem redução: renda > 7.350)
    assert r["vencimento"] == "2026-04-30"


def test_exportar_csv_latin1():
    arqs = CL.exportar_csv(["a;ção"] * 1001)
    assert len(arqs) == 2
    assert "ção".encode("latin-1") in arqs[0]
