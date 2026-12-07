import { Link } from "react-router-dom";
import { anoAtual, brl, dataBR } from "../api";
import { Alerta, Card, Kpi, useApi } from "../components/ui";

export default function Painel() {
  const { data: d } = useApi("/relatorios/dashboard");
  const { data: mensal } = useApi<any[]>(`/relatorios/receita-mensal/${anoAtual()}`);
  if (!d) return null;
  const max = Math.max(1, ...(mensal || []).map((m) => Math.max(Number(m.receitas), Number(m.despesas))));
  return (
    <>
      <h1>Painel</h1>
      {!d.configurado && (
        <Alerta tipo="aviso">
          Comece cadastrando os dados da sociedade, sócios e contas bancárias em <Link to="/cadastros">Cadastros</Link>.
        </Alerta>
      )}
      <div className="kpis">
        <Kpi label="Receita do mês" valor={d.receita_mes} />
        <Kpi label="Despesas do mês" valor={d.despesa_mes} />
        <Kpi label="Resultado do mês" valor={d.resultado_mes} tom={Number(d.resultado_mes) >= 0 ? "pos" : "neg"} />
        <Kpi label="Saldo em bancos" valor={d.saldo_bancos} />
      </div>
      <div className="kpis">
        <Kpi label="Receita no ano" valor={d.receita_ano} />
        <Kpi label="Despesas no ano" valor={d.despesa_ano} />
        <Kpi label="Resultado no ano" valor={d.resultado_ano} tom={Number(d.resultado_ano) >= 0 ? "pos" : "neg"} />
        <Kpi label="Transações a conciliar" valor={String(d.transacoes_pendentes)} />
      </div>
      <div className="grid2">
        <Card titulo={`Receitas × despesas ${anoAtual()}`}>
          <div className="barras">
            {(mensal || []).map((m) => (
              <div key={m.mes} className="barra-mes" title={`${m.mes}: receitas ${brl(m.receitas)} / despesas ${brl(m.despesas)}`}>
                <div className="par">
                  <i className="rec" style={{ height: `${(Number(m.receitas) / max) * 100}%` }} />
                  <i className="desp" style={{ height: `${(Number(m.despesas) / max) * 100}%` }} />
                </div>
                <small>{m.mes.slice(5)}</small>
              </div>
            ))}
          </div>
          <p className="legenda"><i className="rec" /> Receitas <i className="desp" /> Despesas</p>
        </Card>
        <Card titulo="Próximas obrigações" acoes={<Link to="/agenda">ver agenda</Link>}>
          <table>
            <tbody>
              {d.proximas_obrigacoes.map((o: any, i: number) => (
                <tr key={i}>
                  <td className="nowrap">{dataBR(o.data)}</td>
                  <td>{o.obrigacao}</td>
                  <td className="muted">{o.competencia}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
      {d.apuracoes_em_aberto.length > 0 && (
        <Card titulo="Impostos apurados e não pagos" acoes={<Link to="/impostos">ir para impostos</Link>}>
          <table>
            <thead><tr><th>Tributo</th><th>Competência</th><th>Vencimento</th><th className="num">Valor</th></tr></thead>
            <tbody>
              {d.apuracoes_em_aberto.map((a: any) => (
                <tr key={a.id}><td>{a.tipo}</td><td>{a.competencia}</td><td>{dataBR(a.vencimento)}</td><td className="num">{brl(a.valor)}</td></tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
