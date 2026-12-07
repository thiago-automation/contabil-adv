import datetime as dt
import io
import zipfile
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..domain.tax.carne_leao import PLANO_CONTAS_PADRAO
from ..models import ItemDIRPF, PagamentoPF, RendimentoPF
from ..services import pf as P
from .util import to_dict

router = APIRouter(prefix="/pf", tags=["pessoa fisica"])


class RendimentoIn(BaseModel):
    socio_id: int
    data: dt.date
    tipo: str = Field(pattern="^(trabalho_nao_assalariado|aluguel|outros)$")
    valor: Decimal = Field(gt=0)
    recebido_de: str = Field(pattern="^(PF|PJ|EX)$")
    historico: str | None = None
    cpf_titular: str | None = None
    cpf_beneficiario: str | None = None
    cnpj: str | None = None
    irrf: Decimal = Decimal(0)
    deducao: Decimal = Decimal(0)


class PagamentoIn(BaseModel):
    socio_id: int
    data: dt.date
    codigo: str
    valor: Decimal = Field(gt=0)
    historico: str | None = None
    competencia: str | None = None


class ItemIn(BaseModel):
    socio_id: int
    ano: int
    ficha: str = Field(pattern="^(bem|divida|pagamento)$")
    codigo: str | None = None
    descricao: str
    documento: str | None = None
    valor: Decimal = Decimal(0)
    valor_anterior: Decimal = Decimal(0)
    extra: dict | None = None


def _crud(path, model, schema):
    @router.get(path, name=f"listar_{model.__tablename__}")
    def listar(socio_id: int, ano: int, db: Session = Depends(get_db)):
        q = select(model).where(model.socio_id == socio_id)
        if hasattr(model, "data"):
            q = q.where(model.data >= dt.date(ano, 1, 1), model.data <= dt.date(ano, 12, 31)).order_by(model.data)
        else:
            q = q.where(model.ano == ano)
        return [to_dict(o) for o in db.scalars(q).all()]

    @router.post(path, status_code=201, name=f"criar_{model.__tablename__}")
    def criar(body: schema, db: Session = Depends(get_db)):  # type: ignore[valid-type]
        o = model(**body.model_dump())
        db.add(o)
        db.commit()
        db.refresh(o)
        return to_dict(o)

    @router.delete(path + "/{oid}", status_code=204, name=f"excluir_{model.__tablename__}")
    def excluir(oid: int, db: Session = Depends(get_db)):
        o = db.get(model, oid)
        if not o:
            raise HTTPException(404, "Não encontrado")
        db.delete(o)
        db.commit()


_crud("/rendimentos", RendimentoPF, RendimentoIn)
_crud("/pagamentos", PagamentoPF, PagamentoIn)
_crud("/itens-dirpf", ItemDIRPF, ItemIn)


@router.get("/codigos-carne-leao")
def codigos():
    return PLANO_CONTAS_PADRAO


@router.get("/carne-leao/{socio_id}/{ano}")
def carne_leao(socio_id: int, ano: int, db: Session = Depends(get_db)):
    return P.carne_leao_ano(db, socio_id, ano)


@router.get("/carne-leao-exportar/{socio_id}")
def exportar(socio_id: int, tipo: str, inicio: dt.date, fim: dt.date, db: Session = Depends(get_db)):
    arquivos = P.exportar_carne_leao(db, socio_id, inicio, fim, tipo)
    base = f"carne-leao-{tipo}-{inicio:%Y%m%d}-{fim:%Y%m%d}"
    if len(arquivos) == 1:
        return Response(arquivos[0], media_type="text/csv; charset=iso-8859-1",
                        headers={"Content-Disposition": f'attachment; filename="{base}.csv"'})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i, a in enumerate(arquivos, 1):
            z.writestr(f"{base}-parte{i}.csv", a)
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{base}.zip"'})


@router.get("/dirpf/{socio_id}/{ano}")
def dirpf(socio_id: int, ano: int, db: Session = Depends(get_db)):
    return P.dossie_dirpf(db, socio_id, ano)
