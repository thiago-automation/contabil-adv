import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..domain.obrigacoes import gerar_agenda
from ..domain.tax.comparador import comparar
from ..domain.tax.prolabore import calcular_prolabore
from ..domain.tax.rules import listar_regras
from ..models import Apuracao, DistribuicaoLucro, Lancamento, ProlaborePagamento, Socio
from ..services import contabil as C
from ..services import fiscal as F
from .util import to_dict

router = APIRouter(prefix="/fiscal", tags=["fiscal"])


@router.get("/regras")
def regras():
    return listar_regras()


@router.get("/simples/das/{competencia}")
def das(competencia: str, salvar: bool = False, db: Session = Depends(get_db)):
    return F.apurar_das(db, competencia, salvar)


@router.get("/presumido/trimestre/{ano}/{trimestre}")
def presumido_tri(ano: int, trimestre: int, salvar: bool = False, db: Session = Depends(get_db)):
    if trimestre not in (1, 2, 3, 4):
        raise HTTPException(422, "Trimestre deve ser 1 a 4")
    return F.apurar_presumido_trimestre(db, ano, trimestre, salvar)


@router.get("/presumido/mensal/{competencia}")
def presumido_mes(competencia: str, salvar: bool = False, db: Session = Depends(get_db)):
    return F.apurar_pis_cofins_iss(db, competencia, salvar)


@router.get("/apuracoes")
def apuracoes(db: Session = Depends(get_db)):
    return [to_dict(a) for a in db.scalars(select(Apuracao).order_by(Apuracao.competencia.desc(), Apuracao.tipo)).all()]


class PagarIn(BaseModel):
    data: dt.date
    conta_bancaria_id: int


@router.post("/apuracoes/{aid}/pagar")
def pagar(aid: int, body: PagarIn, db: Session = Depends(get_db)):
    ap = db.get(Apuracao, aid)
    if not ap:
        raise HTTPException(404, "Apuração não encontrada")
    return to_dict(F.pagar_apuracao(db, ap, body.data, body.conta_bancaria_id))


@router.post("/apuracoes/{aid}/estornar")
def estornar(aid: int, db: Session = Depends(get_db)):
    ap = db.get(Apuracao, aid)
    if not ap:
        raise HTTPException(404, "Apuração não encontrada")
    return to_dict(F.estornar_pagamento(db, ap))


@router.delete("/apuracoes/{aid}", status_code=204)
def excluir_apuracao(aid: int, db: Session = Depends(get_db)):
    ap = db.get(Apuracao, aid)
    if not ap:
        raise HTTPException(404, "Apuração não encontrada")
    if ap.status == "paga":
        raise HTTPException(409, "Estorne o pagamento antes de excluir")
    db.delete(ap)
    db.commit()


# ---------------------------------------------------------------- pró-labore
@router.get("/prolabore/simular")
def simular_prolabore(bruto: Decimal, competencia: str | None = None, dependentes: int = 0):
    data = dt.date.fromisoformat(f"{competencia}-01") if competencia else dt.date.today()
    return calcular_prolabore(bruto, data, dependentes)


class ProlaboreIn(BaseModel):
    socio_id: int
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")
    data_pagamento: dt.date
    conta_bancaria_id: int
    bruto: Decimal | None = None


@router.post("/prolabore", status_code=201)
def pagar_prolabore(body: ProlaboreIn, db: Session = Depends(get_db)):
    return to_dict(F.pagar_prolabore(db, **body.model_dump()))


@router.get("/prolabore")
def listar_prolabore(ano: int | None = None, db: Session = Depends(get_db)):
    q = select(ProlaborePagamento).order_by(ProlaborePagamento.competencia.desc())
    if ano:
        q = q.where(ProlaborePagamento.competencia.like(f"{ano}-%"))
    return [{**to_dict(p), "socio": p.socio.nome} for p in db.scalars(q).all()]


def _excluir_com_lancamentos(db: Session, lancamento_ids: list[int]):
    for lid in lancamento_ids:
        l = db.get(Lancamento, lid)
        if l:
            C.checar_periodo_aberto(db, l.data)
            db.delete(l)


@router.delete("/prolabore/{pid}", status_code=204)
def estornar_prolabore(pid: int, db: Session = Depends(get_db)):
    p = db.get(ProlaborePagamento, pid)
    if not p:
        raise HTTPException(404, "Não encontrado")
    ids = [p.lancamento_id] if p.lancamento_id else []
    ids += db.scalars(select(Lancamento.id).where(Lancamento.origem == "prolabore", Lancamento.socio_id == p.socio_id,
                                                  Lancamento.data == p.data_pagamento,
                                                  Lancamento.historico.like(f"INSS patronal%{p.competencia}%"))).all()
    _excluir_com_lancamentos(db, ids)
    db.delete(p)
    db.commit()


# ---------------------------------------------------------------- lucros
@router.get("/lucros/limite/{ano}")
def limite(ano: int, db: Session = Depends(get_db)):
    return F.limite_distribuivel(db, ano)


class DistribuicaoIn(BaseModel):
    socio_id: int
    data: dt.date
    valor: Decimal = Field(gt=0)
    ano_apuracao: int
    transicao: bool = False
    conta_bancaria_id: int
    observacao: str | None = None


@router.post("/lucros", status_code=201)
def distribuir(body: DistribuicaoIn, db: Session = Depends(get_db)):
    return F.distribuir_lucro(db, **body.model_dump())


@router.get("/lucros")
def listar_lucros(db: Session = Depends(get_db)):
    return [{**to_dict(d), "socio": d.socio.nome} for d in db.scalars(select(DistribuicaoLucro).order_by(DistribuicaoLucro.data.desc())).all()]


@router.delete("/lucros/{did}", status_code=204)
def estornar_lucro(did: int, db: Session = Depends(get_db)):
    d = db.get(DistribuicaoLucro, did)
    if not d:
        raise HTTPException(404, "Não encontrado")
    _excluir_com_lancamentos(db, [d.lancamento_id] if d.lancamento_id else [])
    db.delete(d)
    db.commit()


# ---------------------------------------------------------------- comparador e agenda
@router.get("/comparador")
def comparador(ano: int, receita_mensal: Decimal, prolabore_mensal: Decimal, socios: int = 1,
               aliquota_iss: Decimal = Decimal(5), iss_fixo_por_profissional: Decimal | None = None):
    return comparar(ano, receita_mensal, prolabore_mensal, socios, aliquota_iss, iss_fixo_por_profissional)


@router.get("/agenda/{ano}")
def agenda(ano: int, db: Session = Depends(get_db)):
    s = F.sociedade(db)
    eventos = gerar_agenda(ano, s.regime, s.dia_vencimento_iss or 10)
    aps = {(a.tipo, a.competencia): a for a in db.scalars(select(Apuracao)).all()}
    for e in eventos:
        if e["competencia"] and "/" in e["competencia"]:
            m, a = e["competencia"].split("/")
            comp = f"{a}-{m}"
            tipo = "DAS" if "DAS" in e["obrigacao"] else "PIS_COFINS" if "PIS" in e["obrigacao"] else "ISS" if e["obrigacao"].startswith("ISS") else None
            ap = aps.get((tipo, comp)) if tipo else None
            e["status"] = ap.status if ap else None
    socios = db.scalars(select(Socio).where(Socio.ativo.is_(True))).all()
    return {"regime": s.regime, "socios": len(socios), "eventos": eventos}
