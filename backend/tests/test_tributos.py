import datetime as dt
from decimal import Decimal as D

import pytest

from app.domain.tax import dividendos, presumido, simples
from app.domain.tax.comparador import comparar
from app.domain.tax.dirpf import simular
from app.domain.tax.irpf import irpf_mensal
from app.domain.tax.prolabore import calcular_prolabore
from app.domain.tax.rules import RegraNaoEncontrada, regra

JAN26 = dt.date(2026, 1, 1)


def test_regra_por_vigencia():
    assert regra("inss", dt.date(2025, 6, 1))["teto"] == 8157.41
    assert regra("inss", JAN26)["teto"] == 8475.55
    with pytest.raises(RegraNaoEncontrada):
        regra("reducao_irpf", dt.date(2025, 12, 31))


# ----------------------------------------------------------------- Simples Anexo IV
def test_das_faixa1():
    r = simples.calcular_das(10000, 120000, JAN26)
    assert r["faixa"] == 1
    assert r["aliquota_efetiva"] == D("4.5000")
    assert r["valor_das"] == D("450.00")


def test_das_faixa2_aliquota_efetiva():
    # RBT12 250.000 → (250000×9% − 8100)/250000 = 5,76%
    r = simples.calcular_das(20000, 250000, JAN26)
    assert r["faixa"] == 2
    assert r["aliquota_efetiva"] == D("5.7600")
    assert r["valor_das"] == D("1152.00")
    assert sum(r["tributos"].values()) == r["valor_das"]


def test_das_teto_iss_5_porcento():
    # Faixa 5 com RBT12 3,5 mi: efetiva = (3.5M×22% − 183.780)/3.5M = 16,749%; ISS 40% = 6,7% > 5% → limita
    r = simples.calcular_das(300000, 3500000, JAN26)
    assert r["tributos"]["ISS"] == D("15000.00")  # 5% de 300 mil
    assert any("limitado a 5%" in m for m in r["memoria"])


def test_das_iss_retido_reduz_guia():
    sem = simples.calcular_das(10000, 120000, JAN26)
    com = simples.calcular_das(10000, 120000, JAN26, receita_com_iss_retido=10000)
    assert sem["valor_das"] - com["valor_das"] == D("200.25")  # 10000 × 4,5% × 44,5%


def test_rbt12_proporcional():
    v, _ = simples.rbt12([], 15000, 0)
    assert v == D("180000.00")
    v, _ = simples.rbt12([10000, 20000], 0, 2)
    assert v == D("180000.00")  # média 15 mil × 12
    v, _ = simples.rbt12([10000] * 12, 0, 30)
    assert v == D("120000.00")


# ----------------------------------------------------------------- Presumido
def test_presumido_trimestre_com_adicional():
    r = presumido.apurar_trimestre([100000, 100000, 100000], JAN26)
    # base 96.000; IRPJ 14.400; adicional (96.000 − 60.000)×10% = 3.600; CSLL 8.640
    assert r["base_irpj"] == D("96000.00")
    assert r["irpj"] == D("14400.00")
    assert r["adicional_irpj"] == D("3600.00")
    assert r["csll"] == D("8640.00")
    assert r["total"] == D("26640.00")


def test_presumido_retencoes_compensam():
    r = presumido.apurar_trimestre([50000, 0, 0], JAN26, irrf_retido=750, csll_retida=500)
    assert r["irpj_devido"] == D("1650.00")  # 16.000 × 15% = 2.400 − 750
    assert r["csll_devida"] == D("940.00")   # 1.440 − 500


def test_pis_cofins_e_iss():
    pc = presumido.apurar_pis_cofins(10000, JAN26)
    assert (pc["pis"], pc["cofins"]) == (D("65.00"), D("300.00"))
    assert presumido.calcular_iss(10000, aliquota_municipal=5)["valor"] == D("500.00")
    assert presumido.calcular_iss(10000, iss_fixo_por_profissional=120, profissionais=2)["valor"] == D("240.00")


# ----------------------------------------------------------------- IRPF / pró-labore
def test_irpf_isencao_5_mil_2026():
    # 5.000 − desconto simplificado 607,20 = 4.392,80 → imposto de tabela 312,89, totalmente reduzido
    r = irpf_mensal(D("4392.80"), 5000, JAN26)
    assert r.imposto_tabela == D("312.89")
    assert r.imposto == D("0.00")


def test_irpf_reducao_gradual():
    # rendimento 6.000: redução = 978,62 − 0,133145×6000 = 179,75
    base = D("6000") - D("607.20")
    r = irpf_mensal(base, 6000, JAN26)
    assert r.reducao == D("179.75")


def test_irpf_sem_reducao_2025():
    r = irpf_mensal(4500, 5000, dt.date(2025, 10, 1))
    assert r.reducao == 0 and r.imposto > 0


def test_prolabore_teto_inss():
    r = calcular_prolabore(15000, JAN26)
    assert r["inss_segurado"] == D("932.31")  # 11% × 8.475,55
    assert r["inss_patronal"] == D("3000.00")
    # base IR = 15000 − 932,31 = 14067,69 → 27,5% − 908,73 = 2959,88475 → 2959,88
    assert r["irrf"] == D("2959.88")
    assert r["liquido"] == D("11107.81")


def test_prolabore_ate_5_mil_sem_irrf():
    r = calcular_prolabore(5000, JAN26)
    assert r["irrf"] == D("0.00")
    assert r["inss_segurado"] == D("550.00")


# ----------------------------------------------------------------- dividendos
def test_dividendos_abaixo_limite():
    assert dividendos.irrf_dividendos_mes([30000, 20000], JAN26)["irrf"] == 0


def test_dividendos_acima_limite_tributa_total():
    r = dividendos.irrf_dividendos_mes([60000], JAN26)
    assert r["irrf"] == D("6000.00")


def test_dividendos_2025_isentos():
    assert dividendos.irrf_dividendos_mes([500000], dt.date(2025, 12, 1))["irrf"] == 0


def test_irpfm():
    assert not dividendos.irpfm_estimado(500000, 0, 0, 2026)["aplica"]
    r = dividendos.irpfm_estimado(900000, 20000, 0, 2026)
    assert r["aliquota"] == D("5.00")
    assert r["imposto_minimo"] == D("45000.00")
    assert r["complemento"] == D("25000.00")
    assert dividendos.irpfm_estimado(2000000, 0, 0, 2026)["aliquota"] == D("10.00")


# ----------------------------------------------------------------- DIRPF / comparador
def test_dirpf_recomenda_modelo():
    r = simular(2026, 120000, previdencia_oficial=11187.72, despesas_saude=30000, imposto_retido=15000)
    assert r["recomendado"] == "completo"
    r2 = simular(2026, 120000, imposto_retido=15000)
    assert r2["simplificado"]["desconto"] == D("16754.34")


def test_dirpf_isencao_anual_60_mil():
    r = simular(2026, 60000)
    assert r["simplificado"]["imposto_devido"] == 0


def test_comparador():
    r = comparar(2026, 30000, 5000)
    assert r["receita_anual"] == D("360000.00")
    assert r["recomendado"] in ("simples", "presumido")
    assert r["simples"]["total"] > 0 and r["presumido"]["total"] > 0
