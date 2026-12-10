const API_URL = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
let token = null;

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? null : res.json();
}

export async function login(initData) {
  const data = await request("/auth/telegram", { method: "POST", body: { init_data: initData } });
  token = data.access_token;
  return request("/auth/me");
}

function query(params) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") q.set(k, v);
  });
  const s = q.toString();
  return s ? `?${s}` : "";
}

export const api = {
  stores: () => request("/admin/panel/stores"),
  staff: (filters) => request(`/admin/panel/staff${query(filters)}`),
  staffMember: (id) => request(`/admin/panel/staff/${id}`),
  createStaff: (body) => request("/admin/panel/staff", { method: "POST", body }),
  updateStaff: (id, body) => request(`/admin/panel/staff/${id}`, { method: "PATCH", body }),
  deactivate: (id) => request(`/admin/panel/staff/${id}/deactivate`, { method: "POST" }),
  activate: (id) => request(`/admin/panel/staff/${id}/activate`, { method: "POST" }),
  resetTelegram: (id) => request(`/admin/panel/staff/${id}/reset-telegram`, { method: "POST" }),
  couriers: () => request("/admin/panel/couriers"),
  courier: (id) => request(`/admin/panel/couriers/${id}`),
  createCourier: (body) => request("/admin/panel/couriers", { method: "POST", body }),
  deactivateCourier: (id) => request(`/admin/panel/couriers/${id}/deactivate`, { method: "POST" }),
  activateCourier: (id) => request(`/admin/panel/couriers/${id}/activate`, { method: "POST" }),
  resetCourierTelegram: (id) => request(`/admin/panel/couriers/${id}/reset-telegram`, { method: "POST" }),
  stats: (period) => request(`/admin/panel/stats${query({ period })}`),
  orderSummary: () => request("/admin/panel/orders/summary"),
  orders: (filters) => request(`/admin/panel/orders${query(filters)}`),
  order: (id) => request(`/admin/panel/orders/${id}`),
};
