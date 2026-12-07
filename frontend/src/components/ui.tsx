import { ReactNode, useCallback, useEffect, useState } from "react";
import { api, brl } from "../api";

export function useApi<T = any>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const reload = useCallback(async () => {
    if (!path) return;
    setCarregando(true);
    setErro(null);
    try {
      setData(await api.get<T>(path));
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setCarregando(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  useEffect(() => {
    reload();
  }, [reload]);
  return { data, erro, carregando, reload, setData };
}

/** Executa uma ação assíncrona mostrando erro/sucesso. */
export function useAcao() {
  const [msg, setMsg] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const run = async (fn: () => Promise<unknown>, sucesso?: string) => {
    setOcupado(true);
    setMsg(null);
    try {
      const r = await fn();
      if (sucesso) setMsg({ tipo: "ok", texto: sucesso });
      return r;
    } catch (e) {
      setMsg({ tipo: "erro", texto: (e as Error).message });
    } finally {
      setOcupado(false);
    }
  };
  return { msg, ocupado, run, setMsg, Aviso: () => (msg ? <Alerta tipo={msg.tipo}>{msg.texto}</Alerta> : null) };
}

export function Alerta({ tipo = "info", children }: { tipo?: "ok" | "erro" | "info" | "aviso"; children: ReactNode }) {
  return <div className={`alerta alerta-${tipo}`}>{children}</div>;
}

export function Card({ titulo, acoes, children }: { titulo?: ReactNode; acoes?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      {(titulo || acoes) && (
        <header>
          <h3>{titulo}</h3>
          <div className="acoes">{acoes}</div>
        </header>
      )}
      {children}
    </section>
  );
}

export function Campo({ label, children, dica }: { label: string; children: ReactNode; dica?: string }) {
  return (
    <label className="campo">
      <span>{label}</span>
      {children}
      {dica && <small>{dica}</small>}
    </label>
  );
}

export function Kpi({ label, valor, tom }: { label: string; valor: unknown; tom?: "pos" | "neg" }) {
  return (
    <div className={`kpi ${tom ?? ""}`}>
      <span>{label}</span>
      <strong>{typeof valor === "string" ? valor : brl(valor)}</strong>
    </div>
  );
}

export function Memoria({ linhas }: { linhas?: string[] }) {
  if (!linhas?.length) return null;
  return (
    <details className="memoria">
      <summary>Memória de cálculo</summary>
      <ul>{linhas.map((l, i) => <li key={i}>{l}</li>)}</ul>
    </details>
  );
}

/** Formulário controlado simples a partir de um objeto de estado. */
export function useForm<T extends Record<string, any>>(inicial: T) {
  const [v, setV] = useState<T>(inicial);
  const bind = (k: keyof T, tipo: "text" | "number" | "date" | "checkbox" = "text") =>
    tipo === "checkbox"
      ? { checked: !!v[k], onChange: (e: any) => setV({ ...v, [k]: e.target.checked }), type: "checkbox" }
      : { value: v[k] ?? "", onChange: (e: any) => setV({ ...v, [k]: e.target.value }), type: tipo };
  return { v, setV, bind, reset: () => setV(inicial) };
}

export const vazioParaNull = (o: Record<string, any>) =>
  Object.fromEntries(Object.entries(o).map(([k, x]) => [k, x === "" ? null : x]));
