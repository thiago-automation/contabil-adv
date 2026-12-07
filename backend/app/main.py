from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import auth, cadastros, contabil, fiscal, importacao, pf, relatorios
from .config import settings
from .db import Base, SessionLocal, engine
from .models import AuditLog
from .security import usuario_atual
from .seed import seed_plano_contas


def init_db() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_plano_contas(db)


@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="ContábilAdv", version="0.1.0", lifespan=lifespan,
              description="Gestão contábil e fiscal para sociedades de advogados (Simples Nacional / Lucro Presumido), "
                          "Carnê-Leão e DIRPF do sócio.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def auditoria(request: Request, call_next):
    resp = await call_next(request)
    if request.method in ("POST", "PUT", "DELETE") and request.url.path.startswith("/api/") \
            and not request.url.path.startswith("/api/auth/login"):
        with SessionLocal() as db:
            db.add(AuditLog(usuario=getattr(request.state, "usuario", None), metodo=request.method,
                            caminho=request.url.path[:300], status=resp.status_code))
            db.commit()
    return resp


protegido = [Depends(usuario_atual)]
app.include_router(auth.router, prefix="/api")
for r in (cadastros.router, contabil.router, importacao.router, fiscal.router, pf.router, relatorios.router):
    app.include_router(r, prefix="/api", dependencies=protegido)


@app.get("/api/health")
def health():
    return {"ok": True}


_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = _dist / path
        return FileResponse(f if path and f.is_file() else _dist / "index.html")
