// denge — tek sayfa uygulama: yönlendirme ve tüm ekranlar.
import { api, cached, cacheAge, session, setUnauthorizedHandler } from './api.js';
import {
  icon, esc, toast, confirmDialog, longDate, shortDay, dayMonth, levelChip, gauge, historyChart, LEVELS,
} from './ui.js';
import { showInstallSheet, shouldAsk, isStandalone } from './install.js';
import {
  pushConfig, pushSupport, permission, currentSubscription, enablePush, disablePush, forgetDevice,
  syncPush, shouldOfferPush, dismissPushOffer, sendTestPush,
} from './push.js';

const root = document.getElementById('app');
const state = { user: session.user, pair: null, questions: null };
let renderSeq = 0;
let timers = [];

const PENDING_CODE_KEY = 'denge.pendingCode';
const CHECKIN_KEY = 'denge.checkin';
const RESULT_KEY = 'denge.lastResult';
const NOTES_KEY = 'denge.notes';

// ------------------------------------------------------------ küçük yardımcılar
function ss(key, value) {
  try {
    if (value === undefined) return JSON.parse(sessionStorage.getItem(key) || 'null');
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, JSON.stringify(value));
  } catch { /* depolama kapalı */ }
  return null;
}
function readNotes() {
  try { return JSON.parse(localStorage.getItem(NOTES_KEY) || '{}') || {}; } catch { return {}; }
}
function saveNote(day, text) {
  try {
    const notes = readNotes();
    if (text) notes[day] = text; else delete notes[day];
    localStorage.setItem(NOTES_KEY, JSON.stringify(notes));
  } catch { /* yok say */ }
}
function every(ms, fn) {
  const id = setInterval(fn, ms);
  timers.push(id);
}
function clearTimers() {
  timers.forEach(clearInterval);
  timers = [];
}
function setTitle(t) { document.title = t ? `${t} · denge` : 'denge'; }
function firstName(name) { return String(name || '').trim().split(/\s+/)[0] || ''; }

// Türkçe ilgi eki: Deniz'in, Ayşe'nin, Umut'un, Ömür'ün, Ali'nin
export function genitive(name) {
  const n = String(name || '');
  const lower = n.toLocaleLowerCase('tr-TR');
  const vowels = lower.match(/[aeıioöuü]/g);
  if (!vowels) return `${n}'in`;
  const last = vowels[vowels.length - 1];
  const suffix = { a: 'ın', ı: 'ın', e: 'in', i: 'in', o: 'un', u: 'un', ö: 'ün', ü: 'ün' }[last];
  const endsWithVowel = /[aeıioöuü]$/.test(lower);
  return `${n}'${endsWithVowel ? 'n' : ''}${suffix}`;
}

