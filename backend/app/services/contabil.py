"""Serviços do razão: lançamentos, saldos e demonstrações."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..domain.ledger import LancamentoInvalido, saldo, validar_partidas
from ..domain.money import ZERO, D, q2
from ..models import ContaBancaria, ContaContabil, Lancamento, Partida, PeriodoFechado


def conta(db: Session, chave: str) -> ContaContabil:
    c = db.scalar(select(ContaContabil).where(ContaContabil.chave == chave))
    if not c:
        raise HTTPException(500, f"Conta de sistema '{chave}' não encontrada no plano de contas")
    return c


def conta_banco(db: Session, conta_bancaria_id: int) -> ContaContabil:
    cb = db.get(ContaBancaria, conta_bancaria_id)
    if not cb:
        raise HTTPException(404, "Conta bancária não encontrada")
    return cb.conta_contabil


def checar_periodo_aberto(db: Session, data: dt.date) -> None:
    if db.get(PeriodoFechado, data.strftime("%Y-%m")):
        raise HTTPException(409, f"Período {data:%m/%Y} está fechado. Reabra-o para alterar lançamentos.")


def criar_lancamento(db: Session, data: dt.date, historico: str, partidas: list[dict], origem="manual",
                     cliente_id=None, contrato_id=None, socio_id=None, documento=None, commit=True) -> Lancamento:
    checar_periodo_aberto(db, data)
    partidas = [p for p in partidas if q2(p.get("debito") or 0) or q2(p.get("credito") or 0)]
    try:
        validar_partidas(partidas)
    except LancamentoInvalido as e:
        raise HTTPException(422, str(e))
    for p in partidas:
        c = db.get(ContaContabil, p["conta_id"])
        if not c or not c.analitica:
            raise HTTPException(422, f"Conta {p['conta_id']} inexistente ou sintética (não aceita lançamentos)")
    lanc = Lancamento(data=data, historico=historico, origem=origem, cliente_id=cliente_id,
                      contrato_id=contrato_id, socio_id=socio_id, documento=documento)
    for p in partidas:
        lanc.partidas.append(Partida(conta_id=p["conta_id"], debito=q2(p.get("debito") or 0), credito=q2(p.get("credito") or 0)))
    db.add(lanc)
    if commit:
        db.commit()
        db.refresh(lanc)
    else:
        db.flush()
    return lanc


def excluir_lancamento(db: Session, lanc: Lancamento) -> None:
    checar_periodo_aberto(db, lanc.data)
    db.delete(lanc)
    db.commit()


def lancamento_simples(db: Session, tipo: str, data: dt.date, valor, conta_id: int, conta_bancaria_id: int,
                       historico: str, irrf_retido=0, csrf_retida=0, iss_retido=0, **kw) -> Lancamento:
    """Receita ou despesa paga/recebida via conta bancária, com retenções sofridas na receita."""
    valor = q2(valor)
    banco = conta_banco(db, conta_bancaria_id)
    if tipo == "receita":
        ret = {"irrf_recuperar": q2(irrf_retido), "csrf_recuperar": q2(csrf_retida), "iss_retido": q2(iss_retido)}
        liquido = valor - sum(ret.values(), ZERO)
        if liquido < 0:
            raise HTTPException(422, "Retenções maiores que o valor bruto")
        partidas = [{"conta_id": conta_id, "credito": valor}, {"conta_id": banco.id, "debito": liquido}]
        partidas += [{"conta_id": conta(db, k).id, "debito": v} for k, v in ret.items() if v]
    elif tipo == "despesa":
        partidas = [{"conta_id": conta_id, "debito": valor}, {"conta_id": banco.id, "credito": valor}]
    else:
        raise HTTPException(422, "tipo deve ser 'receita' ou 'despesa'")
    return criar_lancamento(db, data, historico, partidas, **kw)


def _movimento(db: Session, inicio: dt.date | None, fim: dt.date | None):
    q = (select(Partida.conta_id, func.coalesce(func.sum(Partida.debito), 0), func.coalesce(func.sum(Partida.credito), 0))
         .join(Lancamento).group_by(Partida.conta_id))
    if inicio:
        q = q.where(Lancamento.data >= inicio)
    if fim:
        q = q.where(Lancamento.data <= fim)
    return {cid: (D(d), D(c)) for cid, d, c in db.execute(q)}


def receita_bruta(db: Session, inicio: dt.date, fim: dt.date) -> Decimal:
    q = (select(func.coalesce(func.sum(Partida.credito - Partida.debito), 0)).join(Lancamento).join(ContaContabil)
         .where(ContaContabil.compoe_receita_bruta.is_(True), Lancamento.data >= inicio, Lancamento.data <= fim))
    return q2(db.scalar(q))


def receita_com_iss_retido(db: Session, inicio: dt.date, fim: dt.date) -> Decimal:
    iss = conta(db, "iss_retido")
    ids = select(Partida.lancamento_id).where(Partida.conta_id == iss.id, Partida.debito > 0)
    q = (select(func.coalesce(func.sum(Partida.credito - Partida.debito), 0)).join(Lancamento).join(ContaContabil)
         .where(ContaContabil.compoe_receita_bruta.is_(True), Lancamento.id.in_(ids),
                Lancamento.data >= inicio, Lancamento.data <= fim))
    return q2(db.scalar(q))


def movimento_conta(db: Session, chave: str, inicio: dt.date, fim: dt.date) -> tuple[Decimal, Decimal]:
    c = conta(db, chave)
    return _movimento(db, inicio, fim).get(c.id, (ZERO, ZERO))


def saldo_conta(db: Session, chave: str, ate: dt.date) -> Decimal:
    c = conta(db, chave)
    d, cr = _movimento(db, None, ate).get(c.id, (ZERO, ZERO))
    return saldo(c.natureza, d, cr)


def balancete(db: Session, inicio: dt.date, fim: dt.date) -> list[dict]:
    anterior = _movimento(db, None, inicio - dt.timedelta(days=1))
    periodo = _movimento(db, inicio, fim)
    contas = db.scalars(select(ContaContabil).order_by(ContaContabil.codigo)).all()
    linhas = {}
    for c in contas:
        ad, ac = anterior.get(c.id, (ZERO, ZERO))
        pd_, pc = periodo.get(c.id, (ZERO, ZERO))
        linhas[c.codigo] = {"conta_id": c.id, "codigo": c.codigo, "nome": c.nome, "tipo": c.tipo, "analitica": c.analitica,
                            "natureza": c.natureza, "_ad": ad, "_ac": ac, "debitos": pd_, "creditos": pc}
    # agrega sintéticas
    for c in contas:
        if c.analitica:
            continue
        pref = c.codigo + "."
        filhos = [l for k, l in linhas.items() if k.startswith(pref) and l["analitica"]]
        alvo = linhas[c.codigo]
        for f in filhos:
            for k in ("_ad", "_ac", "debitos", "creditos"):
                alvo[k] += f[k]
    out = []
    for l in linhas.values():
        l["saldo_anterior"] = saldo(l["natureza"], l.pop("_ad"), l.pop("_ac"))
        l["saldo_final"] = q2(l["saldo_anterior"] + saldo(l["natureza"], l["debitos"], l["creditos"]))
        l["debitos"], l["creditos"] = q2(l["debitos"]), q2(l["creditos"])
        if l["saldo_anterior"] or l["debitos"] or l["creditos"] or not l["analitica"]:
            out.append(l)
    return out


def dre(db: Session, inicio: dt.date, fim: dt.date) -> dict:
    mov = _movimento(db, inicio, fim)
    contas = db.scalars(select(ContaContabil).where(ContaContabil.analitica.is_(True),
                                                    ContaContabil.tipo.in_(["RECEITA", "DESPESA"])).order_by(ContaContabil.codigo)).all()
    grupos: dict[str, list] = defaultdict(list)
    tot = {"RECEITA": ZERO, "DESPESA": ZERO}
    for c in contas:
        d, cr = mov.get(c.id, (ZERO, ZERO))
        v = saldo(c.natureza, d, cr)
        if v:
            grupos[c.tipo].append({"codigo": c.codigo, "nome": c.nome, "valor": v})
            tot[c.tipo] += v
    rb = receita_bruta(db, inicio, fim)
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "receita_bruta": rb,
            "receitas": grupos["RECEITA"], "despesas": grupos["DESPESA"],
            "total_receitas": q2(tot["RECEITA"]), "total_despesas": q2(tot["DESPESA"]),
            "resultado": q2(tot["RECEITA"] - tot["DESPESA"])}


def resultado_acumulado(db: Session, ate: dt.date) -> Decimal:
    r = dre(db, dt.date(1900, 1, 1), ate)
    return r["resultado"]


def balanco(db: Session, data: dt.date) -> dict:
    linhas = balancete(db, dt.date(1900, 1, 1), data)
    get = {l["codigo"]: l["saldo_final"] for l in linhas}
    res = resultado_acumulado(db, data)
    ativo, passivo, pl = get.get("1", ZERO), get.get("2", ZERO), get.get("3", ZERO)
    return {"data": data.isoformat(), "ativo": [l for l in linhas if l["tipo"] == "ATIVO"],
            "passivo": [l for l in linhas if l["tipo"] == "PASSIVO"], "pl": [l for l in linhas if l["tipo"] == "PL"],
            "total_ativo": ativo, "total_passivo": passivo, "resultado_nao_distribuido": res,
            "total_pl": q2(pl + res), "fecha": q2(ativo) == q2(passivo + pl + res)}


def livro_caixa(db: Session, inicio: dt.date, fim: dt.date, conta_bancaria_id: int | None = None) -> dict:
    if conta_bancaria_id:
        ids = [conta_banco(db, conta_bancaria_id).id]
    else:
        ids = [c.id for c in db.scalars(select(ContaContabil).where(ContaContabil.codigo.like("1.1.1.%"))).all()]
    ant = _movimento(db, None, inicio - dt.timedelta(days=1))
    saldo_ini = q2(sum((ant.get(i, (ZERO, ZERO))[0] - ant.get(i, (ZERO, ZERO))[1] for i in ids), ZERO))
    q = (select(Lancamento, Partida).join(Partida).where(Partida.conta_id.in_(ids), Lancamento.data >= inicio,
                                                         Lancamento.data <= fim).order_by(Lancamento.data, Lancamento.id))
    movs, s = [], saldo_ini
    for lanc, p in db.execute(q):
        s = q2(s + p.debito - p.credito)
        contra = [pp.conta.nome for pp in lanc.partidas if pp.conta_id not in ids]
        movs.append({"data": lanc.data.isoformat(), "lancamento_id": lanc.id, "historico": lanc.historico,
                     "contrapartida": ", ".join(contra), "entrada": q2(p.debito), "saida": q2(p.credito), "saldo": s})
    return {"saldo_inicial": saldo_ini, "movimentos": movs, "saldo_final": s,
            "total_entradas": q2(sum((m["entrada"] for m in movs), ZERO)),
            "total_saidas": q2(sum((m["saida"] for m in movs), ZERO))}


def razao(db: Session, conta_id: int, inicio: dt.date, fim: dt.date) -> dict:
    c = db.get(ContaContabil, conta_id)
    if not c:
        raise HTTPException(404, "Conta não encontrada")
    d0, c0 = _movimento(db, None, inicio - dt.timedelta(days=1)).get(c.id, (ZERO, ZERO))
    s = saldo(c.natureza, d0, c0)
    ini = s
    q = (select(Lancamento, Partida).join(Partida).where(Partida.conta_id == c.id, Lancamento.data >= inicio,
                                                         Lancamento.data <= fim).order_by(Lancamento.data, Lancamento.id))
    movs = []
    for lanc, p in db.execute(q):
        s = q2(s + saldo(c.natureza, p.debito, p.credito))
        movs.append({"data": lanc.data.isoformat(), "lancamento_id": lanc.id, "historico": lanc.historico,
                     "debito": q2(p.debito), "credito": q2(p.credito), "saldo": s})
    return {"conta": {"id": c.id, "codigo": c.codigo, "nome": c.nome}, "saldo_inicial": ini, "movimentos": movs, "saldo_final": s}
