# ContábilAdv

Sistema web de **gestão contábil e fiscal para sociedades de advogados** no Brasil — sociedade unipessoal (SUA) ou com vários sócios — cobrindo a contabilidade da sociedade, os tributos da PJ, o pró-labore, a distribuição de lucros e a vida fiscal do sócio como pessoa física (**Carnê-Leão** e **DIRPF**).

> ⚠️ **Aviso importante.** As regras tributárias mudam todo ano. Os valores calculados aqui são um apoio à gestão e **devem ser conferidos por um contador** antes de qualquer pagamento ou declaração. O sistema não transmite nada à Receita Federal nem à prefeitura: ele calcula, organiza e gera arquivos/roteiros para você transmitir nos portais oficiais.

## O que o sistema faz

| Área | Funcionalidades |
|---|---|
| **Escrituração** | Partidas dobradas (livro-caixa, Diário e Razão a partir do mesmo razão), plano de contas para advocacia, lançamentos simples (receita/despesa) ou avançados, anexos (NF, recibos), fechamento de período |
| **Extratos bancários** | Importação OFX e CSV (Nubank, Inter, genérico), deduplicação, conciliação, regras de classificação automática |
| **Simples Nacional – Anexo IV** | RBT12 (com proporcionalização para início de atividade), alíquota efetiva, repartição por tributo, teto de 5% de ISS, ISS retido, memória de cálculo, vencimento ajustado a feriados |
| **Lucro Presumido** | IRPJ (+ adicional) e CSLL trimestrais, PIS/COFINS cumulativos, ISS por alíquota ou **ISS fixo por profissional**, compensação de retenções (IRRF 1,5%, CSRF 4,65%, ISS) |
| **Comparador de regimes** | Simulação anual Simples × Presumido, incluindo INSS patronal |
| **Pró-labore** | INSS 11% até o teto, IRRF com a **redução da Lei 15.270/2025** (isenção até R$ 5 mil), INSS patronal 20%, lançamentos automáticos |
| **Distribuição de lucros** | Limite isento (presunção × lucro contábil), **IRRF de 10% sobre dividendos > R$ 50 mil/mês** (Lei 15.270/2025), regra de transição de lucros até 2025 |
| **Carnê-Leão (PF)** | Rendimentos recebidos em nome próprio, livro-caixa com transporte de saldo, cálculo mensal (DARF 0190) e **exportação no leiaute oficial de importação do Carnê-Leão Web** |
| **DIRPF** | Dossiê ficha a ficha (rendimentos de PJ, isentos, bens e direitos com as quotas, pagamentos), simulação completo × simplificado e **estimativa do IRPF mínimo** (altas rendas) |
| **Relatórios** | DRE, balancete, balanço patrimonial, livro-caixa, razão, receita por cliente — com exportação Excel e impressão em PDF |
| **Agenda fiscal** | DAS, DCTFWeb/eSocial, EFD-Reinf, PIS/COFINS, IRPJ/CSLL, DEFIS/ECD/ECF, DIRPF, anuidade OAB — com dias úteis e feriados nacionais |
| **Segurança** | Login com JWT, 2FA (TOTP), perfil **contador** somente leitura, trilha de auditoria |

## Arquitetura

```
frontend/  React + TypeScript (Vite)            → SPA servida pelo próprio backend em produção
backend/
  app/domain/        regras puras, sem banco (testáveis isoladamente)
    tax/rules/*.yaml tabelas fiscais versionadas por vigência, com fonte legal
    tax/             simples, presumido, prolabore, dividendos, carne_leao, dirpf, comparador
    importers/       OFX, CSV, classificador
    ledger.py        validação de partidas dobradas
    obrigacoes.py    agenda fiscal e dias úteis
  app/services/      orquestra domínio + banco (lançamentos, apurações, PF)
  app/api/           rotas FastAPI
  tests/             testes de domínio com casos calculados à mão + fluxo completo da API
```

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2, PostgreSQL (produção) ou SQLite (desenvolvimento).
- **Frontend:** React 19 + TypeScript + Vite; Node é usado só para o build.
- **Valores monetários** sempre em `Decimal`, arredondamento `ROUND_HALF_UP`.

## Como rodar

### Desenvolvimento

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))") uvicorn app.main:app --reload --port 8000

# frontend (outro terminal)
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxy de /api para :8000)
```

No primeiro acesso a tela pede para criar o usuário administrador.

**Dados de exemplo (fictícios):** com o backend rodando, `python scripts/demo.py http://localhost:8000` cria uma sociedade, um sócio e um ano de movimento. Login: `demo@example.com` / `demo12345`.

### Produção (Docker)

```bash
cp .env.example .env      # defina POSTGRES_PASSWORD e SECRET_KEY
docker compose up -d --build
# acesse http://localhost:8000 (coloque um proxy HTTPS — Caddy/Nginx — na frente)
```

Faça backup diário do volume `pgdata` (ex.: `pg_dump`) e do volume `uploads`.

### Testes

```bash
cd backend && pytest -q && ruff check .
cd frontend && npm run build
```

## Fluxo de uso mensal

1. **Extratos bancários** → importe o OFX do mês e concilie (as regras aprendem com você).
2. Lance receitas com **retenções** (IRRF/CSRF/ISS) quando o cliente reter.
3. **Impostos** → *Calcular e salvar* o DAS (ou PIS/COFINS/ISS e IRPJ/CSLL no Presumido), confira com o PGDAS-D e registre o pagamento.
4. **Pró-labore** → registre o pagamento; recolha INSS/IRRF quando pagar as guias.
5. **Lucros** → distribua respeitando o limite e o IRRF de 10% acima de R$ 50 mil/mês.
6. **Relatórios** → feche o período.

Anual: **Carnê-Leão** (exportar CSV → Carnê-Leão Web), **DIRPF** (dossiê + simulação), DEFIS/ECF com o contador.

## Atualizando as regras fiscais

Todas as tabelas estão em [`backend/app/domain/tax/rules/`](backend/app/domain/tax/rules). Para um novo ano, **adicione uma nova versão** com `vigencia_inicio` no YAML (não altere a antiga, para que meses passados continuem calculando certo) e acrescente casos de teste. Veja [docs/regras-fiscais.md](docs/regras-fiscais.md).

## Limitações conhecidas / próximos passos

- Não transmite declarações (PGDAS-D, DCTFWeb, eSocial, DEFIS, DIRPF): gera valores e roteiros.
- A DIRPF não tem leiaute público de importação; o sistema gera o dossiê de preenchimento. A importação automática existe apenas para o Carnê-Leão Web.
- IRPF mínimo: estimativa simplificada (sem o redutor de tributação da PJ).
- Feriados estaduais/municipais não são considerados na agenda.
- Esquema do banco criado com `create_all`; para evoluir em produção, adotar Alembic.
- Roadmap: emissão de NFS-e (padrão nacional), Open Finance, geração de arquivos DEFIS/ECD, CBS/IBS da reforma tributária (fase de testes em 2026), multi-sociedade.
