import { useState } from "react";
import { api, anoAtual, brl, dataBR, hojeISO } from "../api";
import { Alerta, Campo, Card, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

export default function CarneLeao() {
  const b = useBasicos();
  const [socioId, setSocioId] = useState("");
  const [ano, setAno] = useState(anoAtual());
  const sid = socioId || b.socios[0]?.id;
  const meses = useApi<any[]>(sid ? `/pf/carne-leao/${sid}/${ano}` : null, [sid, ano]);
  const rends = useApi<any[]>(sid ? `/pf/rendimentos?socio_id=${sid}&ano=${ano}` : null, [sid, ano]);
  const pags = useApi<any[]>(sid ? `/pf/pagamentos?socio_id=${sid}&ano=${ano}` : null, [sid, ano]);
  const codigos = useApi<Record<string, string>>("/pf/codigos-carne-leao");
  const a = useAcao();
  const recarregar = () => { meses.reload(); rends.reload(); pags.reload(); };
  const exportar = (tipo: string) => a.run(() => api.download(`/pf/carne-leao-exportar/${sid}?tipo=${tipo}&inicio=${ano}-01-01&fim=${ano}-12-31`));

  return (
    <>
      <h1>Carnê-Leão do sócio (pessoa física)</h1>
      <Alerta tipo="info">
        Use para rendimentos que o advogado recebe <strong>em nome próprio</strong>, fora da sociedade (ex.: honorários pagos por pessoa física
        diretamente a ele, aluguéis). Os arquivos exportados seguem o leiaute oficial de importação do Carnê-Leão Web (e-CAC → Escrituração → Importar).
      </Alerta>
      <div className="filtros barra">
        <select value={socioId} onChange={(e) => setSocioId(e.target.value)}>{b.socios.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select>
        <input type="number" value={ano} onChange={(e) => setAno(Number(e.target.value))} />
        <button onClick={() => exportar("rendimentos")} disabled={!sid}>Exportar rendimentos (.csv)</button>
        <button onClick={() => exportar("pagamentos")} disabled={!sid}>Exportar pagamentos (.csv)</button>
      </div>
      <a.Aviso />
      <Card titulo={`Apuração mensal ${ano}`}>
        <table>
          <thead><tr><th>Mês</th><th className="num">Tributável</th><th className="num">Livro-caixa</th><th className="num">Deduções</th><th className="num">Base</th><th className="num">Imposto (DARF 0190)</th><th>Vencimento</th></tr></thead>
          <tbody>{(meses.data || []).map((m) => (
            <tr key={m.competencia} className={Number(m.rendimentos_tributaveis) ? "" : "muted"}>
              <td>{m.competencia}</td><td className="num">{brl(m.rendimentos_tributaveis)}</td><td className="num">{brl(m.livro_caixa_deduzido)}</td>
              <td className="num">{brl(m.deducao_total)}{m.usa_desconto_simplificado ? " (simpl.)" : ""}</td><td className="num">{brl(m.base_calculo)}</td>
              <td className="num"><strong>{brl(m.imposto)}</strong></td><td>{dataBR(m.vencimento)}</td>
            </tr>
          ))}</tbody>
        </table>
      </Card>
      <div className="grid2">
        <NovoRendimento sid={sid} onOk={recarregar} />
        <NovoPagamento sid={sid} codigos={codigos.data || {}} onOk={recarregar} />
      </div>
      <div className="grid2">
        <Card titulo="Rendimentos lançados">
          <table><tbody>{(rends.data || []).map((r) => (
            <tr key={r.id}><td>{dataBR(r.data)}</td><td>{r.historico}<div className="muted">{r.tipo} · {r.recebido_de}</div></td><td className="num">{brl(r.valor)}</td>
              <td><button className="link perigo" onClick={() => a.run(async () => { await api.del(`/pf/rendimentos/${r.id}`); recarregar(); })}>excluir</button></td></tr>
          ))}</tbody></table>
        </Card>
        <Card titulo="Pagamentos lançados">
          <table><tbody>{(pags.data || []).map((p) => (
            <tr key={p.id}><td>{dataBR(p.data)}</td><td>{p.historico}<div className="muted">{p.codigo} {codigos.data?.[p.codigo]}</div></td><td className="num">{brl(p.valor)}</td>
              <td><button className="link perigo" onClick={() => a.run(async () => { await api.del(`/pf/pagamentos/${p.id}`); recarregar(); })}>excluir</button></td></tr>
          ))}</tbody></table>
        </Card>
      </div>
    </>
  );
}

function NovoRendimento({ sid, onOk }: { sid?: number; onOk: () => void }) {
  const ini = { data: hojeISO(), tipo: "trabalho_nao_assalariado", valor: "", recebido_de: "PF", historico: "", cpf_titular: "", cpf_beneficiario: "", cnpj: "", irrf: "", deducao: "" };
  const [f, setF] = useState(ini);
  const a = useAcao();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Card titulo="Novo rendimento">
      <div className="form-grid">
        <Campo label="Data"><input type="date" value={f.data} onChange={set("data")} /></Campo>
        <Campo label="Tipo"><select value={f.tipo} onChange={set("tipo")}>
          <option value="trabalho_nao_assalariado">Trabalho não assalariado (honorários)</option><option value="aluguel">Aluguel</option><option value="outros">Outros</option></select></Campo>
        <Campo label="Valor"><input type="number" step="0.01" value={f.valor} onChange={set("valor")} /></Campo>
        <Campo label="Recebido de"><select value={f.recebido_de} onChange={set("recebido_de")}><option value="PF">Pessoa física</option><option value="PJ">Pessoa jurídica</option><option value="EX">Exterior</option></select></Campo>
        <Campo label="Histórico"><input value={f.historico} onChange={set("historico")} /></Campo>
        {f.recebido_de === "PF" && <>
          <Campo label="CPF de quem pagou"><input value={f.cpf_titular} onChange={set("cpf_titular")} /></Campo>
          {f.tipo === "trabalho_nao_assalariado" && <Campo label="CPF do beneficiário do serviço"><input value={f.cpf_beneficiario} onChange={set("cpf_beneficiario")} /></Campo>}
        </>}
        {f.recebido_de === "PJ" && <>
          <Campo label="CNPJ"><input value={f.cnpj} onChange={set("cnpj")} /></Campo>
          <Campo label="IRRF retido"><input type="number" step="0.01" value={f.irrf} onChange={set("irrf")} /></Campo>
        </>}
        {f.tipo === "aluguel" && <Campo label="Deduções do aluguel" dica="IPTU, condomínio, taxa de administração pagos por você"><input type="number" step="0.01" value={f.deducao} onChange={set("deducao")} /></Campo>}
      </div>
      <a.Aviso />
      <button className="primario" disabled={!sid || !f.valor} onClick={() => a.run(async () => {
        await api.post("/pf/rendimentos", { ...f, socio_id: sid, irrf: f.irrf || 0, deducao: f.deducao || 0 });
        setF({ ...ini, data: f.data }); onOk();
      })}>Adicionar</button>
    </Card>
  );
}

function NovoPagamento({ sid, codigos, onOk }: { sid?: number; codigos: Record<string, string>; onOk: () => void }) {
  const ini = { data: hojeISO(), codigo: "P10.01.00002", valor: "", historico: "", competencia: "" };
  const [f, setF] = useState(ini);
  const a = useAcao();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Card titulo="Nova despesa / pagamento (livro-caixa)">
      <div className="form-grid">
        <Campo label="Data"><input type="date" value={f.data} onChange={set("data")} /></Campo>
        <Campo label="Tipo"><select value={f.codigo} onChange={set("codigo")}>
          {Object.entries(codigos).map(([k, v]) => <option key={k} value={k}>{k.startsWith("P10") ? "✓ " : ""}{v}</option>)}</select></Campo>
        <Campo label="Valor"><input type="number" step="0.01" value={f.valor} onChange={set("valor")} /></Campo>
        <Campo label="Histórico"><input value={f.historico} onChange={set("historico")} /></Campo>
        {f.codigo === "P20.01.00001" && <Campo label="Competência"><input type="month" value={f.competencia} onChange={set("competencia")} /></Campo>}
      </div>
      <p className="muted">✓ = dedutível no livro-caixa (limitado aos rendimentos do trabalho não assalariado do mês; o excesso passa para os meses seguintes do mesmo ano).</p>
      <a.Aviso />
      <button className="primario" disabled={!sid || !f.valor} onClick={() => a.run(async () => {
        await api.post("/pf/pagamentos", { ...f, socio_id: sid, competencia: f.competencia || null });
        setF({ ...ini, data: f.data, codigo: f.codigo }); onOk();
      })}>Adicionar</button>
    </Card>
  );
}
