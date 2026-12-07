import { useState } from "react";
import { api, anoAtual, brl, dataBR, hojeISO, mesAtual } from "../api";
import { Alerta, Campo, Card, Kpi, Memoria, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

export default function Impostos() {
  const soc = useApi("/sociedade");
  const aps = useApi<any[]>("/fiscal/apuracoes");
  if (!soc.data) return <><h1>Impostos da sociedade</h1><Alerta tipo="aviso">Cadastre a sociedade primeiro.</Alerta></>;
  return (
    <>
      <h1>Impostos da sociedade</h1>
      <p className="muted">Regime: <strong>{soc.data.regime === "simples" ? "Simples Nacional — Anexo IV" : "Lucro Presumido"}</strong></p>
      {soc.data.regime === "simples" ? <Simples onSalvo={aps.reload} /> : <Presumido onSalvo={aps.reload} />}
      <Apuracoes aps={aps} />
      <Comparador />
    </>
  );
}

function Simples({ onSalvo }: { onSalvo: () => void }) {
  const [comp, setComp] = useState(mesAtual());
  const [r, setR] = useState<any>(null);
  const a = useAcao();
  const calc = (salvar: boolean) => a.run(async () => { setR(await api.get(`/fiscal/simples/das/${comp}?salvar=${salvar}`)); if (salvar) onSalvo(); }, salvar ? "Apuração salva." : undefined);
  return (
    <Card titulo="Apuração do DAS (PGDAS-D)">
      <div className="form-grid">
        <Campo label="Competência"><input type="month" value={comp} onChange={(e) => setComp(e.target.value)} /></Campo>
      </div>
      <button onClick={() => calc(false)}>Calcular</button> <button className="primario" onClick={() => calc(true)}>Calcular e salvar</button>
      <a.Aviso />
      {r && (
        <>
          <div className="kpis">
            <Kpi label="Receita do mês" valor={r.receita_mes} />
            <Kpi label="RBT12" valor={r.rbt12} />
            <Kpi label={`Alíquota efetiva (faixa ${r.faixa})`} valor={`${Number(r.aliquota_efetiva).toFixed(4)}%`} />
            <Kpi label={`DAS — vence ${dataBR(r.vencimento)}`} valor={r.valor_das} />
          </div>
          {r.alertas.map((x: string) => <Alerta key={x} tipo="aviso">{x}</Alerta>)}
          <table className="compacta">
            <thead><tr>{Object.keys(r.tributos).map((k) => <th key={k} className="num">{k}</th>)}</tr></thead>
            <tbody><tr>{Object.values(r.tributos).map((v, i) => <td key={i} className="num">{brl(v)}</td>)}</tr></tbody>
          </table>
          <Memoria linhas={r.memoria} />
          <p className="muted">Transmita no PGDAS-D (portal do Simples Nacional) e confira se o valor bate com este cálculo.</p>
        </>
      )}
    </Card>
  );
}

function Presumido({ onSalvo }: { onSalvo: () => void }) {
  const [comp, setComp] = useState(mesAtual());
  const [tri, setTri] = useState({ ano: anoAtual(), t: Math.ceil((new Date().getMonth() + 1) / 3) });
  const [m, setM] = useState<any>(null);
  const [t, setT] = useState<any>(null);
  const a = useAcao();
  return (
    <div className="grid2">
      <Card titulo="PIS, COFINS e ISS (mensal)">
        <Campo label="Competência"><input type="month" value={comp} onChange={(e) => setComp(e.target.value)} /></Campo>
        <button className="primario" onClick={() => a.run(async () => { setM(await api.get(`/fiscal/presumido/mensal/${comp}?salvar=true`)); onSalvo(); })}>Apurar e salvar</button>
        {m && (
          <div className="kpis">
            <Kpi label="PIS" valor={m.pis_cofins.pis_devido} />
            <Kpi label="COFINS" valor={m.pis_cofins.cofins_devida} />
            <Kpi label={`ISS (${m.iss.modalidade})`} valor={m.iss.valor} />
          </div>
        )}
      </Card>
      <Card titulo="IRPJ e CSLL (trimestral)">
        <div className="form-grid">
          <Campo label="Ano"><input type="number" value={tri.ano} onChange={(e) => setTri({ ...tri, ano: Number(e.target.value) })} /></Campo>
          <Campo label="Trimestre"><select value={tri.t} onChange={(e) => setTri({ ...tri, t: Number(e.target.value) })}>{[1, 2, 3, 4].map((x) => <option key={x}>{x}</option>)}</select></Campo>
        </div>
        <button className="primario" onClick={() => a.run(async () => { setT(await api.get(`/fiscal/presumido/trimestre/${tri.ano}/${tri.t}?salvar=true`)); onSalvo(); })}>Apurar e salvar</button>
        {t && (
          <>
            <div className="kpis">
              <Kpi label="IRPJ + adicional" valor={t.irpj_devido} />
              <Kpi label="CSLL" valor={t.csll_devida} />
              <Kpi label={`Total — vence ${dataBR(t.vencimento)}`} valor={t.total} />
            </div>
            <Memoria linhas={t.memoria} />
          </>
        )}
      </Card>
      <a.Aviso />
    </div>
  );
}

function Apuracoes({ aps }: { aps: ReturnType<typeof useApi<any[]>> }) {
  const b = useBasicos();
  const [pag, setPag] = useState({ data: hojeISO(), banco: "" });
  const a = useAcao();
  return (
    <Card titulo="Apurações salvas" acoes={
      <div className="filtros">
        <span className="muted">Pagar em</span>
        <input type="date" value={pag.data} onChange={(e) => setPag({ ...pag, data: e.target.value })} />
        <select value={pag.banco} onChange={(e) => setPag({ ...pag, banco: e.target.value })}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select>
      </div>}>
      <a.Aviso />
      <table>
        <thead><tr><th>Tributo</th><th>Competência</th><th>Vencimento</th><th className="num">Valor</th><th>Status</th><th /></tr></thead>
        <tbody>{(aps.data || []).map((x) => (
          <tr key={x.id}>
            <td>{x.tipo}</td><td>{x.competencia}</td><td>{dataBR(x.vencimento)}</td><td className="num">{brl(x.valor)}</td>
            <td><span className={`tag ${x.status === "paga" ? "ok" : "pend"}`}>{x.status}</span></td>
            <td className="nowrap">
              {x.status === "paga"
                ? <button className="link" onClick={() => a.run(async () => { await api.post(`/fiscal/apuracoes/${x.id}/estornar`); aps.reload(); })}>estornar pagamento</button>
                : <>
                    <button className="link" onClick={() => a.run(async () => { await api.post(`/fiscal/apuracoes/${x.id}/pagar`, { data: pag.data, conta_bancaria_id: Number(pag.banco || b.bancos[0]?.id) }); aps.reload(); }, "Pagamento lançado na contabilidade.")}>registrar pagamento</button>
                    <button className="link perigo" onClick={() => a.run(async () => { await api.del(`/fiscal/apuracoes/${x.id}`); aps.reload(); })}>excluir</button>
                  </>}
            </td>
          </tr>
        ))}</tbody>
      </table>
    </Card>
  );
}

function Comparador() {
  const [f, setF] = useState({ ano: anoAtual(), receita_mensal: 30000, prolabore_mensal: 5000, socios: 1, aliquota_iss: 5, iss_fixo_por_profissional: "" });
  const [r, setR] = useState<any>(null);
  const a = useAcao();
  const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "").map(([k, v]) => [k, String(v)]));
  return (
    <Card titulo="Comparador de regimes: Simples Nacional × Lucro Presumido">
      <div className="form-grid">
        <Campo label="Ano"><input type="number" value={f.ano} onChange={(e) => setF({ ...f, ano: Number(e.target.value) })} /></Campo>
        <Campo label="Receita mensal média"><input type="number" value={f.receita_mensal} onChange={(e) => setF({ ...f, receita_mensal: Number(e.target.value) })} /></Campo>
        <Campo label="Pró-labore mensal por sócio"><input type="number" value={f.prolabore_mensal} onChange={(e) => setF({ ...f, prolabore_mensal: Number(e.target.value) })} /></Campo>
        <Campo label="Sócios"><input type="number" value={f.socios} onChange={(e) => setF({ ...f, socios: Number(e.target.value) })} /></Campo>
        <Campo label="ISS no Presumido (%)"><input type="number" value={f.aliquota_iss} onChange={(e) => setF({ ...f, aliquota_iss: Number(e.target.value) })} /></Campo>
        <Campo label="ou ISS fixo por profissional (R$/mês)"><input type="number" value={f.iss_fixo_por_profissional} onChange={(e) => setF({ ...f, iss_fixo_por_profissional: e.target.value })} /></Campo>
      </div>
      <button className="primario" onClick={() => a.run(async () => setR(await api.get(`/fiscal/comparador?${q}`)))}>Comparar</button>
      <a.Aviso />
      {r && (
        <>
          <table className="compacta">
            <thead><tr><th /><th className="num">Simples</th><th className="num">Presumido</th></tr></thead>
            <tbody>
              <tr><td>Tributos sobre receita/lucro</td><td className="num">{brl(r.simples.das)}</td><td className="num">{brl(Number(r.presumido.irpj_csll) + Number(r.presumido.pis_cofins) + Number(r.presumido.iss))}</td></tr>
              <tr><td>INSS patronal sobre pró-labore</td><td className="num">{brl(r.simples.inss_patronal)}</td><td className="num">{brl(r.presumido.inss_patronal)}</td></tr>
              <tr className="total"><td>Total anual</td><td className="num">{brl(r.simples.total)}</td><td className="num">{brl(r.presumido.total)}</td></tr>
              <tr><td>Carga sobre a receita</td><td className="num">{r.simples.carga_percentual}%</td><td className="num">{r.presumido.carga_percentual}%</td></tr>
            </tbody>
          </table>
          <Alerta tipo="ok">Mais vantajoso: <strong>{r.recomendado === "simples" ? "Simples Nacional" : "Lucro Presumido"}</strong>, economia estimada de {brl(r.economia_anual)} por ano.</Alerta>
          <p className="muted">{r.observacao} A opção pelo regime é feita em janeiro e vale para o ano inteiro.</p>
        </>
      )}
    </Card>
  );
}
