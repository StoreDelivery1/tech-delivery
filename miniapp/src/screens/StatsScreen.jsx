import { useEffect, useState } from "react";
import { api } from "../api.js";
import { SIZES } from "../constants.js";

const PERIODS = [
  { key: "today", label: "Сьогодні" },
  { key: "week", label: "Тиждень" },
  { key: "month", label: "Місяць" },
  { key: "all", label: "Весь час" },
];

export default function StatsScreen() {
  const [period, setPeriod] = useState("today");
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [showIdle, setShowIdle] = useState(false);

  useEffect(() => {
    setData(null);
    api
      .stats(period)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, [period]);

  const rows = data ? data.couriers.filter((c) => showIdle || c.total > 0) : [];
  const idle = data ? data.couriers.filter((c) => c.total === 0).length : 0;

  return (
    <section>
      <div className="chips">
        {PERIODS.map((p) => (
          <button key={p.key} className={`chip ${period === p.key ? "active" : ""}`} onClick={() => setPeriod(p.key)}>
            {p.label}
          </button>
        ))}
      </div>

      {error && <div className="error">{error}</div>}
      {!data && !error && <div className="muted center">Завантаження…</div>}

      {data && (
        <>
          <div className="stat-grid">
            <div className="stat-tile total">
              <div className="stat-value">{data.totals.total}</div>
              <div className="muted small">Виконано всього</div>
            </div>
            {SIZES.map((s) => (
              <div key={s.key} className="stat-tile">
                <div className="stat-value">{data.totals[s.key]}</div>
                <div className="small">{s.label}</div>
                <div className="muted tiny">{s.hint}</div>
              </div>
            ))}
          </div>
          {data.totals.NONE > 0 && (
            <div className="muted small count">Без вказаного розміру: {data.totals.NONE}</div>
          )}

          <h3>По кур'єрах</h3>
          {rows.length === 0 ? (
            <div className="muted center">За цей період виконаних замовлень немає.</div>
          ) : (
            <div className="card table-card">
              <table className="table">
                <thead>
                  <tr>
                    <th>Кур'єр</th>
                    <th className="num">Мале</th>
                    <th className="num">Серед.</th>
                    <th className="num">Габарит</th>
                    <th className="num">Усього</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr key={c.courier_id}>
                      <td>{c.full_name}</td>
                      <td className="num">{c.SMALL}</td>
                      <td className="num">{c.MEDIUM}</td>
                      <td className="num">{c.LARGE}</td>
                      <td className="num strong">{c.total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {idle > 0 && (
            <button className="button secondary wide" onClick={() => setShowIdle(!showIdle)}>
              {showIdle ? "Сховати кур'єрів без замовлень" : `Показати кур'єрів без замовлень (${idle})`}
            </button>
          )}
        </>
      )}
    </section>
  );
}
