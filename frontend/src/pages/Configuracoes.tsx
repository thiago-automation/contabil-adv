import { useState } from "react";
import { api } from "../api";
import { Alerta, Campo, Card, useAcao, useApi } from "../components/ui";

export default function Configuracoes({ user }: { user: any }) {
  const regras = useApi<any[]>("/fiscal/regras");
  const [totp, setTotp] = useState<{ secret: string; uri: string } | null>(null);
  const [codigo, setCodigo] = useState("");
  const [novo, setNovo] = useState({ nome: "", email: "", senha: "", papel: "contador" });
  const a = useAcao();
  return (
    <>
      <h1>Configurações</h1>
      <div className="grid2">
        <Card titulo="Autenticação em dois fatores (2FA)">
          {user.totp_ativo ? <Alerta tipo="ok">2FA ativo nesta conta.</Alerta> : (
            <>
              <p className="muted">Use um app autenticador (Google Authenticator, Authy, 1Password…).</p>
              {!totp ? <button onClick={() => a.run(async () => setTotp(await api.post("/auth/2fa/iniciar")))}>Gerar chave</button> : (
                <>
                  <p>Adicione no app a chave: <code>{totp.secret}</code></p>
                  <p className="muted break">{totp.uri}</p>
                  <Campo label="Código gerado pelo app"><input value={codigo} onChange={(e) => setCodigo(e.target.value)} /></Campo>
                  <button className="primario" onClick={() => a.run(async () => { const fd = new FormData(); fd.append("codigo", codigo); await api.form("/auth/2fa/ativar", fd); }, "2FA ativado. Será exigido no próximo login.")}>Ativar</button>
                </>
              )}
            </>
          )}
          <a.Aviso />
        </Card>
        <Card titulo="Novo usuário">
          <p className="muted">O perfil <strong>contador</strong> tem acesso somente leitura — ideal para o contador revisar os números.</p>
          <div className="form-grid">
            <Campo label="Nome"><input value={novo.nome} onChange={(e) => setNovo({ ...novo, nome: e.target.value })} /></Campo>
            <Campo label="E-mail"><input value={novo.email} onChange={(e) => setNovo({ ...novo, email: e.target.value })} /></Campo>
            <Campo label="Senha"><input type="password" value={novo.senha} onChange={(e) => setNovo({ ...novo, senha: e.target.value })} /></Campo>
            <Campo label="Perfil"><select value={novo.papel} onChange={(e) => setNovo({ ...novo, papel: e.target.value })}><option value="contador">Contador (leitura)</option><option value="admin">Administrador</option></select></Campo>
          </div>
          <button className="primario" onClick={() => a.run(async () => { await api.post("/auth/usuarios", novo); setNovo({ nome: "", email: "", senha: "", papel: "contador" }); }, "Usuário criado.")}>Criar</button>
        </Card>
      </div>
      <Card titulo="Regras fiscais carregadas">
        <p className="muted">As tabelas ficam em <code>backend/app/domain/tax/rules/*.yaml</code>, versionadas por vigência. Atualize-as todo ano e confira com a legislação.</p>
        <table>
          <thead><tr><th>Regra</th><th>Descrição</th><th>Fonte legal</th><th>Vigências</th></tr></thead>
          <tbody>{(regras.data || []).map((r) => (
            <tr key={r.nome}><td><code>{r.nome}</code></td><td>{r.descricao}</td><td className="muted">{r.fonte_legal}</td>
              <td className="nowrap">{r.versoes.map((v: any) => `${v.vigencia_inicio}${v.vigencia_fim ? ` a ${v.vigencia_fim}` : " →"}`).join(", ")}</td></tr>
          ))}</tbody>
        </table>
      </Card>
    </>
  );
}
