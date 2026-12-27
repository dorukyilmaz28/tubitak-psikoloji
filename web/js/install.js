// "Ana ekrana ekle" akışı.
// Kural: uygulama ana ekrandan açıldıysa hiç sorulmaz; tarayıcıda açıldıysa aynı cihazda yalnızca bir kez sorulur.
import { icon } from './ui.js';

const STORE_KEY = 'denge.installPrompt.v1';
const COOKIE_KEY = 'denge_install';

let deferredPrompt = null;
const waiters = [];

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault(); // Tarayıcının kendi küçük çubuğu yerine bizim penceremizi göster
  deferredPrompt = event;
  while (waiters.length) waiters.shift()(event);
});

window.addEventListener('appinstalled', () => {
  remember('installed');
  deferredPrompt = null;
  closeSheet();
});

export function isStandalone() {
  try {
    return (
      window.matchMedia('(display-mode: standalone)').matches ||
      window.matchMedia('(display-mode: fullscreen)').matches ||
      window.matchMedia('(display-mode: minimal-ui)').matches ||
      window.navigator.standalone === true
    );
  } catch {
    return false;
  }
}

export function platform() {
  const ua = navigator.userAgent || '';
  const iOS = /iphone|ipad|ipod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (iOS) return 'ios';
  if (/android/i.test(ua)) return 'android';
  return 'desktop';
}

function readCookie() {
  try {
    return document.cookie.split('; ').some((c) => c.startsWith(COOKIE_KEY + '='));
  } catch {
    return false;
  }
}

export function alreadyAsked() {
  let stored = null;
  try {
    stored = localStorage.getItem(STORE_KEY);
  } catch {
    stored = null;
  }
  return Boolean(stored) || readCookie();
}

function remember(outcome) {
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify({ outcome, at: new Date().toISOString() }));
  } catch {
    /* özel pencerede depolama kapalı olabilir; çerez yedeği aşağıda */
  }
  try {
    document.cookie = `${COOKIE_KEY}=1; max-age=${60 * 60 * 24 * 365 * 5}; path=/; samesite=lax`;
  } catch {
    /* yok say */
  }
}

export function shouldAsk() {
  return !isStandalone() && !alreadyAsked();
}

export function canPromptNatively() {
  return Boolean(deferredPrompt);
}

function waitForNativePrompt(ms) {
  if (deferredPrompt) return Promise.resolve(deferredPrompt);
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      const i = waiters.indexOf(done);
      if (i >= 0) waiters.splice(i, 1);
      resolve(null);
    }, ms);
    function done(evt) {
      clearTimeout(timer);
      resolve(evt);
    }
    waiters.push(done);
  });
}

let sheetEl = null;
let sheetResolve = null;

function closeSheet() {
  if (!sheetEl) return;
  const el = sheetEl;
  sheetEl = null;
  el.classList.remove('open');
  setTimeout(() => el.remove(), 220);
  document.removeEventListener('keydown', onKey);
  if (sheetResolve) {
    const r = sheetResolve;
    sheetResolve = null;
    r();
  }
}

function onKey(e) {
  if (e.key === 'Escape') {
    remember('later');
    closeSheet();
  }
}

function stepsFor(kind) {
  if (kind === 'ios') {
    return [
      { ic: 'share', text: 'Safari\'de alttaki <b>Paylaş</b> simgesine dokun.' },
      { ic: 'plusSquare', text: 'Listeyi kaydırıp <b>Ana Ekrana Ekle</b>\'yi seç.' },
      { ic: 'check', text: 'Sağ üstteki <b>Ekle</b>\'ye dokun. denge artık ana ekranında!' },
    ];
  }
  if (kind === 'android') {
    return [
      { ic: 'dots', text: 'Tarayıcının sağ üstündeki <b>⋮</b> menüsüne dokun.' },
      { ic: 'plusSquare', text: '<b>Ana ekrana ekle</b> veya <b>Uygulamayı yükle</b>\'yi seç.' },
      { ic: 'check', text: 'Onayla. denge artık ana ekranında!' },
    ];
  }
  return [
    { ic: 'download', text: 'Adres çubuğunun sağındaki <b>yükle</b> simgesine tıkla.' },
    { ic: 'dots', text: 'Simge yoksa tarayıcı menüsünden <b>Uygulamayı yükle</b> veya <b>Ana ekrana ekle</b>\'yi seç.' },
  ];
}

