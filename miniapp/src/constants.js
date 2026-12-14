export const ROLES = [
  { value: "SELLER", label: "Продавець-консультант" },
  { value: "SENIOR_SELLER", label: "Старший продавець" },
  { value: "DEPUTY_SENIOR_SELLER", label: "Заступник старшого продавця" },
  { value: "EXPERT", label: "Експерт" },
  { value: "EXPERT_PLUS", label: "Експерт+" },
];

export const AVAILABILITY = {
  AVAILABLE: { label: "Вільний", tone: "ok" },
  BUSY: { label: "Зайнятий", tone: "warn" },
  ON_BREAK: { label: "На обіді", tone: "warn" },
  OFFLINE: { label: "Не на зміні", tone: "muted" },
};

export function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  return d.toLocaleString("uk-UA", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export const SIZES = [
  { key: "SMALL", label: "Мале", hint: "0,2–5 кг" },
  { key: "MEDIUM", label: "Середнє", hint: "5,1–15 кг" },
  { key: "LARGE", label: "Габарит", hint: "понад 15 кг" },
];

export const ORDER_GROUPS = [
  { key: "waiting", label: "Очікують кур'єра" },
  { key: "in_progress", label: "В роботі" },
  { key: "awaiting", label: "Чекають підтвердження" },
  { key: "delivered", label: "Доставлені" },
  { key: "canceled", label: "Скасовані" },
  { key: "urgent", label: "Термінові" },
];
