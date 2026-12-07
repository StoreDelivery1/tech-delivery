import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { ROLES } from "../constants.js";
import StoreSelect from "../components/StoreSelect.jsx";
import StaffDetail from "./StaffDetail.jsx";
import StaffCreate from "./StaffCreate.jsx";

export default function StaffScreen() {
  const [stores, setStores] = useState([]);
  const [filters, setFilters] = useState({ q: "", role: "", store_id: null, status: "ACTIVE" });
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [view, setView] = useState({ name: "list" });

  useEffect(() => {
    api.stores().then(setStores).catch((e) => setError(e.message));
  }, []);

  const load = useCallback(() => {
    setItems(null);
    api
      .staff(filters)
      .then((data) => {
        setItems(data);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, [filters]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  const back = useCallback(() => {
    setView({ name: "list" });
    load();
  }, [load]);

  if (view.name === "detail") return <StaffDetail id={view.id} stores={stores} onBack={back} />;
  if (view.name === "create") return <StaffCreate stores={stores} onBack={back} />;

  return (
    <section>
      <div className="toolbar">
        <input
          className="input"
          placeholder="Пошук за ПІБ…"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
        />
        <button className="button" onClick={() => setView({ name: "create" })}>
          + Додати
        </button>
      </div>
      <div className="chips">
        <button className={`chip ${filters.role === "" ? "active" : ""}`} onClick={() => setFilters({ ...filters, role: "" })}>
          Усі
        </button>
        {ROLES.map((r) => (
          <button
            key={r.value}
            className={`chip ${filters.role === r.value ? "active" : ""}`}
            onClick={() => setFilters({ ...filters, role: r.value })}
          >
            {r.label}
          </button>
        ))}
      </div>
      <div className="row">
        <StoreSelect stores={stores} value={filters.store_id} allowAll onChange={(id) => setFilters({ ...filters, store_id: id })} />
        <select className="input narrow" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
          <option value="ACTIVE">Активні</option>
          <option value="INACTIVE">Деактивовані</option>
          <option value="">Усі статуси</option>
        </select>
      </div>

      {error && <div className="error">{error}</div>}
      {items === null && !error && <div className="muted center">Завантаження…</div>}
      {items && items.length === 0 && <div className="muted center">Нікого не знайдено.</div>}
      {items && items.length > 0 && <div className="muted small count">Знайдено: {items.length}</div>}
      <ul className="list">
        {items?.map((s) => (
          <li key={s.id} className="card clickable" onClick={() => setView({ name: "detail", id: s.id })}>
            <div className="card-title">
              {s.full_name}
              {!s.telegram_linked && <span className="badge muted">не активовано</span>}
              {s.status === "INACTIVE" && <span className="badge danger">деактивовано</span>}
            </div>
            <div className="small">{s.role_label}</div>
            <div className="muted small">{s.store_name || "Магазин не призначено"}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}