/**
 * Pencereyi gösterir. Pencere hangi yolla kapanırsa kapansın bu cihaz "soruldu" olarak işaretlenir.
 * @param {{force?: boolean}} opts force: ayarlardan elle açıldığında true
 */
let opening = false;

export async function showInstallSheet(opts = {}) {
  // Aynı anda iki çağrı (açılıştaki otomatik soru + Ayarlar) iki pencere açmasın
  if (sheetEl || opening) return;
  if (!opts.force && !shouldAsk()) return;
  if (isStandalone()) return;
  opening = true;
  let native = null;
  const kind = platform();
  try {
    // Chrome/Edge/Samsung'da tarayıcının yükleme olayı birkaç saniye geç gelebilir
    native = kind === 'ios' ? null : await waitForNativePrompt(opts.force ? 300 : 2500);
  } finally {
    opening = false;
  }
  if (sheetEl) return;
  if (!opts.force && !shouldAsk()) return;

  const el = document.createElement('div');
  el.className = 'sheet-backdrop';
  el.setAttribute('role', 'dialog');
  el.setAttribute('aria-modal', 'true');
  el.setAttribute('aria-labelledby', 'install-title');

  const body = native
    ? `<p class="sheet-text">Daha hızlı aç, günlük değerlendirmeni kaçırma. Uygulama gibi tam ekran çalışır.</p>
       <button class="btn btn-primary btn-block" data-act="install">${icon('plusSquare')} Ana Ekrana Ekle</button>
       <button class="btn btn-ghost btn-block" data-act="later">Şimdi değil</button>`
    : `<p class="sheet-text">Daha hızlı aç, günlük değerlendirmeni kaçırma. Bunun için:</p>
       <ol class="steps">${stepsFor(kind).map((s, i) => `
         <li><span class="step-no">${i + 1}</span><span class="step-ic">${icon(s.ic)}</span><span>${s.text}</span></li>`).join('')}
       </ol>
       <button class="btn btn-primary btn-block" data-act="ok">Anladım</button>`;

  el.innerHTML = `
    <div class="sheet" tabindex="-1">
      <div class="sheet-handle" aria-hidden="true"></div>
      <div class="sheet-head">
        <img src="/icons/icon-192.png" alt="" width="56" height="56" class="sheet-appicon">
        <div>
          <div class="eyebrow">UYGULAMA OLARAK KULLAN</div>
          <h2 id="install-title" class="sheet-title">Uygulamayı ana ekranına ekle</h2>
        </div>
      </div>
      ${body}
    </div>`;

  document.body.appendChild(el);
  sheetEl = el;
  requestAnimationFrame(() => el.classList.add('open'));
  el.querySelector('.sheet').focus();
  document.addEventListener('keydown', onKey);

  el.addEventListener('click', async (e) => {
    if (e.target === el) {
      remember('later');
      closeSheet();
      return;
    }
    const btn = e.target.closest('[data-act]');
    if (!btn) return;
    const act = btn.dataset.act;
    if (act === 'install' && deferredPrompt) {
      const prompt = deferredPrompt;
      deferredPrompt = null;
      try {
        await prompt.prompt();
        const choice = await prompt.userChoice;
        remember(choice && choice.outcome === 'accepted' ? 'accepted' : 'dismissed');
      } catch {
        remember('dismissed');
      }
      closeSheet();
    } else {
      remember(act === 'ok' ? 'shown-instructions' : 'later');
      closeSheet();
    }
  });

  return new Promise((resolve) => {
    sheetResolve = resolve;
  });
}

// Testler ve hata ayıklama için
export const _internal = { STORE_KEY, COOKIE_KEY, remember };
