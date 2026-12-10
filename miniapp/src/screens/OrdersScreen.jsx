import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { ORDER_GROUPS, formatDate } from "../constants.js";
import OrderDetail from "./OrderDetail.jsx";

export default function OrdersScreen() {
  const [summary, setSummary] = useState(null);
  const [group, setGroup] = useState("waiting");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [openId, setOpenId] = useState(null);

  const load = useCallback(() => {
    setItems(null);
    api.orderSummary().then(setSummary).catch(() => {});
    const q = search.trim();
    api
      .orders(q ? { q } : { group })
      .then((data) => {
        setItems(data);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, [group, search]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  const back = useCallback(() => {
    setOpenId(null);
    load();
  }, [load]);

  if (openId) return <OrderDetail id={openId} onBack={back} />;

  return (
    <section>
      <div className="toolbar">
        <input
          className="input"
          placeholder="Пошук за номером заявки…"
          inputMode="numeric"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      {!search.trim() && (
        <div className="chips">
          {ORDER_GROUPS.map((g) => (
            <button key={g.key} className={`chip ${group === g.key ? "active" : ""}`} onClick={() => setGroup(g.key)}>
              {g.label}
              {summary && ` (${summary[g.key]})`}
            </button>
          ))}
        </div>
      )}

      {error && <div className="error">{error}</div>}
      {items === null && !error && <div className="muted center">Завантаження…</div>}
      {items && items.length === 0 && <div className="muted center">Замовлень немає.</div>}
      <ul className="list">
        {items?.map((o) => (
          <li key={o.id} className="card clickable" onClick={() => setOpenId(o.id)}>
            <div className="card-title">
              №{o.number}
              <span className="badge muted">{o.status_label}</span>
              {o.is_urgent && <span className="badge danger">терміново</span>}
            </div>
            <div className="small">
              {o.from_store} → {o.to_store}
            </div>
            <div className="muted small">
              {o.size_label} · {o.courier_name ? `кур'єр: ${o.courier_name}` : "без кур'єра"} · {formatDate(o.created_at)}
            </div>
            {o.urgent_reason && <div className="small danger-text">{o.urgent_reason}</div>}
          </li>
        ))}
      </ul>
    </section>
  );
}
