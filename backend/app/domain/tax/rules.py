"""Carregador de regras fiscais versionadas por vigência.

Cada arquivo YAML em ``rules/`` possui ``fonte_legal`` e uma lista ``versoes`` com
``vigencia_inicio`` (e opcionalmente ``vigencia_fim``). Atualizar tabelas no ano
seguinte = adicionar uma nova versão no YAML + casos de teste, sem mexer em código.
"""
from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

RULES_DIR = Path(__file__).parent / "rules"


class RegraNaoEncontrada(LookupError):
    pass


@lru_cache(maxsize=None)
def _load(nome: str) -> dict[str, Any]:
    path = RULES_DIR / f"{nome}.yaml"
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _as_date(v) -> dt.date | None:
    if v is None or isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v))


def regra(nome: str, data: dt.date) -> dict[str, Any]:
    """Retorna a versão da regra ``nome`` vigente em ``data``."""
    doc = _load(nome)
    candidatas = []
    for v in doc["versoes"]:
        ini = _as_date(v["vigencia_inicio"])
        fim = _as_date(v.get("vigencia_fim"))
        if ini <= data and (fim is None or data <= fim):
            candidatas.append((ini, v))
    if not candidatas:
        raise RegraNaoEncontrada(f"Nenhuma versão de '{nome}' vigente em {data.isoformat()}")
    candidatas.sort(key=lambda t: t[0])
    versao = dict(candidatas[-1][1])
    versao["_fonte_legal"] = doc.get("fonte_legal")
    return versao


def listar_regras() -> list[dict[str, Any]]:
    out = []
    for p in sorted(RULES_DIR.glob("*.yaml")):
        doc = _load(p.stem)
        out.append({
            "nome": p.stem,
            "descricao": doc.get("descricao"),
            "fonte_legal": doc.get("fonte_legal"),
            "versoes": [
                {"vigencia_inicio": str(v["vigencia_inicio"]), "vigencia_fim": str(v.get("vigencia_fim") or "")}
                for v in doc["versoes"]
            ],
        })
    return out
