
import datetime as dt
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db


def to_dict(obj) -> dict[str, Any]:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns}


def make_crud(router: APIRouter, path: str, model, schema: type[BaseModel], order_by=None, validate=None):
    """Registra GET (lista), POST, PUT e DELETE padrão para um modelo simples."""

    @router.get(path, name=f"listar_{model.__tablename__}")
    def listar(db: Session = Depends(get_db)):
        q = select(model)
        if order_by is not None:
            q = q.order_by(order_by)
        return [to_dict(o) for o in db.scalars(q).all()]

    @router.post(path, status_code=201, name=f"criar_{model.__tablename__}")
    def criar(body: schema, db: Session = Depends(get_db)):  # type: ignore[valid-type]
        data = body.model_dump()
        if validate:
            validate(db, data)
        obj = model(**data)
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return to_dict(obj)

    @router.put(path + "/{obj_id}", name=f"atualizar_{model.__tablename__}")
    def atualizar(obj_id: int, body: schema, db: Session = Depends(get_db)):  # type: ignore[valid-type]
        obj = db.get(model, obj_id)
        if not obj:
            raise HTTPException(404, "Registro não encontrado")
        data = body.model_dump()
        if validate:
            validate(db, data)
        for k, v in data.items():
            setattr(obj, k, v)
        db.commit()
        db.refresh(obj)
        return to_dict(obj)

    @router.delete(path + "/{obj_id}", status_code=204, name=f"excluir_{model.__tablename__}")
    def excluir(obj_id: int, db: Session = Depends(get_db)):
        obj = db.get(model, obj_id)
        if not obj:
            raise HTTPException(404, "Registro não encontrado")
        db.delete(obj)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(409, "Registro em uso por outros lançamentos; não pode ser excluído.")


def parse_periodo(inicio: dt.date | None, fim: dt.date | None) -> tuple[dt.date, dt.date]:
    hoje = dt.date.today()
    return inicio or dt.date(hoje.year, 1, 1), fim or dt.date(hoje.year, 12, 31)


Money = Decimal
