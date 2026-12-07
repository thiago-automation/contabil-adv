import { useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api, auth } from "./api";
import Login from "./pages/Login";
import Painel from "./pages/Painel";
import Cadastros from "./pages/Cadastros";
import Lancamentos from "./pages/Lancamentos";
import Importacao from "./pages/Importacao";
import Impostos from "./pages/Impostos";
import Prolabore from "./pages/Prolabore";
import Lucros from "./pages/Lucros";
import CarneLeao from "./pages/CarneLeao";
import Dirpf from "./pages/Dirpf";
import Relatorios from "./pages/Relatorios";
import Agenda from "./pages/Agenda";
import Configuracoes from "./pages/Configuracoes";

const MENU: [string, string][] = [
  ["/", "Painel"],
  ["/lancamentos", "Lançamentos"],
  ["/importacao", "Extratos bancários"],
  ["/impostos", "Impostos da sociedade"],
  ["/prolabore", "Pró-labore"],
  ["/lucros", "Distribuição de lucros"],
  ["/carne-leao", "Carnê-Leão (PF)"],
  ["/dirpf", "DIRPF do sócio"],
  ["/relatorios", "Relatórios"],
  ["/agenda", "Agenda fiscal"],
  ["/cadastros", "Cadastros"],
  ["/configuracoes", "Configurações"],
];

export default function App() {
  const [user, setUser] = useState<any>(null);
  const [pronto, setPronto] = useState(false);

  useEffect(() => {
    if (!auth.get()) return setPronto(true);
    api.get("/auth/me").then(setUser).catch(() => auth.clear()).finally(() => setPronto(true));
  }, []);

  if (!pronto) return null;
  if (!user) return <Login onLogin={setUser} />;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="marca">
          <strong>ContábilAdv</strong>
          <small>Sociedade de advogados</small>
        </div>
        <nav>
          {MENU.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="usuario">
          <span>{user.nome}</span>
          <small>{user.papel === "admin" ? "Administrador" : "Contador (leitura)"}</small>
          <button className="link" onClick={() => { auth.clear(); location.href = "/"; }}>Sair</button>
        </div>
      </aside>
      <main className="conteudo">
        <Routes>
          <Route path="/" element={<Painel />} />
          <Route path="/lancamentos" element={<Lancamentos />} />
          <Route path="/importacao" element={<Importacao />} />
          <Route path="/impostos" element={<Impostos />} />
          <Route path="/prolabore" element={<Prolabore />} />
          <Route path="/lucros" element={<Lucros />} />
          <Route path="/carne-leao" element={<CarneLeao />} />
          <Route path="/dirpf" element={<Dirpf />} />
          <Route path="/relatorios" element={<Relatorios />} />
          <Route path="/agenda" element={<Agenda />} />
          <Route path="/cadastros" element={<Cadastros />} />
          <Route path="/configuracoes" element={<Configuracoes user={user} />} />
        </Routes>
      </main>
    </div>
  );
}
