import { useState } from "react";
import { anoAtual, dataBR } from "../api";
import { Alerta, Card, useApi } from "../components/ui";

export default function Agenda() {
  const [ano, setAno] = useState(anoAtual());
  const { data, erro } = useApi(`/fiscal/agenda/${ano}`, [ano]);
  const hoje = new Date().toISOString().slice(0, 10);
  const porMes: Record<string, any[]> = {};
  (data?.eventos || []).forEach((e: any) => (porMes[e.data.slice(0, 7)] ||= []).push(e));
  return (
    <>
      <h1>Agenda fiscal</h1>
      <div className="filtros barra"><input type="number" value={ano} onChange={(e) => setAno(Number(e.target.value))} /></div>
      {erro && <Alerta tipo="aviso">{erro}</Alerta>}
      <Alerta tipo="info">Datas ajustadas para dias úteis considerando feriados nacionais. Feriados estaduais/municipais e mudanças de prazo da Receita não são considerados — confirme as datas oficiais.</Alerta>
      <div className="grid3">
        {Object.entries(porMes).map(([mes, evs]) => (
          <Card key={mes} titulo={new Date(`${mes}-15`).toLocaleDateString("pt-BR", { month: "long", year: "numeric" })}>
            <table className="compacta">
              <tbody>{evs.map((e, i) => (
                <tr key={i} className={e.data < hoje ? "muted" : ""}>
                  <td className="nowrap">{dataBR(e.data).slice(0, 5)}</td>
                  <td>{e.obrigacao}{e.competencia && <span className="muted"> · {e.competencia}</span>}</td>
                  <td>{e.status && <span className={`tag ${e.status === "paga" ? "ok" : "pend"}`}>{e.status}</span>}</td>
                </tr>
              ))}</tbody>
            </table>
          </Card>
        ))}
      </div>
    </>
  );
}
