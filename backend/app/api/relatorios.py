import datetime as dt
import io
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..domain.obrigacoes import gerar_agenda
from ..models import (
    Apuracao,
    Cliente,
    ContaContabil,
    Lancamento,
    Partida,
    Sociedade,
    TransacaoExtrato,
)
from ..services import contabil as C
from .util import parse_periodo

router = APIRouter(prefix="/relatorios", tags=["relatorios"])


@router.get("/dre")
def dre(inicio: dt.date | None = None, fim: dt.date | None = None, db: Session = Depends(get_db)):
    return C.dre(db, *parse_periodo(inicio, fim))


@router.get("/balancete")
def balancete(inicio: dt.date | None = None, fim: dt.date | None = None, db: Session = Depends(get_db)):
    return C.balancete(db, *parse_periodo(inicio, fim))


@router.get("/balanco")
def balanco(data: dt.date | None = None, db: Session = Depends(get_db)):
    return C.balanco(db, data or dt.date.today())


@router.get("/livro-caixa")
def livro_caixa(inicio: dt.date | None = None, fim: dt.date | None = None, conta_bancaria_id: int | None = None,
                db: Session = Depends(get_db)):
    return C.livro_caixa(db, *parse_periodo(inicio, fim), conta_bancaria_id)


@router.get("/razao/{conta_id}")
def razao(conta_id: int, inicio: dt.date | None = None, fim: dt.date | None = None, db: Session = Depends(get_db)):
    return C.razao(db, conta_id, *parse_periodo(inicio, fim))


@router.get("/receita-por-cliente")
def receita_por_cliente(inicio: dt.date | None = None, fim: dt.date | None = None, db: Session = Depends(get_db)):
    ini, f = parse_periodo(inicio, fim)
    q = (select(Cliente.id, Cliente.nome, func.sum(Partida.credito - Partida.debito))
         .select_from(Lancamento).join(Partida).join(ContaContabil).outerjoin(Cliente, Lancamento.cliente_id == Cliente.id)
         .where(ContaContabil.compoe_receita_bruta.is_(True), Lancamento.data >= ini, Lancamento.data <= f)
         .group_by(Cliente.id, Cliente.nome).order_by(func.sum(Partida.credito - Partida.debito).desc()))
    return [{"cliente_id": cid, "cliente": nome or "(sem cliente)", "receita": Decimal(v or 0)} for cid, nome, v in db.execute(q)]


@router.get("/receita-mensal/{ano}")
def receita_mensal(ano: int, db: Session = Depends(get_db)):
    from ..domain.obrigacoes import _ultimo_dia
    out = []
    for m in range(1, 13):
        d = C.dre(db, dt.date(ano, m, 1), _ultimo_dia(ano, m))
        out.append({"mes": f"{ano}-{m:02d}", "receitas": d["total_receitas"], "despesas": d["total_despesas"], "resultado": d["resultado"]})
    return out


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    hoje = dt.date.today()
    ini_mes = hoje.replace(day=1)
    soc = db.scalar(select(Sociedade).limit(1))
    mes = C.dre(db, ini_mes, hoje)
    ano = C.dre(db, dt.date(hoje.year, 1, 1), hoje)
    pend = db.scalar(select(func.count(TransacaoExtrato.id)).where(TransacaoExtrato.status == "pendente"))
    caixa = C.livro_caixa(db, hoje, hoje)["saldo_final"]
    proximas = []
    if soc:
        ag = gerar_agenda(hoje.year, soc.regime, soc.dia_vencimento_iss or 10) + gerar_agenda(hoje.year + 1, soc.regime, soc.dia_vencimento_iss or 10)
        proximas = [e for e in ag if e["data"] >= hoje.isoformat()][:8]
    abertas = db.scalars(select(Apuracao).where(Apuracao.status == "calculada").order_by(Apuracao.vencimento)).all()
    return {
        "configurado": soc is not None,
        "receita_mes": mes["total_receitas"], "despesa_mes": mes["total_despesas"], "resultado_mes": mes["resultado"],
        "receita_ano": ano["total_receitas"], "despesa_ano": ano["total_despesas"], "resultado_ano": ano["resultado"],
        "saldo_bancos": caixa, "transacoes_pendentes": pend,
        "apuracoes_em_aberto": [{"id": a.id, "tipo": a.tipo, "competencia": a.competencia, "valor": a.valor,
                                 "vencimento": a.vencimento} for a in abertas],
        "proximas_obrigacoes": proximas,
    }


def _xlsx(titulo: str, cabecalho: list[str], linhas: list[list]) -> Response:
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:30]
    ws.append(cabecalho)
    for c in ws[1]:
        c.font = Font(bold=True)
    for l in linhas:
        ws.append([float(v) if isinstance(v, Decimal) else v for v in l])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(12, min(60, max(len(str(c.value or "")) for c in col) + 2))
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{titulo}.xlsx"'})


@router.get("/exportar/{relatorio}.xlsx")
def exportar(relatorio: str, inicio: dt.date | None = None, fim: dt.date | None = None, db: Session = Depends(get_db)):
    ini, f = parse_periodo(inicio, fim)
    if relatorio == "dre":
        d = C.dre(db, ini, f)
        linhas = [["RECEITAS", "", ""]] + [[r["codigo"], r["nome"], r["valor"]] for r in d["receitas"]]
        linhas += [["", "Total receitas", d["total_receitas"]], ["DESPESAS", "", ""]]
        linhas += [[r["codigo"], r["nome"], r["valor"]] for r in d["despesas"]]
        linhas += [["", "Total despesas", d["total_despesas"]], ["", "RESULTADO", d["resultado"]]]
        return _xlsx(f"DRE_{ini}_{f}", ["Conta", "Descrição", "Valor"], linhas)
    if relatorio == "balancete":
        b = C.balancete(db, ini, f)
        return _xlsx(f"Balancete_{ini}_{f}", ["Código", "Conta", "Saldo anterior", "Débitos", "Créditos", "Saldo final"],
                     [[l["codigo"], l["nome"], l["saldo_anterior"], l["debitos"], l["creditos"], l["saldo_final"]] for l in b])
    if relatorio == "livro-caixa":
        lc = C.livro_caixa(db, ini, f)
        linhas = [["", "Saldo inicial", "", None, None, lc["saldo_inicial"]]]
        linhas += [[m["data"], m["historico"], m["contrapartida"], m["entrada"], m["saida"], m["saldo"]] for m in lc["movimentos"]]
        return _xlsx(f"LivroCaixa_{ini}_{f}", ["Data", "Histórico", "Contrapartida", "Entrada", "Saída", "Saldo"], linhas)
    raise HTTPException(404, "Relatório desconhecido")
