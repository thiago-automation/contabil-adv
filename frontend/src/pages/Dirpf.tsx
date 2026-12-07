import { useState } from "react";
import { api, anoAtual, brl } from "../api";
import { Alerta, Campo, Card, Kpi, Memoria, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

const PAGAMENTOS = [["10", "Médicos"], ["11", "Dentistas"], ["12", "Psicólogos"], ["13", "Fisioterapeutas"], ["21", "Hospitais/clínicas/laboratórios"],
  ["26", "Planos de saúde"], ["01", "Instrução (escola/faculdade)"], ["36", "Previdência complementar (PGBL)"]];

export default function Dirpf() {
  const b = useBasicos();
  const [socioId, setSocioId] = useState("");
  const [ano, setAno] = useState(anoAtual() - (new Date().getMonth() < 6 ? 1 : 0));
  const sid = socioId || b.socios[0]?.id;
  const d = useApi(sid ? `/pf/dirpf/${sid}/${ano}` : null, [sid, ano]);
  const itens = useApi<any[]>(sid ? `/pf/itens-dirpf?socio_id=${sid}&ano=${ano}` : null, [sid, ano]);
  const r = d.data;
  const recarregar = () => { d.reload(); itens.reload(); };

  return (
    <>
      <h1>DIRPF do sócio</h1>
      <div className="filtros barra no-print">
        <select value={socioId} onChange={(e) => setSocioId(e.target.value)}>{b.socios.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select>
        <label>Ano-calendário <input type="number" value={ano} onChange={(e) => setAno(Number(e.target.value))} /></label>
        <button onClick={() => window.print()}>Imprimir / salvar PDF</button>
      </div>
      {d.erro && <Alerta tipo="erro">{d.erro}</Alerta>}
      {r && (
        <>
          <h2>Dossiê de preenchimento — exercício {r.exercicio} (ano-calendário {r.ano_calendario})</h2>
          <p className="muted">{r.contribuinte.nome} · CPF {r.contribuinte.cpf} · {r.contribuinte.dependentes} dependente(s)</p>
          <div className="kpis">
            <Kpi label="Completo: imposto devido" valor={r.simulacao.completo.imposto_devido} />
            <Kpi label="Simplificado: imposto devido" valor={r.simulacao.simplificado.imposto_devido} />
            <Kpi label="Imposto já pago/retido" valor={r.simulacao.imposto_pago_antecipado} />
            <Kpi label={`Recomendado: ${r.simulacao.recomendado}`} valor={(() => { const m = r.simulacao[r.simulacao.recomendado]; return Number(m.a_pagar) ? `Pagar ${brl(m.a_pagar)}` : `Restituir ${brl(m.a_restituir)}`; })()} tom="pos" />
          </div>
          {r.simulacao.observacao && <p className="muted">{r.simulacao.observacao}</p>}
          <Memoria linhas={[...r.simulacao.completo.memoria, ...r.simulacao.simplificado.memoria]} />

          <Card titulo="Ficha: Rendimentos tributáveis recebidos de pessoa jurídica">
            <table><thead><tr><th>Fonte pagadora</th><th>CNPJ</th><th className="num">Rendimentos</th><th className="num">Contrib. previdenciária</th><th className="num">IRRF</th></tr></thead>
              <tbody>{r.fichas.rendimentos_tributaveis_pj.map((x: any, i: number) => (
                <tr key={i}><td>{x.fonte}<div className="muted">{x.descricao}</div></td><td>{x.cnpj}</td><td className="num">{brl(x.rendimentos)}</td><td className="num">{brl(x.previdencia_oficial)}</td><td className="num">{brl(x.imposto_retido)}</td></tr>
              ))}</tbody></table>
          </Card>
          <Card titulo="Ficha: Rendimentos isentos e não tributáveis">
            <table><tbody>{r.fichas.rendimentos_isentos.map((x: any, i: number) => (
              <tr key={i}><td>Linha {x.linha} — {x.tipo}</td><td>{x.fonte} ({x.cnpj})</td><td className="num">{brl(x.valor)}</td></tr>
            ))}</tbody></table>
            {Number(r.fichas.irrf_dividendos_lei_15270) > 0 && <p>IRRF de 10% sobre dividendos (Lei 15.270/2025) retido no ano: <strong>{brl(r.fichas.irrf_dividendos_lei_15270)}</strong> (compensável com o IRPF mínimo).</p>}
          </Card>
          <Card titulo="Carnê-Leão">
            <p>Tributável no ano: <strong>{brl(r.fichas.carne_leao.total_tributavel)}</strong> · Livro-caixa: {brl(r.fichas.carne_leao.total_livro_caixa)} · Imposto: {brl(r.fichas.carne_leao.total_imposto)}</p>
            <p className="muted">{r.fichas.carne_leao.instrucao}</p>
          </Card>
          <Card titulo="Ficha: Bens e direitos">
            <table><thead><tr><th>Grupo/Código</th><th>Discriminação</th><th className="num">31/12 anterior</th><th className="num">31/12 atual</th></tr></thead>
              <tbody>{r.fichas.bens_e_direitos.map((x: any, i: number) => (
                <tr key={i}><td>{x.grupo}/{x.codigo}</td><td>{x.discriminacao}</td><td className="num">{x.situacao_anterior == null ? "—" : brl(x.situacao_anterior)}</td><td className="num">{brl(x.situacao_atual)}</td></tr>
              ))}</tbody></table>
          </Card>
          <Card titulo="Ficha: Pagamentos efetuados">
            <table><tbody>{r.fichas.pagamentos_efetuados.map((x: any, i: number) => (
              <tr key={i}><td>{x.codigo}</td><td>{x.descricao}</td><td>{x.cpf_cnpj}</td><td className="num">{brl(x.valor)}</td></tr>
            ))}</tbody></table>
          </Card>
          {r.irpfm.aplica && (
            <Alerta tipo="aviso">IRPF mínimo (renda acima de R$ 600 mil): alíquota {r.irpfm.aliquota}%, complemento estimado {brl(r.irpfm.complemento)}. {r.irpfm.memoria.join(" ")}</Alerta>
          )}
          {r.avisos.map((x: string) => <p key={x} className="muted">• {x}</p>)}
        </>
      )}
      <ItensDirpf sid={sid} ano={ano} itens={itens.data || []} onOk={recarregar} />
    </>
  );
}

function ItensDirpf({ sid, ano, itens, onOk }: { sid?: number; ano: number; itens: any[]; onOk: () => void }) {
  const ini = { ficha: "pagamento", codigo: "10", descricao: "", documento: "", valor: "", valor_anterior: "", grupo: "" };
  const [f, setF] = useState(ini);
  const a = useAcao();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <Card titulo="Dados complementares do ano (saúde, educação, bens, dívidas)" acoes={null}>
      <div className="form-grid no-print">
        <Campo label="Ficha"><select value={f.ficha} onChange={set("ficha")}><option value="pagamento">Pagamento efetuado</option><option value="bem">Bem ou direito</option><option value="divida">Dívida e ônus</option></select></Campo>
        {f.ficha === "pagamento"
          ? <Campo label="Código"><select value={f.codigo} onChange={set("codigo")}>{PAGAMENTOS.map(([c, n]) => <option key={c} value={c}>{c} — {n}</option>)}</select></Campo>
          : <>
              {f.ficha === "bem" && <Campo label="Grupo"><input value={f.grupo} onChange={set("grupo")} placeholder="ex.: 01 imóveis, 06 depósitos" /></Campo>}
              <Campo label="Código"><input value={f.codigo} onChange={set("codigo")} /></Campo>
            </>}
        <Campo label="Descrição"><input value={f.descricao} onChange={set("descricao")} /></Campo>
        <Campo label={f.ficha === "pagamento" ? "CPF/CNPJ do beneficiário" : "CNPJ (se houver)"}><input value={f.documento} onChange={set("documento")} /></Campo>
        <Campo label={f.ficha === "pagamento" ? "Valor pago" : "Valor em 31/12 do ano"}><input type="number" step="0.01" value={f.valor} onChange={set("valor")} /></Campo>
        {f.ficha !== "pagamento" && <Campo label="Valor em 31/12 do ano anterior"><input type="number" step="0.01" value={f.valor_anterior} onChange={set("valor_anterior")} /></Campo>}
      </div>
      <a.Aviso />
      <button className="primario no-print" disabled={!sid || !f.descricao} onClick={() => a.run(async () => {
        await api.post("/pf/itens-dirpf", { socio_id: sid, ano, ficha: f.ficha, codigo: f.codigo || null, descricao: f.descricao, documento: f.documento || null,
          valor: f.valor || 0, valor_anterior: f.valor_anterior || 0, extra: f.grupo ? { grupo: f.grupo } : null });
        setF({ ...ini, ficha: f.ficha }); onOk();
      })}>Adicionar</button>
      <table><tbody>{itens.map((i) => (
        <tr key={i.id}><td>{i.ficha}</td><td>{i.codigo}</td><td>{i.descricao}</td><td className="num">{brl(i.valor)}</td>
          <td className="no-print"><button className="link perigo" onClick={() => a.run(async () => { await api.del(`/pf/itens-dirpf/${i.id}`); onOk(); })}>excluir</button></td></tr>
      ))}</tbody></table>
    </Card>
  );
}
