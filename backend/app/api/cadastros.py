import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    Cliente,
    ContaBancaria,
    ContaContabil,
    ContratoHonorarios,
    ReceitaHistorica,
    Sociedade,
    Socio,
)
from .util import make_crud, to_dict

router = APIRouter(tags=["cadastros"])


class SociedadeIn(BaseModel):
    razao_social: str
    cnpj: str
    registro_oab: str | None = None
    municipio: str | None = None
    uf: str | None = None
    regime: str = Field(default="simples", pattern="^(simples|presumido)$")
    inicio_atividade: dt.date
    aliquota_iss: Decimal | None = None
    iss_fixo_por_profissional: Decimal | None = None
    dia_vencimento_iss: int = 10
    escrituracao_completa: bool = True
    capital_social: Decimal = Decimal(0)


@router.get("/sociedade")
def get_sociedade(db: Session = Depends(get_db)):
    s = db.scalar(select(Sociedade).limit(1))
    return to_dict(s) if s else None


@router.put("/sociedade")
def put_sociedade(body: SociedadeIn, db: Session = Depends(get_db)):
    s = db.scalar(select(Sociedade).limit(1)) or Sociedade()
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    db.add(s)
    db.commit()
    db.refresh(s)
    return to_dict(s)


class SocioIn(BaseModel):
    nome: str
    cpf: str
    oab: str | None = None
    participacao: Decimal = Decimal(100)
    prolabore_mensal: Decimal = Decimal(0)
    dependentes: int = 0
    codigo_ocupacao_carne_leao: str | None = None
    ativo: bool = True


class ClienteIn(BaseModel):
    nome: str
    documento: str | None = None
    tipo: str = Field(default="PF", pattern="^(PF|PJ)$")
    retem_tributos: bool = False
    email: str | None = None
    observacoes: str | None = None


class ContratoIn(BaseModel):
    cliente_id: int
    descricao: str
    tipo: str = Field(default="contratual", pattern="^(contratual|exito|sucumbencia|consultoria)$")
    valor_total: Decimal | None = None
    percentual_exito: Decimal | None = None
    numero_processo: str | None = None
    data_inicio: dt.date | None = None
    ativo: bool = True


class ReceitaHistoricaIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-\d{2}$")
    valor: Decimal


make_crud(router, "/socios", Socio, SocioIn, order_by=Socio.nome)
make_crud(router, "/clientes", Cliente, ClienteIn, order_by=Cliente.nome)
make_crud(router, "/contratos", ContratoHonorarios, ContratoIn, order_by=ContratoHonorarios.id.desc())


class ContaBancariaIn(BaseModel):
    banco: str
    agencia: str | None = None
    numero: str | None = None


@router.get("/contas-bancarias")
def listar_contas_bancarias(db: Session = Depends(get_db)):
    return [{**to_dict(c), "conta_contabil_codigo": c.conta_contabil.codigo} for c in db.scalars(select(ContaBancaria)).all()]


@router.post("/contas-bancarias", status_code=201)
def criar_conta_bancaria(body: ContaBancariaIn, db: Session = Depends(get_db)):
    existentes = db.scalars(select(ContaContabil.codigo).where(ContaContabil.codigo.like("1.1.1.%"))).all()
    n = max([int(c.split(".")[-1]) for c in existentes] + [0]) + 1
    nome = f"{body.banco} {body.agencia or ''} {body.numero or ''}".strip()
    cc = ContaContabil(codigo=f"1.1.1.{n:02d}", nome=f"Banco {nome}", tipo="ATIVO", natureza="D", analitica=True)
    db.add(cc)
    db.flush()
    cb = ContaBancaria(banco=body.banco, agencia=body.agencia, numero=body.numero, conta_contabil_id=cc.id)
    db.add(cb)
    db.commit()
    return {**to_dict(cb), "conta_contabil_codigo": cc.codigo}


@router.get("/receitas-historicas")
def listar_hist(db: Session = Depends(get_db)):
    return [to_dict(r) for r in db.scalars(select(ReceitaHistorica).order_by(ReceitaHistorica.competencia)).all()]


@router.put("/receitas-historicas")
def salvar_hist(body: ReceitaHistoricaIn, db: Session = Depends(get_db)):
    r = db.get(ReceitaHistorica, body.competencia) or ReceitaHistorica(competencia=body.competencia)
    r.valor = body.valor
    db.add(r)
    db.commit()
    return to_dict(r)


@router.delete("/receitas-historicas/{competencia}", status_code=204)
def excluir_hist(competencia: str, db: Session = Depends(get_db)):
    r = db.get(ReceitaHistorica, competencia)
    if not r:
        raise HTTPException(404, "Não encontrado")
    db.delete(r)
    db.commit()
