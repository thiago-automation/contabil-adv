import { useState } from "react";
import { api, anoAtual, brl, dataBR, hojeISO } from "../api";
import { Alerta, Campo, Card, Kpi, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

export default function Lucros() {
  const b = useBasicos();
  const [ano, setAno] = useState(anoAtual());
  const lim = useApi(`/fiscal/lucros/limite/${ano}`, [ano]);
  const lista = useApi<any[]>("/fiscal/lucros");
  const [f, setF] = useState({ socio_id: "", data: hojeISO(), valor: "", transicao: false, conta_bancaria_id: "", observacao: "" });
  const [res, setRes] = useState<any>(null);
  const a = useAcao();
  const l = lim.data;

  const distribuir = () => a.run(async () => {
    setRes(await api.post("/fiscal/lucros", { socio_id: Number(f.socio_id || b.socios[0]?.id), data: f.data, valor: f.valor,
      ano_apuracao: ano, transicao: f.transicao, conta_bancaria_id: Number(f.conta_bancaria_id || b.bancos[0]?.id), observacao: f.observacao || null }));
    lista.reload(); lim.reload();
  });

  return (
    <>
      <h1>Distribuição de lucros</h1>
      <Alerta tipo="info">
        Desde 2026 (Lei 15.270/2025), lucros acima de R$ 50 mil pagos no mês ao mesmo sócio sofrem IRRF de 10% sobre o total.
        Lucros apurados até 2025 com distribuição aprovada até 31/12/2025 seguem isentos (regra de transição).
      </Alerta>
      <Card titulo="Lucro disponível" acoes={<input type="number" value={ano} onChange={(e) => setAno(Number(e.target.value))} />}>
        {l && (
          <>
            <div className="kpis">
              <Kpi label="Resultado contábil do ano" valor={l.resultado_contabil_ano} />
              <Kpi label="Lucro presumido isento" valor={l.lucro_presumido_isento} />
              <Kpi label="Saldo contábil disponível" valor={l.saldo_contabil_disponivel} />
              <Kpi label="Limite aplicável" valor={l.limite_disponivel} tom="pos" />
            </div>
            <p className="muted">{l.memoria_presumido}. {l.observacao}</p>
          </>
        )}
      </Card>
      <div className="grid2">
        <Card titulo="Nova distribuição">
          <div className="form-grid">
            <Campo label="Sócio"><select value={f.socio_id} onChange={(e) => setF({ ...f, socio_id: e.target.value })}>{b.socios.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></Campo>
            <Campo label="Data do pagamento"><input type="date" value={f.data} onChange={(e) => setF({ ...f, data: e.target.value })} /></Campo>
            <Campo label="Valor bruto"><input type="number" step="0.01" value={f.valor} onChange={(e) => setF({ ...f, valor: e.target.value })} /></Campo>
            <Campo label="Conta bancária"><select value={f.conta_bancaria_id} onChange={(e) => setF({ ...f, conta_bancaria_id: e.target.value })}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select></Campo>
            <Campo label={`Lucro apurado em ${ano}`} dica="Altere o ano no quadro acima"><input disabled value={ano} /></Campo>
            <Campo label="Regra de transição (lucros até 2025)"><input type="checkbox" checked={f.transicao} onChange={(e) => setF({ ...f, transicao: e.target.checked })} /></Campo>
            <Campo label="Observação (ata/aprovação)"><input value={f.observacao} onChange={(e) => setF({ ...f, observacao: e.target.value })} /></Campo>
          </div>
          <a.Aviso />
          <button className="primario" onClick={distribuir} disabled={!f.valor || a.ocupado}>Distribuir</button>
          {res && (
            <>
              <div className="kpis"><Kpi label="Bruto" valor={res.valor} /><Kpi label="IRRF" valor={res.irrf} /><Kpi label="Líquido pago" valor={res.liquido} tom="pos" /></div>
              {res.memoria.map((m: string) => <p key={m} className="muted">{m}</p>)}
              {res.alertas.map((m: string) => <Alerta key={m} tipo="aviso">{m}</Alerta>)}
            </>
          )}
        </Card>
        <Card titulo="Histórico">
          <table>
            <thead><tr><th>Data</th><th>Sócio</th><th>Ano</th><th className="num">Valor</th><th className="num">IRRF</th><th /></tr></thead>
            <tbody>{(lista.data || []).map((d) => (
              <tr key={d.id}><td>{dataBR(d.data)}</td><td>{d.socio}</td><td>{d.ano_apuracao_lucro}{d.transicao_ate_2025 ? " (transição)" : ""}</td>
                <td className="num">{brl(d.valor)}</td><td className="num">{brl(d.irrf)}</td>
                <td><button className="link perigo" onClick={() => confirm("Estornar distribuição?") && a.run(async () => { await api.del(`/fiscal/lucros/${d.id}`); lista.reload(); lim.reload(); })}>estornar</button></td></tr>
            ))}</tbody>
          </table>
        </Card>
      </div>
    </>
  );
}
