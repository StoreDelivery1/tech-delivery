import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { AVAILABILITY, formatDate } from "../constants.js";
import CourierCreate from "./CourierCreate.jsx";
import CourierDetail from "./CourierDetail.jsx";

export default function CouriersScreen() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [view, setView] = useState({ name: "list" });

  const load = useCallback(() => {
    setItems(null);
    api
      .couriers()
      .then((data) => {
        setItems(data);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  const back = useCallback(() => {
    setView({ name: "list" });
    load();
  }, [load]);

  if (view.name === "create") return <CourierCreate onBack={back} />;
  if (view.name === "detail") return <CourierDetail id={view.id} onBack={back} />;

  const order = { AVAILABLE: 0, BUSY: 1, ON_BREAK: 2, OFFLINE: 3 };
  const q = search.trim().toLowerCase();
  const sorted = (items || [])
    .filter((c) => !q || c.full_name.toLowerCase().includes(q))
    .sort((a, b) => (order[a.availability] ?? 3) - (order[b.availability] ?? 3));
  const onShift = (items || []).filter((c) => c.availability !== "OFFLINE").length;
  const onBreak = (items || []).filter((c) => c.availability === "ON_BREAK").length;

  return (
    <section>
      <div className="toolbar">
        <input className="input" placeholder="Пошук за ПІБ…" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button className="button" onClick={() => setView({ name: "create" })}>
          + Додати
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {!items && !error && <div className="muted center">Завантаження…</div>}
      {items && (
        <div className="muted small count">
          Усього: {items.length} · на зміні: {onShift}
          {onBreak > 0 && ` · на обіді: ${onBreak}`}
        </div>
      )}
      <ul className="list">
        {sorted.map((c) => {
          const a = AVAILABILITY[c.availability] || { label: "—", tone: "muted" };
          return (
            <li key={c.id} className="card clickable" onClick={() => setView({ name: "detail", id: c.id })}>
              <div className="card-title">
                {c.full_name}
                <span className={`badge ${a.tone}`}>{a.label}</span>
                {!c.telegram_linked && <span className="badge muted">не активовано</span>}
                {c.status === "INACTIVE" && <span className="badge danger">деактивовано</span>}
              </div>
              <div className="muted small">Останній вхід: {formatDate(c.last_login_at)}</div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
