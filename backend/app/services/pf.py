"""Pessoa física do sócio: Carnê-Leão e dossiê da DIRPF."""
from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..domain.money import ZERO, D, q2
from ..domain.obrigacoes import _ultimo_dia
from ..domain.tax import carne_leao as CL
from ..domain.tax.dirpf import simular
from ..domain.tax.dividendos import irpfm_estimado
from ..models import (
    DistribuicaoLucro,
    ItemDIRPF,
    PagamentoPF,
    ProlaborePagamento,
    RendimentoPF,
    Socio,
)
from .fiscal import sociedade

CODIGOS_SAUDE = {"09", "10", "11", "12", "13", "14", "15", "21", "22", "26"}
CODIGOS_EDUCACAO = {"01", "02"}
CODIGO_PGBL = "36"


def _socio(db: Session, socio_id: int) -> Socio:
    s = db.get(Socio, socio_id)
    if not s:
        raise HTTPException(404, "Sócio não encontrado")
    return s


def _rend(r: RendimentoPF) -> CL.Rendimento:
    return CL.Rendimento(r.data, r.tipo, r.valor, r.recebido_de, r.historico or "", r.cpf_titular or "",
                         r.cpf_beneficiario or "", r.cnpj or "", r.irrf, r.deducao)


def _pag(p: PagamentoPF) -> CL.Pagamento:
    comp = ""
    if p.competencia:
        a, m = p.competencia.split("-")
        comp = f"{m}/{a}"
    return CL.Pagamento(p.data, p.codigo, p.valor, p.historico or "", comp)


def _do_periodo(db, model, socio_id, ini, fim):
    return db.scalars(select(model).where(model.socio_id == socio_id, model.data >= ini, model.data <= fim)
                      .order_by(model.data)).all()


def carne_leao_ano(db: Session, socio_id: int, ano: int) -> list[dict]:
    socio = _socio(db, socio_id)
    saldo_lc = ZERO
    meses = []
    for m in range(1, 13):
        ini, fim = dt.date(ano, m, 1), _ultimo_dia(ano, m)
        rends = [_rend(r) for r in _do_periodo(db, RendimentoPF, socio_id, ini, fim)]
        pags = [_pag(p) for p in _do_periodo(db, PagamentoPF, socio_id, ini, fim)]
        res = CL.calcular_mes(rends, pags, ini, socio.dependentes, saldo_lc)
        saldo_lc = D(res["saldo_livro_caixa_transportar"])
        res["rendimentos_pj"] = q2(sum((D(r.valor) for r in rends if r.recebido_de == "PJ"), ZERO))
        res["irrf_pj"] = q2(sum((D(r.irrf) for r in rends if r.recebido_de == "PJ"), ZERO))
        meses.append(res)
    return meses


def exportar_carne_leao(db: Session, socio_id: int, ini: dt.date, fim: dt.date, tipo: str) -> list[bytes]:
    socio = _socio(db, socio_id)
    if tipo == "rendimentos":
        try:
            linhas = [CL.linha_rendimento(_rend(r), socio.codigo_ocupacao_carne_leao or "")
                      for r in _do_periodo(db, RendimentoPF, socio_id, ini, fim)]
        except ValueError as e:
            raise HTTPException(422, str(e))
    elif tipo == "pagamentos":
        linhas = [CL.linha_pagamento(_pag(p)) for p in _do_periodo(db, PagamentoPF, socio_id, ini, fim)]
    else:
        raise HTTPException(422, "tipo deve ser 'rendimentos' ou 'pagamentos'")
    if not linhas:
        raise HTTPException(404, "Nenhum lançamento no período")
    return CL.exportar_csv(linhas)


