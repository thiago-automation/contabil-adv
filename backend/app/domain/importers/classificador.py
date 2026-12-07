"""Classificação automática de transações importadas por regras (texto do histórico → conta contábil)."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Regra:
    id: int
    padrao: str           # texto ou regex (prefixo "re:")
    conta_id: int
    sentido: str = "ambos"  # entrada | saida | ambos
    prioridade: int = 0


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def classificar(descricao: str, valor, regras: list[Regra]) -> Regra | None:
    desc = normalizar(descricao)
    sentido = "entrada" if valor > 0 else "saida"
    for r in sorted(regras, key=lambda r: -r.prioridade):
        if r.sentido not in ("ambos", sentido):
            continue
        if r.padrao.startswith("re:"):
            if re.search(r.padrao[3:], desc, re.IGNORECASE):
                return r
        elif normalizar(r.padrao) in desc:
            return r
    return None


def hash_transacao(conta_bancaria_id: int, data, valor, descricao: str, id_externo: str = "") -> str:
    chave = f"{conta_bancaria_id}|{id_externo}" if id_externo else f"{conta_bancaria_id}|{data}|{valor}|{normalizar(descricao)}"
    return hashlib.sha256(chave.encode()).hexdigest()
