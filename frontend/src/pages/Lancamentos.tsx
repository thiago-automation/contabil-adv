import { useState } from "react";
import { api, anoAtual, brl, dataBR, hojeISO } from "../api";
import { Campo, Card, useAcao, useApi, useForm } from "../components/ui";
import { useBasicos } from "../hooks";

export default function Lancamentos() {
  const b = useBasicos();
  const [filtro, setFiltro] = useState({ inicio: `${anoAtual()}-01-01`, fim: `${anoAtual()}-12-31`, busca: "" });
  const lista = useApi<any[]>(`/lancamentos?inicio=${filtro.inicio}&fim=${filtro.fim}&busca=${encodeURIComponent(filtro.busca)}`);
  const [modo, setModo] = useState<"receita" | "despesa" | "avancado">("receita");
  const a = useAcao();

  const excluir = (id: number) => confirm("Excluir lançamento?") && a.run(async () => { await api.del(`/lancamentos/${id}`); lista.reload(); });
  const anexar = (id: number, file?: File) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("arquivo", file);
    a.run(async () => { await api.form(`/lancamentos/${id}/anexo`, fd); lista.reload(); }, "Anexo salvo.");
  };

  return (
    <>
      <h1>Lançamentos</h1>
      <Card titulo="Novo lançamento" acoes={
        <div className="abas mini">
          {(["receita", "despesa", "avancado"] as const).map((m) => (
            <button key={m} className={m === modo ? "ativa" : ""} onClick={() => setModo(m)}>
              {m === "avancado" ? "Partidas (avançado)" : m[0].toUpperCase() + m.slice(1)}
            </button>
          ))}
        </div>}>
        {modo === "avancado" ? <Avancado b={b} onOk={lista.reload} /> : <Simples tipo={modo} b={b} onOk={lista.reload} />}
      </Card>
      <Card titulo="Lançamentos registrados" acoes={
        <div className="filtros">
          <input type="date" value={filtro.inicio} onChange={(e) => setFiltro({ ...filtro, inicio: e.target.value })} />
          <input type="date" value={filtro.fim} onChange={(e) => setFiltro({ ...filtro, fim: e.target.value })} />
          <input placeholder="Buscar histórico" value={filtro.busca} onChange={(e) => setFiltro({ ...filtro, busca: e.target.value })} />
        </div>}>
        <a.Aviso />
        <table>
          <thead><tr><th>Data</th><th>Histórico</th><th>Partidas</th><th className="num">Valor</th><th>Origem</th><th /></tr></thead>
          <tbody>
            {(lista.data || []).map((l) => (
              <tr key={l.id}>
                <td className="nowrap">{dataBR(l.data)}</td>
                <td>{l.historico}{l.cliente && <div className="muted">{l.cliente}</div>}</td>
                <td className="partidas">
                  {l.partidas.map((p: any, i: number) => (
                    <div key={i}>{Number(p.debito) ? "D" : "C"} {p.conta} <span className="muted">{brl(Number(p.debito) || p.credito)}</span></div>
                  ))}
                </td>
                <td className="num">{brl(l.valor)}</td>
                <td><span className="tag">{l.origem}</span></td>
                <td className="nowrap">
                  {l.anexo_path
                    ? <button className="link" onClick={() => api.download(`/lancamentos/${l.id}/anexo`, l.anexo_path)}>anexo</button>
                    : <label className="link">anexar<input type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.xml" onChange={(e) => anexar(l.id, e.target.files?.[0])} /></label>}
                  <button className="link perigo" onClick={() => excluir(l.id)}>excluir</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}

function Simples({ tipo, b, onOk }: { tipo: "receita" | "despesa"; b: ReturnType<typeof useBasicos>; onOk: () => void }) {
  const f = useForm<any>({ data: hojeISO(), valor: "", conta_id: "", conta_bancaria_id: "", historico: "", documento: "",
    cliente_id: "", irrf_retido: "", csrf_retida: "", iss_retido: "" });
  const a = useAcao();
  const contas = tipo === "receita" ? b.receitas : b.despesas;
  const salvar = () => a.run(async () => {
    const v = f.v;
    await api.post("/lancamentos/simples", {
      tipo, data: v.data, valor: v.valor, conta_id: Number(v.conta_id), conta_bancaria_id: Number(v.conta_bancaria_id || b.bancos[0]?.id),
      historico: v.historico, documento: v.documento || null, cliente_id: v.cliente_id ? Number(v.cliente_id) : null,
      irrf_retido: v.irrf_retido || 0, csrf_retida: v.csrf_retida || 0, iss_retido: v.iss_retido || 0,
    });
    f.setV({ ...f.v, valor: "", historico: "", documento: "", irrf_retido: "", csrf_retida: "", iss_retido: "" });
    onOk();
  }, "Lançamento registrado.");
  return (
    <>
      <div className="form-grid">
        <Campo label="Data"><input {...f.bind("data", "date")} /></Campo>
        <Campo label={tipo === "receita" ? "Valor bruto (R$)" : "Valor (R$)"}><input {...f.bind("valor", "number")} step="0.01" /></Campo>
        <Campo label={tipo === "receita" ? "Tipo de receita" : "Categoria da despesa"}>
          <select {...f.bind("conta_id")}><option value="">Selecione…</option>{contas.map((c) => <option key={c.id} value={c.id}>{c.codigo} {c.nome}</option>)}</select>
        </Campo>
        <Campo label="Conta bancária">
          <select {...f.bind("conta_bancaria_id")}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select>
        </Campo>
        <Campo label="Histórico"><input {...f.bind("historico")} /></Campo>
        <Campo label="Documento (NF, recibo)"><input {...f.bind("documento")} /></Campo>
        {tipo === "receita" && (
          <>
            <Campo label="Cliente">
              <select {...f.bind("cliente_id")}><option value="">—</option>{b.clientes.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
            </Campo>
            <Campo label="IRRF retido pelo cliente"><input {...f.bind("irrf_retido", "number")} step="0.01" /></Campo>
            <Campo label="CSRF retida (4,65%)"><input {...f.bind("csrf_retida", "number")} step="0.01" /></Campo>
            <Campo label="ISS retido"><input {...f.bind("iss_retido", "number")} step="0.01" /></Campo>
          </>
        )}
      </div>
      {!b.bancos.length && <p className="muted">Cadastre uma conta bancária em Cadastros.</p>}
      <a.Aviso />
      <button className="primario" onClick={salvar} disabled={a.ocupado || !f.v.conta_id || !f.v.valor}>Registrar {tipo}</button>
    </>
  );
}

function Avancado({ b, onOk }: { b: ReturnType<typeof useBasicos>; onOk: () => void }) {
  const [cab, setCab] = useState({ data: hojeISO(), historico: "", documento: "" });
  const [linhas, setLinhas] = useState([{ conta_id: "", debito: "", credito: "" }, { conta_id: "", debito: "", credito: "" }]);
  const a = useAcao();
  const td = linhas.reduce((s, l) => s + Number(l.debito || 0), 0);
  const tc = linhas.reduce((s, l) => s + Number(l.credito || 0), 0);
  const set = (i: number, k: string, v: string) => setLinhas(linhas.map((l, j) => (j === i ? { ...l, [k]: v } : l)));
  const salvar = () => a.run(async () => {
    await api.post("/lancamentos", { ...cab, documento: cab.documento || null,
      partidas: linhas.filter((l) => l.conta_id).map((l) => ({ conta_id: Number(l.conta_id), debito: l.debito || 0, credito: l.credito || 0 })) });
    setLinhas([{ conta_id: "", debito: "", credito: "" }, { conta_id: "", debito: "", credito: "" }]);
    onOk();
  }, "Lançamento registrado.");
  return (
    <>
      <div className="form-grid">
        <Campo label="Data"><input type="date" value={cab.data} onChange={(e) => setCab({ ...cab, data: e.target.value })} /></Campo>
        <Campo label="Histórico"><input value={cab.historico} onChange={(e) => setCab({ ...cab, historico: e.target.value })} /></Campo>
        <Campo label="Documento"><input value={cab.documento} onChange={(e) => setCab({ ...cab, documento: e.target.value })} /></Campo>
      </div>
      <table>
        <thead><tr><th>Conta</th><th className="num">Débito</th><th className="num">Crédito</th></tr></thead>
        <tbody>
          {linhas.map((l, i) => (
            <tr key={i}>
              <td><select value={l.conta_id} onChange={(e) => set(i, "conta_id", e.target.value)}>
                <option value="">Selecione…</option>{b.analiticas.map((c) => <option key={c.id} value={c.id}>{c.codigo} {c.nome}</option>)}
              </select></td>
              <td><input type="number" step="0.01" value={l.debito} onChange={(e) => set(i, "debito", e.target.value)} /></td>
              <td><input type="number" step="0.01" value={l.credito} onChange={(e) => set(i, "credito", e.target.value)} /></td>
            </tr>
          ))}
          <tr className="total"><td><button className="link" onClick={() => setLinhas([...linhas, { conta_id: "", debito: "", credito: "" }])}>+ partida</button></td>
            <td className="num">{brl(td)}</td><td className="num">{brl(tc)}</td></tr>
        </tbody>
      </table>
      {Math.abs(td - tc) > 0.001 && <p className="erro-txt">Débitos e créditos precisam ser iguais (diferença {brl(td - tc)}).</p>}
      <a.Aviso />
      <button className="primario" onClick={salvar} disabled={a.ocupado || Math.abs(td - tc) > 0.001 || td === 0}>Registrar</button>
    </>
  );
}
