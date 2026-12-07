import { useEffect, useState } from "react";
import { api, brl } from "../api";
import { Alerta, Campo, Card, useAcao, useApi, useForm, vazioParaNull } from "../components/ui";

const ABAS = ["Sociedade", "Sócios", "Clientes", "Contas bancárias", "Receitas anteriores"] as const;

export default function Cadastros() {
  const [aba, setAba] = useState<(typeof ABAS)[number]>("Sociedade");
  return (
    <>
      <h1>Cadastros</h1>
      <div className="abas">
        {ABAS.map((a) => <button key={a} className={a === aba ? "ativa" : ""} onClick={() => setAba(a)}>{a}</button>)}
      </div>
      {aba === "Sociedade" && <Sociedade />}
      {aba === "Sócios" && <Socios />}
      {aba === "Clientes" && <Clientes />}
      {aba === "Contas bancárias" && <Bancos />}
      {aba === "Receitas anteriores" && <Historico />}
    </>
  );
}

function Sociedade() {
  const { data } = useApi("/sociedade");
  const f = useForm<any>({ razao_social: "", cnpj: "", registro_oab: "", municipio: "", uf: "", regime: "simples",
    inicio_atividade: "", aliquota_iss: "", iss_fixo_por_profissional: "", dia_vencimento_iss: 10,
    escrituracao_completa: true, capital_social: 0 });
  const a = useAcao();
  useEffect(() => { if (data) f.setV({ ...f.v, ...Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v ?? ""])) }); }, [data]);
  const salvar = () => a.run(() => api.put("/sociedade", vazioParaNull(f.v)), "Dados da sociedade salvos.");
  return (
    <Card titulo="Dados da sociedade">
      <div className="form-grid">
        <Campo label="Razão social"><input {...f.bind("razao_social")} /></Campo>
        <Campo label="CNPJ"><input {...f.bind("cnpj")} /></Campo>
        <Campo label="Registro na OAB"><input {...f.bind("registro_oab")} /></Campo>
        <Campo label="Município"><input {...f.bind("municipio")} /></Campo>
        <Campo label="UF"><input maxLength={2} {...f.bind("uf")} /></Campo>
        <Campo label="Início das atividades"><input {...f.bind("inicio_atividade", "date")} /></Campo>
        <Campo label="Regime tributário">
          <select {...f.bind("regime")}>
            <option value="simples">Simples Nacional (Anexo IV)</option>
            <option value="presumido">Lucro Presumido</option>
          </select>
        </Campo>
        <Campo label="Capital social (R$)"><input {...f.bind("capital_social", "number")} step="0.01" /></Campo>
        <Campo label="Alíquota ISS (%)" dica="Lucro Presumido, se o ISS for sobre a receita"><input {...f.bind("aliquota_iss", "number")} step="0.01" /></Campo>
        <Campo label="ISS fixo por profissional (R$/mês)" dica="Se o município cobra ISS fixo da sociedade de advogados"><input {...f.bind("iss_fixo_por_profissional", "number")} step="0.01" /></Campo>
        <Campo label="Dia de vencimento do ISS"><input {...f.bind("dia_vencimento_iss", "number")} /></Campo>
        <Campo label="Escrituração contábil completa" dica="Permite distribuir o lucro contábil isento acima da presunção">
          <input {...f.bind("escrituracao_completa", "checkbox")} />
        </Campo>
      </div>
      <a.Aviso />
      <button className="primario" onClick={salvar} disabled={a.ocupado}>Salvar</button>
    </Card>
  );
}

