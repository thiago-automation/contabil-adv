from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

Money = Numeric(14, 2)


class Usuario(Base):
    __tablename__ = "usuario"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    nome: Mapped[str] = mapped_column(String(200))
    senha_hash: Mapped[str] = mapped_column(String(300))
    papel: Mapped[str] = mapped_column(String(20), default="admin")  # admin | contador (somente leitura)
    totp_secret: Mapped[str | None] = mapped_column(String(64))
    totp_ativo: Mapped[bool] = mapped_column(Boolean, default=False)


class Sociedade(Base):
    __tablename__ = "sociedade"
    id: Mapped[int] = mapped_column(primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(200))
    cnpj: Mapped[str] = mapped_column(String(18))
    registro_oab: Mapped[str | None] = mapped_column(String(50))
    municipio: Mapped[str | None] = mapped_column(String(100))
    uf: Mapped[str | None] = mapped_column(String(2))
    regime: Mapped[str] = mapped_column(String(20), default="simples")  # simples | presumido
    inicio_atividade: Mapped[dt.date] = mapped_column(Date)
    aliquota_iss: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    iss_fixo_por_profissional: Mapped[Decimal | None] = mapped_column(Money)
    dia_vencimento_iss: Mapped[int] = mapped_column(Integer, default=10)
    escrituracao_completa: Mapped[bool] = mapped_column(Boolean, default=True)
    capital_social: Mapped[Decimal] = mapped_column(Money, default=0)


class Socio(Base):
    __tablename__ = "socio"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(200))
    cpf: Mapped[str] = mapped_column(String(14))
    oab: Mapped[str | None] = mapped_column(String(30))
    participacao: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=100)
    prolabore_mensal: Mapped[Decimal] = mapped_column(Money, default=0)
    dependentes: Mapped[int] = mapped_column(Integer, default=0)
    codigo_ocupacao_carne_leao: Mapped[str | None] = mapped_column(String(10))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Cliente(Base):
    __tablename__ = "cliente"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(200))
    documento: Mapped[str | None] = mapped_column(String(18))
    tipo: Mapped[str] = mapped_column(String(2), default="PF")  # PF | PJ
    retem_tributos: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[str | None] = mapped_column(String(200))
    observacoes: Mapped[str | None] = mapped_column(Text)


class ContratoHonorarios(Base):
    __tablename__ = "contrato_honorarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("cliente.id"))
    descricao: Mapped[str] = mapped_column(String(300))
    tipo: Mapped[str] = mapped_column(String(20), default="contratual")  # contratual | exito | sucumbencia | consultoria
    valor_total: Mapped[Decimal | None] = mapped_column(Money)
    percentual_exito: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    numero_processo: Mapped[str | None] = mapped_column(String(40))
    data_inicio: Mapped[dt.date | None] = mapped_column(Date)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    cliente: Mapped[Cliente] = relationship()


class ContaContabil(Base):
    __tablename__ = "conta_contabil"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(10))  # ATIVO | PASSIVO | PL | RECEITA | DESPESA
    natureza: Mapped[str] = mapped_column(String(1))  # D | C
    analitica: Mapped[bool] = mapped_column(Boolean, default=True)
    compoe_receita_bruta: Mapped[bool] = mapped_column(Boolean, default=False)
    codigo_carne_leao: Mapped[str | None] = mapped_column(String(20))
    chave: Mapped[str | None] = mapped_column(String(40), unique=True)  # identificador interno p/ contas de sistema


class ContaBancaria(Base):
    __tablename__ = "conta_bancaria"
    id: Mapped[int] = mapped_column(primary_key=True)
    banco: Mapped[str] = mapped_column(String(100))
    agencia: Mapped[str | None] = mapped_column(String(20))
    numero: Mapped[str | None] = mapped_column(String(30))
    conta_contabil_id: Mapped[int] = mapped_column(ForeignKey("conta_contabil.id"))
    conta_contabil: Mapped[ContaContabil] = relationship()


class Lancamento(Base):
    __tablename__ = "lancamento"
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[dt.date] = mapped_column(Date, index=True)
    historico: Mapped[str] = mapped_column(String(300))
    documento: Mapped[str | None] = mapped_column(String(100))
    origem: Mapped[str] = mapped_column(String(20), default="manual")  # manual|extrato|prolabore|apuracao|distribuicao|abertura
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("cliente.id"))
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("contrato_honorarios.id"))
    socio_id: Mapped[int | None] = mapped_column(ForeignKey("socio.id"))
    anexo_path: Mapped[str | None] = mapped_column(String(300))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    partidas: Mapped[list[Partida]] = relationship(back_populates="lancamento", cascade="all, delete-orphan")
    cliente: Mapped[Cliente | None] = relationship()


class Partida(Base):
    __tablename__ = "partida"
    id: Mapped[int] = mapped_column(primary_key=True)
    lancamento_id: Mapped[int] = mapped_column(ForeignKey("lancamento.id", ondelete="CASCADE"), index=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("conta_contabil.id"), index=True)
    debito: Mapped[Decimal] = mapped_column(Money, default=0)
    credito: Mapped[Decimal] = mapped_column(Money, default=0)
    lancamento: Mapped[Lancamento] = relationship(back_populates="partidas")
    conta: Mapped[ContaContabil] = relationship()


class ReceitaHistorica(Base):
    """Receita bruta de meses anteriores ao uso do sistema (para RBT12)."""
    __tablename__ = "receita_historica"
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)  # AAAA-MM
    valor: Mapped[Decimal] = mapped_column(Money)


