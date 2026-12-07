import { useApi } from "./components/ui";

export type Conta = { id: number; codigo: string; nome: string; tipo: string; analitica: boolean; chave?: string };

export function useBasicos() {
  const contas = useApi<Conta[]>("/contas");
  const bancos = useApi<any[]>("/contas-bancarias");
  const socios = useApi<any[]>("/socios");
  const clientes = useApi<any[]>("/clientes");
  const analiticas = (contas.data || []).filter((c) => c.analitica);
  return {
    contas: contas.data || [],
    analiticas,
    receitas: analiticas.filter((c) => c.tipo === "RECEITA"),
    despesas: analiticas.filter((c) => c.tipo === "DESPESA"),
    bancos: bancos.data || [],
    socios: socios.data || [],
    clientes: clientes.data || [],
    reloadContas: contas.reload,
  };
}
