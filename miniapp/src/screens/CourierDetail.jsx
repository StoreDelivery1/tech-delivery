import { useEffect, useState } from "react";
import { api } from "../api.js";
import { AVAILABILITY, formatDate } from "../constants.js";
import CodeBox from "../components/CodeBox.jsx";
import { confirm, haptic, useBackButton } from "../tg.js";

export default function CourierDetail({ id, onBack }) {
  const [person, setPerson] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState(null);

  useEffect(() => useBackButton(onBack), [onBack]);
  useEffect(() => {
    api.courier(id).then(setPerson).catch((e) => setError(e.message));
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
  if (!person) return <div className="muted center">Завантаження…</div>;

  const a = AVAILABILITY[person.availability] || { label: "—", tone: "muted" };

  const toggleStatus = async () => {
    const deactivate = person.status === "ACTIVE";
    const ok = await confirm(
      deactivate ? `Деактивувати кур'єра ${person.full_name}? Доступ до бота буде закрито.` : `Повернути доступ ${person.full_name}?`
    );
    if (ok) run(() => (deactivate ? api.deactivateCourier(id) : api.activateCourier(id)));
  };

  const resetTelegram = async () => {
    const ok = await confirm(`Відв'язати Telegram у ${person.full_name} і видати новий код активації?`);
    if (!ok) return;
    const updated = await run(() => api.resetCourierTelegram(id));
    if (updated) setCode(updated);
  };

  return (
    <section>
      <h2>{person.full_name}</h2>
      <div className="card">
        <div className="card-title">
          Кур'єр <span className={`badge ${a.tone}`}>{a.label}</span>
        </div>
        <div className="small">
          Статус: {person.status === "ACTIVE" ? "активний" : "деактивований"} ·{" "}
          {person.telegram_linked ? `Telegram ${person.username ? "@" + person.username : "прив'язано"}` : "Telegram не прив'язано"}
        </div>
        <div className="muted small">Останній вхід: {formatDate(person.last_login_at)}</div>
      </div>

      {error && <div className="error">{error}</div>}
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
