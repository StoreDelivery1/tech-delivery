import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDate } from "../constants.js";
import { useBackButton } from "../tg.js";

const PRIORITY = { LOW: "Низька", NORMAL: "Звичайна", HIGH: "Висока", URGENT: "Термінова" };

export default function OrderDetail({ id, onBack }) {
  const [order, setOrder] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => useBackButton(onBack), [onBack]);
  useEffect(() => {
    api.order(id).then(setOrder).catch((e) => setError(e.message));
  }, [id]);

  if (error) return <div className="error">{error}</div>;
  if (!order) return <div className="muted center">Завантаження…</div>;

  const rows = [
    ["Статус", order.status_label],
    ["Звідки", order.from_store],
    ["Куди", order.to_store],
    ["Розмір", order.size_label],
    ["Пріоритет", PRIORITY[order.priority] || order.priority],
    ["Кур'єр", order.courier_name || "—"],
    ["Створив", order.creator_name || "—"],
    ["Створено", formatDate(order.created_at)],
    ["Прийнято", formatDate(order.accepted_at)],
    ["Забрано", formatDate(order.picked_up_at)],
    ["Передано", formatDate(order.delivered_at)],
    ["Підтверджено", formatDate(order.confirmed_at)],
  ];

  return (
    <section>
      <h2>
        Заявка №{order.number} {order.is_urgent && <span className="badge danger">терміново</span>}
      </h2>
      {order.urgent_reason && <div className="small danger-text">{order.urgent_reason}</div>}
      <div className="card">
        <div className="small">{order.description}</div>
        {order.manager_comment && <div className="muted small comment">💬 {order.manager_comment}</div>}
      </div>
      <div className="card details">
        {rows.map(([k, v]) => (
          <div key={k} className="detail-row">
            <span className="muted small">{k}</span>
            <span className="small">{v}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
