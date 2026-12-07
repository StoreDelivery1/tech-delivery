import { useEffect, useState } from "react";
import { api } from "../api.js";
import { ROLES, formatDate } from "../constants.js";
import StoreSelect from "../components/StoreSelect.jsx";
import CodeBox from "../components/CodeBox.jsx";
import { confirm, haptic, useBackButton } from "../tg.js";

export default function StaffDetail({ id, stores, onBack }) {
  const [person, setPerson] = useState(null);
  const [form, setForm] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState(null);

  useEffect(() => useBackButton(onBack), [onBack]);

  useEffect(() => {
    api
      .staffMember(id)
      .then((p) => {
        setPerson(p);
        setForm({ full_name: p.full_name, role: p.role, store_id: p.store_id });
      })
      .catch((e) => setError(e.message));
  }, [id]);

  const run = async (action) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await action();
      setPerson((prev) => ({ ...prev, ...updated }));
      haptic();
      return updated;
    } catch (e) {
      setError(e.message);
      haptic("error");
      return null;
    } finally {
      setBusy(false);
    }
  };

  if (error && !person) return <div className="error">{error}</div>;
  if (!person || !form) return <div className="muted center">Завантаження…</div>;

  const changed =
    form.full_name.trim() !== person.full_name || form.role !== person.role || form.store_id !== person.store_id;

  const save = () => {
    const body = {};
    if (form.full_name.trim() !== person.full_name) body.full_name = form.full_name.trim();
    if (form.role !== person.role) body.role = form.role;
    if (form.store_id !== person.store_id) body.store_id = form.store_id;
    return run(() => api.updateStaff(id, body));
  };

  const toggleStatus = async () => {
    const deactivate = person.status === "ACTIVE";
    const ok = await confirm(
      deactivate ? `Деактивувати ${person.full_name}? Доступ до бота буде закрито.` : `Повернути доступ ${person.full_name}?`
    );
    if (ok) run(() => (deactivate ? api.deactivate(id) : api.activate(id)));
  };

  const resetTelegram = async () => {
    const ok = await confirm(`Відв'язати Telegram у ${person.full_name} і видати новий код активації?`);
    if (!ok) return;
    const updated = await run(() => api.resetTelegram(id));
    if (updated) setCode(updated);
  };

  return (
    <section>
      <h2>{person.full_name}</h2>
      <div className="card">
        <div className="small">
          Статус: {person.status === "ACTIVE" ? "активний" : "деактивований"} ·{" "}
          {person.telegram_linked ? `Telegram ${person.username ? "@" + person.username : "прив'язано"}` : "Telegram не прив'язано"}
        </div>
        <div className="muted small">Останній вхід: {formatDate(person.last_login_at)}</div>
      </div>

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
      <StoreSelect stores={stores} value={form.store_id} onChange={(sid) => setForm({ ...form, store_id: sid })} />

      {error && <div className="error">{error}</div>}
      <button className="button wide" disabled={!changed || busy || !form.store_id} onClick={save}>
        Зберегти зміни
      </button>

      {code && <CodeBox code={code.activation_code} expiresAt={code.activation_code_expires_at} />}
      {!person.telegram_linked && !code && person.activation_code && (
        <CodeBox code={person.activation_code} expiresAt={person.activation_code_expires_at} />
      )}

      <div className="actions">
        <button className="button secondary" disabled={busy} onClick={resetTelegram}>
          Відв'язати Telegram і видати новий код
        </button>
        <button className={`button ${person.status === "ACTIVE" ? "danger" : "secondary"}`} disabled={busy} onClick={toggleStatus}>
          {person.status === "ACTIVE" ? "Деактивувати" : "Повернути доступ"}
        </button>
      </div>
    </section>
  );
}
