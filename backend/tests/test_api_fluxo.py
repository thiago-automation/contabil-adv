"""Fluxo completo: setup → cadastros → receitas/despesas → extrato → DAS → pró-labore → lucros → relatórios → DIRPF."""
from decimal import Decimal as D
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        r = client.post("/api/auth/setup", json={"nome": "Adv", "email": "adv@example.com", "senha": "senha-forte-123"})
        assert r.status_code == 200, r.text
        client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield client


def conta(c, chave):
    return next(x for x in c.get("/api/contas").json() if x["chave"] == chave)["id"]


def test_sem_token_bloqueia():
    with TestClient(app) as anon:
        assert anon.get("/api/contas").status_code == 401


def test_fluxo_mensal(c):
    assert c.put("/api/sociedade", json={"razao_social": "Silva Sociedade Individual de Advocacia", "cnpj": "12.345.678/0001-90",
                                         "regime": "simples", "inicio_atividade": "2025-01-01", "capital_social": 10000}).status_code == 200
    socio = c.post("/api/socios", json={"nome": "Fulano Silva", "cpf": "123.456.789-09", "prolabore_mensal": 5000,
                                        "codigo_ocupacao_carne_leao": "241"}).json()
    cli = c.post("/api/clientes", json={"nome": "Empresa Alfa", "tipo": "PJ"}).json()
    banco = c.post("/api/contas-bancarias", json={"banco": "Itaú", "agencia": "0001", "numero": "12345-6"}).json()
    assert banco["conta_contabil_codigo"] == "1.1.1.01"

    # histórico de receita 2025 (antes do sistema): 20 mil/mês
    for m in range(1, 13):
        c.put("/api/receitas-historicas", json={"competencia": f"2025-{m:02d}", "valor": 20000})

    # capital integralizado
    r = c.post("/api/lancamentos", json={"data": "2026-03-01", "historico": "Integralização de capital", "partidas": [
        {"conta_id": banco["conta_contabil_id"], "debito": 10000}, {"conta_id": conta(c, "capital"), "credito": 10000}]})
    assert r.status_code == 201, r.text

    # receita com retenção de ISS
    r = c.post("/api/lancamentos/simples", json={"tipo": "receita", "data": "2026-03-10", "valor": 30000,
                                                  "conta_id": conta(c, "rec_contratuais"), "conta_bancaria_id": banco["id"],
                                                  "historico": "Honorários março", "cliente_id": cli["id"], "iss_retido": 600})
    assert r.status_code == 201, r.text

    # lançamento desbalanceado é recusado
    r = c.post("/api/lancamentos", json={"data": "2026-03-01", "historico": "x", "partidas": [
        {"conta_id": banco["conta_contabil_id"], "debito": 10}, {"conta_id": conta(c, "capital"), "credito": 9}]})
    assert r.status_code == 422

    # importação OFX + conciliação + deduplicação
    with open(FIX / "extrato.ofx", "rb") as f:
        r = c.post("/api/importacao/extrato", data={"conta_bancaria_id": banco["id"]}, files={"arquivo": ("extrato.ofx", f)})
    assert r.json() == {"lidas": 3, "novas": 3, "duplicadas": 0}
    with open(FIX / "extrato.ofx", "rb") as f:
        assert c.post("/api/importacao/extrato", data={"conta_bancaria_id": banco["id"]},
                      files={"arquivo": ("extrato.ofx", f)}).json()["duplicadas"] == 3
    pend = c.get("/api/importacao/transacoes").json()
    tarifa = next(t for t in pend if "TARIFA" in t["descricao"])
    assert tarifa["conta_sugerida_id"] == conta(c, "desp_tarifas")
    for t in pend:
        cid = t["conta_sugerida_id"] or (conta(c, "rec_contratuais") if D(str(t["valor"])) > 0 else conta(c, "desp_outras"))
        assert c.post(f"/api/importacao/transacoes/{t['id']}/conciliar", json={"conta_id": cid}).status_code == 200
    assert c.get("/api/importacao/transacoes").json() == []

    # DAS de março: receita bruta 35 mil; RBT12 = 12 × 20 mil (jan/fev 2026 sem receita no sistema → 0)
    das = c.get("/api/fiscal/simples/das/2026-03?salvar=true").json()
    assert D(str(das["receita_mes"])) == D("35000.00")
    assert das["faixa"] == 2
    assert D(str(das["iss_retido_compensado"])) > 0
    ap_id = das["apuracao_id"]
    assert c.post(f"/api/fiscal/apuracoes/{ap_id}/pagar", json={"data": "2026-04-20", "conta_bancaria_id": banco["id"]}).status_code == 200

    # pró-labore
    pl = c.post("/api/fiscal/prolabore", json={"socio_id": socio["id"], "competencia": "2026-03",
                                               "data_pagamento": "2026-03-31", "conta_bancaria_id": banco["id"]})
    assert pl.status_code == 201, pl.text
    assert D(str(pl.json()["irrf"])) == 0  # isenção até 5 mil (Lei 15.270)

    # lucros: 60 mil no mês → IRRF 10% sobre o total
    lim = c.get("/api/fiscal/lucros/limite/2026").json()
    assert D(str(lim["saldo_contabil_disponivel"])) > 0
    d = c.post("/api/fiscal/lucros", json={"socio_id": socio["id"], "data": "2026-03-31", "valor": 20000,
                                           "ano_apuracao": 2026, "conta_bancaria_id": banco["id"]}).json()
    assert D(str(d["irrf"])) == 0
    d2 = c.post("/api/fiscal/lucros", json={"socio_id": socio["id"], "data": "2026-03-31", "valor": 40000,
                                            "ano_apuracao": 2026, "conta_bancaria_id": banco["id"]}).json()
    assert D(str(d2["irrf"])) == D("6000.00")
    assert d2["alertas"]  # acima do lucro disponível

    # balanço fecha
    bal = c.get("/api/relatorios/balanco?data=2026-12-31").json()
    assert bal["fecha"] is True
    dre = c.get("/api/relatorios/dre?inicio=2026-03-01&fim=2026-03-31").json()
    assert D(str(dre["total_receitas"])) == D("35000.00")
    assert c.get("/api/relatorios/exportar/dre.xlsx?inicio=2026-01-01&fim=2026-12-31").status_code == 200
    lc = c.get("/api/relatorios/livro-caixa?inicio=2026-01-01&fim=2026-12-31").json()
    assert lc["movimentos"]

    # período fechado bloqueia alterações
    c.post("/api/periodos-fechados/2026-03")
    r = c.post("/api/lancamentos/simples", json={"tipo": "despesa", "data": "2026-03-15", "valor": 10, "conta_id": conta(c, "desp_outras"),
                                                  "conta_bancaria_id": banco["id"], "historico": "x"})
    assert r.status_code == 409
    c.delete("/api/periodos-fechados/2026-03")

    # Carnê-Leão: rendimento PF fora da sociedade + exportação
    assert c.post("/api/pf/rendimentos", json={"socio_id": socio["id"], "data": "2026-03-15", "tipo": "trabalho_nao_assalariado",
                                               "valor": 3000, "recebido_de": "PF", "historico": "Consulta avulsa",
                                               "cpf_titular": "98765432100"}).status_code == 201
    assert c.post("/api/pf/pagamentos", json={"socio_id": socio["id"], "data": "2026-03-20", "codigo": "P10.01.00004",
                                              "valor": 1000, "historico": "Anuidade OAB"}).status_code == 201
    meses = c.get(f"/api/pf/carne-leao/{socio['id']}/2026").json()
    assert D(str(meses[2]["rendimentos_tributaveis"])) == D("3000.00")
    exp = c.get(f"/api/pf/carne-leao-exportar/{socio['id']}?tipo=rendimentos&inicio=2026-01-01&fim=2026-12-31")
    assert exp.status_code == 200
    assert exp.content.decode("latin-1") == "15/03/2026;R01.001.001;241;3000,00;;Consulta avulsa;PF;98765432100;;S"

    # dossiê DIRPF
    dos = c.get(f"/api/pf/dirpf/{socio['id']}/2026").json()
    fichas = dos["fichas"]
    assert D(str(fichas["rendimentos_tributaveis_pj"][0]["rendimentos"])) == D("5000.00")
    assert D(str(fichas["rendimentos_isentos"][0]["valor"])) == D("60000.00")
    assert D(str(fichas["irrf_dividendos_lei_15270"])) == D("6000.00")
    assert fichas["bens_e_direitos"][0]["codigo"] == "02"
    assert dos["simulacao"]["recomendado"] in ("completo", "simplificado")

    # agenda e dashboard
    assert c.get("/api/fiscal/agenda/2026").json()["eventos"]
    assert c.get("/api/relatorios/dashboard").json()["configurado"] is True


def test_contador_somente_leitura(c):
    assert c.post("/api/auth/usuarios", json={"nome": "Contador", "email": "cont@example.com", "senha": "outra-senha-1"}).status_code == 201
    tok = c.post("/api/auth/login", data={"username": "cont@example.com", "password": "outra-senha-1"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/api/contas", headers=h).status_code == 200
    assert c.post("/api/clientes", json={"nome": "x"}, headers=h).status_code == 403
