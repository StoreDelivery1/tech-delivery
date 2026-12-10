import { useEffect, useState } from "react";
import { api } from "../api.js";
import CodeBox from "../components/CodeBox.jsx";
import { haptic, useBackButton } from "../tg.js";

export default function CourierCreate({ onBack }) {
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [created, setCreated] = useState(null);

  useEffect(() => useBackButton(onBack), [onBack]);

  const submit = async () => {
    setSaving(true);
    setError(null);
    try {
      setCreated(await api.createCourier({ full_name: name.trim() }));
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
        <h2>Кур'єра створено</h2>
        <div className="card">
          <div className="card-title">{created.full_name}</div>
        </div>
        <CodeBox code={created.activation_code} expiresAt={created.activation_code_expires_at} />
        <p className="muted small">Передайте цей код кур'єру — він введе його в боті після /start.</p>
        <button className="button wide" onClick={onBack}>
          До списку
        </button>
      </section>
    );
  }

  return (
    <section>
      <h2>Новий кур'єр</h2>
      <label className="label">ПІБ</label>
      <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
      {error && <div className="error">{error}</div>}
      <button className="button wide" disabled={name.trim().length < 2 || saving} onClick={submit}>
        {saving ? "Створюю…" : "Створити"}
      </button>
    </section>
  );
}
