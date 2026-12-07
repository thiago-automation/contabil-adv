"""Plano de contas padrão para sociedade de advogados (simplificado, ITG 1000)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ContaContabil

# (codigo, nome, tipo, natureza, analitica, chave, compoe_receita_bruta, codigo_carne_leao)
PLANO = [
    ("1", "ATIVO", "ATIVO", "D", False, None, False, None),
    ("1.1", "Ativo Circulante", "ATIVO", "D", False, None, False, None),
    ("1.1.1", "Caixa e Bancos", "ATIVO", "D", False, "caixa_bancos", False, None),
    ("1.1.1.00", "Caixa (dinheiro)", "ATIVO", "D", True, "caixa", False, None),
    ("1.1.2", "Honorários a Receber", "ATIVO", "D", True, "honorarios_receber", False, None),
    ("1.1.3", "Custas a Reembolsar por Clientes", "ATIVO", "D", True, "custas_reembolsar", False, None),
    ("1.1.4", "Tributos a Recuperar/Compensar", "ATIVO", "D", False, None, False, None),
    ("1.1.4.01", "IRRF Retido por Tomadores", "ATIVO", "D", True, "irrf_recuperar", False, None),
    ("1.1.4.02", "CSRF Retida (CSLL/PIS/COFINS)", "ATIVO", "D", True, "csrf_recuperar", False, None),
    ("1.1.4.03", "ISS Retido por Tomadores", "ATIVO", "D", True, "iss_retido", False, None),
    ("1.2", "Ativo Não Circulante", "ATIVO", "D", False, None, False, None),
    ("1.2.1", "Imobilizado (computadores, móveis)", "ATIVO", "D", True, "imobilizado", False, None),
    ("2", "PASSIVO", "PASSIVO", "C", False, None, False, None),
    ("2.1", "Passivo Circulante", "PASSIVO", "C", False, None, False, None),
    ("2.1.1", "Fornecedores a Pagar", "PASSIVO", "C", True, "fornecedores", False, None),
    ("2.1.2", "Tributos a Recolher", "PASSIVO", "C", False, None, False, None),
    ("2.1.2.01", "DAS a Recolher", "PASSIVO", "C", True, "das_recolher", False, None),
    ("2.1.2.02", "IRPJ/CSLL a Recolher", "PASSIVO", "C", True, "irpj_csll_recolher", False, None),
    ("2.1.2.03", "PIS/COFINS a Recolher", "PASSIVO", "C", True, "pis_cofins_recolher", False, None),
    ("2.1.2.04", "ISS a Recolher", "PASSIVO", "C", True, "iss_recolher", False, None),
    ("2.1.3", "Obrigações Sociais", "PASSIVO", "C", False, None, False, None),
    ("2.1.3.01", "INSS a Recolher", "PASSIVO", "C", True, "inss_recolher", False, None),
    ("2.1.3.02", "IRRF a Recolher", "PASSIVO", "C", True, "irrf_recolher", False, None),
    ("2.1.4", "Pró-labore a Pagar", "PASSIVO", "C", True, "prolabore_pagar", False, None),
    ("2.1.5", "Lucros a Distribuir", "PASSIVO", "C", True, "lucros_pagar", False, None),
    ("2.1.6", "Adiantamentos de Clientes (custas)", "PASSIVO", "C", True, "adiantamento_clientes", False, None),
    ("3", "PATRIMÔNIO LÍQUIDO", "PL", "C", False, None, False, None),
    ("3.1", "Capital Social", "PL", "C", True, "capital", False, None),
    ("3.2", "Lucros Acumulados", "PL", "C", True, "lucros_acumulados", False, None),
    ("4", "RECEITAS", "RECEITA", "C", False, None, False, None),
    ("4.1", "Receita de Honorários", "RECEITA", "C", False, None, False, None),
    ("4.1.1", "Honorários Contratuais", "RECEITA", "C", True, "rec_contratuais", True, None),
    ("4.1.2", "Honorários de Êxito", "RECEITA", "C", True, "rec_exito", True, None),
    ("4.1.3", "Honorários Sucumbenciais", "RECEITA", "C", True, "rec_sucumbencia", True, None),
    ("4.1.4", "Consultoria e Pareceres", "RECEITA", "C", True, "rec_consultoria", True, None),
    ("4.2", "Receitas Financeiras", "RECEITA", "C", True, "rec_financeiras", False, None),
    ("4.9", "Outras Receitas", "RECEITA", "C", True, "rec_outras", False, None),
    ("5", "DESPESAS", "DESPESA", "D", False, None, False, None),
    ("5.1", "Tributos sobre a Receita", "DESPESA", "D", False, None, False, None),
    ("5.1.1", "Simples Nacional (DAS)", "DESPESA", "D", True, "desp_das", False, None),
    ("5.1.2", "PIS/COFINS", "DESPESA", "D", True, "desp_pis_cofins", False, None),
    ("5.1.3", "ISS", "DESPESA", "D", True, "desp_iss", False, "P10.01.00010"),
    ("5.2", "Despesas com Pessoal", "DESPESA", "D", False, None, False, None),
    ("5.2.1", "Pró-labore", "DESPESA", "D", True, "desp_prolabore", False, None),
    ("5.2.2", "INSS Patronal (CPP)", "DESPESA", "D", True, "desp_inss_patronal", False, None),
    ("5.2.3", "Salários e Estagiários", "DESPESA", "D", True, "desp_salarios", False, "P10.01.00013"),
    ("5.2.4", "Encargos (FGTS/INSS empregados)", "DESPESA", "D", True, "desp_encargos", False, "P10.01.00013"),
    ("5.3", "Despesas de Ocupação", "DESPESA", "D", False, None, False, None),
    ("5.3.1", "Aluguel do Escritório", "DESPESA", "D", True, "desp_aluguel", False, "P10.01.00002"),
    ("5.3.2", "Condomínio", "DESPESA", "D", True, "desp_condominio", False, "P10.01.00003"),
    ("5.3.3", "Energia Elétrica", "DESPESA", "D", True, "desp_energia", False, "P10.01.00007"),
    ("5.3.4", "Água", "DESPESA", "D", True, "desp_agua", False, "P10.01.00001"),
    ("5.3.5", "Telefone e Internet", "DESPESA", "D", True, "desp_telefone", False, "P10.01.00014"),
    ("5.3.6", "IPTU do Escritório", "DESPESA", "D", True, "desp_iptu", False, "P10.01.00009"),
    ("5.4", "Despesas Administrativas", "DESPESA", "D", False, None, False, None),
    ("5.4.1", "Material de Escritório", "DESPESA", "D", True, "desp_material", False, "P10.01.00012"),
    ("5.4.2", "Softwares e Sistemas Jurídicos", "DESPESA", "D", True, "desp_software", False, None),
    ("5.4.3", "Honorários Contábeis", "DESPESA", "D", True, "desp_contabilidade", False, None),
    ("5.4.4", "Anuidade OAB", "DESPESA", "D", True, "desp_oab", False, "P10.01.00004"),
    ("5.4.5", "Cursos, Livros e Atualização", "DESPESA", "D", True, "desp_cursos", False, None),
    ("5.4.6", "Correios, Cópias e Autenticações", "DESPESA", "D", True, "desp_copias", False, "P10.01.00005"),
    ("5.4.7", "Certificado Digital", "DESPESA", "D", True, "desp_certificado", False, None),
    ("5.5", "Despesas Processuais", "DESPESA", "D", False, None, False, None),
    ("5.5.1", "Custas e Emolumentos não Reembolsáveis", "DESPESA", "D", True, "desp_custas", False, "P10.01.00006"),
    ("5.5.2", "Deslocamentos e Diligências", "DESPESA", "D", True, "desp_deslocamento", False, None),
    ("5.6", "Despesas Financeiras", "DESPESA", "D", False, None, False, None),
    ("5.6.1", "Tarifas Bancárias", "DESPESA", "D", True, "desp_tarifas", False, None),
    ("5.6.2", "Juros e Multas", "DESPESA", "D", True, "desp_juros", False, None),
    ("5.7", "IRPJ e CSLL (Lucro Presumido)", "DESPESA", "D", True, "desp_irpj_csll", False, None),
    ("5.9", "Outras Despesas", "DESPESA", "D", True, "desp_outras", False, None),
]

REGRAS_PADRAO = [
    ("TARIFA", "desp_tarifas", "saida"),
    ("PACOTE SERVICOS", "desp_tarifas", "saida"),
    ("OAB", "desp_oab", "saida"),
    ("DAS", "desp_das", "saida"),
    ("SIMPLES NACIONAL", "desp_das", "saida"),
    ("ENERGIA", "desp_energia", "saida"),
    ("CONDOMINIO", "desp_condominio", "saida"),
    ("ALUGUEL", "desp_aluguel", "saida"),
    ("RENDIMENTO", "rec_financeiras", "entrada"),
]


def seed_plano_contas(db: Session) -> None:
    from .models import RegraClassificacao
    if db.scalar(select(ContaContabil.id).limit(1)):
        return
    for cod, nome, tipo, nat, anal, chave, rb, cl in PLANO:
        db.add(ContaContabil(codigo=cod, nome=nome, tipo=tipo, natureza=nat, analitica=anal,
                             chave=chave, compoe_receita_bruta=rb, codigo_carne_leao=cl))
    db.flush()
    for padrao, chave, sentido in REGRAS_PADRAO:
        conta = db.scalar(select(ContaContabil).where(ContaContabil.chave == chave))
        db.add(RegraClassificacao(padrao=padrao, conta_id=conta.id, sentido=sentido))
    db.commit()
