import datetime as dt
import hashlib
import hmac
import os

import jwt
import pyotp
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import Usuario

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
_ITER = 390_000


def hash_senha(senha: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt, _ITER)
    return f"pbkdf2_sha256${_ITER}${salt.hex()}${dk.hex()}"


def verificar_senha(senha: str, armazenado: str) -> bool:
    try:
        _, it, salt, dk = armazenado.split("$")
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(salt), int(it))
    return hmac.compare_digest(calc.hex(), dk)


def criar_token(usuario: Usuario) -> str:
    exp = dt.datetime.now(dt.UTC) + dt.timedelta(minutes=settings.token_minutes)
    return jwt.encode({"sub": str(usuario.id), "papel": usuario.papel, "exp": exp}, settings.secret_key, algorithm="HS256")


def verificar_totp(secret: str, codigo: str) -> bool:
    return pyotp.TOTP(secret).verify(codigo or "", valid_window=1)


def usuario_atual(request: Request, token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> Usuario:
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Não autenticado")
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido ou expirado")
    u = db.get(Usuario, int(payload["sub"]))
    if not u:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuário não encontrado")
    if request.method not in ("GET", "HEAD", "OPTIONS") and u.papel != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Perfil somente leitura")
    request.state.usuario = u.email
    return u
