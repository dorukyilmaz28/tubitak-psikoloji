// Sunucu ile iletişim ve oturum saklama.

const TOKEN_KEY = 'denge.token';
const USER_KEY = 'denge.user';

const mem = {}; // localStorage kapalıysa bellek yedeği

function getItem(k) {
  try { return localStorage.getItem(k); } catch { return mem[k] ?? null; }
}
function setItem(k, v) {
  try { localStorage.setItem(k, v); } catch { mem[k] = v; }
}
function removeItem(k) {
  try { localStorage.removeItem(k); } catch { delete mem[k]; }
}

export const session = {
  get token() { return getItem(TOKEN_KEY); },
  get user() {
    try { return JSON.parse(getItem(USER_KEY) || 'null'); } catch { return null; }
  },
  save(token, user) {
    if (token) setItem(TOKEN_KEY, token);
    if (user) setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    cache.clear();
    removeItem(TOKEN_KEY);
    removeItem(USER_KEY);
  },
};

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) { onUnauthorized = fn; }

// Ekranlar arası hızlı geçiş için GET yanıtlarının kısa süreli bellek önbelleği.
// Herhangi bir değiştirme isteği (POST) önbelleği tamamen temizler; böylece eski veri gösterilmez.
const cache = new Map(); // path -> { data, at }

export function cached(path) {
  const hit = cache.get(path);
  return hit ? hit.data : null;
}
export function cacheAge(path) {
  const hit = cache.get(path);
  return hit ? Date.now() - hit.at : Infinity;
}
export function clearCache() { cache.clear(); }

export async function api(path, { method = 'GET', body, keepalive = false } = {}) {
  const headers = { Accept: 'application/json' };
  const token = session.token;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      cache: 'no-store',
      keepalive,
    });
  } catch {
    throw new ApiError(0, 'İnternet bağlantısı yok gibi görünüyor. Bağlantını kontrol edip tekrar dene.');
  }
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) {
    const msg = (data && data.error) || 'Bir sorun oluştu. Lütfen tekrar dene.';
    if (res.status === 401 && token) onUnauthorized();
    throw new ApiError(res.status, msg);
  }
  if (method === 'GET') cache.set(path, { data, at: Date.now() });
  else cache.clear();
  return data;
}