class TransacaoExtrato(Base):
    __tablename__ = "transacao_extrato"
    __table_args__ = (UniqueConstraint("hash"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("conta_bancaria.id"))
    data: Mapped[dt.date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Money)
    descricao: Mapped[str] = mapped_column(String(300))
    id_externo: Mapped[str | None] = mapped_column(String(100))
    hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente | conciliada | ignorada
    conta_sugerida_id: Mapped[int | None] = mapped_column(ForeignKey("conta_contabil.id"))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamento.id", ondelete="SET NULL"))
    arquivo: Mapped[str | None] = mapped_column(String(200))


class RegraClassificacao(Base):
    __tablename__ = "regra_classificacao"
    id: Mapped[int] = mapped_column(primary_key=True)
    padrao: Mapped[str] = mapped_column(String(200))
    conta_id: Mapped[int] = mapped_column(ForeignKey("conta_contabil.id"))
    sentido: Mapped[str] = mapped_column(String(10), default="ambos")
    prioridade: Mapped[int] = mapped_column(Integer, default=0)


class Apuracao(Base):
    __tablename__ = "apuracao"
    __table_args__ = (UniqueConstraint("tipo", "competencia"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(30))  # DAS | IRPJ_CSLL | PIS_COFINS | ISS
    competencia: Mapped[str] = mapped_column(String(7))  # AAAA-MM ou AAAA-Tn
    valor: Mapped[Decimal] = mapped_column(Money)
    detalhe: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="calculada")  # calculada | paga
    vencimento: Mapped[dt.date | None] = mapped_column(Date)
    lancamento_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamento.id", ondelete="SET NULL"))


class ProlaborePagamento(Base):
    __tablename__ = "prolabore_pagamento"
    __table_args__ = (UniqueConstraint("socio_id", "competencia"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socio.id"))
    competencia: Mapped[str] = mapped_column(String(7))
    data_pagamento: Mapped[dt.date] = mapped_column(Date)
    bruto: Mapped[Decimal] = mapped_column(Money)
    inss_segurado: Mapped[Decimal] = mapped_column(Money)
    irrf: Mapped[Decimal] = mapped_column(Money)
    inss_patronal: Mapped[Decimal] = mapped_column(Money)
    liquido: Mapped[Decimal] = mapped_column(Money)
    detalhe: Mapped[dict] = mapped_column(JSON)
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamento.id", ondelete="SET NULL"))
    socio: Mapped[Socio] = relationship()


class DistribuicaoLucro(Base):
    __tablename__ = "distribuicao_lucro"
    id: Mapped[int] = mapped_column(primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socio.id"))
    data: Mapped[dt.date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Money)
    ano_apuracao_lucro: Mapped[int] = mapped_column(Integer)
    transicao_ate_2025: Mapped[bool] = mapped_column(Boolean, default=False)
    irrf: Mapped[Decimal] = mapped_column(Money, default=0)
    observacao: Mapped[str | None] = mapped_column(String(300))
    lancamento_id: Mapped[int | None] = mapped_column(ForeignKey("lancamento.id", ondelete="SET NULL"))
    socio: Mapped[Socio] = relationship()


class RendimentoPF(Base):
    """Rendimentos do sócio como pessoa física, fora da sociedade (Carnê-Leão)."""
    __tablename__ = "rendimento_pf"
    id: Mapped[int] = mapped_column(primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socio.id"))
    data: Mapped[dt.date] = mapped_column(Date)
    tipo: Mapped[str] = mapped_column(String(30))
    valor: Mapped[Decimal] = mapped_column(Money)
    recebido_de: Mapped[str] = mapped_column(String(2))
    historico: Mapped[str | None] = mapped_column(String(200))
    cpf_titular: Mapped[str | None] = mapped_column(String(14))
    cpf_beneficiario: Mapped[str | None] = mapped_column(String(14))
    cnpj: Mapped[str | None] = mapped_column(String(18))
    irrf: Mapped[Decimal] = mapped_column(Money, default=0)
    deducao: Mapped[Decimal] = mapped_column(Money, default=0)


class PagamentoPF(Base):
    """Despesas de livro-caixa, previdência oficial e pensão do sócio (Carnê-Leão)."""
    __tablename__ = "pagamento_pf"
    id: Mapped[int] = mapped_column(primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socio.id"))
    data: Mapped[dt.date] = mapped_column(Date)
    codigo: Mapped[str] = mapped_column(String(20))
    valor: Mapped[Decimal] = mapped_column(Money)
    historico: Mapped[str | None] = mapped_column(String(200))
    competencia: Mapped[str | None] = mapped_column(String(7))


class ItemDIRPF(Base):
    """Dados anuais complementares para a DIRPF: bens, dívidas, pagamentos dedutíveis, dependentes."""
    __tablename__ = "item_dirpf"
    id: Mapped[int] = mapped_column(primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socio.id"))
    ano: Mapped[int] = mapped_column(Integer)
    ficha: Mapped[str] = mapped_column(String(30))  # bem | divida | pagamento | dependente | rendimento_pj_externo
    codigo: Mapped[str | None] = mapped_column(String(10))
    descricao: Mapped[str] = mapped_column(String(500))
    documento: Mapped[str | None] = mapped_column(String(18))
    valor: Mapped[Decimal] = mapped_column(Money, default=0)
    valor_anterior: Mapped[Decimal] = mapped_column(Money, default=0)
    extra: Mapped[dict | None] = mapped_column(JSON)


class PeriodoFechado(Base):
    __tablename__ = "periodo_fechado"
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)
    fechado_em: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    quando: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    usuario: Mapped[str | None] = mapped_column(String(200))
    metodo: Mapped[str] = mapped_column(String(10))
    caminho: Mapped[str] = mapped_column(String(300))
    status: Mapped[int] = mapped_column(Integer)
