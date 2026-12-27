// Ortak arayüz yardımcıları: ikonlar, kaçış, bildirim, diyalog, tarih, gösterge ve grafik.

const P = {
  book: '<path d="M2 5.5C4.5 4 7.5 4 12 6c4.5-2 7.5-2 10-.5V19c-2.5-1.5-5.5-1.5-10 .5-4.5-2-7.5-2-10-.5z"/><path d="M12 6v13.5"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
  sparkle: '<path d="M12 3l1.8 5.4L19 10l-5.2 1.6L12 17l-1.8-5.4L5 10l5.2-1.6z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  home: '<path d="M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
  chart: '<path d="M5 20V10M10 20V4M15 20v-7M20 20v-4"/>',
  sliders: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  chevronLeft: '<path d="M15 5l-7 7 7 7"/>',
  chevronRight: '<path d="M9 5l7 7-7 7"/>',
  heart: '<path d="M12 20s-7-4.4-9-9a4.8 4.8 0 0 1 9-3 4.8 4.8 0 0 1 9 3c-2 4.6-9 9-9 9z"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  chat: '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/>',
  phone: '<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 5a2 2 0 0 1 2-2z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  share: '<path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
  refresh: '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>',
  logout: '<path d="M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4"/><path d="M10 17l-5-5 5-5M5 12h11"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M3 3l18 18"/><path d="M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.6 9.6 0 0 0 4.4-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  leaf: '<path d="M5 19C5 10 11 5 20 4c0 9-5 15-14 15z"/><path d="M5 19l8-8"/>',
  plusSquare: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M12 8v8M8 12h8"/>',
  dots: '<circle cx="12" cy="5" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="12" cy="19" r="1.2"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M5 20h14"/>',
  minus: '<path d="M6 12h12"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z"/>',
  smartphone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
};

