import { FormEvent, useEffect, useState } from "react";
import { api, auth } from "../api";
import { Alerta, Campo } from "../components/ui";

export default function Login({ onLogin }: { onLogin: (u: any) => void }) {
  const [setup, setSetup] = useState(false);
  const [f, setF] = useState({ nome: "", email: "", senha: "", totp: "" });
  const [precisa2fa, setPrecisa2fa] = useState(false);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get("/auth/status").then((s) => setSetup(s.precisa_setup));
  }, []);

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setErro("");
    try {
      let tok;
      if (setup) {
        tok = await api.post("/auth/setup", { nome: f.nome, email: f.email, senha: f.senha });
      } else {
        const fd = new FormData();
        fd.append("username", f.email);
        fd.append("password", f.senha);
        fd.append("totp", f.totp);
        tok = await api.form("/auth/login", fd);
      }
      auth.set(tok.access_token);
      onLogin(await api.get("/auth/me"));
    } catch (e: any) {
      if (/2FA|dois fatores/i.test(e.message)) setPrecisa2fa(true);
      setErro(e.message);
    }
  };

  return (
    <div className="login">
      <form onSubmit={enviar} className="card">
        <h2>ContábilAdv</h2>
        <p className="muted">{setup ? "Primeiro acesso: crie o usuário administrador." : "Gestão contábil e fiscal da sociedade de advogados."}</p>
        {setup && (
          <Campo label="Nome">
            <input value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} required />
          </Campo>
        )}
        <Campo label="E-mail">
          <input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required />
        </Campo>
        <Campo label="Senha" dica={setup ? "Mínimo de 8 caracteres" : undefined}>
          <input type="password" value={f.senha} onChange={(e) => setF({ ...f, senha: e.target.value })} required minLength={setup ? 8 : 1} />
        </Campo>
        {precisa2fa && (
          <Campo label="Código 2FA">
            <input inputMode="numeric" value={f.totp} onChange={(e) => setF({ ...f, totp: e.target.value })} />
          </Campo>
        )}
        {erro && <Alerta tipo="erro">{erro}</Alerta>}
        <button className="primario">{setup ? "Criar e entrar" : "Entrar"}</button>
      </form>
    </div>
  );
}
