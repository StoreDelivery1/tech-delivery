import { useEffect, useState } from "react";
import { api } from "../api.js";
import { AVAILABILITY, formatDate } from "../constants.js";

export default function CouriersScreen() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.couriers().then(setItems).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="error">{error}</div>;
  if (!items) return <div className="muted center">Завантаження…</div>;

  const order = { AVAILABLE: 0, BUSY: 1, OFFLINE: 2 };
  const sorted = [...items].sort((a, b) => (order[a.availability] ?? 3) - (order[b.availability] ?? 3));
  const onShift = items.filter((c) => c.availability !== "OFFLINE").length;

  return (
    <section>
      <div className="muted small count">
        Усього: {items.length} · на зміні: {onShift}
      </div>
      <ul className="list">
        {sorted.map((c) => {
          const a = AVAILABILITY[c.availability] || { label: "—", tone: "muted" };
          return (
            <li key={c.id} className="card">
              <div className="card-title">
                {c.full_name}
                <span className={`badge ${a.tone}`}>{a.label}</span>
                {c.status === "INACTIVE" && <span className="badge danger">деактивовано</span>}
              </div>
              <div className="muted small">
                {c.telegram_linked ? (c.username ? "@" + c.username : "Telegram прив'язано") : "Telegram не прив'язано"} · останній
                вхід {formatDate(c.last_login_at)}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
