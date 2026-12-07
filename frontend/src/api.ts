const TOKEN = "contabiladv.token";

export const auth = {
  get: () => localStorage.getItem(TOKEN),
  set: (t: string) => localStorage.setItem(TOKEN, t),
  clear: () => localStorage.removeItem(TOKEN),
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function mensagem(body: unknown): string {
  const d = (body as { detail?: unknown })?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => `${(e.loc || []).slice(1).join(".")}: ${e.msg}`).join("; ");
  return "Erro inesperado";
}

async function request<T>(method: string, path: string, body?: unknown, form?: FormData): Promise<T> {
  const headers: Record<string, string> = {};
  const t = auth.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(`/api${path}`, { method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined) });
  if (r.status === 401 && !path.startsWith("/auth/login")) {
    auth.clear();
    window.location.href = "/";
  }
  if (r.status === 204) return undefined as T;
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(r.status, mensagem(data));
  return data as T;
}

export const api = {
  get: <T = any>(p: string) => request<T>("GET", p),
  post: <T = any>(p: string, b?: unknown) => request<T>("POST", p, b ?? {}),
  put: <T = any>(p: string, b: unknown) => request<T>("PUT", p, b),
  del: (p: string) => request<void>("DELETE", p),
  form: <T = any>(p: string, f: FormData) => request<T>("POST", p, undefined, f),
  async download(p: string, nome?: string) {
    const r = await fetch(`/api${p}`, { headers: { Authorization: `Bearer ${auth.get()}` } });
    if (!r.ok) throw new ApiError(r.status, mensagem(await r.json().catch(() => ({}))));
    const cd = r.headers.get("Content-Disposition") || "";
    const fn = nome || /filename="([^"]+)"/.exec(cd)?.[1] || "arquivo";
    const url = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: fn });
    a.click();
    URL.revokeObjectURL(url);
  },
};

export const brl = (v: unknown) =>
  Number(v ?? 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const num = (v: unknown) => Number(v ?? 0);
export const dataBR = (iso?: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
export const hojeISO = () => new Date().toISOString().slice(0, 10);
export const anoAtual = () => new Date().getFullYear();
export const mesAtual = () => new Date().toISOString().slice(0, 7);
