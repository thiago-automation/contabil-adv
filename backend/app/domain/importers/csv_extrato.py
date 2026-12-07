"""Importação de extratos CSV com presets por banco e mapeamento genérico de colunas."""
from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .ofx import TransacaoImportada


@dataclass
class MapeamentoCSV:
    coluna_data: str
    coluna_descricao: str
    coluna_valor: str | None = None          # valor com sinal
    coluna_credito: str | None = None        # ou colunas separadas
    coluna_debito: str | None = None
    coluna_id: str | None = None
    formato_data: str = "%d/%m/%Y"
    decimal_virgula: bool = True
    pular_linhas: int = 0


PRESETS: dict[str, MapeamentoCSV] = {
    # Nubank conta: Data,Valor,Identificador,Descrição (data dd/mm/aaaa, ponto decimal)
    "nubank": MapeamentoCSV("Data", "Descrição", "Valor", coluna_id="Identificador", decimal_virgula=False),
    # Banco Inter: Data Lançamento;Histórico;Descrição;Valor;Saldo (5 linhas de cabeçalho)
    "inter": MapeamentoCSV("Data Lançamento", "Descrição", "Valor", pular_linhas=4),
    # Genérico: Data;Descrição;Valor
    "generico": MapeamentoCSV("Data", "Descrição", "Valor"),
}


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _num(txt: str, virgula: bool) -> Decimal:
    t = (txt or "").strip().replace("R$", "").replace(" ", "").replace("\xa0", "")
    if not t:
        return Decimal(0)
    if virgula:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return Decimal(t)
    except InvalidOperation as e:
        raise ValueError(f"Valor inválido: {txt!r}") from e


def parse_csv(raw: bytes, mapa: MapeamentoCSV) -> list[TransacaoImportada]:
    texto = _decode(raw)
    linhas = texto.splitlines()[mapa.pular_linhas:]
    amostra = "\n".join(linhas[:5])
    delim = ";" if amostra.count(";") >= amostra.count(",") else ","
    reader = csv.DictReader(io.StringIO("\n".join(linhas)), delimiter=delim)
    if reader.fieldnames:
        reader.fieldnames = [f.strip() for f in reader.fieldnames]
    out = []
    for i, row in enumerate(reader, start=1):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if not row.get(mapa.coluna_data):
            continue
        try:
            data = dt.datetime.strptime(row[mapa.coluna_data][:10], mapa.formato_data).date()
        except ValueError as e:
            raise ValueError(f"Linha {i}: data inválida {row[mapa.coluna_data]!r} (formato {mapa.formato_data})") from e
        if mapa.coluna_valor:
            valor = _num(row.get(mapa.coluna_valor, ""), mapa.decimal_virgula)
        else:
            valor = _num(row.get(mapa.coluna_credito or "", ""), mapa.decimal_virgula) - abs(
                _num(row.get(mapa.coluna_debito or "", ""), mapa.decimal_virgula))
        out.append(TransacaoImportada(data, valor, row.get(mapa.coluna_descricao, ""),
                                      row.get(mapa.coluna_id or "", "") if mapa.coluna_id else ""))
    return out
