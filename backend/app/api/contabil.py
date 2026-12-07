import datetime as dt
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..db import get_db
from ..models import ContaContabil, Lancamento, Partida, PeriodoFechado
from ..services import contabil as C
from ..services import fiscal as F
from .util import to_dict

router = APIRouter(tags=["contabil"])


@router.get("/contas")
def listar_contas(db: Session = Depends(get_db)):
    return [to_dict(c) for c in db.scalars(select(ContaContabil).order_by(ContaContabil.codigo)).all()]


class ContaIn(BaseModel):
    codigo: str
    nome: str
    tipo: str = Field(pattern="^(ATIVO|PASSIVO|PL|RECEITA|DESPESA)$")
    compoe_receita_bruta: bool = False
    codigo_carne_leao: str | None = None


@router.post("/contas", status_code=201)
def criar_conta(body: ContaIn, db: Session = Depends(get_db)):
    if db.scalar(select(ContaContabil).where(ContaContabil.codigo == body.codigo)):
        raise HTTPException(409, "Código já existe")
    pai = ".".join(body.codigo.split(".")[:-1])
    if pai and not db.scalar(select(ContaContabil).where(ContaContabil.codigo == pai)):
        raise HTTPException(422, f"Conta-pai {pai} não existe")
    nat = "D" if body.tipo in ("ATIVO", "DESPESA") else "C"
    c = ContaContabil(**body.model_dump(), natureza=nat, analitica=True)
    db.add(c)
    paic = db.scalar(select(ContaContabil).where(ContaContabil.codigo == pai))
    if paic and paic.analitica:
        if db.scalar(select(Partida.id).where(Partida.conta_id == paic.id).limit(1)):
            raise HTTPException(422, "A conta-pai já possui lançamentos e não pode virar sintética")
        paic.analitica = False
    db.commit()
    return to_dict(c)


def _lanc_dict(l: Lancamento) -> dict:
    d = to_dict(l)
    d["partidas"] = [{"conta_id": p.conta_id, "conta": f"{p.conta.codigo} {p.conta.nome}", "debito": p.debito,
                      "credito": p.credito} for p in l.partidas]
    d["valor"] = sum((p.debito for p in l.partidas), Decimal(0))
    d["cliente"] = l.cliente.nome if l.cliente else None
    return d


@router.get("/lancamentos")
def listar_lancamentos(inicio: dt.date | None = None, fim: dt.date | None = None, conta_id: int | None = None,
                       busca: str | None = None, limite: int = 500, db: Session = Depends(get_db)):
    q = select(Lancamento).options(selectinload(Lancamento.partidas).selectinload(Partida.conta),
                                   selectinload(Lancamento.cliente)).order_by(Lancamento.data.desc(), Lancamento.id.desc())
    if inicio:
        q = q.where(Lancamento.data >= inicio)
    if fim:
        q = q.where(Lancamento.data <= fim)
    if conta_id:
        q = q.where(Lancamento.id.in_(select(Partida.lancamento_id).where(Partida.conta_id == conta_id)))
    if busca:
        q = q.where(or_(Lancamento.historico.ilike(f"%{busca}%"), Lancamento.documento.ilike(f"%{busca}%")))
    return [_lanc_dict(l) for l in db.scalars(q.limit(limite)).all()]


class PartidaIn(BaseModel):
    conta_id: int
    debito: Decimal = Decimal(0)
    credito: Decimal = Decimal(0)


class LancamentoIn(BaseModel):
    data: dt.date
    historico: str
    documento: str | None = None
    cliente_id: int | None = None
    contrato_id: int | None = None
    partidas: list[PartidaIn]


@router.post("/lancamentos", status_code=201)
def criar_lancamento(body: LancamentoIn, db: Session = Depends(get_db)):
    l = C.criar_lancamento(db, body.data, body.historico, [p.model_dump() for p in body.partidas],
                           cliente_id=body.cliente_id, contrato_id=body.contrato_id, documento=body.documento)
    return _lanc_dict(l)