export function icon(name, cls = '') {
  const body = P[name] || P.info;
  return `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
}

export function esc(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// --- bildirim (toast)
let toastTimer = null;
export function toast(message, kind = 'info') {
  let el = document.getElementById('toast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'toast';
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
    document.body.appendChild(el);
  }
  el.className = `toast toast-${kind} show`;
  el.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200);
}

// --- onay diyaloğu
export function confirmDialog({ title, text, okText = 'Tamam', cancelText = 'Vazgeç', danger = false }) {
  return new Promise((resolve) => {
    const el = document.createElement('div');
    el.className = 'sheet-backdrop';
    el.setAttribute('role', 'alertdialog');
    el.setAttribute('aria-modal', 'true');
    el.innerHTML = `
      <div class="sheet dialog" tabindex="-1">
        <h2 class="sheet-title">${esc(title)}</h2>
        <p class="sheet-text">${esc(text)}</p>
        <button class="btn ${danger ? 'btn-danger' : 'btn-primary'} btn-block" data-v="1">${esc(okText)}</button>
        <button class="btn btn-ghost btn-block" data-v="0">${esc(cancelText)}</button>
      </div>`;
    document.body.appendChild(el);
    requestAnimationFrame(() => el.classList.add('open'));
    el.querySelector('.sheet').focus();
    const finish = (v) => {
      el.classList.remove('open');
      document.removeEventListener('keydown', onKey);
      setTimeout(() => el.remove(), 220);
      resolve(v);
    };
    const onKey = (e) => { if (e.key === 'Escape') finish(false); };
    document.addEventListener('keydown', onKey);
    el.addEventListener('click', (e) => {
      if (e.target === el) return finish(false);
      const b = e.target.closest('[data-v]');
      if (b) finish(b.dataset.v === '1');
    });
  });
}

// --- tarih
const DAYS = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
const DAYS_SHORT = ['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'];
const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];

export function parseDay(iso) {
  const [y, m, d] = String(iso).split('-').map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}
export function longDate(iso) {
  const d = parseDay(iso);
  return `${DAYS[d.getDay()]}, ${d.getDate()} ${MONTHS[d.getMonth()]}`.toLocaleUpperCase('tr-TR');
}
export function shortDay(iso) {
  return DAYS_SHORT[parseDay(iso).getDay()];
}
export function dayMonth(iso) {
  const d = parseDay(iso);
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
}
export function dayNum(iso) {
  return String(parseDay(iso).getDate());
}

// --- seviyeler
export const LEVELS = {
  dusuk: { label: 'Düşük', cls: 'lv-dusuk' },
  orta: { label: 'Orta', cls: 'lv-orta' },
  yuksek: { label: 'Yüksek', cls: 'lv-yuksek' },
  cok_yuksek: { label: 'Çok yüksek', cls: 'lv-cok' },
};

export function levelChip(level) {
  const l = LEVELS[level] || LEVELS.orta;
  return `<span class="chip ${l.cls}"><span class="dot"></span>${l.label}</span>`;
}

// --- yarım daire gösterge
function polar(cx, cy, r, deg) {
  const rad = (Math.PI / 180) * deg;
  return [cx + r * Math.cos(rad), cy - r * Math.sin(rad)];
}
function arc(cx, cy, r, fromScore, toScore) {
  const a1 = 180 - (fromScore / 100) * 180;
  const a2 = 180 - (toScore / 100) * 180;
  const [x1, y1] = polar(cx, cy, r, a1);
  const [x2, y2] = polar(cx, cy, r, a2);
  return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
}
export function gauge(score) {
  const s = Math.max(0, Math.min(100, Number(score) || 0));
  const cx = 110, cy = 104, r = 84;
  const segs = [
    [0, 29, 'var(--lv-dusuk)'],
    [31, 54, 'var(--lv-orta)'],
    [56, 74, 'var(--lv-yuksek)'],
    [76, 100, 'var(--lv-cok)'],
  ];
  return `<svg class="gauge" viewBox="0 0 220 120" role="img" aria-label="Baskı puanı 100 üzerinden ${s}">
    ${segs.map(([a, b, c]) => `<path d="${arc(cx, cy, r, a, b)}" stroke="${c}" stroke-width="16" fill="none" stroke-linecap="round"/>`).join('')}
    <g class="needle" style="--a:${(s * 1.8).toFixed(1)}deg"><line x1="${cx}" y1="${cy}" x2="${(cx - (r - 22)).toFixed(2)}" y2="${cy}" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/></g>
    <circle cx="${cx}" cy="${cy}" r="9" fill="var(--ink)"/>
  </svg>`;
}

// --- geçmiş grafiği
export function historyChart(items) {
  const n = items.length;
  const many = n > 10;
  const bars = items.map((it, i) => {
    const lv = it.level ? LEVELS[it.level] : null;
    const h = it.score == null ? 0 : Math.max(8, it.score);
    const label = many ? (i % 5 === 0 || i === n - 1 ? dayNum(it.day) : '') : dayNum(it.day);
    const title = it.score == null
      ? `${dayMonth(it.day)}: değerlendirme yok`
      : `${dayMonth(it.day)}: ${lv ? lv.label : ''} (${it.score}/100)`;
    return `<div class="bar-col" title="${esc(title)}">
      <div class="bar-track">${it.score == null
        ? '<div class="bar-empty"></div>'
        : `<div class="bar ${lv ? lv.cls : ''}" style="height:${h}%;animation-delay:${Math.round(i * (many ? 18 : 60))}ms"></div>`}</div>
      <div class="bar-label">${label}</div>
    </div>`;
  }).join('');
  const sr = items
    .map((it) => `${dayMonth(it.day)}: ${it.score == null ? 'değerlendirme yok' : (LEVELS[it.level]?.label || '') + ', ' + it.score}`)
    .join('; ');
  return `<div class="chart ${many ? 'chart-many' : ''}" role="img" aria-label="${esc(sr)}">${bars}</div>
    <div class="legend">
      <span class="chip lv-dusuk"><span class="dot"></span>Düşük</span>
      <span class="chip lv-orta"><span class="dot"></span>Orta</span>
      <span class="chip lv-yuksek"><span class="dot"></span>Yüksek</span>
      <span class="chip lv-cok"><span class="dot"></span>Çok yüksek</span>
    </div>
    <p class="small muted">Kısa gri çizgi: o gün değerlendirme yapılmadı.</p>`;
}
