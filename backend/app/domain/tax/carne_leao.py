"""Carnê-Leão: cálculo mensal e exportação no leiaute oficial de importação do Carnê-Leão Web.

Leiaute conforme "Instruções para Utilização dos Arquivos de Modelos para Importação da
Escrituração no Carnê Leão Web" (Receita Federal, 2025): CSV separado por ';', sem cabeçalho,
até 1.000 linhas por arquivo, valores com vírgula decimal.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from ..money import ZERO, D, q2
from .irpf import irpf_mensal
from .rules import regra

CODIGOS_RENDIMENTO = {
    "trabalho_nao_assalariado": "R01.001.001",
    "aluguel": "R01.003.001",
    "outros": "R01.004.001",
}

# Plano de contas padrão do Carnê-Leão Web (P10 = dedutível no livro-caixa, P11 = não dedutível)
PLANO_CONTAS_PADRAO = {
    "P10.01.00001": "Água do escritório",
    "P10.01.00002": "Aluguel do escritório",
    "P10.01.00003": "Condomínio do escritório",
    "P10.01.00004": "Contribuições obrigatórias a entidades de classe (OAB)",
    "P10.01.00005": "Cópia e autenticação de documentos",
    "P10.01.00006": "Emolumentos pagos a terceiros",
    "P10.01.00007": "Energia do escritório",
    "P10.01.00008": "Gás do escritório",
    "P10.01.00009": "IPTU do escritório",
    "P10.01.00010": "ISS",
    "P10.01.00011": "Material de conservação e limpeza",
    "P10.01.00012": "Material de escritório",
    "P10.01.00013": "Remuneração a terceiros com vínculo, INSS e FGTS",
    "P10.01.00014": "Telefone do escritório",
    "P11.01.00002": "Aquisição de computador (não dedutível)",
    "P11.01.00004": "Aquisição de máquina e equipamento (não dedutível)",
    "P11.01.00007": "Combustível (não dedutível)",
    "P11.01.00010": "Locomoção e transporte (não dedutível)",
    "P11.01.00011": "Livros/revistas em geral (não dedutível)",
    "P11.01.00012": "Estacionamento (não dedutível)",
    "P11.01.00014": "Manutenção do veículo (não dedutível)",
    "P20.01.00001": "Previdência oficial (INSS)",
    "P20.01.00002": "Pensão alimentícia",
}


@dataclass
class Rendimento:
    data: dt.date
    tipo: str               # trabalho_nao_assalariado | aluguel | outros
    valor: object
    recebido_de: str        # PF | PJ | EX
    historico: str = ""
    cpf_titular: str = ""
    cpf_beneficiario: str = ""
    cnpj: str = ""
    irrf: object = 0
    deducao: object = 0     # aluguel: despesas dedutíveis (IPTU, condomínio, taxa de administração)


@dataclass
class Pagamento:
    data: dt.date
    codigo: str
    valor: object
    historico: str = ""
    competencia: str = ""   # mm/aaaa (previdência oficial)


def _num(v) -> str:
    return f"{q2(v):.2f}".replace(".", ",")


def _txt(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[;\r\n]", " ", s or "")).strip()[:200]


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def linha_rendimento(r: Rendimento, codigo_ocupacao: str) -> str:
    codigo = CODIGOS_RENDIMENTO[r.tipo]
    data = r.data.strftime("%d/%m/%Y")
    hist = _txt(r.historico) or "Rendimento"
    if r.tipo == "trabalho_nao_assalariado":
        if not codigo_ocupacao:
            raise ValueError("Informe o código de ocupação do Carnê-Leão nas configurações do sócio.")
        base = [data, codigo, codigo_ocupacao, _num(r.valor), "", hist, r.recebido_de]
        if r.recebido_de == "PF":
            benef = _digits(r.cpf_beneficiario)
            return ";".join(base + [_digits(r.cpf_titular), benef] + ([] if benef else ["S"]))
        if r.recebido_de == "PJ":
            irrf = D(r.irrf)
            return ";".join(base + ["", "", "", _digits(r.cnpj), "S" if irrf else "N"] + ([_num(irrf)] if irrf else []))
        return ";".join(base)
    ded = _num(r.deducao) if (r.tipo == "aluguel" and D(r.deducao)) else ""
    return ";".join([data, codigo, "", _num(r.valor), ded, hist, r.recebido_de])


def linha_pagamento(p: Pagamento) -> str:
    data = p.data.strftime("%d/%m/%Y")
    hist = _txt(p.historico) or PLANO_CONTAS_PADRAO.get(p.codigo, "Pagamento")
    if p.codigo.startswith("P20."):
        comp = p.competencia if p.codigo == "P20.01.00001" else ""
        return ";".join([data, p.codigo, _num(p.valor), hist, "", "", comp])
    return ";".join([data, p.codigo, _num(p.valor), hist])


def exportar_csv(linhas: list[str]) -> list[bytes]:
    """Gera um ou mais arquivos (máx. 1.000 linhas cada), codificados em ISO-8859-1 como os modelos oficiais."""
    arquivos = []
    for i in range(0, max(len(linhas), 1), 1000):
        bloco = linhas[i:i + 1000]
        arquivos.append(("\r\n".join(bloco)).encode("latin-1", errors="replace"))
    return arquivos


def calcular_mes(rendimentos: list[Rendimento], pagamentos: list[Pagamento], data: dt.date,
                 dependentes: int = 0, saldo_livro_caixa_anterior=0) -> dict:
    """Calcula o carnê-leão do mês. Rendimentos de PJ não entram na base (sofrem retenção na fonte)."""
    cfg = regra("irpf_mensal", data)
    trab = q2(sum((D(r.valor) for r in rendimentos if r.tipo == "trabalho_nao_assalariado" and r.recebido_de != "PJ"), ZERO))
    outros = q2(sum((D(r.valor) - D(r.deducao) for r in rendimentos if r.tipo != "trabalho_nao_assalariado" and r.recebido_de != "PJ"), ZERO))
    tributavel = q2(trab + outros)

    despesas_lc = q2(sum((D(p.valor) for p in pagamentos if p.codigo.startswith("P10.")), ZERO)) + D(saldo_livro_caixa_anterior)
    livro_caixa = min(despesas_lc, trab)
    saldo_transportar = q2(despesas_lc - livro_caixa)
    previdencia = q2(sum((D(p.valor) for p in pagamentos if p.codigo == "P20.01.00001"), ZERO))
    pensao = q2(sum((D(p.valor) for p in pagamentos if p.codigo == "P20.01.00002"), ZERO))
    legais = q2(livro_caixa + previdencia + pensao + D(cfg["deducao_dependente"]) * dependentes)
    simpl = min(D(cfg["desconto_simplificado"]), tributavel)
    usa_simpl = simpl > legais
    deducao = min(simpl if usa_simpl else legais, tributavel)
    base = q2(max(ZERO, tributavel - deducao))
    ir = irpf_mensal(base, tributavel, data)
    venc = _ultimo_dia_util_mes_seguinte(data)
    return {
        "competencia": data.strftime("%Y-%m"),
        "rendimentos_tributaveis": tributavel,
        "livro_caixa_deduzido": q2(livro_caixa),
        "saldo_livro_caixa_transportar": saldo_transportar if data.month < 12 else ZERO,
        "previdencia_oficial": previdencia,
        "pensao": pensao,
        "usa_desconto_simplificado": usa_simpl,
        "deducao_total": q2(deducao),
        "base_calculo": base,
        "imposto": ir.imposto,
        "darf_codigo": "0190",
        "vencimento": venc.isoformat(),
        "memoria": ir.memoria,
    }


def _ultimo_dia_util_mes_seguinte(data: dt.date) -> dt.date:
    from ..obrigacoes import _mes_seguinte, _ultimo_dia, ajustar_dia_util
    a, m = _mes_seguinte(data.year, data.month)
    return ajustar_dia_util(_ultimo_dia(a, m), "antecipa")