class SimplesIn(BaseModel):
    tipo: str = Field(pattern="^(receita|despesa)$")
    data: dt.date
    valor: Decimal = Field(gt=0)
    conta_id: int
    conta_bancaria_id: int
    historico: str
    documento: str | None = None
    cliente_id: int | None = None
    contrato_id: int | None = None
    irrf_retido: Decimal = Decimal(0)
    csrf_retida: Decimal = Decimal(0)
    iss_retido: Decimal = Decimal(0)


@router.post("/lancamentos/simples", status_code=201)
def criar_simples(body: SimplesIn, db: Session = Depends(get_db)):
    l = C.lancamento_simples(db, **body.model_dump())
    return _lanc_dict(l)


@router.delete("/lancamentos/{lid}", status_code=204)
def excluir(lid: int, db: Session = Depends(get_db)):
    l = db.get(Lancamento, lid)
    if not l:
        raise HTTPException(404, "Lançamento não encontrado")
    if l.origem in ("prolabore", "distribuicao", "apuracao"):
        raise HTTPException(409, "Lançamento gerado automaticamente; estorne pela tela de origem (pró-labore, lucros ou apuração).")
    C.excluir_lancamento(db, l)


@router.post("/lancamentos/{lid}/anexo")
async def anexar(lid: int, arquivo: UploadFile = File(...), db: Session = Depends(get_db)):
    l = db.get(Lancamento, lid)
    if not l:
        raise HTTPException(404, "Lançamento não encontrado")
    ext = (arquivo.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in {"pdf", "png", "jpg", "jpeg", "xml"}:
        raise HTTPException(422, "Formato não permitido (pdf, png, jpg, xml)")
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    nome = f"{uuid.uuid4().hex}.{ext}"
    conteudo = await arquivo.read()
    if len(conteudo) > 10 * 1024 * 1024:
        raise HTTPException(413, "Arquivo maior que 10 MB")
    (settings.uploads_dir / nome).write_bytes(conteudo)
    l.anexo_path = nome
    db.commit()
    return {"anexo": nome}


@router.get("/lancamentos/{lid}/anexo")
def baixar_anexo(lid: int, db: Session = Depends(get_db)):
    l = db.get(Lancamento, lid)
    if not l or not l.anexo_path:
        raise HTTPException(404, "Sem anexo")
    return FileResponse(settings.uploads_dir / l.anexo_path)


@router.get("/periodos-fechados")
def periodos(db: Session = Depends(get_db)):
    return [p.competencia for p in db.scalars(select(PeriodoFechado).order_by(PeriodoFechado.competencia)).all()]


@router.post("/periodos-fechados/{competencia}")
def fechar(competencia: str, db: Session = Depends(get_db)):
    if not db.get(PeriodoFechado, competencia):
        db.add(PeriodoFechado(competencia=competencia))
        db.commit()
    return {"fechado": competencia}


@router.delete("/periodos-fechados/{competencia}")
def reabrir(competencia: str, db: Session = Depends(get_db)):
    p = db.get(PeriodoFechado, competencia)
    if p:
        db.delete(p)
        db.commit()
    return {"reaberto": competencia}


class RecolherIn(BaseModel):
    chave_passivo: str
    valor: Decimal = Field(gt=0)
    data: dt.date
    conta_bancaria_id: int
    historico: str


@router.post("/obrigacoes/recolher", status_code=201)
def recolher(body: RecolherIn, db: Session = Depends(get_db)):
    l = F.recolher_obrigacao(db, **body.model_dump())
    return _lanc_dict(l)


@router.get("/obrigacoes/saldos")
def saldos_obrigacoes(db: Session = Depends(get_db)):
    hoje = dt.date.today()
    chaves = ["inss_recolher", "irrf_recolher", "fornecedores", "lucros_pagar", "irrf_recuperar", "csrf_recuperar", "iss_retido"]
    return [{"chave": k, "nome": C.conta(db, k).nome, "saldo": C.saldo_conta(db, k, hoje)} for k in chaves]
