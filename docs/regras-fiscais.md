# Regras fiscais implementadas

Cada número usado nos cálculos está em um YAML de `backend/app/domain/tax/rules/`, com a fonte legal. Esta página resume as regras e o que precisa ser **conferido a cada ano**.

| Arquivo | Conteúdo | Fonte | Conferir |
|---|---|---|---|
| `simples_anexo_iv.yaml` | Faixas, alíquotas, deduções e repartição do Anexo IV; teto de ISS 5%; presunção de 32% para lucro isento | LC 123/2006, Anexo IV; Res. CGSN 140/2018 art. 145 | Raramente muda |
| `presumido.yaml` | Presunção 32%, IRPJ 15% + adicional 10% (> R$ 20 mil/mês), CSLL 9%, PIS 0,65%, COFINS 3%, retenções | Lei 9.249/95; Lei 9.430/96; Lei 9.718/98; Lei 10.833/03 | Raramente muda |
| `irpf_mensal.yaml` | Tabela progressiva mensal, dedução por dependente, desconto simplificado mensal | Lei 15.191/2025 | **Todo ano** |
| `reducao_irpf.yaml` | Redução mensal (até R$ 5 mil zera; gradual até R$ 7.350) e anual (até R$ 60 mil; gradual até R$ 88.200) | Lei 15.270/2025 | **Todo ano** |
| `irpf_anual.yaml` | Tabela anual, limites de educação, desconto simplificado, PGBL | Lei 9.250/95 | **Todo ano** (a tabela de 2026 é derivada da mensal × 12 — confirmar com a RFB) |
| `inss.yaml` | Salário mínimo, teto, 11% segurado, 20% patronal | Lei 8.212/91; portaria anual | **Todo ano** (2026: mínimo R$ 1.621,00; teto R$ 8.475,55) |
| `dividendos.yaml` | IRRF 10% sobre o total pago no mês quando > R$ 50 mil por PJ/sócio, a partir de 2026 | Lei 9.249/95 art. 6º-A (Lei 15.270/2025) | Acompanhar regulamentação |
| `irpfm.yaml` | IRPF mínimo: 0% em R$ 600 mil até 10% em R$ 1,2 milhão | Lei 9.250/95 art. 16-A (Lei 15.270/2025) | Acompanhar regulamentação |

## Carnê-Leão Web — leiaute de importação

Implementado conforme o pacote oficial "Modelos de escrituração para o Carnê-Leão" da Receita Federal (instruções de 2025):

- CSV separado por `;`, **sem cabeçalho**, até 1.000 linhas por arquivo, ISO-8859-1, vírgula decimal.
- Rendimentos: `data;código;ocupação;valor;dedução;histórico;PF|PJ|EX;CPF titular;CPF beneficiário;indicador CPF não informado;CNPJ;indicador IRRF;valor IRRF`
  - `R01.001.001` trabalho não assalariado · `R01.003.001` aluguel · `R01.004.001` outros
- Pagamentos do plano de contas padrão: `data;código;valor;histórico` (`P10.*` dedutível, `P11.*` não dedutível)
- Previdência oficial / pensão: `data;P20.01.0000x;valor;histórico;multa;juros;competência`
- Desde 2026 o "Imposto pago" não é mais lançado manualmente (a RFB importa os pagamentos), por isso o sistema não o exporta.
- O **código de ocupação** do advogado deve ser consultado na tabela auxiliar do Carnê-Leão Web e informado no cadastro do sócio.

## Lançamentos contábeis automáticos

| Evento | Débito | Crédito |
|---|---|---|
| Receita com retenção | Banco (líquido) + IRRF/CSRF/ISS a recuperar | Receita de honorários (bruto) |
| Pagamento do DAS | Despesa DAS (inclui ISS retido compensado) | Banco + ISS retido |
| Pró-labore | Despesa pró-labore | INSS a recolher + IRRF a recolher + Banco |
| INSS patronal | Despesa INSS patronal | INSS a recolher |
| Distribuição de lucros | Lucros acumulados | IRRF a recolher + Banco |
