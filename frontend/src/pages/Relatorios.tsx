import { useState } from "react";
import { api, anoAtual, brl, dataBR } from "../api";
import { Alerta, Card, useAcao, useApi } from "../components/ui";
import { useBasicos } from "../hooks";

const TIPOS = ["DRE", "Balancete", "Balanço", "Livro-caixa", "Razão", "Receita por cliente"] as const;

export default function Relatorios() {
  const [tipo, setTipo] = useState<(typeof TIPOS)[number]>("DRE");
  const [p, setP] = useState({ inicio: `${anoAtual()}-01-01`, fim: `${anoAtual()}-12-31` });
  const a = useAcao();
  const exp = { DRE: "dre", Balancete: "balancete", "Livro-caixa": "livro-caixa" } as Record<string, string>;
  return (
    <>
      <h1>Relatórios</h1>
      <div className="abas no-print">{TIPOS.map((t) => <button key={t} className={t === tipo ? "ativa" : ""} onClick={() => setTipo(t)}>{t}</button>)}</div>
      <div className="filtros barra no-print">
        <input type="date" value={p.inicio} onChange={(e) => setP({ ...p, inicio: e.target.value })} />
        <input type="date" value={p.fim} onChange={(e) => setP({ ...p, fim: e.target.value })} />
        <button onClick={() => window.print()}>Imprimir / PDF</button>
        {exp[tipo] && <button onClick={() => a.run(() => api.download(`/relatorios/exportar/${exp[tipo]}.xlsx?inicio=${p.inicio}&fim=${p.fim}`))}>Exportar Excel</button>}
      </div>
      <a.Aviso />
      <h2 className="so-print">{tipo} — {dataBR(p.inicio)} a {dataBR(p.fim)}</h2>
      {tipo === "DRE" && <Dre p={p} />}
      {tipo === "Balancete" && <Balancete p={p} />}
      {tipo === "Balanço" && <Balanco data={p.fim} />}
      {tipo === "Livro-caixa" && <LivroCaixa p={p} />}
      {tipo === "Razão" && <Razao p={p} />}
      {tipo === "Receita por cliente" && <PorCliente p={p} />}
    </>
  );
}

type P = { p: { inicio: string; fim: string } };
const qs = ({ inicio, fim }: P["p"]) => `inicio=${inicio}&fim=${fim}`;

function Dre({ p }: P) {
  const { data: d } = useApi(`/relatorios/dre?${qs(p)}`);
  if (!d) return null;
  return (
    <Card titulo="Demonstração do Resultado">
      <table>
        <tbody>
          <tr className="grupo"><td colSpan={2}>Receitas</td></tr>
          {d.receitas.map((r: any) => <tr key={r.codigo}><td>{r.codigo} {r.nome}</td><td className="num">{brl(r.valor)}</td></tr>)}
          <tr className="total"><td>Total de receitas</td><td className="num">{brl(d.total_receitas)}</td></tr>
          <tr className="grupo"><td colSpan={2}>Despesas</td></tr>
          {d.despesas.map((r: any) => <tr key={r.codigo}><td>{r.codigo} {r.nome}</td><td className="num">({brl(r.valor)})</td></tr>)}
          <tr className="total"><td>Total de despesas</td><td className="num">({brl(d.total_despesas)})</td></tr>
          <tr className="total destaque"><td>Resultado do período</td><td className="num">{brl(d.resultado)}</td></tr>
        </tbody>
      </table>
      <p className="muted">Receita bruta (base do Simples/Presumido): {brl(d.receita_bruta)}</p>
    </Card>
  );
}

function Balancete({ p }: P) {
  const { data } = useApi<any[]>(`/relatorios/balancete?${qs(p)}`);
  return (
    <Card titulo="Balancete de verificação">
      <table>
        <thead><tr><th>Conta</th><th className="num">Saldo anterior</th><th className="num">Débitos</th><th className="num">Créditos</th><th className="num">Saldo final</th></tr></thead>
        <tbody>{(data || []).map((l) => (
          <tr key={l.codigo} className={l.analitica ? "" : "grupo"}>
            <td style={{ paddingLeft: `${(l.codigo.split(".").length - 1) * 14 + 8}px` }}>{l.codigo} {l.nome}</td>
            <td className="num">{brl(l.saldo_anterior)}</td><td className="num">{brl(l.debitos)}</td><td className="num">{brl(l.creditos)}</td><td className="num">{brl(l.saldo_final)}</td>
          </tr>
        ))}</tbody>
      </table>
    </Card>
  );
}

