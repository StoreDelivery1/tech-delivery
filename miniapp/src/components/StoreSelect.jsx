import { useMemo, useState } from "react";

export default function StoreSelect({ stores, value, onChange, allowAll = false }) {
  const [search, setSearch] = useState("");
  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return q ? stores.filter((s) => s.display_name.toLowerCase().includes(q)) : stores;
  }, [stores, search]);

  return (
    <div className="store-select">
      <input className="input" placeholder="Пошук магазину…" value={search} onChange={(e) => setSearch(e.target.value)} />
      <select className="input" value={value ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}>
        <option value="">{allowAll ? "Усі магазини" : "Оберіть магазин"}</option>
        {filtered.map((s) => (
          <option key={s.id} value={s.id}>
            {s.display_name}
          </option>
        ))}
      </select>
    </div>
  );
}
