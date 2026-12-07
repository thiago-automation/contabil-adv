import pyotp
from fastapi import APIRouter, Depends, Form, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Usuario
from ..security import (
    criar_token,
    hash_senha,
    usuario_atual,
    verificar_senha,
    verificar_totp,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class SetupIn(BaseModel):
    nome: str
    email: str
    senha: str = Field(min_length=8)


class UsuarioIn(SetupIn):
    papel: str = Field(default="contador", pattern="^(admin|contador)$")


@router.get("/status")
def status(db: Session = Depends(get_db)):
    return {"precisa_setup": db.scalar(select(func.count(Usuario.id))) == 0}


@router.post("/setup")
def setup(body: SetupIn, db: Session = Depends(get_db)):
    if db.scalar(select(func.count(Usuario.id))):
        raise HTTPException(409, "Sistema já configurado")
    u = Usuario(nome=body.nome, email=body.email.lower(), senha_hash=hash_senha(body.senha), papel="admin")
    db.add(u)
    db.commit()
    return {"access_token": criar_token(u), "token_type": "bearer"}


@router.post("/login")
def login(username: str = Form(...), password: str = Form(...), totp: str = Form(""), db: Session = Depends(get_db)):
    u = db.scalar(select(Usuario).where(Usuario.email == username.lower()))
    if not u or not verificar_senha(password, u.senha_hash):
        raise HTTPException(401, "E-mail ou senha inválidos")
    if u.totp_ativo:
        if not totp:
            raise HTTPException(401, "Código de autenticação em dois fatores obrigatório", headers={"X-2FA": "required"})
        if not verificar_totp(u.totp_secret, totp):
            raise HTTPException(401, "Código 2FA inválido")
    return {"access_token": criar_token(u), "token_type": "bearer"}


@router.get("/me")
def me(u: Usuario = Depends(usuario_atual)):
    return {"id": u.id, "nome": u.nome, "email": u.email, "papel": u.papel, "totp_ativo": u.totp_ativo}


@router.post("/2fa/iniciar")
def iniciar_2fa(u: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    u.totp_secret = pyotp.random_base32()
    db.commit()
    return {"secret": u.totp_secret, "uri": pyotp.TOTP(u.totp_secret).provisioning_uri(u.email, issuer_name="ContábilAdv")}


@router.post("/2fa/ativar")
def ativar_2fa(codigo: str = Form(...), u: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    if not u.totp_secret or not verificar_totp(u.totp_secret, codigo):
        raise HTTPException(422, "Código inválido")
    u.totp_ativo = True
    db.commit()
    return {"ok": True}


@router.post("/usuarios", status_code=201)
def criar_usuario(body: UsuarioIn, u: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    if db.scalar(select(Usuario).where(Usuario.email == body.email.lower())):
        raise HTTPException(409, "E-mail já cadastrado")
    novo = Usuario(nome=body.nome, email=body.email.lower(), senha_hash=hash_senha(body.senha), papel=body.papel)
    db.add(novo)
    db.commit()
    return {"id": novo.id, "email": novo.email, "papel": novo.papel}
