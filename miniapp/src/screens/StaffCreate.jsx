import { useEffect, useState } from "react";
import { api } from "../api.js";
import { ROLES } from "../constants.js";
import StoreSelect from "../components/StoreSelect.jsx";
import CodeBox from "../components/CodeBox.jsx";
import { haptic, useBackButton } from "../tg.js";

export default function StaffCreate({ stores, onBack }) {
  const [form, setForm] = useState({ full_name: "", role: "SELLER", store_id: null });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [created, setCreated] = useState(null);

  useEffect(() => useBackButton(onBack), [onBack]);

  const valid = form.full_name.trim().length >= 2 && form.store_id;

  const submit = async () => {
    setSaving(true);
    setError(null);
    try {
      const result = await api.createStaff({ ...form, full_name: form.full_name.trim() });
      setCreated(result);
      haptic();
    } catch (e) {
      setError(e.message);
      haptic("error");
    } finally {
      setSaving(false);
    }
  };

  if (created) {
    return (
      <section>
        <h2>Працівника створено</h2>
        <div className="card">
          <div className="card-title">{created.full_name}</div>
          <div className="small">{created.role_label}</div>
          <div className="muted small">{created.store_name}</div>
        </div>
        <CodeBox code={created.activation_code} expiresAt={created.activation_code_expires_at} />
        <p className="muted small">Передайте цей код працівнику — він введе його в боті після /start.</p>
        <button className="button wide" onClick={onBack}>
          До списку
        </button>
      </section>
    );
  }

  return (
    <section>
      <h2>Новий працівник магазину</h2>
      <label className="label">ПІБ</label>
      <input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
      <label className="label">Посада</label>
      <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
        {ROLES.map((r) => (
          <option key={r.value} value={r.value}>
            {r.label}
          </option>
        ))}
      </select>
      <label className="label">Магазин</label>
      <StoreSelect stores={stores} value={form.store_id} onChange={(id) => setForm({ ...form, store_id: id })} />
      {error && <div className="error">{error}</div>}
      <button className="button wide" disabled={!valid || saving} onClick={submit}>
        {saving ? "Створюю…" : "Створити"}
      </button>
    </section>
  );
}
