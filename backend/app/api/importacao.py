from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..domain.importers.classificador import Regra, classificar, hash_transacao
from ..domain.importers.csv_extrato import PRESETS, MapeamentoCSV, parse_csv
from ..domain.importers.ofx import parse_ofx
from ..models import (
    ContaBancaria,
    ContaContabil,
    Lancamento,
    RegraClassificacao,
    TransacaoExtrato,
)
from ..services import contabil as C
from .util import make_crud, to_dict

router = APIRouter(prefix="/importacao", tags=["importacao"])


@router.get("/presets")
def presets():
    return {k: vars(v) for k, v in PRESETS.items()}


@router.post("/extrato")
async def importar(conta_bancaria_id: int = Form(...), arquivo: UploadFile = File(...), preset: str = Form("generico"),
                   mapeamento: str | None = Form(None), db: Session = Depends(get_db)):
    if not db.get(ContaBancaria, conta_bancaria_id):
        raise HTTPException(404, "Conta bancária não encontrada")
    raw = await arquivo.read()
    nome = arquivo.filename or "extrato"
    try:
        if nome.lower().endswith((".ofx", ".qfx")) or b"<OFX" in raw[:2000].upper():
            trans = parse_ofx(raw)
        else:
            if mapeamento:
                import json
                mapa = MapeamentoCSV(**json.loads(mapeamento))
            else:
                mapa = PRESETS.get(preset) or PRESETS["generico"]
            trans = parse_csv(raw, mapa)
    except (ValueError, KeyError) as e:
        raise HTTPException(422, f"Não foi possível ler o arquivo: {e}")
    regras = [Regra(r.id, r.padrao, r.conta_id, r.sentido, r.prioridade) for r in db.scalars(select(RegraClassificacao)).all()]
    novas = duplicadas = 0
    for t in trans:
        h = hash_transacao(conta_bancaria_id, t.data, t.valor, t.descricao, t.id_externo)
        if db.scalar(select(TransacaoExtrato.id).where(TransacaoExtrato.hash == h)):
            duplicadas += 1
            continue
        r = classificar(t.descricao, t.valor, regras)
        db.add(TransacaoExtrato(conta_bancaria_id=conta_bancaria_id, data=t.data, valor=t.valor, descricao=t.descricao[:300],
                                id_externo=t.id_externo or None, hash=h, conta_sugerida_id=r.conta_id if r else None, arquivo=nome))
        novas += 1
    db.commit()
    return {"lidas": len(trans), "novas": novas, "duplicadas": duplicadas}


@router.get("/transacoes")
def listar(status: str = "pendente", conta_bancaria_id: int | None = None, db: Session = Depends(get_db)):
    q = select(TransacaoExtrato).order_by(TransacaoExtrato.data, TransacaoExtrato.id)
    if status != "todas":
        q = q.where(TransacaoExtrato.status == status)
    if conta_bancaria_id:
        q = q.where(TransacaoExtrato.conta_bancaria_id == conta_bancaria_id)
    return [to_dict(t) for t in db.scalars(q).all()]


class ConciliarIn(BaseModel):
    conta_id: int
    historico: str | None = None
    cliente_id: int | None = None
    criar_regra: str | None = None   # padrão de texto para criar regra de classificação
    irrf_retido: Decimal = Decimal(0)
    csrf_retida: Decimal = Decimal(0)
    iss_retido: Decimal = Decimal(0)


@router.post("/transacoes/{tid}/conciliar")
def conciliar(tid: int, body: ConciliarIn, db: Session = Depends(get_db)):
    t = db.get(TransacaoExtrato, tid)
    if not t or t.status != "pendente":
        raise HTTPException(404, "Transação pendente não encontrada")
    conta = db.get(ContaContabil, body.conta_id)
    if not conta:
        raise HTTPException(404, "Conta não encontrada")
    valor = abs(Decimal(t.valor))
    tipo = "receita" if t.valor > 0 else "despesa"
    retencoes = body.irrf_retido + body.csrf_retida + body.iss_retido
    if tipo == "receita" and retencoes:
        valor = valor + retencoes   # o extrato mostra o líquido; a receita é o bruto
    l = C.lancamento_simples(db, tipo, t.data, valor, body.conta_id, t.conta_bancaria_id, body.historico or t.descricao,
                             irrf_retido=body.irrf_retido if tipo == "receita" else 0,
                             csrf_retida=body.csrf_retida if tipo == "receita" else 0,
                             iss_retido=body.iss_retido if tipo == "receita" else 0,
                             origem="extrato", cliente_id=body.cliente_id, commit=False)
    t.status, t.lancamento_id = "conciliada", l.id
    if body.criar_regra:
        db.add(RegraClassificacao(padrao=body.criar_regra, conta_id=body.conta_id,
                                  sentido="entrada" if tipo == "receita" else "saida"))
    db.commit()
    return to_dict(t)


@router.post("/transacoes/{tid}/vincular/{lancamento_id}")
def vincular(tid: int, lancamento_id: int, db: Session = Depends(get_db)):
    """Concilia com um lançamento já existente (ex.: pró-labore ou DAS lançados pelo sistema)."""
    t = db.get(TransacaoExtrato, tid)
    if not t or not db.get(Lancamento, lancamento_id):
        raise HTTPException(404, "Não encontrado")
    t.status, t.lancamento_id = "conciliada", lancamento_id
    db.commit()
    return to_dict(t)


@router.post("/transacoes/{tid}/ignorar")
def ignorar(tid: int, db: Session = Depends(get_db)):
    t = db.get(TransacaoExtrato, tid)
    if not t:
        raise HTTPException(404, "Não encontrado")
    t.status = "ignorada"
    db.commit()
    return to_dict(t)


@router.post("/transacoes/{tid}/reabrir")
def reabrir(tid: int, db: Session = Depends(get_db)):
    t = db.get(TransacaoExtrato, tid)
    if not t:
        raise HTTPException(404, "Não encontrado")
    if t.status == "conciliada" and t.lancamento_id:
        l = db.get(Lancamento, t.lancamento_id)
        if l and l.origem == "extrato":
            C.checar_periodo_aberto(db, l.data)
            db.delete(l)
    t.status, t.lancamento_id = "pendente", None
    db.commit()
    return to_dict(t)


class RegraIn(BaseModel):
    padrao: str
    conta_id: int
    sentido: str = Field(default="ambos", pattern="^(entrada|saida|ambos)$")
    prioridade: int = 0


make_crud(router, "/regras", RegraClassificacao, RegraIn, order_by=RegraClassificacao.prioridade.desc())
