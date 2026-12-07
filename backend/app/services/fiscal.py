"""Apurações de tributos da sociedade, pró-labore e distribuição de lucros (com lançamentos contábeis)."""
from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..domain.money import ZERO, D, q2
from ..domain.obrigacoes import _mes_seguinte, _ultimo_dia, ajustar_dia_util
from ..domain.tax import dividendos as divmod_
from ..domain.tax import presumido, simples
from ..domain.tax.prolabore import calcular_prolabore
from ..models import (
    Apuracao,
    DistribuicaoLucro,
    ProlaborePagamento,
    ReceitaHistorica,
    Sociedade,
    Socio,
)
from . import contabil as C


def sociedade(db: Session) -> Sociedade:
    s = db.scalar(select(Sociedade).limit(1))
    if not s:
        raise HTTPException(409, "Cadastre os dados da sociedade primeiro.")
    return s


def _mes(comp: str) -> tuple[dt.date, dt.date]:
    try:
        a, m = map(int, comp.split("-"))
        ini = dt.date(a, m, 1)
    except ValueError:
        raise HTTPException(422, "Competência deve estar no formato AAAA-MM")
    return ini, _ultimo_dia(a, m)


def _meses_entre(a: dt.date, b: dt.date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def receita_mes(db: Session, ano: int, mes: int) -> object:
    hist = db.get(ReceitaHistorica, f"{ano:04d}-{mes:02d}")
    if hist:
        return D(hist.valor)
    return C.receita_bruta(db, dt.date(ano, mes, 1), _ultimo_dia(ano, mes))


def _salvar(db: Session, tipo: str, comp: str, valor, detalhe: dict, venc: dt.date) -> Apuracao:
    ap = db.scalar(select(Apuracao).where(Apuracao.tipo == tipo, Apuracao.competencia == comp))
    if ap and ap.status == "paga":
        raise HTTPException(409, f"Apuração {tipo} {comp} já está paga; estorne o pagamento para recalcular.")
    if not ap:
        ap = Apuracao(tipo=tipo, competencia=comp)
        db.add(ap)
    ap.valor, ap.detalhe, ap.vencimento, ap.status = q2(valor), _json(detalhe), venc, "calculada"
    db.commit()
    db.refresh(ap)
    return ap


def _json(o):
    if isinstance(o, dict):
        return {k: _json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json(v) for v in o]
    if hasattr(o, "quantize"):
        return str(o)
    return o


def apurar_das(db: Session, comp: str, salvar=True) -> dict:
    s = sociedade(db)
    ini, fim = _mes(comp)
    receita = C.receita_bruta(db, ini, fim)
    meses_ant = max(0, _meses_entre(s.inicio_atividade.replace(day=1), ini))
    anteriores = []
    for k in range(min(12, meses_ant), 0, -1):
        a, m = _mes_seguinte(ini.year, ini.month, -k)
        anteriores.append(receita_mes(db, a, m))
    rbt, mem_rbt = simples.rbt12(anteriores, receita, meses_ant)
    iss_ret = C.receita_com_iss_retido(db, ini, fim)
    res = simples.calcular_das(receita, rbt, ini, iss_ret)
    res["memoria"].insert(0, mem_rbt)
    res["iss_retido_compensado"] = q2(iss_ret * D(res["aliquota_efetiva"]) / 100) if iss_ret else ZERO
    a, m = _mes_seguinte(ini.year, ini.month)
    venc = ajustar_dia_util(dt.date(a, m, 20), "posterga")
    res["vencimento"] = venc.isoformat()
    if salvar:
        res["apuracao_id"] = _salvar(db, "DAS", comp, res["valor_das"], res, venc).id
    return res


def apurar_presumido_trimestre(db: Session, ano: int, trimestre: int, salvar=True) -> dict:
    meses = [3 * (trimestre - 1) + i for i in (1, 2, 3)]
    ini, fim = dt.date(ano, meses[0], 1), _ultimo_dia(ano, meses[-1])
    receitas = [C.receita_bruta(db, dt.date(ano, m, 1), _ultimo_dia(ano, m)) for m in meses]
    irrf = C.movimento_conta(db, "irrf_recuperar", ini, fim)[0]
    csrf = C.movimento_conta(db, "csrf_recuperar", ini, fim)[0]
    csll_ret = q2(csrf * D("1") / D("4.65"))
    res = presumido.apurar_trimestre(receitas, ini, irrf, csll_ret)
    res["irrf_compensado"], res["csll_compensada"] = q2(irrf), csll_ret
    a, m = _mes_seguinte(ano, meses[-1])
    venc = ajustar_dia_util(_ultimo_dia(a, m), "antecipa")
    res["vencimento"] = venc.isoformat()
    if salvar:
        res["apuracao_id"] = _salvar(db, "IRPJ_CSLL", f"{ano}-T{trimestre}", res["total"], res, venc).id
    return res


def apurar_pis_cofins_iss(db: Session, comp: str, salvar=True) -> dict:
    s = sociedade(db)
    ini, fim = _mes(comp)
    receita = C.receita_bruta(db, ini, fim)
    csrf = C.movimento_conta(db, "csrf_recuperar", ini, fim)[0]
    pis_ret, cofins_ret = q2(csrf * D("0.65") / D("4.65")), q2(csrf * D("3") / D("4.65"))
    pc = presumido.apurar_pis_cofins(receita, ini, pis_ret, cofins_ret)
    pc["pis_compensado"], pc["cofins_compensada"] = pis_ret, cofins_ret
    profissionais = len(db.scalars(select(Socio).where(Socio.ativo.is_(True))).all()) or 1
    iss_ret = C.movimento_conta(db, "iss_retido", ini, fim)[0]
    iss = presumido.calcular_iss(receita, s.aliquota_iss, s.iss_fixo_por_profissional, profissionais, iss_ret)
    iss["iss_compensado"] = q2(iss_ret) if iss["modalidade"] == "aliquota" else ZERO
    a, m = _mes_seguinte(ini.year, ini.month)
    v_pc = ajustar_dia_util(dt.date(a, m, 25), "antecipa")
    v_iss = ajustar_dia_util(dt.date(a, m, min(s.dia_vencimento_iss or 10, 28)), "posterga")
    out = {"pis_cofins": {**pc, "vencimento": v_pc.isoformat()}, "iss": {**iss, "vencimento": v_iss.isoformat()}}
    if salvar:
        out["pis_cofins"]["apuracao_id"] = _salvar(db, "PIS_COFINS", comp, pc["pis_devido"] + pc["cofins_devida"], out["pis_cofins"], v_pc).id
        out["iss"]["apuracao_id"] = _salvar(db, "ISS", comp, iss["valor"], out["iss"], v_iss).id
    return out


def pagar_apuracao(db: Session, ap: Apuracao, data: dt.date, conta_bancaria_id: int) -> Apuracao:
    if ap.status == "paga":
        raise HTTPException(409, "Apuração já paga")
    det = ap.detalhe or {}
    banco = C.conta_banco(db, conta_bancaria_id)
    valor = q2(ap.valor)
    partidas = [{"conta_id": banco.id, "credito": valor}]
    if ap.tipo == "DAS":
        comp_iss = D(det.get("iss_retido_compensado") or 0)
        partidas.append({"conta_id": C.conta(db, "desp_das").id, "debito": valor + comp_iss})
        if comp_iss:
            partidas.append({"conta_id": C.conta(db, "iss_retido").id, "credito": comp_iss})
    elif ap.tipo == "IRPJ_CSLL":
        irrf, csll = D(det.get("irrf_compensado") or 0), D(det.get("csll_compensada") or 0)
        usado_irrf = min(irrf, D(det.get("irpj", 0)) + D(det.get("adicional_irpj", 0)))
        usado_csll = min(csll, D(det.get("csll", 0)))
        partidas.append({"conta_id": C.conta(db, "desp_irpj_csll").id, "debito": q2(valor + usado_irrf + usado_csll)})
        if usado_irrf:
            partidas.append({"conta_id": C.conta(db, "irrf_recuperar").id, "credito": usado_irrf})
        if usado_csll:
            partidas.append({"conta_id": C.conta(db, "csrf_recuperar").id, "credito": usado_csll})
    elif ap.tipo == "PIS_COFINS":
        comp = D(det.get("pis_compensado") or 0) + D(det.get("cofins_compensada") or 0)
        comp = min(comp, D(det.get("pis", 0)) + D(det.get("cofins", 0)))
        partidas.append({"conta_id": C.conta(db, "desp_pis_cofins").id, "debito": q2(valor + comp)})
        if comp:
            partidas.append({"conta_id": C.conta(db, "csrf_recuperar").id, "credito": q2(comp)})
    elif ap.tipo == "ISS":
        comp = D(det.get("iss_compensado") or 0)
        partidas.append({"conta_id": C.conta(db, "desp_iss").id, "debito": q2(valor + comp)})
        if comp:
            partidas.append({"conta_id": C.conta(db, "iss_retido").id, "credito": q2(comp)})
    else:
        raise HTTPException(422, f"Tipo de apuração desconhecido: {ap.tipo}")
    lanc = C.criar_lancamento(db, data, f"Pagamento {ap.tipo} {ap.competencia}", partidas, origem="apuracao", commit=False)
    ap.status, ap.lancamento_pagamento_id = "paga", lanc.id
    db.commit()
    db.refresh(ap)
    return ap


def estornar_pagamento(db: Session, ap: Apuracao) -> Apuracao:
    if ap.lancamento_pagamento_id:
        from ..models import Lancamento
        lanc = db.get(Lancamento, ap.lancamento_pagamento_id)
        if lanc:
            C.checar_periodo_aberto(db, lanc.data)
            db.delete(lanc)
    ap.status, ap.lancamento_pagamento_id = "calculada", None
    db.commit()
    db.refresh(ap)
    return ap


# ---------------------------------------------------------------- pró-labore
def pagar_prolabore(db: Session, socio_id: int, competencia: str, data_pagamento: dt.date, conta_bancaria_id: int,
                    bruto=None) -> ProlaborePagamento:
    comp = competencia
    socio = db.get(Socio, socio_id)
    if not socio:
        raise HTTPException(404, "Sócio não encontrado")
    if db.scalar(select(ProlaborePagamento).where(ProlaborePagamento.socio_id == socio_id, ProlaborePagamento.competencia == comp)):
        raise HTTPException(409, f"Pró-labore de {comp} já registrado para este sócio")
    ini, _ = _mes(comp)
    calc = calcular_prolabore(bruto if bruto is not None else socio.prolabore_mensal, ini, socio.dependentes)
    banco = C.conta_banco(db, conta_bancaria_id)
    partidas = [
        {"conta_id": C.conta(db, "desp_prolabore").id, "debito": calc["bruto"]},
        {"conta_id": C.conta(db, "inss_recolher").id, "credito": calc["inss_segurado"]},
        {"conta_id": C.conta(db, "irrf_recolher").id, "credito": calc["irrf"]},
        {"conta_id": banco.id, "credito": calc["liquido"]},
    ]
    lanc = C.criar_lancamento(db, data_pagamento, f"Pró-labore {comp} - {socio.nome}", partidas, origem="prolabore",
                              socio_id=socio.id, commit=False)
    if calc["inss_patronal"]:
        C.criar_lancamento(db, data_pagamento, f"INSS patronal (CPP 20%) s/ pró-labore {comp} - {socio.nome}", [
            {"conta_id": C.conta(db, "desp_inss_patronal").id, "debito": calc["inss_patronal"]},
            {"conta_id": C.conta(db, "inss_recolher").id, "credito": calc["inss_patronal"]},
        ], origem="prolabore", socio_id=socio.id, commit=False)
    pp = ProlaborePagamento(socio_id=socio.id, competencia=comp, data_pagamento=data_pagamento, bruto=calc["bruto"],
                            inss_segurado=calc["inss_segurado"], irrf=calc["irrf"], inss_patronal=calc["inss_patronal"],
                            liquido=calc["liquido"], detalhe=_json(calc), lancamento_id=lanc.id)
    db.add(pp)
    db.commit()
    db.refresh(pp)
    return pp


def recolher_obrigacao(db: Session, chave_passivo: str, valor, data: dt.date, conta_bancaria_id: int, historico: str):
    if chave_passivo not in {"inss_recolher", "irrf_recolher", "das_recolher", "iss_recolher", "pis_cofins_recolher",
                             "irpj_csll_recolher", "fornecedores", "lucros_pagar"}:
        raise HTTPException(422, "Conta de obrigação inválida")
    banco = C.conta_banco(db, conta_bancaria_id)
    return C.criar_lancamento(db, data, historico, [
        {"conta_id": C.conta(db, chave_passivo).id, "debito": q2(valor)},
        {"conta_id": banco.id, "credito": q2(valor)},
    ], origem="apuracao")


# ---------------------------------------------------------------- lucros
def limite_distribuivel(db: Session, ano: int) -> dict:
    s = sociedade(db)
    ini, fim = dt.date(ano, 1, 1), dt.date(ano, 12, 31)
    rb = C.receita_bruta(db, ini, fim)
    aps = db.scalars(select(Apuracao).where(Apuracao.competencia.like(f"{ano}-%"))).all()
    if s.regime == "simples":
        irpj = sum((D((a.detalhe or {}).get("tributos", {}).get("IRPJ", 0)) for a in aps if a.tipo == "DAS"), ZERO)
        presumido_isento = simples.lucro_presumido_isento(rb, irpj, ini)
        mem = f"32% × receita bruta R$ {rb} − IRPJ contido no DAS R$ {q2(irpj)}"
    else:
        tot = {"irpj": ZERO, "csll": ZERO, "pis": ZERO, "cofins": ZERO}
        for a in aps:
            d = a.detalhe or {}
            if a.tipo == "IRPJ_CSLL":
                tot["irpj"] += D(d.get("irpj", 0)) + D(d.get("adicional_irpj", 0))
                tot["csll"] += D(d.get("csll", 0))
            elif a.tipo == "PIS_COFINS":
                tot["pis"] += D(d.get("pis", 0))
                tot["cofins"] += D(d.get("cofins", 0))
        presumido_isento = presumido.lucro_presumido_isento(rb, tot["irpj"], tot["csll"], tot["pis"], tot["cofins"], ini)
        mem = f"32% × receita bruta R$ {rb} − IRPJ − CSLL − PIS − COFINS"
    resultado_ano = C.dre(db, ini, fim)["resultado"]
    saldo_lucros = C.saldo_conta(db, "lucros_acumulados", fim)
    contabil_disponivel = q2(C.resultado_acumulado(db, fim) + saldo_lucros)
    distribuido = q2(sum((D(d.valor) for d in db.scalars(select(DistribuicaoLucro).where(
        DistribuicaoLucro.ano_apuracao_lucro == ano)).all()), ZERO))
    aplicavel = contabil_disponivel if s.escrituracao_completa else q2(presumido_isento - distribuido)
    return {
        "ano": ano, "receita_bruta": rb, "resultado_contabil_ano": resultado_ano,
        "lucro_presumido_isento": presumido_isento, "memoria_presumido": mem,
        "saldo_contabil_disponivel": contabil_disponivel, "distribuido_no_ano": distribuido,
        "escrituracao_completa": s.escrituracao_completa, "limite_disponivel": aplicavel,
        "observacao": ("Com escrituração contábil completa, o limite é o lucro contábil apurado. Sem ela, valores acima "
                       "da presunção são tributáveis na pessoa física."),
    }


def distribuir_lucro(db: Session, socio_id: int, data: dt.date, valor, ano_apuracao: int, transicao: bool,
                     conta_bancaria_id: int, observacao: str | None = None) -> dict:
    socio = db.get(Socio, socio_id)
    if not socio:
        raise HTTPException(404, "Sócio não encontrado")
    valor = q2(valor)
    if transicao and ano_apuracao > 2025:
        raise HTTPException(422, "A regra de transição só se aplica a lucros apurados até 2025.")
    ini_mes = data.replace(day=1)
    fim_mes = _ultimo_dia(data.year, data.month)
    no_mes = db.scalars(select(DistribuicaoLucro).where(
        DistribuicaoLucro.socio_id == socio_id, DistribuicaoLucro.data >= ini_mes, DistribuicaoLucro.data <= fim_mes,
        DistribuicaoLucro.transicao_ate_2025.is_(False))).all()
    irrf = ZERO
    calc = {"irrf": ZERO, "memoria": ["Lucro de transição (apurado até 2025 e aprovado até 31/12/2025): sem IRRF."]}
    if not transicao:
        calc = divmod_.irrf_dividendos_mes([d.valor for d in no_mes] + [valor], data)
        ja_retido = sum((D(d.irrf) for d in no_mes), ZERO)
        irrf = q2(max(ZERO, calc["irrf"] - ja_retido))
        if ja_retido and irrf:
            calc["memoria"].append(f"IRRF já retido no mês R$ {q2(ja_retido)}; retenção complementar nesta distribuição R$ {irrf}")
    if irrf >= valor:
        raise HTTPException(422, "IRRF maior que o valor distribuído")
    limite = limite_distribuivel(db, ano_apuracao)
    alertas = []
    if valor > limite["limite_disponivel"]:
        alertas.append(f"Valor acima do limite disponível calculado (R$ {limite['limite_disponivel']}).")
    banco = C.conta_banco(db, conta_bancaria_id)
    lanc = C.criar_lancamento(db, data, f"Distribuição de lucros {ano_apuracao} - {socio.nome}", [
        {"conta_id": C.conta(db, "lucros_acumulados").id, "debito": valor},
        {"conta_id": C.conta(db, "irrf_recolher").id, "credito": irrf},
        {"conta_id": banco.id, "credito": q2(valor - irrf)},
    ], origem="distribuicao", socio_id=socio.id, commit=False)
    dist = DistribuicaoLucro(socio_id=socio.id, data=data, valor=valor, ano_apuracao_lucro=ano_apuracao,
                             transicao_ate_2025=transicao, irrf=irrf, observacao=observacao, lancamento_id=lanc.id)
    db.add(dist)
    db.commit()
    return {"id": dist.id, "valor": valor, "irrf": irrf, "liquido": q2(valor - irrf), "memoria": calc["memoria"], "alertas": alertas}
