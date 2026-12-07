"""Popula uma instância vazia com dados FICTÍCIOS de demonstração.

Uso:  python scripts/demo.py [URL]   (padrão http://localhost:8000)
Cria o usuário demo@example.com / senha demo12345.
"""
import random
import sys

import httpx

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api"
c = httpx.Client(base_url=URL, timeout=30)


def ok(r):
    if r.status_code >= 400:
        raise SystemExit(f"{r.request.method} {r.request.url} → {r.status_code}: {r.text}")
    return r.json() if r.content else None


if c.get("/auth/status").json()["precisa_setup"]:
    tok = ok(c.post("/auth/setup", json={"nome": "Usuário Demo", "email": "demo@example.com", "senha": "demo12345"}))
else:
    tok = ok(c.post("/auth/login", data={"username": "demo@example.com", "password": "demo12345"}))
c.headers["Authorization"] = f"Bearer {tok['access_token']}"

ok(c.put("/sociedade", json={"razao_social": "Exemplo Sociedade Individual de Advocacia", "cnpj": "00.000.000/0001-00",
                             "registro_oab": "SP 00.000", "municipio": "São Paulo", "uf": "SP", "regime": "simples",
                             "inicio_atividade": "2024-01-01", "capital_social": 20000, "escrituracao_completa": True}))
socio = ok(c.post("/socios", json={"nome": "Advogado Exemplo", "cpf": "000.000.000-00", "oab": "SP 000000",
                                   "prolabore_mensal": 5000, "dependentes": 1, "codigo_ocupacao_carne_leao": "000"}))
clientes = [ok(c.post("/clientes", json={"nome": n, "tipo": t})) for n, t in
            [("Cliente Alfa Ltda", "PJ"), ("Cliente Beta S.A.", "PJ"), ("Maria Exemplo", "PF"), ("João Exemplo", "PF")]]
banco = ok(c.post("/contas-bancarias", json={"banco": "Banco Exemplo", "agencia": "0001", "numero": "12345-6"}))
contas = {x["chave"]: x["id"] for x in ok(c.get("/contas")) if x["chave"]}

for m in range(1, 13):
    ok(c.put("/receitas-historicas", json={"competencia": f"2025-{m:02d}", "valor": 24000 + m * 500}))

random.seed(42)
for m in range(1, 12):
    for _ in range(3):
        cli = random.choice(clientes)
        ok(c.post("/lancamentos/simples", json={
            "tipo": "receita", "data": f"2026-{m:02d}-{random.randint(5, 25):02d}", "valor": random.choice([4500, 8000, 9500, 12000]),
            "conta_id": contas[random.choice(["rec_contratuais", "rec_contratuais", "rec_exito", "rec_consultoria"])],
            "conta_bancaria_id": banco["id"], "historico": f"Honorários {cli['nome']}", "cliente_id": cli["id"]}))
    for chave, valor, hist in [("desp_aluguel", 3200, "Aluguel sala"), ("desp_condominio", 650, "Condomínio"),
                               ("desp_software", 389, "Sistema jurídico"), ("desp_telefone", 210, "Internet e telefone"),
                               ("desp_contabilidade", 600, "Contador"), ("desp_tarifas", 59.9, "Tarifa bancária")]:
        ok(c.post("/lancamentos/simples", json={"tipo": "despesa", "data": f"2026-{m:02d}-10", "valor": valor,
                                                 "conta_id": contas[chave], "conta_bancaria_id": banco["id"], "historico": hist}))
    comp = f"2026-{m:02d}"
    das = ok(c.get(f"/fiscal/simples/das/{comp}?salvar=true"))
    if m < 11:
        ok(c.post(f"/fiscal/apuracoes/{das['apuracao_id']}/pagar", json={"data": f"2026-{m + 1:02d}-20", "conta_bancaria_id": banco["id"]}))
    ok(c.post("/fiscal/prolabore", json={"socio_id": socio["id"], "competencia": comp, "data_pagamento": f"2026-{m:02d}-28",
                                          "conta_bancaria_id": banco["id"]}))
ok(c.post("/fiscal/lucros", json={"socio_id": socio["id"], "data": "2026-06-30", "valor": 40000, "ano_apuracao": 2026,
                                   "conta_bancaria_id": banco["id"], "observacao": "Antecipação de lucros 1º semestre"}))
ok(c.post("/pf/rendimentos", json={"socio_id": socio["id"], "data": "2026-04-12", "tipo": "trabalho_nao_assalariado",
                                    "valor": 3500, "recebido_de": "PF", "historico": "Consulta avulsa em nome próprio",
                                    "cpf_titular": "00000000000"}))
ok(c.post("/pf/pagamentos", json={"socio_id": socio["id"], "data": "2026-01-31", "codigo": "P10.01.00004", "valor": 1100,
                                   "historico": "Anuidade OAB"}))
print("Dados de demonstração criados. Login: demo@example.com / demo12345")
