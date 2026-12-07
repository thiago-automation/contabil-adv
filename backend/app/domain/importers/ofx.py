"""Parser de extratos OFX (SGML 1.x e XML 2.x) sem dependências externas."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass
class TransacaoImportada:
    data: dt.date
    valor: Decimal          # positivo = crédito (entrada), negativo = débito (saída)
    descricao: str
    id_externo: str = ""


def _decode(raw: bytes) -> str:
    head = raw[:600].decode("ascii", errors="ignore").upper()
    if "CHARSET:1252" in head or "ENCODING=\"WINDOWS-1252\"" in head or "CHARSET:ISO-8859-1" in head:
        return raw.decode("cp1252", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _campo(bloco: str, tag: str) -> str:
    m = re.search(rf"<{tag}>([^<\r\n]*)", bloco, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _valor(txt: str) -> Decimal:
    t = txt.strip().replace(" ", "")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation as e:
        raise ValueError(f"Valor inválido no OFX: {txt!r}") from e


def parse_ofx(raw: bytes) -> list[TransacaoImportada]:
    texto = _decode(raw)
    blocos = re.findall(r"<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|(?=</BANKTRANLIST>))", texto, re.IGNORECASE | re.DOTALL)
    if not blocos and "<OFX" not in texto.upper():
        raise ValueError("Arquivo não parece ser um OFX válido.")
    out = []
    for b in blocos:
        data_txt = _campo(b, "DTPOSTED")[:8]
        if not data_txt:
            continue
        data = dt.date(int(data_txt[:4]), int(data_txt[4:6]), int(data_txt[6:8]))
        memo = _campo(b, "MEMO")
        nome = _campo(b, "NAME")
        desc = " - ".join(x for x in (nome, memo) if x) or _campo(b, "TRNTYPE")
        out.append(TransacaoImportada(data, _valor(_campo(b, "TRNAMT")), desc, _campo(b, "FITID")))
    return out