function CrudSimples({ path, colunas, campos, inicial, titulo }: {
  path: string; titulo: string; inicial: Record<string, any>;
  colunas: [string, string, ((v: any) => any)?][];
  campos: (f: ReturnType<typeof useForm<any>>) => React.ReactNode;
}) {
  const lista = useApi<any[]>(path);
  const f = useForm<any>(inicial);
  const [editando, setEditando] = useState<number | null>(null);
  const a = useAcao();
  const salvar = () => a.run(async () => {
    const body = vazioParaNull(f.v);
    if (editando) await api.put(`${path}/${editando}`, body); else await api.post(path, body);
    f.reset(); setEditando(null); lista.reload();
  }, "Salvo.");
  const excluir = (id: number) => confirm("Excluir este registro?") && a.run(async () => { await api.del(`${path}/${id}`); lista.reload(); });
  return (
    <div className="grid2">
      <Card titulo={editando ? `Editar ${titulo}` : `Novo ${titulo}`}>
        <div className="form-grid">{campos(f)}</div>
        <a.Aviso />
        <button className="primario" onClick={salvar} disabled={a.ocupado}>Salvar</button>
        {editando && <button onClick={() => { f.reset(); setEditando(null); }}>Cancelar</button>}
      </Card>
      <Card titulo={`${titulo[0].toUpperCase()}${titulo.slice(1)}s cadastrados`}>
        <table>
          <thead><tr>{colunas.map(([, l]) => <th key={l}>{l}</th>)}<th /></tr></thead>
          <tbody>
            {(lista.data || []).map((o) => (
              <tr key={o.id}>
                {colunas.map(([k, l, fmt]) => <td key={l}>{fmt ? fmt(o[k]) : String(o[k] ?? "")}</td>)}
                <td className="nowrap">
                  <button className="link" onClick={() => { setEditando(o.id); f.setV({ ...inicial, ...Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v ?? ""])) }); }}>editar</button>
                  <button className="link perigo" onClick={() => excluir(o.id)}>excluir</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

function Socios() {
  return (
    <CrudSimples path="/socios" titulo="sócio"
      inicial={{ nome: "", cpf: "", oab: "", participacao: 100, prolabore_mensal: 0, dependentes: 0, codigo_ocupacao_carne_leao: "", ativo: true }}
      colunas={[["nome", "Nome"], ["oab", "OAB"], ["participacao", "Part. %"], ["prolabore_mensal", "Pró-labore", brl]]}
      campos={(f) => (
        <>
          <Campo label="Nome"><input {...f.bind("nome")} /></Campo>
          <Campo label="CPF"><input {...f.bind("cpf")} /></Campo>
          <Campo label="Nº OAB"><input {...f.bind("oab")} /></Campo>
          <Campo label="Participação (%)"><input {...f.bind("participacao", "number")} step="0.01" /></Campo>
          <Campo label="Pró-labore mensal (R$)"><input {...f.bind("prolabore_mensal", "number")} step="0.01" /></Campo>
          <Campo label="Dependentes (IR)"><input {...f.bind("dependentes", "number")} /></Campo>
          <Campo label="Código de ocupação (Carnê-Leão)" dica="Consulte a tabela de ocupações do Carnê-Leão Web (e-CAC)">
            <input {...f.bind("codigo_ocupacao_carne_leao")} />
          </Campo>
          <Campo label="Ativo"><input {...f.bind("ativo", "checkbox")} /></Campo>
        </>
      )} />
  );
}

function Clientes() {
  return (
    <CrudSimples path="/clientes" titulo="cliente"
      inicial={{ nome: "", documento: "", tipo: "PF", retem_tributos: false, email: "", observacoes: "" }}
      colunas={[["nome", "Nome"], ["tipo", "Tipo"], ["documento", "CPF/CNPJ"], ["retem_tributos", "Retém?", (v) => (v ? "sim" : "não")]]}
      campos={(f) => (
        <>
          <Campo label="Nome / razão social"><input {...f.bind("nome")} /></Campo>
          <Campo label="Tipo"><select {...f.bind("tipo")}><option>PF</option><option>PJ</option></select></Campo>
          <Campo label="CPF/CNPJ"><input {...f.bind("documento")} /></Campo>
          <Campo label="E-mail"><input {...f.bind("email")} /></Campo>
          <Campo label="Retém tributos na fonte" dica="Ex.: órgãos públicos, PJ do Lucro Real/Presumido"><input {...f.bind("retem_tributos", "checkbox")} /></Campo>
          <Campo label="Observações"><input {...f.bind("observacoes")} /></Campo>
        </>
      )} />
  );
}

function Bancos() {
  const lista = useApi<any[]>("/contas-bancarias");
  const f = useForm({ banco: "", agencia: "", numero: "" });
  const a = useAcao();
  return (
    <div className="grid2">
      <Card titulo="Nova conta bancária">
        <div className="form-grid">
          <Campo label="Banco"><input {...f.bind("banco")} /></Campo>
          <Campo label="Agência"><input {...f.bind("agencia")} /></Campo>
          <Campo label="Conta"><input {...f.bind("numero")} /></Campo>
        </div>
        <a.Aviso />
        <button className="primario" onClick={() => a.run(async () => { await api.post("/contas-bancarias", f.v); f.reset(); lista.reload(); }, "Conta criada.")}>Adicionar</button>
      </Card>
      <Card titulo="Contas">
        <table>
          <thead><tr><th>Banco</th><th>Agência</th><th>Conta</th><th>Conta contábil</th></tr></thead>
          <tbody>{(lista.data || []).map((c) => <tr key={c.id}><td>{c.banco}</td><td>{c.agencia}</td><td>{c.numero}</td><td>{c.conta_contabil_codigo}</td></tr>)}</tbody>
        </table>
      </Card>
    </div>
  );
}

function Historico() {
  const lista = useApi<any[]>("/receitas-historicas");
  const f = useForm({ competencia: "", valor: "" });
  const a = useAcao();
  return (
    <div className="grid2">
      <Card titulo="Receita bruta de meses anteriores">
        <Alerta tipo="info">Informe a receita bruta dos 12 meses anteriores ao início do uso do sistema. Ela é usada no cálculo da RBT12 do Simples Nacional.</Alerta>
        <div className="form-grid">
          <Campo label="Competência"><input type="month" value={f.v.competencia} onChange={(e) => f.setV({ ...f.v, competencia: e.target.value })} /></Campo>
          <Campo label="Receita bruta (R$)"><input {...f.bind("valor", "number")} step="0.01" /></Campo>
        </div>
        <a.Aviso />
        <button className="primario" onClick={() => a.run(async () => { await api.put("/receitas-historicas", f.v); f.reset(); lista.reload(); })}>Salvar</button>
      </Card>
      <Card titulo="Lançadas">
        <table>
          <tbody>{(lista.data || []).map((r) => (
            <tr key={r.competencia}><td>{r.competencia}</td><td className="num">{brl(r.valor)}</td>
              <td><button className="link perigo" onClick={() => a.run(async () => { await api.del(`/receitas-historicas/${r.competencia}`); lista.reload(); })}>excluir</button></td></tr>
          ))}</tbody>
        </table>
      </Card>
    </div>
  );
}
