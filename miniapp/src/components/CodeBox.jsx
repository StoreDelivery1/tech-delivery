import { formatDate } from "../constants.js";
import { haptic } from "../tg.js";

export default function CodeBox({ code, expiresAt }) {
  if (!code) return null;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      haptic();
    } catch {
      /* clipboard may be unavailable */
    }
  };
  return (
    <div className="codebox">
      <div className="muted small">Код активації</div>
      <div className="code" onClick={copy}>{code}</div>
      <div className="muted small">Дійсний до {formatDate(expiresAt)} · натисніть, щоб скопіювати</div>
    </div>
  );
}