def dossie_dirpf(db: Session, socio_id: int, ano: int) -> dict:
    socio = _socio(db, socio_id)
    soc = sociedade(db)
    ini, fim = dt.date(ano, 1, 1), dt.date(ano, 12, 31)

    pls = db.scalars(select(ProlaborePagamento).where(ProlaborePagamento.socio_id == socio_id,
                                                      ProlaborePagamento.data_pagamento >= ini,
                                                      ProlaborePagamento.data_pagamento <= fim)).all()
    pl_bruto = q2(sum((D(p.bruto) for p in pls), ZERO))
    pl_inss = q2(sum((D(p.inss_segurado) for p in pls), ZERO))
    pl_irrf = q2(sum((D(p.irrf) for p in pls), ZERO))

    dists = _do_periodo(db, DistribuicaoLucro, socio_id, ini, fim)
    lucros = q2(sum((D(d.valor) for d in dists), ZERO))
    irrf_div = q2(sum((D(d.irrf) for d in dists), ZERO))

    cl = carne_leao_ano(db, socio_id, ano)
    cl_trib = q2(sum((D(m["rendimentos_tributaveis"]) for m in cl), ZERO))
    cl_lc = q2(sum((D(m["livro_caixa_deduzido"]) for m in cl), ZERO))
    cl_imposto = q2(sum((D(m["imposto"]) for m in cl), ZERO))
    pj_ext = q2(sum((D(m["rendimentos_pj"]) for m in cl), ZERO))
    pj_ext_irrf = q2(sum((D(m["irrf_pj"]) for m in cl), ZERO))
    pags_pf = _do_periodo(db, PagamentoPF, socio_id, ini, fim)
    prev_cl = q2(sum((D(p.valor) for p in pags_pf if p.codigo == "P20.01.00001"), ZERO))
    pensao = q2(sum((D(p.valor) for p in pags_pf if p.codigo == "P20.01.00002"), ZERO))

    itens = db.scalars(select(ItemDIRPF).where(ItemDIRPF.socio_id == socio_id, ItemDIRPF.ano == ano)).all()
    pagamentos = [i for i in itens if i.ficha == "pagamento"]
    saude = q2(sum((D(i.valor) for i in pagamentos if (i.codigo or "") in CODIGOS_SAUDE), ZERO))
    educ_por_pessoa: dict[str, object] = {}
    for i in pagamentos:
        if (i.codigo or "") in CODIGOS_EDUCACAO:
            k = i.documento or "titular"
            educ_por_pessoa[k] = D(educ_por_pessoa.get(k, 0)) + D(i.valor)
    pgbl = q2(sum((D(i.valor) for i in pagamentos if i.codigo == CODIGO_PGBL), ZERO))

    rend_trib = q2(pl_bruto + cl_trib + pj_ext)
    sim = simular(ano, rend_trib, previdencia_oficial=pl_inss + prev_cl, dependentes=socio.dependentes,
                  despesas_saude=saude, despesas_educacao_por_pessoa=list(educ_por_pessoa.values()), pgbl=pgbl,
                  pensao=pensao, livro_caixa=cl_lc, imposto_retido=pl_irrf + pj_ext_irrf, carne_leao_pago=cl_imposto)
    ir_tabela = min(D(sim["completo"]["imposto_devido"]), D(sim["simplificado"]["imposto_devido"]))
    irpfm = irpfm_estimado(rend_trib + lucros, ir_tabela, irrf_div, ano)

    part = D(socio.participacao) / 100
    bens = [{"grupo": "03", "codigo": "02", "discriminacao": f"Quotas de capital da {soc.razao_social}, CNPJ {soc.cnpj}",
             "cnpj": soc.cnpj, "situacao_atual": q2(D(soc.capital_social) * part), "situacao_anterior": None}]
    for i in itens:
        if i.ficha == "bem":
            bens.append({"grupo": (i.extra or {}).get("grupo"), "codigo": i.codigo, "discriminacao": i.descricao,
                         "cnpj": i.documento, "situacao_atual": q2(i.valor), "situacao_anterior": q2(i.valor_anterior)})

    return {
        "ano_calendario": ano, "exercicio": ano + 1,
        "contribuinte": {"nome": socio.nome, "cpf": socio.cpf, "ocupacao": "Advogado", "dependentes": socio.dependentes},
        "fichas": {
            "rendimentos_tributaveis_pj": [
                {"fonte": soc.razao_social, "cnpj": soc.cnpj, "rendimentos": pl_bruto, "previdencia_oficial": pl_inss,
                 "imposto_retido": pl_irrf, "descricao": "Pró-labore"},
                *([{"fonte": "Outras PJ (ver Carnê-Leão)", "cnpj": "", "rendimentos": pj_ext, "previdencia_oficial": ZERO,
                    "imposto_retido": pj_ext_irrf, "descricao": "Serviços prestados como PF a PJ"}] if pj_ext else []),
            ],
            "rendimentos_isentos": [
                {"linha": "09", "tipo": "Lucros e dividendos recebidos", "fonte": soc.razao_social, "cnpj": soc.cnpj, "valor": lucros},
            ],
            "irrf_dividendos_lei_15270": irrf_div,
            "carne_leao": {"meses": [{"competencia": m["competencia"], "tributavel": m["rendimentos_tributaveis"],
                                      "livro_caixa": m["livro_caixa_deduzido"], "imposto": m["imposto"]} for m in cl],
                           "total_tributavel": cl_trib, "total_livro_caixa": cl_lc, "total_imposto": cl_imposto,
                           "instrucao": "Importe o demonstrativo do Carnê-Leão Web no programa da DIRPF (menu Importar > Carnê-Leão)."},
            "pagamentos_efetuados": [{"codigo": i.codigo, "descricao": i.descricao, "cpf_cnpj": i.documento, "valor": q2(i.valor)} for i in pagamentos],
            "bens_e_direitos": bens,
            "dividas": [{"codigo": i.codigo, "discriminacao": i.descricao, "situacao_atual": q2(i.valor),
                         "situacao_anterior": q2(i.valor_anterior)} for i in itens if i.ficha == "divida"],
        },
        "simulacao": sim,
        "irpfm": irpfm,
        "avisos": [
            "Confira os valores com os informes de rendimentos oficiais (sociedade, bancos, corretoras).",
            "A DIRPF não possui leiaute público de importação: use este dossiê como roteiro de preenchimento no PGD.",
        ],
    }