function Balanco({ data }: { data: string }) {
  const { data: b } = useApi(`/relatorios/balanco?data=${data}`);
  if (!b) return null;
  const linhas = (ls: any[]) => ls.filter((l) => Number(l.saldo_final) || !l.analitica).map((l) => (
    <tr key={l.codigo} className={l.analitica ? "" : "grupo"}><td>{l.codigo} {l.nome}</td><td className="num">{brl(l.saldo_final)}</td></tr>
  ));
  return (
    <>
      {!b.fecha && <Alerta tipo="erro">O balanço não fecha — verifique os lançamentos.</Alerta>}
      <div className="grid2">
        <Card titulo={`Ativo em ${dataBR(b.data)}`}><table><tbody>{linhas(b.ativo)}<tr className="total destaque"><td>Total do ativo</td><td className="num">{brl(b.total_ativo)}</td></tr></tbody></table></Card>
        <Card titulo="Passivo e patrimônio líquido">
          <table><tbody>
            {linhas(b.passivo)}{linhas(b.pl)}
            <tr><td>Resultado não distribuído (acumulado)</td><td className="num">{brl(b.resultado_nao_distribuido)}</td></tr>
            <tr className="total destaque"><td>Total passivo + PL</td><td className="num">{brl(Number(b.total_passivo) + Number(b.total_pl))}</td></tr>
          </tbody></table>
        </Card>
      </div>
    </>
  );
}

function LivroCaixa({ p }: P) {
  const { data: d } = useApi(`/relatorios/livro-caixa?${qs(p)}`);
  if (!d) return null;
  return (
    <Card titulo="Livro-caixa (todas as contas bancárias)">
      <table>
        <thead><tr><th>Data</th><th>Histórico</th><th>Contrapartida</th><th className="num">Entrada</th><th className="num">Saída</th><th className="num">Saldo</th></tr></thead>
        <tbody>
          <tr className="grupo"><td colSpan={5}>Saldo inicial</td><td className="num">{brl(d.saldo_inicial)}</td></tr>
          {d.movimentos.map((m: any, i: number) => (
            <tr key={i}><td className="nowrap">{dataBR(m.data)}</td><td>{m.historico}</td><td className="muted">{m.contrapartida}</td>
              <td className="num pos">{Number(m.entrada) ? brl(m.entrada) : ""}</td><td className="num neg">{Number(m.saida) ? brl(m.saida) : ""}</td><td className="num">{brl(m.saldo)}</td></tr>
          ))}
          <tr className="total"><td colSpan={3}>Totais</td><td className="num">{brl(d.total_entradas)}</td><td className="num">{brl(d.total_saidas)}</td><td className="num">{brl(d.saldo_final)}</td></tr>
        </tbody>
      </table>
    </Card>
  );
}

function Razao({ p }: P) {
  const b = useBasicos();
  const [conta, setConta] = useState("");
  const { data: d } = useApi(conta ? `/relatorios/razao/${conta}?${qs(p)}` : null, [conta, p.inicio, p.fim]);
  return (
    <Card titulo="Razão por conta" acoes={
      <select value={conta} onChange={(e) => setConta(e.target.value)} className="no-print">
        <option value="">Selecione a conta…</option>{b.analiticas.map((c) => <option key={c.id} value={c.id}>{c.codigo} {c.nome}</option>)}
      </select>}>
      {d && (
        <table>
          <thead><tr><th>Data</th><th>Histórico</th><th className="num">Débito</th><th className="num">Crédito</th><th className="num">Saldo</th></tr></thead>
          <tbody>
            <tr className="grupo"><td colSpan={4}>Saldo inicial — {d.conta.codigo} {d.conta.nome}</td><td className="num">{brl(d.saldo_inicial)}</td></tr>
            {d.movimentos.map((m: any, i: number) => (
              <tr key={i}><td>{dataBR(m.data)}</td><td>{m.historico}</td><td className="num">{Number(m.debito) ? brl(m.debito) : ""}</td><td className="num">{Number(m.credito) ? brl(m.credito) : ""}</td><td className="num">{brl(m.saldo)}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

function PorCliente({ p }: P) {
  const { data } = useApi<any[]>(`/relatorios/receita-por-cliente?${qs(p)}`);
  const total = (data || []).reduce((s, x) => s + Number(x.receita), 0) || 1;
  return (
    <Card titulo="Receita de honorários por cliente">
      <table>
        <tbody>{(data || []).map((x) => (
          <tr key={x.cliente}><td>{x.cliente}</td><td className="num">{brl(x.receita)}</td>
            <td style={{ width: "35%" }}><div className="barra-h"><i style={{ width: `${(Number(x.receita) / total) * 100}%` }} /></div></td>
            <td className="num muted">{((Number(x.receita) / total) * 100).toFixed(1)}%</td></tr>
        ))}</tbody>
      </table>
    </Card>
  );
}
