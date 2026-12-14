import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function StoresScreen() {
  const [stores, setStores] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.stores().then(setStores).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="error">{error}</div>;
  if (!stores) return <div className="muted center">Завантаження…</div>;

  const groups = stores.reduce((acc, s) => {
    (acc[s.network] = acc[s.network] || []).push(s);
    return acc;
  }, {});
  const titles = { WAREHOUSE: "Склади", APPLE_ROOM: "Appleroom", JABKO: "Ябко" };

  return (
    <section>
      {Object.entries(groups).map(([network, list]) => (
        <div key={network}>
          <h3>
            {titles[network] || network} <span className="muted small">({list.length})</span>
          </h3>
          <ul className="list">
            {list.map((s) => (
              <li key={s.id} className="card">
                <div className="card-title">{s.display_name}</div>
                <div className="muted small">ID {s.id}</div>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
