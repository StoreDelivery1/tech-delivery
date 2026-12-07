export const ROLES = [
  { value: "SELLER", label: "Продавець-консультант" },
  { value: "SENIOR_SELLER", label: "Старший продавець" },
  { value: "DEPUTY_SENIOR_SELLER", label: "Заступник старшого продавця" },
];

export const AVAILABILITY = {
  AVAILABLE: { label: "Вільний", tone: "ok" },
  BUSY: { label: "Зайнятий", tone: "warn" },
  OFFLINE: { label: "Не на зміні", tone: "muted" },
};

export function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  return d.toLocaleString("uk-UA", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}
