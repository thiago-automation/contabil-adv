import { useState } from "react";
import { api, brl, dataBR } from "../api";
import { Alerta, Campo, Card, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

export default function Importacao() {
  const b = useBasicos();
  const pend = useApi<any[]>("/importacao/transacoes?status=pendente");
  const regras = useApi<any[]>("/importacao/regras");
  const [banco, setBanco] = useState("");
  const [preset, setPreset] = useState("generico");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const a = useAcao();

  const importar = () => a.run(async () => {
    const fd = new FormData();
    fd.append("conta_bancaria_id", banco || String(b.bancos[0]?.id));
    fd.append("preset", preset);
    fd.append("arquivo", arquivo!);
    const r = await api.form("/importacao/extrato", fd);
    pend.reload();
    a.setMsg({ tipo: "ok", texto: `${r.lidas} transações lidas: ${r.novas} novas, ${r.duplicadas} já importadas.` });
  });

  return (
    <>
      <h1>Extratos bancários</h1>
      <Card titulo="Importar extrato">
        <Alerta tipo="info">Aceita OFX (exportado pelo internet banking de praticamente todos os bancos) e CSV. Transações repetidas são ignoradas automaticamente.</Alerta>
        <div className="form-grid">
          <Campo label="Conta bancária">
            <select value={banco} onChange={(e) => setBanco(e.target.value)}>{b.bancos.map((c) => <option key={c.id} value={c.id}>{c.banco} {c.numero}</option>)}</select>
          </Campo>
          <Campo label="Formato do CSV (se não for OFX)">
            <select value={preset} onChange={(e) => setPreset(e.target.value)}>
              <option value="generico">Genérico (Data;Descrição;Valor)</option>
              <option value="nubank">Nubank</option>
              <option value="inter">Banco Inter</option>
            </select>
          </Campo>
          <Campo label="Arquivo"><input type="file" accept=".ofx,.qfx,.csv,.txt" onChange={(e) => setArquivo(e.target.files?.[0] || null)} /></Campo>
        </div>
        <a.Aviso />
        <button className="primario" onClick={importar} disabled={!arquivo || !b.bancos.length || a.ocupado}>Importar</button>
      </Card>
      <Card titulo={`Transações a conciliar (${pend.data?.length ?? 0})`}>
        <table>
          <thead><tr><th>Data</th><th>Descrição</th><th className="num">Valor</th><th>Classificar como</th><th /></tr></thead>
          <tbody>{(pend.data || []).map((t) => <Linha key={t.id} t={t} b={b} onOk={() => { pend.reload(); regras.reload(); }} />)}</tbody>
        </table>
      </Card>
      <Regras regras={regras} b={b} />
    </>
  );
}

function Linha({ t, b, onOk }: { t: any; b: ReturnType<typeof useBasicos>; onOk: () => void }) {
  const entrada = Number(t.valor) > 0;
  const [conta, setConta] = useState(t.conta_sugerida_id ? String(t.conta_sugerida_id) : "");
  const [cliente, setCliente] = useState("");
  const [regra, setRegra] = useState("");
  const [iss, setIss] = useState("");
  const a = useAcao();
  const opcoes = b.analiticas.filter((c) => (entrada ? ["RECEITA", "PL", "PASSIVO", "ATIVO"] : ["DESPESA", "PASSIVO", "PL", "ATIVO"]).includes(c.tipo));
  return (
    <tr>
      <td className="nowrap">{dataBR(t.data)}</td>
      <td>{t.descricao}<a.Aviso /></td>
      <td className={`num ${entrada ? "pos" : "neg"}`}>{brl(t.valor)}</td>
      <td>
        <select value={conta} onChange={(e) => setConta(e.target.value)}>
          <option value="">Selecione…</option>
          {opcoes.map((c) => <option key={c.id} value={c.id}>{c.codigo} {c.nome}</option>)}
        </select>
        {entrada && (
          <div className="linha-extra">
            <select value={cliente} onChange={(e) => setCliente(e.target.value)}><option value="">cliente…</option>{b.clientes.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
            <input placeholder="ISS retido" type="number" step="0.01" value={iss} onChange={(e) => setIss(e.target.value)} />
          </div>
        )}
        <input className="linha-extra" placeholder="Criar regra p/ texto (opcional)" value={regra} onChange={(e) => setRegra(e.target.value)} />
      </td>
      <td className="nowrap">
        <button className="primario mini" disabled={!conta || a.ocupado} onClick={() => a.run(async () => {
          await api.post(`/importacao/transacoes/${t.id}/conciliar`, { conta_id: Number(conta), cliente_id: cliente ? Number(cliente) : null,
            criar_regra: regra || null, iss_retido: iss || 0 });
          onOk();
        })}>Conciliar</button>
        <button className="link" onClick={() => a.run(async () => { await api.post(`/importacao/transacoes/${t.id}/ignorar`); onOk(); })}>ignorar</button>
      </td>
    </tr>
  );
}

function Regras({ regras, b }: { regras: ReturnType<typeof useApi<any[]>>; b: ReturnType<typeof useBasicos> }) {
  const [f, setF] = useState({ padrao: "", conta_id: "", sentido: "ambos", prioridade: 0 });
  const a = useAcao();
  const nome = (id: number) => b.contas.find((c) => c.id === id)?.nome;
  return (
    <Card titulo="Regras de classificação automática">
      <p className="muted">Se a descrição da transação contiver o texto, a conta é sugerida automaticamente. Use o prefixo <code>re:</code> para expressões regulares.</p>
      <div className="form-grid">
        <Campo label="Texto"><input value={f.padrao} onChange={(e) => setF({ ...f, padrao: e.target.value })} /></Campo>
        <Campo label="Conta"><select value={f.conta_id} onChange={(e) => setF({ ...f, conta_id: e.target.value })}>
          <option value="">Selecione…</option>{b.analiticas.map((c) => <option key={c.id} value={c.id}>{c.codigo} {c.nome}</option>)}</select></Campo>
        <Campo label="Sentido"><select value={f.sentido} onChange={(e) => setF({ ...f, sentido: e.target.value })}>
          <option value="ambos">Ambos</option><option value="entrada">Entradas</option><option value="saida">Saídas</option></select></Campo>
      </div>
      <a.Aviso />
      <button onClick={() => a.run(async () => { await api.post("/importacao/regras", { ...f, conta_id: Number(f.conta_id) }); regras.reload(); })} disabled={!f.padrao || !f.conta_id}>Adicionar regra</button>
      <table>
        <thead><tr><th>Texto</th><th>Conta</th><th>Sentido</th><th /></tr></thead>
        <tbody>{(regras.data || []).map((r) => (
          <tr key={r.id}><td>{r.padrao}</td><td>{nome(r.conta_id)}</td><td>{r.sentido}</td>
            <td><button className="link perigo" onClick={() => a.run(async () => { await api.del(`/importacao/regras/${r.id}`); regras.reload(); })}>excluir</button></td></tr>
        ))}</tbody>
      </table>
    </Card>
  );
}
