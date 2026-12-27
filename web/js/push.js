// Telefon bildirimleri (Web Push): izin isteme, abone olma, aboneliği sunucuyla eşitleme.
import { api } from './api.js';
import { isStandalone, platform } from './install.js';

const WANT_KEY = 'denge.push';          // 'on' | 'off' — kullanıcının bu cihazdaki tercihi
const ASK_KEY = 'denge.pushAsk.v1';     // ana sayfadaki bildirim kartı kapatıldı mı

let configPromise = null;

function lsGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function lsSet(k, v) { try { localStorage.setItem(k, v); } catch { /* depolama kapalı */ } }

export function pushConfig() {
  if (!configPromise) {
    configPromise = api('/api/push/config').catch(() => {
      configPromise = null; // bağlantı hatasında sonra tekrar denensin
      return { enabled: false, publicKey: null };
    });
  }
  return configPromise;
}

/** 'ok' | 'ios-install' (iPhone'da önce ana ekrana eklenmeli) | 'unsupported' */
export function pushSupport() {
  const apis = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  if (platform() === 'ios' && !isStandalone()) return 'ios-install';
  return apis ? 'ok' : 'unsupported';
}

export function permission() {
  return 'Notification' in window ? Notification.permission : 'denied';
}

function swReady(ms = 6000) {
  if (!('serviceWorker' in navigator)) return Promise.resolve(null);
  return Promise.race([
    navigator.serviceWorker.ready,
    new Promise((resolve) => setTimeout(() => resolve(null), ms)),
  ]);
}

function keyToBytes(base64url) {
  const pad = '='.repeat((4 - (base64url.length % 4)) % 4);
  const raw = atob((base64url + pad).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

function sameKey(sub, publicKey) {
  const current = sub.options && sub.options.applicationServerKey;
  if (!current) return true; // tarayıcı söylemiyorsa varsay
  const a = new Uint8Array(current);
  const b = keyToBytes(publicKey);
  return a.length === b.length && a.every((v, i) => v === b[i]);
}

export async function currentSubscription() {
  if (pushSupport() !== 'ok') return null;
  const reg = await swReady();
  if (!reg || !reg.pushManager) return null;
  try { return await reg.pushManager.getSubscription(); } catch { return null; }
}

async function subscribe(cfg) {
  const reg = await swReady();
  if (!reg || !reg.pushManager) throw new Error('Bildirim servisi başlatılamadı. Sayfa yenilenip tekrar denenebilir.');
  let sub = await reg.pushManager.getSubscription();
  if (sub && !sameKey(sub, cfg.publicKey)) {
    await sub.unsubscribe().catch(() => {});
    sub = null;
  }
  if (!sub) {
    sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyToBytes(cfg.publicKey) });
  }
  await api('/api/push/subscribe', { method: 'POST', body: sub.toJSON() });
  return sub;
}

/** Kullanıcı "aç" dediğinde: izin ister, abone olur. Hata durumunda anlaşılır bir mesajla fırlatır. */
export async function enablePush() {
  const support = pushSupport();
  if (support === 'ios-install') throw new Error('iPhone\'da bildirimler için önce uygulamanın ana ekrana eklenmesi gerekir.');
  if (support !== 'ok') throw new Error('Bu tarayıcı bildirimleri desteklemiyor.');
  const cfg = await pushConfig();
  if (!cfg.enabled) throw new Error('Bildirimler henüz açılmadı.');
  const result = await Notification.requestPermission();
  if (result !== 'granted') {
    lsSet(ASK_KEY, '1');
    throw new Error(result === 'denied'
      ? 'Bildirim izni kapalı. Telefon ayarlarından bu uygulamaya bildirim izni verilebilir.'
      : 'Bildirim izni verilmedi.');
  }
  await subscribe(cfg);
  lsSet(WANT_KEY, 'on');
  lsSet(ASK_KEY, '1');
}

/** Bu cihazda bildirimleri kapatır (sunucudaki kaydı da siler). */
export async function disablePush() {
  lsSet(WANT_KEY, 'off');
  const sub = await currentSubscription();
  if (!sub) return;
  try { await api('/api/push/unsubscribe', { method: 'POST', body: { endpoint: sub.endpoint } }); } catch { /* yine de kapat */ }
  await sub.unsubscribe().catch(() => {});
}

/** Çıkış yaparken: bu cihaz artık bu hesabın bildirimlerini almasın. */
export async function forgetDevice() {
  const sub = await currentSubscription();
  if (!sub) return;
  try { await api('/api/push/unsubscribe', { method: 'POST', body: { endpoint: sub.endpoint } }); } catch { /* önemli değil */ }
  await sub.unsubscribe().catch(() => {});
}

/**
 * Uygulama açıldığında: kullanıcı bu cihazda bildirimi açmışsa aboneliği sunucuyla eşitler
 * (tarayıcı aboneliği yenilediyse veya sunucu kaydı silindiyse kendiliğinden düzelir).
 */
export async function syncPush() {
  if (pushSupport() !== 'ok' || permission() !== 'granted' || lsGet(WANT_KEY) === 'off') return;
  const cfg = await pushConfig();
  if (!cfg.enabled) return;
  const sub = await currentSubscription();
  if (!sub && lsGet(WANT_KEY) !== 'on') return;
  try { await subscribe(cfg); lsSet(WANT_KEY, 'on'); } catch { /* sessizce geç */ }
}

/** Ana sayfadaki "bildirimleri aç" kartı gösterilmeli mi? */
export async function shouldOfferPush() {
  if (lsGet(ASK_KEY)) return false;
  if (pushSupport() !== 'ok' || permission() !== 'default') return false;
  const cfg = await pushConfig();
  return Boolean(cfg.enabled);
}

export function dismissPushOffer() { lsSet(ASK_KEY, '1'); }

export async function sendTestPush() {
  return api('/api/push/test', { method: 'POST' });
}
