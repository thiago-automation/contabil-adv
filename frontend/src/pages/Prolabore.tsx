import { useEffect, useState } from "react";
import { api, anoAtual, brl, dataBR, hojeISO, mesAtual } from "../api";
import { Alerta, Campo, Card, Kpi, Memoria, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

export default function Prolabore() {
  const b = useBasicos();
  const lista = useApi<any[]>(`/fiscal/prolabore?ano=${anoAtual()}`);
  const [f, setF] = useState({ socio_id: "", competencia: mesAtual(), data_pagamento: hojeISO(), conta_bancaria_id: "", bruto: "" });
  const [sim, setSim] = useState<any>(null);
  const a = useAcao();
  const socio = b.socios.find((s) => String(s.id) === f.socio_id) || b.socios[0];

  useEffect(() => {
    if (!socio) return;
    const bruto = f.bruto || socio.prolabore_mensal;
    api.get(`/fiscal/prolabore/simular?bruto=${bruto}&competencia=${f.competencia}&dependentes=${socio.dependentes}`).then(setSim).catch(() => setSim(null));
  }, [socio?.id, f.bruto, f.competencia]);

  const pagar = () => a.run(async () => {
    await api.post("/fiscal/prolabore", { socio_id: socio.id, competencia: f.competencia, data_pagamento: f.data_pagamento,
      conta_bancaria_id: Number(f.conta_bancaria_id || b.bancos[0]?.id), bruto: f.bruto || null });
    lista.reload();
  }, "Pró-labore lançado (despesa, INSS e IRRF a recolher, INSS patronal).");

  return (
    <>
      <h1>Pró-labore</h1>
      <div className="grid2">
        <Card titulo="Pagar pró-labore">
          <div className="form-grid">
            <Campo label="Sócio"><select value={f.socio_id} onChange={(e) => setF({ ...f, socio_id: e.target.value })}>{b.socios.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></Campo>
            <Campo label="Competência"><input type="month" value={f.competencia} onChange={(e) => setF({ ...f, competencia: e.target.value })} /></Campo>
            <Campo label="Data do pagamento"><input type="date" value={f.data_pagamento} onChange={(e) => setF({ ...f, data_pagamento: e.target.value })} /></Campo>
            <Campo label="Conta bancária"><select value={f.conta_bancaria_id} onChange={(e) => setF({ ...f, conta_bancaria_id: e.target.value })}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select></Campo>
            <Campo label="Valor bruto (opcional)" dica={socio ? `Padrão do cadastro: ${brl(socio.prolabore_mensal)}` : ""}><input type="number" step="0.01" value={f.bruto} onChange={(e) => setF({ ...f, bruto: e.target.value })} /></Campo>
          </div>
          <a.Aviso />
          <button className="primario" onClick={pagar} disabled={!socio || a.ocupado}>Registrar pagamento</button>
        </Card>
        <Card titulo="Simulação">
          {sim ? (
            <>
              <div className="kpis">
                <Kpi label="Bruto" valor={sim.bruto} />
                <Kpi label="INSS 11%" valor={sim.inss_segurado} />
                <Kpi label="IRRF" valor={sim.irrf} />
                <Kpi label="Líquido" valor={sim.liquido} tom="pos" />
              </div>
              <div className="kpis">
                <Kpi label="INSS patronal 20%" valor={sim.inss_patronal} />
                <Kpi label="Custo total p/ sociedade" valor={sim.custo_total} />
              </div>
              {sim.alertas.map((x: string) => <Alerta key={x} tipo="aviso">{x}</Alerta>)}
              <Memoria linhas={sim.memoria} />
            </>
          ) : <p className="muted">Cadastre um sócio para simular.</p>}
        </Card>
      </div>
      <Card titulo={`Pagamentos em ${anoAtual()}`}>
        <table>
          <thead><tr><th>Competência</th><th>Sócio</th><th>Pago em</th><th className="num">Bruto</th><th className="num">INSS</th><th className="num">IRRF</th><th className="num">Líquido</th><th className="num">Patronal</th><th /></tr></thead>
          <tbody>{(lista.data || []).map((p) => (
            <tr key={p.id}><td>{p.competencia}</td><td>{p.socio}</td><td>{dataBR(p.data_pagamento)}</td><td className="num">{brl(p.bruto)}</td>
              <td className="num">{brl(p.inss_segurado)}</td><td className="num">{brl(p.irrf)}</td><td className="num">{brl(p.liquido)}</td><td className="num">{brl(p.inss_patronal)}</td>
              <td><button className="link perigo" onClick={() => confirm("Estornar este pró-labore e seus lançamentos?") && a.run(async () => { await api.del(`/fiscal/prolabore/${p.id}`); lista.reload(); })}>estornar</button></td></tr>
          ))}</tbody>
        </table>
        <p className="muted">Os valores alimentam o eSocial (S-1200/S-1210) e a DCTFWeb, que devem ser transmitidos no portal. INSS e IRRF ficam em “a recolher” até o pagamento das guias.</p>
      </Card>
      <Recolher />
    </>
  );
}

function Recolher() {
  const b = useBasicos();
  const saldos = useApi<any[]>("/obrigacoes/saldos");
  const [f, setF] = useState({ chave_passivo: "inss_recolher", valor: "", data: hojeISO(), conta_bancaria_id: "" });
  const a = useAcao();
  return (
    <Card titulo="Recolher guias (INSS / IRRF)">
      <table className="compacta"><tbody>{(saldos.data || []).map((s) => <tr key={s.chave}><td>{s.nome}</td><td className="num">{brl(s.saldo)}</td></tr>)}</tbody></table>
      <div className="form-grid">
        <Campo label="Obrigação"><select value={f.chave_passivo} onChange={(e) => setF({ ...f, chave_passivo: e.target.value })}>
          <option value="inss_recolher">INSS (DARF DCTFWeb)</option><option value="irrf_recolher">IRRF (pró-labore/dividendos)</option></select></Campo>
        <Campo label="Valor"><input type="number" step="0.01" value={f.valor} onChange={(e) => setF({ ...f, valor: e.target.value })} /></Campo>
        <Campo label="Data"><input type="date" value={f.data} onChange={(e) => setF({ ...f, data: e.target.value })} /></Campo>
        <Campo label="Conta"><select value={f.conta_bancaria_id} onChange={(e) => setF({ ...f, conta_bancaria_id: e.target.value })}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select></Campo>
      </div>
      <a.Aviso />
      <button className="primario" disabled={!f.valor} onClick={() => a.run(async () => {
        await api.post("/obrigacoes/recolher", { ...f, conta_bancaria_id: Number(f.conta_bancaria_id || b.bancos[0]?.id),
          historico: `Recolhimento ${f.chave_passivo === "inss_recolher" ? "INSS" : "IRRF"}` });
        saldos.reload();
      }, "Pagamento lançado.")}>Registrar pagamento da guia</button>
    </Card>
  );
}
