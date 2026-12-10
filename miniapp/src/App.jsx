import { useEffect, useState } from "react";
import { login } from "./api.js";
import { tg } from "./tg.js";
import StaffScreen from "./screens/StaffScreen.jsx";
import CouriersScreen from "./screens/CouriersScreen.jsx";
import StoresScreen from "./screens/StoresScreen.jsx";
import OrdersScreen from "./screens/OrdersScreen.jsx";
import StatsScreen from "./screens/StatsScreen.jsx";

const TABS = [
  { id: "orders", label: "Замовлення" },
  { id: "stats", label: "Статистика" },
  { id: "staff", label: "Працівники" },
  { id: "couriers", label: "Кур'єри" },
  { id: "stores", label: "Магазини" },
];

export default function App() {
  const [state, setState] = useState({ phase: "loading" });
  const [tab, setTab] = useState("orders");

  useEffect(() => {
    const initData = tg?.initData;
    if (!initData) {
      setState({ phase: "error", message: "Відкрийте панель через бота в Telegram." });
      return;
    }
    login(initData)
      .then((me) => {
        if (me.role !== "ADMIN") {
          setState({ phase: "error", message: "Панель доступна лише адміністраторам." });
        } else {
          setState({ phase: "ready", me });
        }
      })
      .catch(() => setState({ phase: "error", message: "Не вдалося увійти. Спробуйте відкрити панель ще раз." }));
  }, []);

  if (state.phase === "loading") return <div className="center muted">Завантаження…</div>;
  if (state.phase === "error") return <div className="center">{state.message}</div>;

  return (
    <div className="app">
      <header className="header">
        <div className="title">Панель керування</div>
        <div className="muted small">{state.me.full_name}</div>
      </header>
      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t.id} className={`tab ${tab === t.id ? "active" : ""}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>
      <main>
        {tab === "orders" && <OrdersScreen />}
        {tab === "stats" && <StatsScreen />}
        {tab === "staff" && <StaffScreen />}
        {tab === "couriers" && <CouriersScreen />}
        {tab === "stores" && <StoresScreen />}
      </main>
    </div>
  );
}