function setBusy(btn, busy, label) {
  if (!btn) return;
  if (busy) {
    btn.dataset.label = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${esc(label || 'Lütfen bekle…')}`;
  } else {
    btn.disabled = false;
    if (btn.dataset.label) btn.innerHTML = btn.dataset.label;
  }
}

function brandBar(role) {
  const student = role === 'ogrenci';
  return `<header class="topbar">
    <a class="brand" href="/" data-link aria-label="denge ana sayfa"><span class="brand-mark">${icon('leaf')}</span>denge</a>
    ${role ? `<span class="role-chip ${student ? 'student' : ''}">${student ? 'Öğrenci' : 'Veli'}</span>` : ''}
  </header>`;
}

function navBar(title, backTo) {
  return `<header class="navbar">
    <button class="back-btn" data-back="${esc(backTo || '')}" aria-label="Geri">${icon('chevronLeft')}</button>
    <h1>${esc(title)}</h1><span></span>
  </header>`;
}

function tabBar(role, current) {
  const tabs = role === 'ogrenci'
    ? [['/ogrenci', 'home', 'Ana sayfa'], ['/ogrenci/gecmis', 'chart', 'Geçmişim'], ['/ogrenci/ayarlar', 'sliders', 'Ayarlar']]
    : [['/veli', 'home', 'Bugün'], ['/veli/gecmis', 'chart', 'Geçmiş'], ['/veli/ayarlar', 'sliders', 'Ayarlar']];
  return `<nav class="tabbar" aria-label="Ana menü">${tabs.map(([href, ic, label]) => `
    <a class="tab" href="${href}" data-link ${href === current ? 'aria-current="page"' : ''}>${icon(ic)}<span>${label}</span></a>`).join('')}
  </nav>`;
}

const privacyNotice = (text = 'Cevapların veline gösterilmez') =>
  `<div class="notice">${icon('lock')}<span>${esc(text)}</span></div>`;

const disclaimer = `<p class="disclaimer">${icon('info')}<span>Tıbbi veya psikolojik tavsiye yerine geçmez.</span></p>`;

function supportLinks() {
  return `<div class="support-links">
    <a href="tel:183">${icon('phone')}<span>ALO 183 · Sosyal Destek Hattı (7/24)</span></a>
    <a href="tel:112">${icon('phone')}<span>Acil durumda 112</span></a>
  </div>`;
}

// Ekran geçiş yönü: 'fwd' (ileri), 'back' (geri tuşu), 'tab' (alt menü) — animasyonu belirler
let navDir = 'fwd';
let quietNext = false; // arka planda tazelenen veriyle sessiz yeniden çizim

function mount(html, cls = '', { keepScroll = false } = {}) {
  if (quietNext) { keepScroll = true; quietNext = false; }
  const y = window.scrollY;
  const anim = keepScroll ? 'no-anim' : `enter-${navDir}`;
  root.innerHTML = `<main class="screen ${cls} ${anim}" id="main">${html}</main>`;
  window.scrollTo(0, keepScroll ? y : 0);
  const main = document.getElementById('main');
  main.querySelectorAll('[data-back]').forEach((b) =>
    b.addEventListener('click', () => {
      if (b.dataset.back) navigate(b.dataset.back);
      else if (history.length > 1) history.back();
      else navigate('/');
    }));
  return main;
}

function errorScreen(message, retry) {
  const main = mount(`${brandBar(state.user?.role)}
    <div class="card warn stack">
      <h2 class="card-title">Bir sorun oluştu</h2>
      <p>${esc(message)}</p>
      <button class="btn btn-primary" id="retry">${icon('refresh')} Tekrar dene</button>
    </div>`);
  main.querySelector('#retry').addEventListener('click', retry || (() => render()));
}

function loadingScreen(role, withTabs, current) {
  mount(`${brandBar(role)}
    <div class="skeleton" style="height:40px;width:60%"></div>
    <div class="skeleton" style="height:180px"></div>
    <div class="skeleton" style="height:120px"></div>
    ${withTabs ? tabBar(role, current) : ''}`, withTabs ? 'has-tabs' : '');
}

/**
 * Veriyi önbellekten hemen verir (ekran beklemeden açılır) ve arkada tazeler;
 * taze veri farklıysa ekran sessizce yeniden çizilir. Önbellek yoksa normal bekler.
 */
async function load(ctx, path) {
  const hit = cached(path);
  if (!hit) return api(path);
  if (cacheAge(path) > 1500) {
    const before = JSON.stringify(hit);
    api(path).then((fresh) => {
      if (ctx.live() && JSON.stringify(fresh) !== before) { quietNext = true; render(); }
    }).catch(() => { /* çevrimdışı vb.: eldeki veriyle devam */ });
  }
  return hit;
}

/** Diğer sekmelerin verisini önceden getir: sekmeye geçince ekran anında açılsın. */
function prefetch(...paths) {
  const run = () => paths.forEach((p) => { if (!cached(p)) api(p).catch(() => {}); });
  if ('requestIdleCallback' in window) requestIdleCallback(run, { timeout: 1500 });
  else setTimeout(run, 400);
}

// ------------------------------------------------------------ yönlendirme
const reduceMotion = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let leaveTimer = null;
const LEAVE_MS = 240;

export function navigate(path, { replace = false, dir = 'fwd' } = {}) {
  navDir = dir;
  clearTimeout(leaveTimer);
  leaveTimer = null;
  if (path === location.pathname + location.search && !replace) {
    render();
    return;
  }
  if (replace) history.replaceState(null, '', path);
  else history.pushState(null, '', path);
  // Her sayfa geçişi: eski içerik yumuşakça solar, sonra yenisi belirir.
  // (Yönlendirme amaçlı replace geçişleri — giriş sonrası vb. — beklemeden yapılır.)
  if (!replace || dir === 'tab') leaveThenRender(path);
  else render();
}

function leaveThenRender(path) {
  const main = document.getElementById('main');
  if (!main || reduceMotion() || main.classList.contains('leaving')) {
    if (main && main.classList.contains('leaving')) {
      clearTimeout(leaveTimer);
      leaveTimer = setTimeout(() => { leaveTimer = null; render(); }, LEAVE_MS);
      return;
    }
    render();
    return;
  }
  // Alt menüde seçili sekme hemen değişsin
  if (path) {
    main.querySelectorAll('.tabbar .tab').forEach((t) => {
      if (new URL(t.href, location.href).pathname === path) t.setAttribute('aria-current', 'page');
      else t.removeAttribute('aria-current');
    });
  }
  main.classList.add('leaving');
  leaveTimer = setTimeout(() => { leaveTimer = null; render(); }, LEAVE_MS);
}

function homeFor(user, pair) {
  if (!user) return '/';
  if (user.role === 'ogrenci') return pair && pair.paired ? '/ogrenci' : '/eslestir';
  return pair && pair.paired ? '/veli' : '/eslestir';
}

let lastMeAt = 0;
async function refreshMe() {
  const data = await api('/api/me');
  lastMeAt = Date.now();
  state.user = data.user;
  state.pair = data.pair;
  session.save(null, data.user);
  return data;
}

const ROUTES = {
  '/': { view: viewWelcome },
  '/kayit/ogrenci': { view: (c) => viewRegister(c, 'ogrenci') },
  '/kayit/veli': { view: (c) => viewRegister(c, 'veli') },
  '/giris': { view: viewLogin },
  '/hakkinda': { view: viewAbout },
  '/eslestir': { view: viewPair, auth: true },
  '/eslesti': { view: viewPaired, auth: true },
  '/ogrenci': { view: viewStudentHome, auth: 'ogrenci', paired: true },
  '/checkin': { view: viewCheckin, auth: 'ogrenci', paired: true },
  '/tamam': { view: viewDone, auth: 'ogrenci', paired: true },
  '/ogrenci/gecmis': { view: (c) => viewHistory(c, 'ogrenci'), auth: 'ogrenci', paired: true },
  '/ogrenci/ayarlar': { view: (c) => viewSettings(c, 'ogrenci'), auth: 'ogrenci' },
  '/veli': { view: viewParentToday, auth: 'veli' },
  '/veli/gecmis': { view: (c) => viewHistory(c, 'veli'), auth: 'veli' },
  '/veli/ayarlar': { view: (c) => viewSettings(c, 'veli'), auth: 'veli' },
};

async function render() {
  clearTimers();
  const seq = ++renderSeq;
  const url = new URL(location.href);
  const route = ROUTES[url.pathname];
  if (!route) {
    navigate(session.token ? homeFor(state.user, state.pair) : '/', { replace: true });
    return;
  }
  const ctx = { seq, url, live: () => seq === renderSeq };

  if (route.auth) {
    if (!session.token) {
      navigate('/giris', { replace: true });
      return;
    }
    // Eşleşme durumu başka cihazda değişmiş olabilir: en geç 30 sn'de bir tazele.
    // Eşleşme bilgisi zaten varsa beklemeden devam et, tazelemeyi arkada yap.
    if (state.pair && Date.now() - lastMeAt > 30000) {
      const before = JSON.stringify(state.pair);
      lastMeAt = Date.now();
      refreshMe().then(() => {
        if (ctx.live() && JSON.stringify(state.pair) !== before) { quietNext = true; render(); }
      }).catch(() => {});
    }
    if (!state.pair) {
      loadingScreen(state.user?.role);
      try {
        await refreshMe();
      } catch (e) {
        if (!ctx.live()) return;
        if (!session.token) return; // 401 -> çıkış zaten yapıldı
        errorScreen(e.message);
        return;
      }
      if (!ctx.live()) return;
    }
    const role = state.user.role;
    if (route.auth !== true && route.auth !== role) {
      navigate(homeFor(state.user, state.pair), { replace: true });
      return;
    }
    if (route.paired && !state.pair.paired) {
      navigate('/eslestir', { replace: true });
      return;
    }
  }

  try {
    await route.view(ctx);
  } catch (e) {
    if (!ctx.live()) return;
    if (!session.token && route.auth) return;
    console.error(e);
    errorScreen(e.message || 'Beklenmeyen bir hata oluştu.');
  }
}

function logoutLocal() {
  session.clear();
  state.user = null;
  state.pair = null;
  ss(CHECKIN_KEY, null);
  ss(RESULT_KEY, null);
}

setUnauthorizedHandler(() => {
  logoutLocal();
  toast('Oturumun sona erdi. Lütfen tekrar giriş yap.');
  navigate('/giris', { replace: true });
});

async function logout() {
  try { await forgetDevice(); } catch { /* yine de çık */ }
  try { await api('/api/logout', { method: 'POST' }); } catch { /* yine de çık */ }
  logoutLocal();
  navigate('/', { replace: true });
}

// ------------------------------------------------------------ hoş geldin / rol seçimi
const heroArt = `<div class="hero-art" aria-hidden="true"><svg viewBox="0 0 400 136" preserveAspectRatio="none">
  <rect width="400" height="136" fill="#DCEDE3"/>
  <circle cx="306" cy="52" r="28" fill="#F6DC9C"/>
  <path d="M0 100 C 70 40, 130 50, 200 85 S 330 110, 400 62 L400 136 L0 136Z" fill="#AFD3BF"/>
  <path d="M0 114 C 90 80, 150 80, 220 104 S 340 118, 400 92 L400 136 L0 136Z" fill="#7FB09A"/>
  <path d="M0 126 C 100 108, 170 110, 240 122 S 350 128, 400 116 L400 136 L0 136Z" fill="#3F7C6A"/>
  <path d="M58 24v24M46 36h24M362 28v16M354 36h16" stroke="#3F7C6A" stroke-width="3" stroke-linecap="round"/>
</svg></div>`;

function viewWelcome(ctx) {
  if (session.token) {
    if (state.user) {
      navigate(state.pair ? homeFor(state.user, state.pair) : '/eslestir', { replace: true });
    } else {
      navigate('/eslestir', { replace: true });
    }
    return;
  }
  setTitle('');
  const invited = Boolean(ss(PENDING_CODE_KEY));
  const main = mount(`${brandBar()}
    <div>
      <div class="eyebrow">Günlük okul dengesi</div>
      <h1 class="h1">Birlikte daha dengede.</h1>
      <p class="lead">Okulun temposunu anlamak ve birbirinize destek olmak için küçük bir adım.</p>
    </div>
    ${heroArt}
    ${invited ? `<div class="notice lav">${icon('link')}<span>Velin seni davet etti. Öğrenci hesabı oluşturarak devam et.</span></div>` : ''}
    <div class="stack">
      <button class="role-card" data-go="/kayit/ogrenci">
        <span class="icon-tile lav">${icon('book')}</span>
        <span><span class="t">Öğrenciyim</span><br><span class="d">Günümü birkaç soruyla değerlendiririm.</span></span>
        <span class="chev">${icon('chevronRight')}</span>
      </button>
      <button class="role-card" data-go="/kayit/veli">
        <span class="icon-tile">${icon('user')}</span>
        <span><span class="t">Veliyim</span><br><span class="d">Çocuğuma nasıl destek olacağımı öğrenirim.</span></span>
        <span class="chev">${icon('chevronRight')}</span>
      </button>
    </div>
    <div class="spacer"></div>
    <p class="small muted" style="text-align:center">Zaten hesabın var mı? <a href="/giris" data-link><b>Giriş yap</b></a> · <a href="/hakkinda" data-link>Nasıl çalışır?</a></p>`);
  main.querySelectorAll('[data-go]').forEach((b) => b.addEventListener('click', () => navigate(b.dataset.go)));
}

// ------------------------------------------------------------ kayıt / giriş
function passwordField(id, placeholder, autocomplete) {
  return `<div class="field"><label for="${id}">Şifre</label>
    <div class="input-wrap">
      <input class="input" id="${id}" name="password" type="password" placeholder="${placeholder}" autocomplete="${autocomplete}" required minlength="8">
      <button type="button" class="eye" aria-label="Şifreyi göster" data-eye="${id}">${icon('eye')}</button>
    </div></div>`;
}

function bindEyes(main) {
  main.querySelectorAll('[data-eye]').forEach((b) => b.addEventListener('click', () => {
    const inp = main.querySelector('#' + b.dataset.eye);
    const show = inp.type === 'password';
    inp.type = show ? 'text' : 'password';
    b.innerHTML = icon(show ? 'eyeOff' : 'eye');
    b.setAttribute('aria-label', show ? 'Şifreyi gizle' : 'Şifreyi göster');
  }));
}

function afterAuth(data) {
  session.save(data.token, data.user);
  state.user = data.user;
  state.pair = data.pair;
  navigate(homeFor(data.user, data.pair), { replace: true });
  syncPush(); // bu cihazda daha önce bildirim açılmışsa yeni hesaba bağla
}

function viewRegister(ctx, role) {
  if (session.token) { navigate('/', { replace: true }); return; }
  const student = role === 'ogrenci';
  setTitle(student ? 'Öğrenci kaydı' : 'Veli kaydı');
  const main = mount(`
    <button class="back-link" data-back="/">${icon('chevronLeft')} Rol seçimi</button>
    <span class="icon-tile ${student ? 'lav' : ''}">${icon(student ? 'book' : 'user')}</span>
    <div>
      <div class="eyebrow">${student ? 'Öğrenci hesabı' : 'Veli hesabı'}</div>
      <h1 class="h1">Hesabını oluştur.</h1>
      <p class="lead">Hesabını oluştur, ardından eşleştirmeyi tamamla.</p>
    </div>
    <form class="stack" id="f" novalidate>
      <div class="field"><label for="name">Ad</label>
        <input class="input" id="name" name="name" placeholder="Adını yaz" autocomplete="given-name" maxlength="40" required></div>
      <div class="field"><label for="email">E-posta</label>
        <input class="input" id="email" name="email" type="email" placeholder="ornek@eposta.com" autocomplete="email" inputmode="email" required></div>
      ${passwordField('password', 'En az 8 karakter', 'new-password')}
      <p class="small muted">Kayıt olarak <a href="/hakkinda" data-link>gizlilik ve çalışma ilkelerini</a> okuduğunu kabul edersin.${student ? ' Cevapların velinle tek tek paylaşılmaz.' : ''}</p>
      <p class="form-error" id="err" role="alert"></p>
      <div class="sticky-actions">
        <button class="btn btn-primary btn-block" type="submit" id="submit">Kayıt ol</button>
        <a class="btn btn-ghost btn-block" href="/giris" data-link>Zaten hesabın var mı? Giriş yap</a>
      </div>
    </form>`);
  bindEyes(main);
  const form = main.querySelector('#f');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = main.querySelector('#err');
    err.textContent = '';
    const name = form.name.value.trim();
    const email = form.email.value.trim();
    const password = form.password.value;
    if (!name) { err.textContent = 'Lütfen adını yaz.'; form.name.focus(); return; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { err.textContent = 'Lütfen geçerli bir e-posta adresi yaz.'; form.email.focus(); return; }
    if (password.length < 8) { err.textContent = 'Şifre en az 8 karakter olmalı.'; form.password.focus(); return; }
    const btn = main.querySelector('#submit');
    setBusy(btn, true, 'Hesap oluşturuluyor…');
    try {
      const data = await api('/api/register', { method: 'POST', body: { role, name, email, password } });
      afterAuth(data);
    } catch (ex) {
      err.textContent = ex.message;
      setBusy(btn, false);
    }
  });
}

function viewLogin() {
  if (session.token) { navigate('/', { replace: true }); return; }
  setTitle('Giriş');
  const main = mount(`
    <button class="back-link" data-back="/">${icon('chevronLeft')} Geri</button>
    <span class="icon-tile">${icon('leaf')}</span>
    <div>
      <div class="eyebrow">Tekrar hoş geldin</div>
      <h1 class="h1">Giriş yap.</h1>
      <p class="lead">Öğrenci ve veli aynı ekrandan giriş yapar.</p>
    </div>
    <form class="stack" id="f" novalidate>
      <div class="field"><label for="email">E-posta</label>
        <input class="input" id="email" name="email" type="email" placeholder="ornek@eposta.com" autocomplete="email" inputmode="email" required></div>
      ${passwordField('password', 'Şifren', 'current-password')}
      <p class="form-error" id="err" role="alert"></p>
      <div class="sticky-actions">
        <button class="btn btn-primary btn-block" type="submit" id="submit">Giriş yap</button>
        <a class="btn btn-ghost btn-block" href="/" data-link>Hesabın yok mu? Kayıt ol</a>
      </div>
    </form>`);
  bindEyes(main);
  const form = main.querySelector('#f');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = main.querySelector('#err');
    err.textContent = '';
    const email = form.email.value.trim();
    const password = form.password.value;
    if (!email || !password) { err.textContent = 'E-posta ve şifreni yaz.'; return; }
    const btn = main.querySelector('#submit');
    setBusy(btn, true, 'Giriş yapılıyor…');
    try {
      const data = await api('/api/login', { method: 'POST', body: { email, password } });
      afterAuth(data);
    } catch (ex) {
      err.textContent = ex.message;
      setBusy(btn, false);
    }
  });
}

// ------------------------------------------------------------ eşleştirme
async function shareCode(code) {
  const link = `${location.origin}/eslestir?kod=${code}`;
  const text = `denge eşleştirme kodum: ${code}\nUygulamayı aç, öğrenci hesabı oluştur ve bu kodu gir:`;
  if (navigator.share) {
    try {
      await navigator.share({ title: 'denge eşleştirme kodu', text, url: link });
      return;
    } catch (e) {
      if (e && e.name === 'AbortError') return;
    }
  }
  try {
    await navigator.clipboard.writeText(`${text} ${link}`);
    toast('Kod ve bağlantı kopyalandı.');
  } catch {
    toast(`Kod: ${code}`);
  }
}

function codeBoxes(prefill = '') {
  const digits = String(prefill).replace(/\D/g, '').slice(0, 6).padEnd(6, ' ').split('');
  return `<div class="code-boxes" role="group" aria-label="6 haneli kod">
    ${digits.map((d, i) => `<input class="code-box" inputmode="numeric" autocomplete="one-time-code" maxlength="1" pattern="[0-9]*" aria-label="${i + 1}. hane" value="${d.trim()}" data-i="${i}">`).join('')}
  </div>`;
}

function bindCodeBoxes(main, onComplete) {
  const boxes = [...main.querySelectorAll('.code-box')];
  const value = () => boxes.map((b) => b.value).join('');
  const fill = (text, start) => {
    const digits = text.replace(/\D/g, '').split('');
    let i = start;
    for (const d of digits) {
      if (i >= boxes.length) break;
      boxes[i].value = d;
      i++;
    }
    boxes[Math.min(i, boxes.length - 1)].focus();
  };
  boxes.forEach((box, i) => {
    box.addEventListener('input', () => {
      const v = box.value.replace(/\D/g, '');
      if (v.length > 1) { fill(v, i); }
      else {
        box.value = v;
        if (v && i < boxes.length - 1) boxes[i + 1].focus();
      }
      // Yalnızca son hane yazıldığında (veya toplu yapıştırmada) otomatik gönder;
      // dolu kutular düzeltilirken her tuşta istek gitmesin.
      if (value().length === 6 && (i === boxes.length - 1 || v.length > 1)) onComplete(value());
    });
    box.addEventListener('keydown', (e) => {
      if (e.key === 'Backspace' && !box.value && i > 0) { boxes[i - 1].focus(); boxes[i - 1].value = ''; e.preventDefault(); }
      if (e.key === 'ArrowLeft' && i > 0) boxes[i - 1].focus();
      if (e.key === 'ArrowRight' && i < boxes.length - 1) boxes[i + 1].focus();
      if (e.key === 'Enter') onComplete(value(), true);
    });
    box.addEventListener('paste', (e) => {
      e.preventDefault();
      fill((e.clipboardData || window.clipboardData).getData('text'), i);
      if (value().length === 6) onComplete(value());
    });
    box.addEventListener('focus', () => box.select());
  });
  return value;
}

async function viewPair(ctx) {
  const role = state.user.role;
  if (state.pair.paired) {
    navigate(homeFor(state.user, state.pair), { replace: true });
    return;
  }
  if (role === 'ogrenci') return viewPairStudent(ctx);
  return viewPairParent(ctx);
}

function viewPairStudent(ctx) {
  setTitle('Eşleştirme');
  const pending = ss(PENDING_CODE_KEY) || '';
  const main = mount(`
    <header class="navbar"><span></span><h1>Hesap eşleştirme</h1><span></span></header>
    <span class="icon-tile lav">${icon('link')}</span>
    <div>
      <div class="eyebrow">Öğrenci eşleştirme</div>
      <h1 class="h2" style="font-size:30px">Velinle bağlantı kur.</h1>
      <p class="lead">Velinin ekranında görünen 6 haneli eşleştirme kodunu gir.</p>
    </div>
    <div class="card stack">
      <label class="h3" style="font-size:15px">6 haneli kod</label>
      ${codeBoxes(pending)}
      <p class="small muted">Velin henüz hesap açmadıysa, önce velinin “Veliyim” seçeneğiyle kayıt olması gerekir.</p>
    </div>
    <p class="form-error" id="err" role="alert"></p>
    ${privacyNotice()}
    <div class="sticky-actions">
      <button class="btn btn-primary btn-block" id="go">Eşleştir</button>
      <button class="btn btn-ghost btn-block" id="out">Çıkış yap</button>
    </div>`);
  const err = main.querySelector('#err');
  const btn = main.querySelector('#go');
  let busy = false;
  const submit = async (code, force) => {
    if (busy) return;
    if (code.length !== 6) {
      if (force) err.textContent = 'Lütfen 6 haneli kodun tamamını gir.';
      return;
    }
    busy = true;
    err.textContent = '';
    setBusy(btn, true, 'Eşleştiriliyor…');
    try {
      const data = await api('/api/pair/join', { method: 'POST', body: { code } });
      state.pair = data.pair;
      ss(PENDING_CODE_KEY, null);
      navigate('/eslesti', { replace: true });
    } catch (ex) {
      err.textContent = ex.message;
      setBusy(btn, false);
      busy = false;
    }
  };
  const value = bindCodeBoxes(main, (v, force) => submit(v, force));
  btn.addEventListener('click', () => submit(value(), true));
  main.querySelector('#out').addEventListener('click', logout);
  if (pending.length !== 6) main.querySelector('.code-box').focus();
}

function viewPairParent(ctx) {
  setTitle('Eşleştirme');
  const code = state.pair.code || '------';
  const pretty = `${code.slice(0, 3)} ${code.slice(3)}`;
  const main = mount(`
    <header class="navbar"><span></span><h1>Hesap eşleştirme</h1><span></span></header>
    <div>
      <div class="eyebrow">Veli eşleştirme</div>
      <h1 class="h2" style="font-size:30px">Çocuğunuzu davet edin.</h1>
      <p class="lead">Çocuğunuz kendi telefonunda öğrenci hesabı açıp aşağıdaki kodu girdiğinde hesaplarınız eşleşir.</p>
    </div>
    <div class="card stack" style="text-align:center">
      <div class="eyebrow">Eşleştirme kodu</div>
      <div><span class="code-display" aria-label="Kod: ${code.split('').join(' ')}">${esc(pretty)}</span></div>
      <button class="btn btn-soft" id="share">${icon('share')} Kodu paylaş</button>
      <div class="notice" aria-live="polite">${icon('clock')}<span>Bağlanması bekleniyor…</span></div>
    </div>
    <div class="card">
      <h2 class="card-title">Eşleşme nasıl çalışır?</h2>
      <p class="muted">Öğrenci hesabında kod girilip “Eşleştir”e dokunulduğunda bağlantı kurulur. Siz yalnızca günlük baskı seviyesini ve önerileri görürsünüz; çocuğunuzun tek tek cevaplarını görmezsiniz.</p>
    </div>
    <div class="sticky-actions">
      <button class="btn btn-primary btn-block" id="go">Veli ekranına geç</button>
    </div>`);
  main.querySelector('#share').addEventListener('click', () => shareCode(code));
  main.querySelector('#go').addEventListener('click', () => navigate('/veli'));
  every(4000, async () => {
    try {
      const data = await refreshMe();
      if (ctx.live() && data.pair.paired) {
        toast(`${firstName(data.pair.partnerName)} bağlandı!`);
        navigate('/eslesti', { replace: true });
      }
    } catch { /* sessizce yeniden dene */ }
  });
}

function viewPaired() {
  setTitle('Eşleşme başarılı');
  if (!state.pair.paired) { navigate('/eslestir', { replace: true }); return; }
  const role = state.user.role;
  const student = role === 'ogrenci';
  const partner = esc(firstName(state.pair.partnerName));
  const main = mount(`${brandBar(role)}
    <div class="card soft stack">
      <span class="icon-tile brand">${icon('check')}</span>
      <div class="eyebrow">Bağlantı hazır</div>
      <h1 class="h2" style="font-size:30px">Eşleşme başarılı!</h1>
      <p class="lead">${student
        ? `Velinle (${partner}) bağlantın kuruldu. Artık günlük değerlendirmene başlayabilirsin.`
        : `${partner} hesabınıza bağlandı. Günlük değerlendirmesini yaptığında sonuç ekranınızda görünecek.`}</p>
    </div>
    <div class="card">
      <h2 class="card-title">Neler paylaşılır?</h2>
      <p class="muted">${student
        ? 'Velin yalnızca genel baskı seviyeni, öne çıkan alanları (ör. sınav) ve destek önerisini görür; tek tek cevaplarını görmez.'
        : 'Yalnızca genel baskı seviyesi, öne çıkan alanlar ve destek önerisi paylaşılır; tek tek cevaplar paylaşılmaz.'}</p>
    </div>
    <div class="sticky-actions"><button class="btn btn-primary btn-block" id="go">Ana sayfaya geç</button></div>`);
  main.querySelector('#go').addEventListener('click', () => navigate(homeFor(state.user, state.pair)));
}

// ------------------------------------------------------------ bildirim teklifi
/** Ana sayfada, bu cihazda bir kez: "bildirimleri aç" kartı. Sunucuda bildirim kapalıysa hiç görünmez. */
async function offerPush(main, ctx, role) {
  const slot = main.querySelector('#pushSlot');
  if (!slot || !(await shouldOfferPush()) || !ctx.live()) return;
  const text = role === 'ogrenci'
    ? 'Değerlendirme saatin geldiğinde telefonuna kısa bir hatırlatma gelsin.'
    : 'Çocuğunuz günlük değerlendirmesini yaptığında telefonunuza kısa bir bildirim gelsin.';
  slot.innerHTML = `<section class="card soft stack" id="pushOffer">
      <div class="row"><span class="icon-tile white">${icon('bell')}</span>
        <div><h2 class="card-title" style="margin:0">Bildirimleri aç</h2><p class="small muted">${text}</p></div></div>
      <div class="row"><button class="btn btn-primary btn-sm" id="pushYes">Aç</button>
        <button class="btn btn-ghost btn-sm" id="pushNo">Şimdi değil</button></div>
    </section>`;
  slot.querySelector('#pushNo').addEventListener('click', () => { dismissPushOffer(); slot.innerHTML = ''; });
  const yes = slot.querySelector('#pushYes');
  yes.addEventListener('click', async () => {
    setBusy(yes, true, 'Açılıyor…');
    try {
      await enablePush();
      slot.innerHTML = '';
      toast('Bildirimler açıldı.');
    } catch (ex) {
      slot.innerHTML = '';
      toast(ex.message, 'error');
    }
  });
}

// ------------------------------------------------------------ öğrenci: öneriler ve nefes egzersizi
function tipsCard(tips, title = 'Bugün senin için') {
  if (!tips || !tips.length) return '';
  return `<section class="card tips-card stack">
      <div class="row"><span class="icon-tile">${icon('heart')}</span><h2 class="card-title" style="margin:0">${esc(title)}</h2></div>
      <ul class="tips">${tips.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>
      <button class="btn btn-soft btn-block" data-breathe>${icon('leaf')} 1 dakikalık nefes egzersizi</button>
    </section>`;
}

/**
 * Yavaş nefes egzersizi: 4 sn al, 6 sn ver (yaklaşık 6 nefes/dakika), 6 tur = 1 dakika.
 * Yavaş ve uzun verişli nefes fizyolojik uyarılmayı azaltır (bkz. docs/02-psikolojik-temel.md).
 */
function openBreathing() {
  if (document.querySelector('.breath-overlay')) return;
  const IN = 4000;
  const OUT = 6000;
  const ROUNDS = 6;
  const el = document.createElement('div');
  el.className = 'breath-overlay';
  el.setAttribute('role', 'dialog');
  el.setAttribute('aria-modal', 'true');
  el.setAttribute('aria-label', 'Nefes egzersizi');
  el.innerHTML = `<div class="breath-box">
      <button class="breath-close" aria-label="Kapat">${icon('close')}</button>
      <p class="eyebrow">1 dakika · ${ROUNDS} nefes</p>
      <div class="breath-stage"><div class="breath-circle"></div><div class="breath-text" aria-live="polite">Hazır ol</div></div>
      <p class="muted breath-sub">Burnundan yavaşça al, ağzından daha yavaş ver.</p>
      <div class="breath-dots">${'<span></span>'.repeat(ROUNDS)}</div>
      <button class="btn btn-primary btn-block breath-done" hidden>Tamam</button>
    </div>`;
  document.body.appendChild(el);
  const circle = el.querySelector('.breath-circle');
  const text = el.querySelector('.breath-text');
  const dots = el.querySelectorAll('.breath-dots span');
  const timeouts = [];
  const later = (fn, ms) => timeouts.push(setTimeout(fn, ms));
  const close = () => {
    timeouts.forEach(clearTimeout);
    document.removeEventListener('keydown', onKey);
    el.classList.remove('open');
    setTimeout(() => el.remove(), 200);
  };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  el.querySelector('.breath-close').addEventListener('click', close);
  el.querySelector('.breath-done').addEventListener('click', close);
  el.addEventListener('click', (e) => { if (e.target === el) close(); });
  requestAnimationFrame(() => el.classList.add('open'));

  const round = (i) => {
    if (i >= ROUNDS) {
      circle.className = 'breath-circle';
      text.textContent = 'Aferin';
      el.querySelector('.breath-sub').textContent = 'Bir dakikanı kendine ayırdın. Şimdi nasıl hissediyorsun?';
      el.querySelector('.breath-done').hidden = false;
      return;
    }
    dots[i].classList.add('on');
    circle.style.transitionDuration = `${IN}ms`;
    circle.className = 'breath-circle grow';
    text.textContent = 'Nefes al';
    later(() => {
      circle.style.transitionDuration = `${OUT}ms`;
      circle.className = 'breath-circle';
      text.textContent = 'Yavaşça ver';
      later(() => round(i + 1), OUT);
    }, IN);
  };
  later(() => round(0), 900);
  el.querySelector('.breath-close').focus();
}

/** Yapay zekânın öğrenciye yazdığı kısa destek notu (yalnızca yapay zekâ açıkken ve zor gün değilse). */
function aiNoteCard(text) {
  if (!text) return '';
  return `<section class="card ai-note stack">
      <div class="row"><span class="icon-tile white">${icon('sparkle')}</span><h2 class="card-title" style="margin:0">Sana kısa bir not</h2></div>
      <p class="ai-note-text">${esc(text)}</p>
      <p class="small muted">Yapay zekâ ile yazıldı.</p>
    </section>`;
}

/** Bitiş ekranı: arkada yazılan not hazır olunca yumuşakça gösterilir. */
function showAiNoteWhenReady(main, ctx) {
  const slot = main.querySelector('#aiSlot');
  const pending = state.finish;
  state.finish = null;
  if (!slot || !pending) return;
  // Not birkaç saniye sürebilir: kısa sürede gelmezse nazik bir bekleme satırı göster
  const waitTimer = setTimeout(() => {
    if (ctx.live() && !slot.innerHTML) {
      slot.innerHTML = `<div class="ai-wait">${icon('sparkle')}<span>Sana kısa bir not hazırlanıyor…</span></div>`;
    }
  }, 700);
  pending.then((res) => {
    clearTimeout(waitTimer);
    if (!ctx.live()) return;
    slot.innerHTML = res && res.studentMessage ? aiNoteCard(res.studentMessage) : '';
  });
}

function bindBreathing(main) {
  main.querySelectorAll('[data-breathe]').forEach((b) => b.addEventListener('click', openBreathing));
}

// ------------------------------------------------------------ öğrenci ana sayfa
function minutesNow() { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); }
function toMinutes(hhmm) { const [h, m] = String(hhmm || '19:00').split(':').map(Number); return h * 60 + m; }

async function viewStudentHome(ctx) {
  setTitle('Ana sayfa');
  if (!cached('/api/student/today')) loadingScreen('ogrenci', true, '/ogrenci');
  const data = await load(ctx, '/api/student/today');
  if (!ctx.live()) return;
  const name = esc(firstName(state.user.name));
  const qCount = state.questions ? state.questions.length : 9;
  const lateReminder = !data.done && state.user.remindersOn && minutesNow() >= toMinutes(state.user.reminderTime);
  const main = mount(`${brandBar('ogrenci')}
    <div>
      <div class="eyebrow">${esc(longDate(data.day))}</div>
      <h1 class="h1">Merhaba, ${name}!</h1>
      <p class="lead">Bugün kendine küçük bir alan aç.</p>
    </div>
    ${data.reminder ? `<div class="notice lav" id="rem">${icon('bell')}<span>Velin sana nazik bir hatırlatma gönderdi. Hazır olduğunda günlük değerlendirmeni yapabilirsin.</span></div>`
      : lateReminder ? `<div class="notice warn">${icon('bell')}<span>Hatırlatma: bugünkü değerlendirmeni henüz yapmadın.</span></div>` : ''}
    <section class="checkin-card">
      <div class="row-between"><span class="eyebrow">Günlük değerlendirme</span><span class="spark">${icon(data.done ? 'check' : 'sparkle')}</span></div>
      ${data.done
        ? `<h2 class="h2">Bugünkü değerlendirmen tamam</h2>
           <p class="meta">Bugünkü baskı seviyen: <b>${esc(data.today.levelLabel)}</b></p>
           <button class="btn btn-block" id="redo">Cevaplarımı güncelle</button>`
        : `<h2 class="h2">Bugünkü değerlendirmen hazır</h2>
           <p class="meta">${qCount} kısa soru · Yaklaşık 1 dakika</p>
           <button class="btn btn-block" id="start">Başla</button>`}
    </section>
    ${data.done && !(data.today && data.today.risk) ? aiNoteCard(data.aiMessage) : ''}
    ${tipsCard(data.tips, data.done ? 'Bugün senin için' : 'Günün küçük önerisi')}
    <div id="pushSlot"></div>
    <section class="card lav">
      <div class="row">
        <span class="icon-tile white" style="width:46px;height:46px;border-radius:12px">${icon('sun')}</span>
        <div><h2 class="card-title" style="margin:0">${data.streak} günlük seri</h2><p class="small" style="color:var(--ink-2)">${data.streak ? 'Küçük adımlar birikir.' : 'Bugün ilk adımı atabilirsin.'}</p></div>
      </div>
      <div class="week">${data.week.map((w) => `
        <div class="week-day"><span class="week-dot ${w.done ? 'done' : ''} ${w.day === data.day ? 'today' : ''}" aria-label="${esc(shortDay(w.day))}: ${w.done ? 'yapıldı' : 'yapılmadı'}">${w.done ? icon('check') : '<span class="pip"></span>'}</span>${esc(shortDay(w.day))}</div>`).join('')}
      </div>
    </section>
    ${privacyNotice()}
    ${tabBar('ogrenci', '/ogrenci')}`, 'has-tabs');
  const start = () => {
    // Aynı gün güncellemede önceki not korunur
    ss(CHECKIN_KEY, { i: 0, answers: {}, note: readNotes()[data.day] || '' });
    navigate('/checkin');
  };
  main.querySelector('#start')?.addEventListener('click', start);
  main.querySelector('#redo')?.addEventListener('click', start);
  if (data.reminder) api('/api/student/reminder-seen', { method: 'POST' }).catch(() => {});
  bindBreathing(main);
  offerPush(main, ctx, 'ogrenci');
  prefetch('/api/student/history?days=7');
  if (!state.questions) loadQuestions().catch(() => {});
}

// ------------------------------------------------------------ günlük değerlendirme (check-in)
const FACE_COLORS = ['#F4C7CB', '#F6D3B5', '#F6E3A6', '#D9EBCF', '#CFE8E0'];
const MOUTHS = [
  'M13 30 Q20 23 27 30', 'M14 29 Q20 25 26 29', 'M14 27 H26', 'M14 25 Q20 30 26 25', 'M13 24 Q20 33 27 24 Z',
];
function face(i) {
  return `<svg class="face" viewBox="0 0 40 40" aria-hidden="true">
    <circle cx="20" cy="20" r="19" fill="${FACE_COLORS[i]}"/>
    <circle cx="14" cy="16" r="1.8" fill="#173F36"/><circle cx="26" cy="16" r="1.8" fill="#173F36"/>
    <path d="${MOUTHS[i]}" stroke="#173F36" stroke-width="2" fill="${i === 4 ? '#173F36' : 'none'}" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`;
}

function optionsHtml(q, selected) {
  const sel = (v) => (String(v) === String(selected) ? 'true' : 'false');
  if (q.type === 'emoji') {
    return `<div class="emoji-scale" role="radiogroup" aria-label="${esc(q.title)}">${q.options.map((o, i) => `
      <button class="emoji-opt" role="radio" aria-checked="${sel(o.value)}" data-v="${esc(o.value)}">${face(i)}<span>${esc(o.label)}</span></button>`).join('')}</div>`;
  }
  if (q.type === 'bars') {
    const idx = q.options.findIndex((o) => String(o.value) === String(selected));
    return `<div class="bars-scale" role="radiogroup" aria-label="${esc(q.title)}">${q.options.map((o, i) => `
      <button class="bars-opt ${idx >= 0 && i <= idx ? 'filled' : ''}" role="radio" aria-checked="${sel(o.value)}" data-v="${esc(o.value)}"><span class="bline"></span><span>${esc(o.label)}</span></button>`).join('')}</div>`;
  }
  if (q.type === 'scale') {
    return `<div class="num-scale" role="radiogroup" aria-label="${esc(q.title)}">${q.options.map((o) => `
      <button class="num-opt" role="radio" aria-checked="${sel(o.value)}" data-v="${esc(o.value)}"><b>${esc(o.value)}</b><span>${esc(o.label)}</span></button>`).join('')}</div>`;
  }
  return `<div class="choices" role="radiogroup" aria-label="${esc(q.title)}">${q.options.map((o) => `
    <button class="choice" role="radio" aria-checked="${sel(o.value)}" data-v="${esc(o.value)}"><span class="radio"></span>${esc(o.label)}</button>`).join('')}</div>`;
}

async function loadQuestions() {
  if (!state.questions) {
    const data = await api('/api/questions');
    state.questions = data.questions;
  }
  return state.questions;
}

async function viewCheckin(ctx) {
  setTitle('Günlük değerlendirme');
  const questions = await loadQuestions();
  if (!ctx.live()) return;
  let flow = ss(CHECKIN_KEY);
  if (!flow || typeof flow.i !== 'number' || !flow.answers) flow = { i: 0, answers: {}, note: '' };
  flow.i = Math.max(0, Math.min(flow.i, questions.length - 1));

  // Sorular arası geçiş: sekmelerdeki gibi eski soru yumuşakça solar, yenisi kademeli belirir
  let moving = false;
  let forward = false;
  const go = (change, isForward) => {
    if (moving) return;
    const current = document.getElementById('main');
    change();
    forward = isForward;
    if (!current || reduceMotion()) { draw(); return; }
    moving = true;
    current.classList.add('leaving');
    setTimeout(() => { moving = false; if (!ctx.live()) return; navDir = 'tab'; draw(); }, LEAVE_MS);
  };

  const draw = (sameQuestion = false) => {
    ss(CHECKIN_KEY, flow);
    const q = questions[flow.i];
    const total = questions.length;
    const last = flow.i === total - 1;
    const answered = flow.answers[q.id] !== undefined;
    const pct = Math.round(((flow.i + 1) / total) * 100);
    const main = mount(`
      ${navBar('Günlük değerlendirme')}
      <div class="progress">
        <div class="progress-meta"><span>SORU ${flow.i + 1} / ${total}</span><span>%${pct}</span></div>
        <div class="progress-bar" aria-hidden="true">${questions.map((_, i) => `<span class="${i < flow.i || (i === flow.i && !(forward && !sameQuestion)) ? 'on' : i === flow.i ? 'now' : ''}"></span>`).join('')}</div>
      </div>
      <section class="q-card ${flow.i % 2 ? 'alt' : ''}">
        <span class="icon-tile white">${icon(q.icon)}</span>
        <div class="eyebrow">${esc(q.dimension)}</div>
        <h1 class="h2" id="qt">${esc(q.title)}</h1>
        <p class="lead">${esc(q.hint)}</p>
      </section>
      ${optionsHtml(q, flow.answers[q.id])}
      ${last ? `<div class="field"><label for="note">Eklemek istediğin bir not var mı? <span class="muted">(isteğe bağlı)</span></label>
        <textarea class="input" id="note" maxlength="500" placeholder="Bugün aklından geçenler…">${esc(flow.note || '')}</textarea>
        <p class="small muted">${icon('lock', 'sm')} Bu not yalnızca bu cihazda saklanır; sunucuya ve veline gönderilmez.</p></div>` : ''}
      ${privacyNotice()}
      <p class="form-error" id="err" role="alert"></p>
      <div class="sticky-actions">
        <button class="btn btn-primary btn-block" id="next" ${answered || q.optional ? '' : 'disabled'}>${last ? 'Değerlendirmeyi bitir' : 'Devam et'}</button>
        ${q.optional && !answered ? '<button class="btn btn-ghost btn-block" id="skip">Bu soruyu atla</button>' : ''}
      </div>`, 'checkin', { keepScroll: sameQuestion });
    if (!sameQuestion) forward = false;

    // Geri: önceki soru veya ana sayfa
    const back = main.querySelector('[data-back]');
    back.replaceWith(back.cloneNode(true));
    main.querySelector('[data-back]').addEventListener('click', () => {
      if (flow.i > 0) go(() => { flow.i -= 1; }, false); else navigate('/ogrenci');
    });

    main.querySelectorAll('[role="radio"]').forEach((b) => b.addEventListener('click', () => {
      const opt = q.options.find((o) => String(o.value) === b.dataset.v);
      if (!opt) return;
      flow.answers[q.id] = opt.value;
      if (last) flow.note = main.querySelector('#note')?.value || '';
      draw(true);
      const again = document.querySelector(`[role="radio"][data-v="${CSS.escape(String(opt.value))}"]`);
      again?.focus({ preventScroll: true });
    }));
    const note = main.querySelector('#note');
    note?.addEventListener('input', () => { flow.note = note.value; ss(CHECKIN_KEY, flow); });
    main.querySelector('#skip')?.addEventListener('click', () => { delete flow.answers[q.id]; advance(); });
    main.querySelector('#next').addEventListener('click', () => advance());

    async function advance() {
      if (!q.optional && flow.answers[q.id] === undefined) return;
      if (!last) { go(() => { flow.i += 1; }, true); return; }
      // Tüm zorunlu sorular cevaplandı mı?
      const missing = questions.findIndex((x) => !x.optional && flow.answers[x.id] === undefined);
      if (missing >= 0) { go(() => { flow.i = missing; }, false); toast('Lütfen bu soruyu cevapla.'); return; }
      const btn = main.querySelector('#next');
      setBusy(btn, true, 'Kaydediliyor…');
      try {
        const res = await api('/api/checkin', { method: 'POST', body: { answers: flow.answers } });
        // Öneri kişiselleştirme + veli bildirimi arkada: öğrenci beklemez
        state.finish = api('/api/checkin/finish', { method: 'POST', keepalive: true }).catch(() => null);
        saveNote(res.day, (flow.note || '').trim());
        ss(CHECKIN_KEY, null);
        ss(RESULT_KEY, res);
        navigate('/tamam', { replace: true });
      } catch (ex) {
        main.querySelector('#err').textContent = ex.message;
        setBusy(btn, false);
      }
    }
  };
  draw();
}

async function viewDone(ctx) {
  setTitle('Bugünlük tamam');
  let res = ss(RESULT_KEY);
  if (!res) {
    const t = await api('/api/student/today');
    if (!ctx.live()) return;
    if (!t.done) { navigate('/ogrenci', { replace: true }); return; }
    res = { ...t.today, tips: t.tips, streak: t.streak };
  }
  const name = esc(firstName(state.user.name));
  const main = mount(`${brandBar('ogrenci')}
    <section class="card soft stack" style="text-align:left">
      <div class="success-art" aria-hidden="true">
        <span class="deco" style="left:18%;top:16%">${icon('plusSquare')}</span>
        <span class="deco" style="right:20%;bottom:16%;color:#B08BC9">${icon('sparkle')}</span>
        <span class="ring"><span class="disc">${icon('check')}</span></span>
      </div>
      <div class="eyebrow">Bugünlük tamam</div>
      <h1 class="h2" style="font-size:30px">Teşekkürler, ${name}!</h1>
      <p class="lead">Bugün kendine kulak verdin. Bu, tek başına değerli bir adım.</p>
      <div class="row"><span class="small" style="font-weight:800">Bugünkü baskı seviyen:</span>${levelChip(res.level)}</div>
    </section>
    ${res.risk ? `<section class="card warn">
      <h2 class="card-title">Zor bir gün geçiriyor olabilirsin. Yalnız değilsin.</h2>
      <p>Güvendiğin bir yetişkinle ya da okulundaki rehber öğretmenle konuşmak iyi gelebilir. İstersen şimdi destek alabileceğin hatlar:</p>
      ${supportLinks()}
    </section>` : ''}
    ${res.risk ? '' : '<div id="aiSlot"></div>'}
    ${tipsCard(res.tips || (res.tip ? [res.tip] : []), 'Senin için birkaç öneri')}
    ${privacyNotice()}
    <div class="sticky-actions"><button class="btn btn-primary btn-block" id="home">Ana sayfaya dön</button></div>`);
  main.querySelector('#home').addEventListener('click', () => { ss(RESULT_KEY, null); navigate('/ogrenci'); });
  bindBreathing(main);
  if (!res.risk) showAiNoteWhenReady(main, ctx); else state.finish = null;
}

// ------------------------------------------------------------ veli: bugün
const COMPARISON = {
  yuksek: (n) => `Bugün ${n} için her zamankinden belirgin şekilde yüksek.`,
  dusuk: (n) => `Bugün ${n} için her zamankinden daha düşük.`,
  normal: (n) => `${n} için her zamanki aralıkta.`,
};

function joinTr(list) {
  if (list.length <= 1) return list.join('');
  return `${list.slice(0, -1).join(', ')} ve ${list[list.length - 1]}`;
}

function capitalize(s) { return s ? s.charAt(0).toLocaleUpperCase('tr-TR') + s.slice(1) : s; }

function recCard(rec) {
  const ai = rec.kaynak === 'ai';
  const safety = rec.kaynak === 'guvenlik';
  return `<section class="rec-card" aria-labelledby="rec-t">
    <div class="rec-head"><span class="icon-tile">${icon(safety ? 'shield' : 'sparkle')}</span>
      <h2 class="h3" id="rec-t" style="font-size:22px">${safety ? 'Bugün için destek önerisi' : ai ? 'Yapay zekâ önerisi' : 'Bugün için öneri'}</h2></div>
    <div class="rec-section">${icon('check')}<h4>Yapabilecekleriniz</h4>
      <ul>${(rec.yap || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>
    <div class="rec-section">${icon('minus')}<h4>Kaçının</h4>
      <ul>${(rec.kacin || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>
    <div class="quote">${icon('chat')}<b>Sohbet cümlesi</b><p>“${esc(rec.cumle || '')}”</p></div>
    ${rec.not ? `<p class="small" style="font-weight:700">${esc(rec.not)}</p>` : ''}
    <p class="source-note">${safety
      ? 'Yoğun zorlanma durumunda yapay zekâ kullanılmaz; önceden hazırlanmış sabit destek metni gösterilir.'
      : ai
        ? 'Öneri, psikolojik ilkelere dayalı öneri havuzundan yapay zekâ ile kişiselleştirildi.'
        : 'Öneri, özerklik desteği ve duygu koçluğu ilkelerine dayalı öneri havuzundan seçildi.'}</p>
  </section>`;
}

function feedbackCard(value) {
  const opts = [['evet', 'Evet'], ['kismen', 'Kısmen'], ['hayir', 'Hayır']];
  return `<section class="card stack" id="fb">
    <h2 class="card-title">Bugünkü öneriyi uygulayabildiniz mi?</h2>
    <div class="seg" role="radiogroup" aria-label="Öneriyi uygulama durumu">${opts.map(([v, l]) => `
      <button role="radio" aria-checked="${value === v}" data-fb="${v}">${l}</button>`).join('')}</div>
    <p class="small muted">${value ? 'Teşekkürler! Cevabınız araştırma için anonim olarak kaydedildi.' : 'Akşam cevaplamanız yeterli; bu cevap uygulamanın gelişmesine yardım eder.'}</p>
  </section>`;
}

async function viewParentToday(ctx) {
  setTitle('Bugün');
  if (!cached('/api/parent/today')) loadingScreen('veli', true, '/veli');
  const data = await load(ctx, '/api/parent/today');
  if (!ctx.live()) return;
  const child = esc(firstName(data.childName) || 'Çocuğunuz');
  let body = '';

  if (data.status === 'eslesmedi') {
    const code = data.pair.code || '';
    body = `<section class="card soft stack">
        <span class="icon-tile white">${icon('link')}</span>
        <h2 class="h3" style="font-size:22px">Henüz eşleşme yok</h2>
        <p class="muted">Çocuğunuz öğrenci hesabı açıp bu kodu girdiğinde değerlendirmeleri burada görünecek.</p>
        <div style="text-align:center"><span class="code-display">${esc(code.slice(0, 3))} ${esc(code.slice(3))}</span></div>
        <button class="btn btn-primary" id="share">${icon('share')} Kodu paylaş</button>
      </section>`;
  } else if (data.status === 'bekleniyor') {
    body = `<section class="card soft stack">
        <span class="icon-tile white">${icon('clock')}</span>
        <h2 class="h3" style="font-size:22px">Henüz değerlendirme yok</h2>
        <p class="muted">${child} günlük değerlendirmesini tamamladığında baskı seviyesi ve destek önerileri burada görünecek.</p>
      </section>
      <section class="card">
        <h2 class="card-title">Beklerken ne yapabilirsiniz?</h2>
        <p class="muted">Dilerseniz bugün okulun nasıl geçtiğini, yanıt vermesi için baskı kurmadan sorabilirsiniz.</p>
      </section>
      <button class="btn btn-soft btn-block" id="remind" ${data.reminded ? 'disabled' : ''}>${icon('bell')} ${data.reminded ? 'Hatırlatma gönderildi' : 'Nazikçe hatırlat'}</button>
      <button class="btn btn-ghost btn-block" id="refresh">${icon('refresh')} Yenile</button>`;
  } else {
    const c = data.checkin;
    const areas = c.areas || [];
    const areaText = areas.length
      ? `${capitalize(joinTr(areas))} bugün daha belirgin.`
      : 'Bugün belirgin bir baskı alanı görünmüyor.';
    const cmp = COMPARISON[c.comparison] ? COMPARISON[c.comparison](child) : '';
    const askEvening = !data.measuring && !data.feedback && state.user.remindersOn &&
      minutesNow() >= toMinutes(state.user.reminderTime);
    body = `${askEvening ? `<div class="notice warn">${icon('bell')}<span>Akşam sorusu: Bugünkü öneriyi uygulayabildiniz mi? Sayfanın altından cevaplayabilirsiniz.</span></div>` : ''}
      <section class="card gauge-card" aria-labelledby="g-t">
        <div class="row-between"><h2 class="h3" id="g-t">Akademik baskı seviyesi</h2><span class="small muted" style="font-weight:800">${esc(c.time)}</span></div>
        ${gauge(c.score)}
        ${levelChip(c.level)}
        <p class="sub">${esc(areaText)}</p>
        ${cmp ? `<p class="sub small">${esc(cmp)}</p>` : ''}
      </section>
      ${c.risk ? `<section class="card warn">
        <h2 class="card-title">${child} bugün çok zorlanıyor olabilir</h2>
        <p>Bugünkü cevaplar yoğun bir zorlanmaya işaret ediyor. Yargılamadan dinlemek ve bir uzmandan destek almak iyi bir adım olabilir. Okul rehber öğretmeni ilk başvuru noktası olabilir.</p>
        ${supportLinks()}
      </section>` : ''}
      ${data.measuring
        ? `<section class="card lav"><h2 class="card-title">Ölçüm dönemi</h2><p class="muted">Araştırmanın ilk haftasında yalnızca baskı seviyesi gösterilir. Öneriler bu dönemden sonra açılacak.</p></section>`
        : data.recommendation ? recCard(data.recommendation) : ''}
      ${data.measuring ? '' : feedbackCard(data.feedback)}`;
  }

  const main = mount(`${brandBar('veli')}
    <div>
      <div class="eyebrow">${esc(longDate(data.day))}</div>
      <h1 class="h1">Bugün</h1>
      <p class="lead" style="font-size:16px">${data.status === 'eslesmedi' ? 'Eşleşme bekleniyor' : `${child} için günlük değerlendirme`}</p>
    </div>
    ${body}
    ${data.status === 'eslesmedi' ? '' : '<div id="pushSlot"></div>'}
    ${disclaimer}
    ${tabBar('veli', '/veli')}`, 'has-tabs');
  offerPush(main, ctx, 'veli');
  prefetch('/api/parent/history?days=7');

  main.querySelector('#share')?.addEventListener('click', () => shareCode(data.pair.code));
  main.querySelector('#refresh')?.addEventListener('click', () => render());
  const remind = main.querySelector('#remind');
  remind?.addEventListener('click', async () => {
    setBusy(remind, true, 'Gönderiliyor…');
    try {
      const res = await api('/api/parent/remind', { method: 'POST' });
      remind.innerHTML = `${icon('bell')} Hatırlatma gönderildi`;
      remind.disabled = true;
      const who = firstName(data.childName) || 'Çocuğunuz';
      toast(res && res.pushed
        ? `${data.childName ? genitive(who) : 'Çocuğunuzun'} telefonuna nazik bir hatırlatma bildirimi gitti.`
        : `${who} uygulamayı açtığında nazik bir hatırlatma görecek.`);
    } catch (ex) {
      setBusy(remind, false);
      toast(ex.message, 'error');
    }
  });
  main.querySelectorAll('[data-fb]').forEach((b) => b.addEventListener('click', async () => {
    const value = b.dataset.fb;
    try {
      await api('/api/parent/feedback', { method: 'POST', body: { value } });
      toast('Teşekkürler, cevabınız kaydedildi.');
      render();
    } catch (ex) {
      toast(ex.message, 'error');
    }
  }));

  if (data.status === 'bekleniyor' || data.status === 'eslesmedi') {
    every(20000, async () => {
      try {
        const fresh = await api('/api/parent/today');
        if (ctx.live() && fresh.status !== data.status) render();
      } catch { /* yok say */ }
    });
  }
}

// ------------------------------------------------------------ geçmiş
async function viewHistory(ctx, role) {
  const student = role === 'ogrenci';
  const current = student ? '/ogrenci/gecmis' : '/veli/gecmis';
  setTitle(student ? 'Geçmişim' : 'Geçmiş');
  const days = ctx.url.searchParams.get('gun') === '30' ? 30 : 7;
  const histPath = `/api/${student ? 'student' : 'parent'}/history?days=${days}`;
  if (!cached(histPath)) loadingScreen(role, true, current);
  const data = await load(ctx, histPath);
  if (!ctx.live()) return;
  const childRaw = firstName(state.pair?.partnerName);
  const childGen = childRaw ? esc(genitive(childRaw)) : 'Çocuğunuzun';
  const items = data.items || [];
  const doneItems = items.filter((x) => x.score != null);
  const counts = { dusuk: 0, orta: 0, yuksek: 0, cok_yuksek: 0 };
  doneItems.forEach((x) => { counts[x.level] = (counts[x.level] || 0) + 1; });
  const range = items.length ? `${dayMonth(items[0].day)} – ${dayMonth(items[items.length - 1].day)}` : '';
  const notes = student ? readNotes() : {};
  const noteItems = student ? items.filter((x) => notes[x.day]).reverse() : [];

  const main = mount(`${brandBar(role)}
    <div>
      <div class="eyebrow">${student ? 'Öğrenci alanı' : 'Veli alanı'}</div>
      <h1 class="h1">${student ? 'Geçmişim' : 'Geçmiş'}</h1>
      <p class="lead" style="font-size:16px">${student ? 'Akademik baskı seviyendeki değişim.' : `${childGen} akademik baskı seviyesindeki değişim.`}</p>
    </div>
    <div class="seg seg-2" role="group" aria-label="Zaman aralığı">
      <button aria-pressed="${days === 7}" data-days="7">7 gün</button>
      <button aria-pressed="${days === 30}" data-days="30">30 gün</button>
    </div>
    ${!student && data.paired === false
      ? `<section class="card"><p class="muted">Henüz bir öğrenciyle eşleşmediniz.</p></section>`
      : `<section class="card">
          <h2 class="h3">Akademik baskı seviyesi</h2>
          <p class="small muted" style="font-weight:700">${esc(range)}</p>
          ${historyChart(items)}
        </section>
        <section class="card">
          <h2 class="card-title">Dönem özeti</h2>
          <p class="muted">${doneItems.length} / ${items.length} günde değerlendirme tamamlandı.</p>
          ${doneItems.length ? `<div class="legend">${Object.entries(counts).filter(([, n]) => n).map(([lv, n]) =>
            `<span class="chip ${LEVELS[lv].cls}"><span class="dot"></span>${LEVELS[lv].label}: ${n} gün</span>`).join('')}</div>` : ''}
        </section>
        ${noteItems.length ? `<section class="card">
          <h2 class="card-title">Notlarım</h2>
          <p class="small muted">${icon('lock')} Yalnızca bu cihazda saklanır.</p>
          <div class="stack" style="margin-top:10px">${noteItems.map((x) => `<div><b class="small">${esc(dayMonth(x.day))}</b><p class="muted">${esc(notes[x.day])}</p></div>`).join('')}</div>
        </section>` : ''}`}
    ${student ? privacyNotice('Velin yalnızca günlük seviyeleri görür; cevapların ve notların sende kalır') : disclaimer}
    ${tabBar(role, current)}`, 'has-tabs');
  main.querySelectorAll('[data-days]').forEach((b) => b.addEventListener('click', () => {
    navigate(`${current}${b.dataset.days === '30' ? '?gun=30' : ''}`, { replace: true, dir: 'tab' });
  }));
}

// ------------------------------------------------------------ ayarlar
/** Ayarlar: telefon bildirimleri satırı (sunucuda bildirim kapalıysa gösterilmez). */
async function drawPushRow(main, ctx, student) {
  const slot = main.querySelector('#pushRow');
  const cfg = await pushConfig();
  if (!slot || !cfg.enabled || !ctx.live()) return;
  const support = pushSupport();
  const perm = permission();
  const sub = support === 'ok' ? await currentSubscription() : null;
  if (!ctx.live()) return;
  const on = Boolean(sub) && perm === 'granted';
  let desc = student ? 'Hatırlatmalar telefonuna bildirim olarak gelsin' : 'Değerlendirme yapıldığında telefonunuza bildirim gelsin';
  let disabled = false;
  if (support === 'ios-install') { desc = student ? 'iPhone\'da önce uygulamayı ana ekrana eklemelisin' : 'iPhone\'da önce uygulamayı ana ekrana eklemelisiniz'; disabled = true; }
  else if (support !== 'ok') { desc = 'Bu tarayıcı bildirimleri desteklemiyor'; disabled = true; }
  else if (perm === 'denied') { desc = student ? 'Bildirim izni kapalı; telefon ayarlarından açabilirsin' : 'Bildirim izni kapalı; telefon ayarlarından açabilirsiniz'; disabled = true; }
  slot.innerHTML = `<div class="list-item static">
      <span class="icon-tile">${icon('smartphone')}</span>
      <span><span class="t">Telefon bildirimleri</span><br><span class="d">${desc}</span>
        ${on ? '<br><button class="link-btn" id="pushTest">Deneme bildirimi gönder</button>' : ''}</span>
      <span class="end"><button class="switch" role="switch" id="pushSw" aria-checked="${on}" aria-label="Telefon bildirimleri" ${disabled ? 'aria-disabled="true"' : ''}></button></span>
    </div>`;
  const sw = slot.querySelector('#pushSw');
  sw.addEventListener('click', async () => {
    if (support === 'ios-install') { showInstallSheet({ force: true }); return; }
    if (disabled) { toast(desc); return; }
    if (sw.dataset.busy) return;
    sw.dataset.busy = '1';
    try {
      if (sw.getAttribute('aria-checked') === 'true') {
        await disablePush();
        toast('Bu cihazda bildirimler kapatıldı.');
      } else {
        await enablePush();
        toast('Bildirimler açıldı.');
      }
    } catch (ex) {
      toast(ex.message, 'error');
    }
    delete sw.dataset.busy;
    if (ctx.live()) drawPushRow(main, ctx, student);
  });
  slot.querySelector('#pushTest')?.addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      await sendTestPush();
      toast('Deneme bildirimi gönderildi.');
    } catch (ex) {
      toast(ex.message, 'error');
    }
    btn.disabled = false;
  });
}

async function viewSettings(ctx, role) {
  const student = role === 'ogrenci';
  const current = student ? '/ogrenci/ayarlar' : '/veli/ayarlar';
  setTitle('Ayarlar');
  const u = state.user;
  const p = state.pair || { paired: false };
  const partner = esc(firstName(p.partnerName));
  const main = mount(`${brandBar(role)}
    <div>
      <div class="eyebrow">${student ? 'Öğrenci hesabı' : 'Veli hesabı'}</div>
      <h1 class="h1">Ayarlar</h1>
      <p class="lead" style="font-size:16px">${student ? 'Eşleşme ve hatırlatma tercihlerini yönet.' : 'Eşleşme ve hatırlatma tercihlerinizi yönetin.'}</p>
    </div>
    <div class="list">
      <button class="list-item" id="pairRow">
        <span class="icon-tile">${icon('link')}</span>
        <span><span class="t">Eşleşme</span><br><span class="d">${p.paired ? `${partner} · ${student ? 'Veli' : 'Öğrenci'} hesabı bağlı` : 'Henüz eşleşme yok'}</span></span>
        <span class="end">${icon('chevronRight')}</span>
      </button>
      <div class="list-item static">
        <span class="icon-tile">${icon('clock')}</span>
        <label for="rt"><span class="t">Hatırlatma saati</span><br><span class="d">${student ? 'Bu saatte değerlendirme hatırlatması gelir' : 'Akşam sorusu için hatırlatma'}</span></label>
        <span class="end"><input type="time" id="rt" class="time-input" value="${esc(u.reminderTime)}"></span>
      </div>
      <div class="list-item static">
        <span class="icon-tile">${icon('bell')}</span>
        <span><span class="t">Hatırlatmalar</span><br><span class="d">${student ? 'Değerlendirme saatinde hatırlat' : 'Akşam sorusunu hatırlat'}</span></span>
        <span class="end"><button class="switch" role="switch" id="sw" aria-checked="${u.remindersOn}" aria-label="Hatırlatmalar"></button></span>
      </div>
      <div id="pushRow" class="list-slot"></div>
      ${isStandalone() ? '' : `<button class="list-item" id="installRow">
        <span class="icon-tile">${icon('smartphone')}</span>
        <span><span class="t">Ana ekrana ekle</span><br><span class="d">Uygulama gibi tek dokunuşla aç</span></span>
        <span class="end">${icon('chevronRight')}</span>
      </button>`}
      <a class="list-item" href="/hakkinda" data-link style="text-decoration:none;color:inherit">
        <span class="icon-tile">${icon('info')}</span>
        <span><span class="t">Nasıl çalışır?</span><br><span class="d">Sorular, puanlama ve kaynaklar</span></span>
        <span class="end">${icon('chevronRight')}</span>
      </a>
    </div>
    <section class="card">
      <h2 class="card-title">Gizlilik</h2>
      <p class="muted">${student
        ? 'Tek tek cevapların veli hesabıyla paylaşılmaz. Velin yalnızca genel baskı seviyeni, öne çıkan alanları ve öneriyi görür. Notların yalnızca bu cihazda kalır.'
        : 'Öğrencinin tek tek cevapları veli hesabıyla paylaşılmaz. Yalnızca genel baskı seviyesi, öne çıkan alanlar ve öneri gösterilir.'}</p>
      <p class="small muted" style="margin-top:8px">${student ? 'Katılımcı kodun' : 'Katılımcı kodunuz'}: <b>${esc(u.participantCode)}</b> · ${esc(u.email)}</p>
    </section>
    ${p.paired ? '<button class="btn btn-outline btn-block" id="unlink">Eşleşmeyi kaldır</button>' : ''}
    <button class="btn btn-soft btn-block" id="logout">${icon('logout')} Çıkış yap</button>
    ${tabBar(role, current)}`, 'has-tabs');

  main.querySelector('#pairRow').addEventListener('click', () => {
    if (p.paired) toast(`${firstName(p.partnerName)} ile eşleşmiş durumda${student ? 'sın' : 'sınız'}.`);
    else navigate('/eslestir');
  });
  const save = async (body, okMsg) => {
    try {
      const res = await api('/api/settings', { method: 'POST', body });
      state.user = res.user;
      session.save(null, res.user);
      toast(okMsg);
    } catch (ex) {
      toast(ex.message, 'error');
    }
  };
  main.querySelector('#rt').addEventListener('change', (e) => {
    if (e.target.value) save({ reminderTime: e.target.value }, 'Hatırlatma saati kaydedildi.');
  });
  const sw = main.querySelector('#sw');
  sw.addEventListener('click', () => {
    const on = sw.getAttribute('aria-checked') !== 'true';
    sw.setAttribute('aria-checked', String(on));
    save({ remindersOn: on }, on ? 'Hatırlatma açıldı.' : 'Hatırlatma kapatıldı.');
  });
  main.querySelector('#installRow')?.addEventListener('click', () => showInstallSheet({ force: true }));
  main.querySelector('#logout').addEventListener('click', logout);
  drawPushRow(main, ctx, student);
  main.querySelector('#unlink')?.addEventListener('click', async () => {
    const ok = await confirmDialog({
      title: 'Eşleşme kaldırılsın mı?',
      text: student
        ? 'Velin artık günlük değerlendirmelerini göremeyecek. Daha sonra yeni bir kodla tekrar eşleşebilirsin.'
        : 'Çocuğunuzun değerlendirmelerini artık göremeyeceksiniz. Yeni bir kodla tekrar eşleşebilirsiniz.',
      okText: 'Eşleşmeyi kaldır',
      danger: true,
    });
    if (!ok) return;
    try {
      const res = await api('/api/pair/unlink', { method: 'POST' });
      state.pair = res.pair;
      toast('Eşleşme kaldırıldı.');
      navigate(student ? '/eslestir' : '/veli', { replace: true });
    } catch (ex) {
      toast(ex.message, 'error');
    }
  });
}

// ------------------------------------------------------------ hakkında
function viewAbout() {
  setTitle('Nasıl çalışır?');
  const main = mount(`
    ${navBar('Nasıl çalışır?')}
    <div>
      <div class="eyebrow">denge hakkında</div>
      <h1 class="h2" style="font-size:30px">Küçük sorular, daha iyi anlayış.</h1>
      <p class="lead">denge, bir TÜBİTAK 2204-A lise araştırma projesi kapsamında geliştirildi.</p>
    </div>
    <section class="card">
      <h2 class="card-title">1. Öğrenci her gün yaklaşık 1 dakika ayırır</h2>
      <p class="muted">Duygu durumu, sınav, ödev yükü, not kaygısı, kendinden beklenti, aileden algılanan beklenti, uyku ve moral hakkında kısa sorular. Sorular, ergenlerde akademik stresin boyutlarını ele alan araştırmalara (Sun ve ark., 2011) ve stresin kişinin değerlendirmesine bağlı olduğunu söyleyen modele (Lazarus ve Folkman, 1984) dayanır.</p>
    </section>
    <section class="card">
      <h2 class="card-title">2. Puan açık bir formülle hesaplanır</h2>
      <p class="muted">Her cevap 0–1 arasında bir değere çevrilir ve ağırlıklı toplamı 0–100 arası puan verir: 0–29 Düşük, 30–54 Orta, 55–74 Yüksek, 75–100 Çok yüksek. Bugünkü puan, öğrencinin son 14 günlük ortalamasıyla da karşılaştırılır. Puanı yapay zekâ vermez.</p>
    </section>
    <section class="card">
      <h2 class="card-title">3. Veli bilimsel ilkelere dayalı öneri alır</h2>
      <p class="muted">Öneriler özerklik desteği (Ryan ve Deci, 2000), psikolojik kontrolden kaçınma (Soenens ve Vansteenkiste, 2010) ve duygu koçluğu (Gottman ve ark., 1996) ilkelerine dayanan bir öneri havuzundan seçilir. Yapay zekâ açıksa bu öneriler kişiselleştirilir; yapay zekâya öğrencinin cevapları ve kimlik bilgileri gönderilmez.</p>
    </section>
    <section class="card soft">
      <h2 class="card-title">Gizlilik</h2>
      <p>Veli, öğrencinin tek tek cevaplarını görmez. Öğrencinin notları yalnızca kendi cihazında kalır. Araştırma verisi ad ve e-posta olmadan, katılımcı koduyla incelenir.</p>
    </section>
    <section class="card warn">
      <h2 class="card-title">Önemli</h2>
      <p>denge bir teşhis veya tedavi aracı değildir; tıbbi veya psikolojik tavsiye yerine geçmez. Kendini çok kötü hissediyorsan güvendiğin bir yetişkinle veya rehber öğretmeninle konuş.</p>
      ${supportLinks()}
    </section>`);
  return main;
}

// ------------------------------------------------------------ başlangıç
document.addEventListener('click', (e) => {
  const a = e.target.closest('a[data-link]');
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin) return;
  e.preventDefault();
  navigate(url.pathname + url.search, { dir: a.closest('.tabbar') ? 'tab' : 'fwd' });
});
window.addEventListener('popstate', () => { clearTimeout(leaveTimer); leaveTimer = null; navDir = 'back'; leaveThenRender(location.pathname); });
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && session.token &&
      ['/ogrenci', '/veli'].includes(location.pathname)) {
    render();
  }
});

function captureInviteCode() {
  const url = new URL(location.href);
  const kod = (url.searchParams.get('kod') || '').replace(/\D/g, '');
  if (kod.length === 6) ss(PENDING_CODE_KEY, kod);
  if (url.searchParams.has('kod') || url.searchParams.has('kaynak')) {
    url.searchParams.delete('kod');
    url.searchParams.delete('kaynak');
    history.replaceState(null, '', url.pathname + (url.search || ''));
  }
  if (kod.length === 6 && !session.token && url.pathname === '/eslestir') {
    history.replaceState(null, '', '/');
  }
}

function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) return;
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch((e) => console.warn('Service worker kaydedilemedi', e));
  });
}

captureInviteCode();
registerServiceWorker();
render().then(() => {
  if (session.token) syncPush();
  // İlk açılışta (ve aynı cihazda yalnızca bir kez) ana ekrana ekle penceresi
  if (shouldAsk()) setTimeout(() => showInstallSheet(), 600);
});
