/* FotoTakip istemcisi. Derleme adımı yok; tarayıcı bu dosyayı doğrudan çalıştırır. */
(() => {
'use strict';

/* ---------- yardımcılar ---------- */
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad = n => String(n).padStart(2, '0');
const dayStr = t => `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
const todayStr = () => dayStr(new Date());
let MONTHS;
const fmtDate = s => I18N.date(s, { day: 'numeric', month: 'short' });
const fmtTime = iso => iso ? new Date(iso).toLocaleString(I18N.locale,
  { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';
const coord = n => n.toLocaleString(I18N.locale, { minimumFractionDigits: 5, maximumFractionDigits: 5 });
const fmtGps = p => p && p.lat != null ? `${coord(p.lat)}° · ${coord(p.lng)}°` : I18N.t("Konum yok");
let GPS_SRC;
const daysBetween = (a, b) => Math.round((new Date(b + 'T00:00') - new Date(a + 'T00:00')) / 864e5);
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch {} } };

let STATUSES;
const ST_ICON = {
  open: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
  progress: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6 1.5A4.5 4.5 0 0 1 6 10.5Z" fill="currentColor"/></svg>',
  hold: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M4.6 4v4m2.8-4v4" stroke="currentColor" stroke-width="1.2"/></svg>',
  review: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="6" cy="6" r="1.6" fill="currentColor"/></svg>',
  done: '<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="currentColor"/><path d="M3.6 6.2l1.6 1.6 3.2-3.4" stroke="var(--surface)" stroke-width="1.5" fill="none"/></svg>'
};
let TYPES;
const TYPE_IC = { before: 'image', progress: 'clock', after: 'check', issue: 'alert' };
/* Simge seti: 24x24, çizgi. Yeni simge eklerken yalnızca yol (path) verisi yazılır. */
const P = {
  board: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="10" rx="1.5"/><rect x="17" y="4" width="4" height="13" rx="1.5"/>',
  gallery: '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/>',
  bell: '<path d="M4 17h16l-2-3V9a6 6 0 0 0-12 0v5zM10 20a2 2 0 0 0 4 0"/>',
  camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  map: '<path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/>',
  pin: '<path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c1-3.5 3.5-5 6.5-5s5.5 1.5 6.5 5"/><circle cx="17" cy="9" r="2.8"/><path d="M16 14.2c2.6 0 4.6 1.3 5.5 4.3"/>',
  shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  crown: '<path d="M3 8l4.5 4L12 5l4.5 7L21 8l-2 11H5z"/>',
  flag: '<path d="M5 21V4h11l-2 4 2 4H5"/>',
  wrench: '<path d="M15 4a5 5 0 0 0-4.6 6.9L4 17.3V20h2.7l6.4-6.4A5 5 0 0 0 20 9l-3 3-3-1-1-3z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  list: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  building: '<rect x="4" y="3" width="12" height="18" rx="1"/><path d="M16 9h4v12h-4M8 7h4M8 11h4M8 15h4"/>',
  phone: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
  logout: '<path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9"/>',
  palette: '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5 1-2 2.5-2H18a3 3 0 0 0 3-3c0-4.6-4-8.5-9-8.5z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10" cy="7" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  cloudoff: '<path d="M3 3l18 18M7 18h10a4 4 0 0 0 1.7-7.6A6 6 0 0 0 8.4 7.6M5 10.5A4 4 0 0 0 7 18"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
  download: '<path d="M12 4v12M7 11l5 5 5-5M4 20h16"/>',
  report: '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h7M9 16h5"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  chevron: '<path d="M9 6l6 6-6 6"/>',
  chevl: '<path d="M15 6l-6 6 6 6"/>',
  pen: '<path d="M4 20l4-1L19 8l-3-3L5 16z"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  chat: '<path d="M4 5h16v11H9l-5 4z"/>',
  checklist: '<path d="M10 6h10M10 12h10M10 18h10M3.5 6l1.5 1.5L7.5 5M3.5 12l1.5 1.5 2.5-2.5M3.5 18l1.5 1.5 2.5-2.5"/>',
  sign: '<path d="M3 17c3 0 4-8 6-8s0 8 3 8 3-4 5-4 2 3 4 3M3 21h18"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v4M12 17.5v.01"/>',
  target: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2.5"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
  nav: '<path d="M3 11l18-8-8 18-2-8z"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.8"/><path d="M21 16l-5-5-9 9"/>',
  sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
  swap: '<path d="M7 7h13M16 3l4 4-4 4M17 17H4M8 13l-4 4 4 4"/>',
  archive: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v11h14V9M10 13h4"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M15 8l2 2"/>',
  bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  drop: '<path d="M12 3s7 7.5 7 12a7 7 0 0 1-14 0c0-4.5 7-12 7-12z"/>',
  snow: '<path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7M9 4l3 2 3-2M9 20l3-2 3 2"/>',
  brush: '<path d="M14 4l6 6-7 7-6-6zM7 11l-3 3c-1 1-1 4-1 6 2 0 5 0 6-1l3-3"/>',
  brick: '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M3 10h18M3 15h18M9 5v5M15 10v5M9 15v4"/>',
  wifi: '<path d="M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M12 19.5v.01"/>',
  flame: '<path d="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-3 2-4 2-7 2 1 3 3 3 3"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"/>',
  cctv: '<path d="M3 7l14 4-2 4L3 11zM15 13l2 4h4M6 12v5H3"/>',
  leaf: '<path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15M5 19l7-7"/>'
};
const ic = (n, c = '') => `<svg class="i ${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || P.wrench}</svg>`;
const IC = { camera: ic('camera'), target: ic('target'), plus: ic('plus') };

/* ---------- arka plan: mesleğe göre desen ya da kişisel fotoğraf ----------
   Desen, paletin simgelerinden çizilen 280px'lik bir SVG karosudur (veri URL'si; ağ gerektirmez). */
const PAT_POS = [[34, 38, -12, 1.5], [150, 22, 8, 1.1], [236, 70, -6, 1.3], [92, 112, 14, 1.0], [196, 150, -16, 1.6], [26, 186, 6, 1.2], [128, 214, -4, 1.4], [238, 246, 12, 1.0], [70, 262, -18, .9]];
const patCache = new Map();
function patternUrl(pal, color, lead) {
  const key = `${pal.id}|${color}|${lead || ''}`;
  if (patCache.has(key)) return patCache.get(key);
  const icons = lead ? [lead, ...pal.icons.filter(i => i !== lead)] : pal.icons;
  const g = PAT_POS.map(([x, y, r, k], n) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${k}) translate(-12 -12)">${P[icons[n % icons.length]] || P.wrench}</g>`).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="280" height="280" viewBox="0 0 280 280"><g fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${g}</g></svg>`;
  const url = `url('data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, '%27')}')`;  // tek tırnak: style="…" içinde kullanılır
  patCache.set(key, url);
  return url;
}
/* Mesleğe göre arka plan: kişinin ilk yeteneğinin simgesi hangi paletteyse o; renk yeteneğin rengi. */
function professionBg(u = S.me) {
  for (const sid of u.skills || []) {
    const k = skill(sid), p = k && ICON_PAL[k.icon];
    if (p) return { kind: 'pal', pal: p, color: k.color, lead: k.icon, label: k.name, auto: true };
  }
  const p = palById(u.role === 'field' ? 'mekanik' : 'ofis') || PALS[0];
  return { kind: 'pal', pal: p, color: p.color, label: ROLE[u.role], auto: true };
}
/* Sahibin kuralları + kişinin seçimi → etkin arka plan. */
function bgOf(choice = S.me.bg || '') {
  const st = S.settings;
  if (st.bg_enabled === false) return { kind: 'none' };
  if (st.bg_choice === false) choice = '';
  if (choice === 'none') return { kind: 'none' };
  if (choice.startsWith('photo:') && st.bg_upload !== false) return { kind: 'photo', url: `/files/bg/${S.me.id}?v=${choice.slice(6)}` };
  const p = choice.startsWith('pal:') && palById(choice.slice(4));
  if (p) return { kind: 'pal', pal: p, color: p.color, label: I18N.t(p.name) };
  return professionBg();
}
const bgStyle = b => b.kind === 'pal' ? `--bg-pat:${patternUrl(b.pal, b.color, b.lead)};--bg-tint:${b.color}` : b.kind === 'photo' ? `--bg-photo:url('${b.url}')` : '';
let bgKey = '';
function applyBackdrop() {
  const el = document.getElementById('backdrop');
  if (!el || !S.me) return;
  const b = bgOf(), key = JSON.stringify([b.kind, b.pal?.id, b.color, b.lead, b.url]);
  if (key === bgKey) return;
  bgKey = key;
  el.className = `backdrop bgfill ${b.kind}`;
  el.setAttribute('style', bgStyle(b));
  document.documentElement.style.setProperty('--bg-tint', b.color || 'var(--accent)');
}
/* Simge paletleri: web/palettes.json (sunucu da aynı dosyayla doğrular). Yüklenemezse çekirdek simgelerle devam edilir. */
let PALS = [{ id: 'genel', name: "Genel", color: '#64748B', icons: ['bolt', 'drop', 'snow', 'brush', 'brick', 'wifi', 'wrench', 'flame', 'sun', 'key', 'cctv', 'leaf'] }];
let SKILL_ICONS = PALS[0].icons.slice();
const ICON_PAL = {};
const palById = id => PALS.find(p => p.id === id);
async function loadPalettes() {
  try {
    const r = await fetch('/palettes.json', { credentials: 'same-origin' });
    if (!r.ok) return;
    const d = await r.json();
    PALS = d.palettes.map(p => {
      for (const [k, v] of Object.entries(p.icons)) if (v && !P[k]) P[k] = v;
      return { id: p.id, name: p.name, color: p.color, icons: Object.keys(p.icons) };
    });
    SKILL_ICONS = PALS.flatMap(p => p.icons);
  } catch {}
  for (const p of PALS) for (const i of p.icons) ICON_PAL[i] = p;
}
const SKILL_COLORS = ['#D97706', '#CA8A04', '#DC2626', '#E11D48', '#C026D3', '#7C3AED', '#4F46E5', '#0284C7', '#0891B2', '#0EA5E9', '#16A34A', '#B45309', '#475569', '#334155'];
let ROLE;
const ROLE_IC = { owner: 'crown', manager: 'shield', lead: 'flag', field: 'wrench' };
let STYLES;
const HUES = ['#0B6E99', '#1E7F4F', '#B76E00', '#6A4CC2', '#C23B22', '#0891B2', '#9D174D', '#4D7C0F'];
const hue = id => HUES[[...String(id)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % HUES.length];
const initials = s => (String(s || '?').trim().split(/\s+/).filter(Boolean).map(w => w[0]).join('').slice(0, 2) || '?').toLocaleUpperCase(I18N.lang);

/* ---------- durum ---------- */
const now0 = new Date();
const S = {
  me: null, users: [], projects: [], allProjects: [], locations: [], skills: [], tasks: [], photos: {},
  holdReasons: {}, templates: [], settings: { auto_rule: true }, needsSetup: false, loaded: false,
  view: 'board', boardMode: 'kanban', mcol: 'progress', quick: '', project: 'all', q: '', searchIds: null,
  open: null, active: null, annot: false, draftPin: null, galType: 'all', mapPick: null, repProj: null,
  cal: { y: now0.getFullYear(), m: now0.getMonth() }, theme: store.get('ft-style') || 'auto',
  cam: { target: 'new', project: null, type: 'before' }, pending: [], addType: 'progress',
  mapLayers: { photos: true, openOnly: false }, mapQ: '', mapMode: null, mapDetail: false, pickPoint: null, pickAddr: undefined, panelMin: false, here: null,
  admTab: 'customers', admQ: '', admArch: false, modal: null, trade: newCommercialState(),
  queueCount: 0, forceOffline: store.get('ft-force-offline') === '1', online: navigator.onLine, flushing: false
};

const user = id => S.users.find(u => u.id === id);
const nameOf = id => id === 'sys' ? I18N.t("Sistem") : user(id)?.name ?? '—';
const proj = id => S.allProjects.find(p => p.id === id);
const locationsOf = pid => S.locations.filter(l => l.project_id === pid);
const task = id => S.tasks.find(t => t.id === id);
const subtasks = id => S.childTasks?.get(id) || [];
const holdLabel = t => [I18N.t(S.holdReasons[t.hold_reason] || t.hold_reason), t.hold_note].filter(Boolean).join(' · ');
const skill = id => S.skills.find(s => s.id === id);
const thumb = pid => `/files/${pid}?s=t`;
const full = pid => `/files/${pid}`;
const can = k => !!S.me?.perms?.[k];
const right = action => can('owner') || !!S.settings.task_rights?.[S.me.role]?.[action];
const isMgr = () => can('admin');
const isLead = () => S.me?.role === 'lead';
const canDispatch = () => isMgr() || isLead();          // atama, onay, yetenek belirleme
const canCust = () => can('customers');
const isPool = t => !t.assignee_id;
const mine = t => canDispatch() || t.assignee_id === S.me.id;  // işi değiştirebilir mi
const canManageUser = u => u.id !== S.me.id && (S.me.role === 'owner' || (S.me.role === 'manager' && ['lead', 'field'].includes(u.role)));
const assignable = () => S.users.filter(u => u.active !== false && (isMgr() || u.id === S.me.id || u.lead_id === S.me.id));
const stName = id => STATUSES.find(s => s.id === id).name;
const stPill = id => `<span class="st ${id}">${ST_ICON[id]}${stName(id)}</span>`;
const skillChip = (id, cls = '') => { const k = skill(id); return k ? `<span class="skill ${cls}" style="--c:${k.color}" title="${esc(k.name)}" role="img" aria-label="${esc(k.name)}">${ic(k.icon)}</span>` : ''; };
const roleBadge = r => `<span class="role ${r}">${ic(ROLE_IC[r], 'xs')}${ROLE[r]}</span>`;
const empty = (i, text, extra = '') => `<div class="empty">${ic(i)}<b>${text}</b>${extra}</div>`;
const coverPid = t => t.photos.length ? t.photos[t.photos.length - 1].pid : null;
const firstOf = (t, type) => t.photos.find(p => p.type === type);
const lastOf = (t, type) => [...t.photos].reverse().find(p => p.type === type);
const annCount = t => t.photos.reduce((n, p) => n + (S.photos[p.pid]?.annotations.length ?? 0), 0);
const isLate = t => t.status !== 'done' && t.due < todayStr();
const dueLabel = t => {
  if (t.status === 'done') return fmtDate(t.due);
  const d = daysBetween(todayStr(), t.due);
  if (d === 0) return I18N.t("Bugün");
  if (d < 0) return I18N.t("{n} gün gecikti", { n: -d });
  if (d === 1) return I18N.t("Yarın");
  return fmtDate(t.due);
};
const dueCls = t => t.status === 'done' ? '' : isLate(t) ? 'late' : t.due === todayStr() ? 'today' : '';
const av = id => { const u = user(id); return u ? `<span class="avatar" title="${esc(u.name)}">${esc(u.short)}</span>` : `<span class="avatar none" title="${esc(I18N.t("Atanmamış"))}">?</span>`; };
const offline = () => S.forceOffline || !navigator.onLine;
const visibleTasks = () => S.tasks.filter(t => (S.project === 'all' || t.project_id === S.project) && (!S.searchIds || S.searchIds.has(t.id)));
let SCORE_LABELS;
const scoreText = score => score.toLocaleString(I18N.locale, { maximumFractionDigits: 2 }) + ' / 5';
const taskSite = (t, p = proj(t.project_id)) => [p?.client || p?.short, t.location_name].filter(Boolean).join(' · ');

function locationTree(locations, excluded) {
  const children = new Map();
  for (const l of [...locations].sort((a, b) => a.name.localeCompare(b.name, I18N.lang))) {
    if (l.id === excluded) continue;
    if (!children.has(l.parent_id)) children.set(l.parent_id, []);
    children.get(l.parent_id).push(l);
  }
  const rows = [], pending = (children.get(null) || []).map(l => [l, 0]).reverse();
  while (pending.length) {
    const [l, depth] = pending.pop();
    rows.push([l, depth]);
    for (const child of [...(children.get(l.id) || [])].reverse()) pending.push([child, depth + 1]);
  }
  return rows;
}

function locationOptions(locations, selected, emptyLabel = I18N.t("Belirtilmedi"), excluded = null) {
  return `<option value="">${emptyLabel}</option>` + locationTree(locations, excluded).map(([l, depth]) =>
    `<option value="${esc(l.id)}"${l.id === selected ? ' selected' : ''}>${'— '.repeat(Math.min(depth, 6))}${esc(l.name)} · ${I18N.t(l.kind)}</option>`).join('');
}

function jobLocationSelect(pid, selected, action, id) {
  const locations = locationsOf(pid);
  return `<label class="field" ${locations.length ? '' : 'hidden'}><span>${ic('pin', 'xs')}${I18N.t("Lokasyon")}</span>
    <select id="${id}" class="select" data-change="${action}">${locationOptions(locations, selected)}</select></label>`;
}

/* ---------- ağ ---------- */
class ApiErr extends Error { constructor(msg, status, code) { super(msg); this.status = status; this.code = code; } }
class NetErr extends Error {}
async function api(method, path, body) {
  const init = { method, headers: {}, credentials: 'same-origin' };
  if (body instanceof Blob) { init.body = body; init.headers['Content-Type'] = body.type || 'application/octet-stream'; }
  else if (body !== undefined) { init.body = JSON.stringify(body); init.headers['Content-Type'] = 'application/json'; }
  let r;
  try { r = await fetch(path, init); } catch (e) { throw new NetErr(I18N.t("Sunucuya ulaşılamıyor")); }
  let data = null;
  try { data = await r.json(); } catch {}
  if (!r.ok) throw new ApiErr(I18N.error(data?.error, I18N.t("Sunucu hatası ({value})", { value: r.status })), r.status, data?.error?.code);
  return data;
}
function fail(e) {
  if (e instanceof NetErr) toast(I18N.t("Sunucuya ulaşılamıyor. Telefonda FotoTakip açık mı, bağlantın var mı?"));
  else if (e?.status === 401) { showLogin(); }
  else toast(esc(e?.message || String(e)));
}
async function run(fn, ok) {
  try {
    const r = await fn();
    const msg = typeof ok === 'function' ? ok(r) : ok;
    if (msg) toast(msg);
    await reload();
    return r;
  } catch (e) {
    fail(e);
    if (!(e instanceof NetErr)) reload().catch(() => {});
    return null;
  }
}

let authEpoch = 0;
async function reload(fresh = false) {
  const epoch = authEpoch;
  const d = await api('GET', fresh ? '/api/bootstrap?fresh=1' : '/api/bootstrap');
  if (epoch !== authEpoch) return;
  if (S.me?.id !== d.me.id || !d.settings.commercial_enabled || S.me?.role !== d.me.role) {
    S.trade = newCommercialState();
    if (S.modal?.kind.startsWith('commercial')) { S.modal = null; renderModal(); }
    if (S.view === 'stock' && !d.settings.commercial_enabled) S.view = 'profile';
    const balance = $('#customer-balance');
    if (balance && (!d.settings.commercial_enabled || !d.me.perms.admin)) balance.hidden = true;
  }
  if (S.me?.id !== d.me.id) { S.integ = null; S.modal = null; renderModal(); mailbox = null; S.filters=null; S.reports=null; S.mailTab = 'inbox'; S.reportTask = null; S.generatedReport = null; S.printedDocument = null; S.reportMode = null; S.reportFilters = null; S.reportSchedule = null; S.trash = null; S.audit = null; S.lowRatings = null; S.lowRatingsError = ''; }
  Object.assign(S, { me: d.me, users: d.users, allProjects: d.projects, projects: d.projects.filter(p => !p.archived), skills: d.skills || [],
    tasks: d.tasks, photos: d.photos, locations: d.locations || [], settings: d.settings, loaded: true,
    holdReasons: d.hold_reasons || {}, templates: d.task_templates || [] });
  S.childTasks = new Map();
  for (const t of d.tasks) {
    if (!t.parent_id) continue;
    if (!S.childTasks.has(t.parent_id)) S.childTasks.set(t.parent_id, []);
    S.childTasks.get(t.parent_id).push(t);
  }
  syncMail();
  if (d.me.theme && d.me.theme !== S.theme) { S.theme = d.me.theme; store.set('ft-style', S.theme); applyTheme(); }
  if (!S.cam.project || !proj(S.cam.project)) S.cam.project = S.projects[0]?.id ?? null;
  if (!locationsOf(S.cam.project).some(l => l.id === S.cam.location)) S.cam.location = null;
  if (!S.mapPick || !proj(S.mapPick)) S.mapPick = S.projects[0]?.id ?? null;
  if (!S.repProj || !proj(S.repProj)) S.repProj = S.projects[0]?.id ?? null;
  if (S.open && !task(S.open)) S.open = null;
  render();
  if (S.view === 'admin' && S.admTab === 'system') { if (S.trash) loadTrash(); if (S.audit) loadAudit(); }
  if (S.view === 'admin' && S.admTab === 'satisfaction') loadLowRatings();
  if (commercialVisible()) loadCommercial();
}
let reloadTimer = null;
const reloadSoon = () => { clearTimeout(reloadTimer); reloadTimer = setTimeout(() => reload().catch(() => {}), 350); };

/* ---------- çevrimdışı kuyruk (IndexedDB) ---------- */
const Q = {
  _db: null,
  open() {
    return this._db ??= new Promise((res, rej) => {
      const r = indexedDB.open('fototakip', 1);
      r.onupgradeneeded = () => r.result.createObjectStore('queue', { keyPath: 'id', autoIncrement: true });
      r.onsuccess = () => res(r.result);
      r.onerror = () => rej(r.error);
    });
  },
  async op(mode, fn) {
    const db = await this.open();
    return new Promise((res, rej) => {
      const tx = db.transaction('queue', mode);
      const req = fn(tx.objectStore('queue'));
      tx.oncomplete = () => res(req?.result);
      tx.onerror = () => rej(tx.error);
    });
  },
  add(item) { return this.op('readwrite', s => s.add(item)); },
  all() { return this.op('readonly', s => s.getAll()); },
  del(id) { return this.op('readwrite', s => s.delete(id)); },
  put(item) { return this.op('readwrite', s => s.put(item)); },
  async mine() {
    const items = await this.all();
    return items.filter(it => S.me && it.params.account === S.me.id);
  }
};
async function refreshQueueCount() { try { S.queueCount = (await Q.mine()).length; } catch { S.queueCount = 0; } renderHeader(); renderDock(); }

/* Bir grup fotoğrafı sırayla yükler. İlk fotoğraf gerekirse işi oluşturur. */
async function uploadGroup(files, params) {
  let taskId = params.task_id || null;
  const results = [];
  for (let i = 0; i < files.length; i++) {
    const qp = new URLSearchParams({ type: params.type, account: params.account });
    if (taskId) qp.set('task_id', taskId);
    else {
      qp.set('new_task', '1');
      qp.set('project_id', params.project_id);
      if (params.title) qp.set('title', params.title);
      if (params.location_id) qp.set('location_id', params.location_id);
    }
    if (params.lat != null) { qp.set('lat', params.lat); qp.set('lng', params.lng); if (params.acc != null) qp.set('acc', params.acc); }
    try {
      const r = await api('POST', '/api/photos?' + qp, files[i]);
      taskId = r.task_id;
      results.push(r);
    } catch (e) {
      if (e instanceof Error) { e.rest = files.slice(i); e.taskId = taskId; e.results = results; }
      throw e;
    }
  }
  return results;
}
async function enqueue(files, params) {
  await Q.add({ files, params, at: new Date().toISOString() });
  await refreshQueueCount();
}
async function flushQueue() {
  if (S.flushing || offline() || !S.me) return;
  S.flushing = true;
  let items;
  try { items = await Q.mine(); } catch { S.flushing = false; return; }
  let sent = 0;
  try {
    for (const it of items) {
      if (it.params.account !== S.me?.id) break;
      try {
        await uploadGroup(it.files, it.params);
        await Q.del(it.id); sent++;
      } catch (e) {
        if (e.results?.length) await Q.put({ ...it, files: e.rest, params: { ...it.params, task_id: e.taskId } });
        if (e.status === 401) { showLogin(); break; }
        if (e instanceof NetErr || e.code === 'account_changed') break;
        toast(I18N.t("Gönderim kuyrukta tutuldu · {value}", { value: esc(e.message) }));
      }
    }
  } finally { S.flushing = false; }
  await refreshQueueCount();
  if (sent) { toast(`${I18N.t("Kuyruktan")} <b>${I18N.t("{value} gönderim", { value: sent })}</b> ${I18N.t("yüklendi")}`); reload().catch(() => {}); }
}

/* ---------- konum ---------- */
let lastPos = null;
function deviceGps() {
  if (!window.isSecureContext || !navigator.geolocation) return Promise.resolve(null);
  if (lastPos && Date.now() - lastPos.t < 120000) return Promise.resolve(lastPos);
  return new Promise(res => {
    const done = v => { if (v) lastPos = v; res(v); };
    const timer = setTimeout(() => done(null), 8000);
    navigator.geolocation.getCurrentPosition(
      p => { clearTimeout(timer); done({ lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6), acc: Math.round(p.coords.accuracy), t: Date.now() }); },
      () => { clearTimeout(timer); done(null); },
      { enableHighAccuracy: true, timeout: 7500, maximumAge: 60000 });
  });
}

/* ---------- bildirimler ---------- */
function toast(html) {
  const el = document.createElement('div');
  el.className = 'toast'; el.innerHTML = html;
  if (el.querySelector('.toast-act')) { el.classList.add('has-act'); el.setAttribute('role', 'status'); }
  const box = $('#toasts'); box.append(el);
  while (box.children.length > 3) box.firstElementChild.remove();
  setTimeout(() => el.remove(), el.classList.contains('has-act') ? 8000 : 4200);
}

/* ---------- giriş ---------- */
function loginHeader(title) {
  return `<header class="welcome">
    <h1><span class="mark">${ic('camera')}</span>FotoTakip</h1>
    <svg viewBox="0 0 400 112" aria-hidden="true" fill="currentColor">
      <circle cx="305" cy="39" r="23" opacity=".32"/>
      <path opacity=".2" d="M0 75 58 45 130 82 214 48 250 70 355 38 400 61V112H0Z"/>
      <path opacity=".56" d="M0 80h34V57h36v23h16V35h42v58h28V71h72v19h43V58h37v25h34V67h58v45H0Z"/>
      <path d="M0 97h54V81h42v16h46V60h22v-9h35v46h14V29h43v68h38V84h32v11h74v17H0Z"/>
      <path stroke="var(--surface)" opacity=".8" stroke-width="5" stroke-dasharray="6 6" d="M221 40h29M221 52h29M221 64h29M221 76h29M170 62h23M170 74h23M170 86h23M94 45h28M94 57h28M94 69h28"/>
    </svg>
  </header><h2>${title}</h2>`;
}
function showSetup(msg = '') {
  S.me = null; S.loaded = false;
  $('#app').hidden = true; $('#sheet').hidden = true;
  const box = $('#login'); box.hidden = false;
  box.innerHTML = `<form id="setup-form" autocomplete="off">
    ${loginHeader(I18N.t("İlk kurulum"))}
    ${window.FotoPrint ? `<a class="btn" href="/import-backup">${I18N.t("Drive veya telefondan yedek yükle")}</a>` : ''}
    <p class="hint">${I18N.t("Kurulum kodu Termux ekranında yazıyor (ya da:")} <code>cat ~/fototakip-data/kurulum-kodu.txt</code>).</p>
    <label class="field"><span>${I18N.t("Kurulum kodu")}</span><input id="su-code" class="input" autocapitalize="characters" placeholder="ABCD-1234" required></label>
    <label class="field"><span>${I18N.t("Adın")}</span><input id="su-name" class="input" autocomplete="name" required maxlength="80"></label>
    <label class="field"><span>${I18N.t("Kullanıcı adı")}</span><input id="su-user" class="input" autocomplete="username" autocapitalize="none" pattern="[a-z0-9._\\-]{3,32}" placeholder="${esc(I18N.t("küçük harf, rakam, nokta, tire"))}" required></label>
    <label class="field"><span>${I18N.t("Parola")}</span><input id="su-pass" class="input" type="password" autocomplete="new-password" minlength="8" required></label>
    <label class="field"><span>${I18N.t("Parola (tekrar)")}</span><input id="su-pass2" class="input" type="password" autocomplete="new-password" minlength="8" required></label>
    <p class="err" id="lg-err" role="alert">${esc(msg)}</p>
    <button class="btn primary" type="submit">${ic('check', 's')}${I18N.t("Hesabı oluştur")}</button>
  </form>`;
  $('#su-code').focus();
}
async function enterWorkspace(fresh = true) {
  const epoch = authEpoch;
  await reload(fresh);
  if (epoch !== authEpoch || !S.me || !S.loaded) return false;
  $('#login').hidden = true;
  $('#app').hidden = false;
  measureChrome();
  return true;
}
async function doSetup() {
  const err = $('#lg-err');
  if ($('#su-pass').value !== $('#su-pass2').value) { err.textContent = I18N.t("Parolalar aynı değil."); return; }
  try {
    await api('POST', '/api/setup', { code: $('#su-code').value, name: $('#su-name').value.trim(), username: $('#su-user').value.trim().toLowerCase(), password: $('#su-pass').value });
    S.needsSetup = false;
    Object.assign(S, { view: 'board', open: null, project: 'all', q: '', searchIds: null, mcol: 'progress', quick: '', pending: [] });
    if (!await enterWorkspace()) return;
    startEvents();
    toast(`${I18N.t("Hoş geldin. İlk müşterini ve ekibini")} <b>${I18N.t("Yönetim")}</b> ${I18N.t("bölümünden ekle.")}`);
  } catch (e) {
    if (!S.needsSetup || e?.code === 'already_setup') { S.needsSetup = false; showLogin(e.message); return; }
    err.textContent = e instanceof NetErr ? I18N.t("Sunucuya ulaşılamıyor.") : e.message;
  }
}
function showLogin(msg = '') {
  authEpoch++; es?.close(); es = null; clearTimeout(reloadTimer);
  S.modal = null; renderModal(); S.integ = null; mailbox = null; mailSeq++;
  S.queueCount = 0;
  S.pending.forEach(p => URL.revokeObjectURL(p.url));
  S.pending = [];
  S.cam = {target:'new', project:null, type:'before'};
  S.addType = 'progress';
  S.filtersOpen = false; S.workOpen = false; S.mapQ = ''; S.admQ = '';
  if (M.el) destroyMap();
  for (const id of ['main','sheet','hdr','dock','toasts']) document.getElementById(id).replaceChildren();
  document.querySelectorAll('dialog[open]').forEach(d => d.close());
  navigator.serviceWorker?.controller?.postMessage('clear-private');
  if (S.needsSetup) return showSetup(msg);
  S.me = null; S.loaded = false;
  $('#app').hidden = true; $('#sheet').hidden = true;
  const box = $('#login'); box.hidden = false;
  box.innerHTML = `<form id="login-form" autocomplete="on">
    ${loginHeader(I18N.t("Hesabına giriş yap"))}
    <label class="field"><span>${I18N.t("Kullanıcı adı")}</span><input id="lg-user" class="input" name="username" autocomplete="username" autocapitalize="none" required></label>
    <div class="field"><label for="lg-pass">${I18N.t("Parola")}</label><div class="password-row"><input id="lg-pass" class="input" type="password" name="password" autocomplete="current-password" required>
      <button type="button" aria-controls="lg-pass" id="toggle-pass">${I18N.t("Göster")}</button></div></div>
    <p class="err" id="lg-err" role="alert">${esc(msg)}</p>
    <button class="btn primary" type="submit">${ic('arrow', 's')}${I18N.t("Giriş yap")}</button>
  </form>`;
  $('#toggle-pass').onclick = e => {
    const input = $('#lg-pass'), show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    e.currentTarget.textContent = show ? I18N.t("Gizle") : I18N.t("Göster");
  };
  const sharedUser = new URLSearchParams(location.hash.slice(1)).get('user');
  if (sharedUser && /^[a-z0-9._-]{3,32}$/.test(sharedUser)) {
    $('#lg-user').value = sharedUser;
    history.replaceState(null, '', location.pathname);
    $('#lg-pass').focus();
  } else $('#lg-user').focus();
}
async function doLogin(username, password) {
  try {
    await api('POST', '/api/login', { username, password });
    Object.assign(S, { view: 'board', open: null, project: 'all', q: '', searchIds: null, mcol: 'progress', quick: '', pending: [] });
    if (!await enterWorkspace()) return;
    startEvents(); refreshQueueCount();
    flushQueue();
  } catch (e) {
    const el = $('#lg-err');
    if (el) el.textContent = e instanceof NetErr ? I18N.t("Sunucuya ulaşılamıyor.") : e.message;
  }
}

/* ---------- canlı güncelleme ---------- */
let es = null;
function startEvents() {
  if (es || !window.EventSource) return;
  es = new EventSource('/api/events');
  es.addEventListener('revoked', () => showLogin(I18N.t("Oturumun kapatıldı.")));
  es.onmessage = ev => {
    try { const d = JSON.parse(ev.data); if (d.by !== S.me?.id) reloadSoon(); } catch {}
  };
  es.onerror = () => { /* tarayıcı kendisi yeniden bağlanır */ };
}

/* ---------- başlık ve menü ---------- */
let availability;
let mailbox = null, mailSeq = 0;
const dateTime = time => new Date(time).toLocaleString(I18N.locale, {dateStyle:'medium',timeStyle:'short'});
const unread = () => mailbox?.inbox.filter(n => !n.opened || (n.require_ack && !n.confirmed)).length || 0;

async function syncMail() {
  if (!S.me || offline()) return;
  const uid = S.me.id, seq = ++mailSeq;
  try {
    const data = await api('GET','/api/notices');
    if (seq !== mailSeq || S.me?.id !== uid) return;
    if (JSON.stringify(mailbox) === JSON.stringify(data)) return;
    mailbox = data;
    renderHeader();
    if (S.view === 'notices') renderMain();
    for (const n of data.inbox.filter(n => !n.delivered)) {
      await api('POST','/api/notices/action',{id:n.id,action:'deliver'});
    }
  } catch (e) {
    if (seq !== mailSeq || S.me?.id !== uid) return;
    if (e.status === 401) return showLogin(I18N.t("Oturumun sona erdi."));
    if (S.view === 'notices' && !mailbox) toast(I18N.t("Duyurular alınamadı."));
  }
}
setInterval(() => { if (!document.hidden) syncMail(); }, 20000);

function noticeBoard() {
  if (!mailbox) return empty('clock',I18N.t("Duyurular yükleniyor"), `<button class="btn" data-act="refreshMail">${I18N.t("Yenile")}</button>`);
  const {inbox,sent,targets} = mailbox;
  const tab = canDispatch() ? S.mailTab || 'inbox' : 'inbox';
  const tabs = [['inbox',I18N.t("Gelen"),inbox],['pending',I18N.t("Planlı"),sent.filter(n=>n.pending)],['sent',I18N.t("Gönderilen"),sent.filter(n=>!n.pending)]];
  const items = tabs.find(a=>a[0]===tab)[2];
  const attention = S.tasks.filter(t => t.status !== 'done' &&
    (isLate(t) || t.rejected_reason || t.remind_on && t.remind_on <= todayStr() || t.status==='review' && right('review') || t.due===todayStr()));
  return `<div class="bar"><h2 class="grow">${I18N.t("Duyuru panosu")}</h2>
    ${canDispatch() ? `<button class="btn primary" data-act="composeNotice">${I18N.t("Yeni duyuru")}</button>` : ''}
    <button class="btn" data-act="refreshMail">${I18N.t("Yenile")}</button></div>
    ${canDispatch() ? `<div class="tabs">${tabs.map(([k,label,rows])=>`<button data-act="mailTab" data-tab="${k}" aria-selected="${k===tab}">${label} · ${rows.length}</button>`).join('')}</div>` : ''}
    ${items.map(n => {
      const incoming = tab==='inbox', opened = !incoming || n.opened;
      const btn = (act,label) => `<button class="btn" data-act="mailAction" data-id="${n.id}" data-mode="${act}">${label}</button>`;
      return `<article class="panel stack notice-item"><div class="bar"><b class="grow">${esc(n.sender ? n.title : systemNoticeTitle(n.title))}</b>
        ${incoming && !opened ? `<span class="pill">${I18N.t("Yeni")}</span>` : ''}</div>
        <small>${incoming ? esc(n.sender ? n.name : I18N.t("Sistem"))+' · ' : ''}${dateTime(n.due*1000)}</small>
        ${opened ? `<p class="notice-message">${esc(n.sender ? n.message : systemNoticeBody(n))}</p>` : btn('open',I18N.t("Duyuruyu aç"))}
        ${opened && n.report_id ? `<button class="btn" data-act="openAutoReport" data-id="${esc(n.report_id)}">${I18N.t("Raporu aç")}</button>` : ''}
        ${opened && n.task_id ? `<button class="btn" data-act="open" data-id="${esc(n.task_id)}">${I18N.t("İşi aç")}</button>` : ''}
        ${incoming ? (n.require_ack && opened ? (n.confirmed ? `<b>${I18N.t("Onayladınız")}</b>` : btn('confirm',I18N.t("Okudum ve anladım"))) : '') :
          `<details><summary>${I18N.t("{n} alıcı{n2}", { n: n.people.length, n2: n.pending ? '' : ' · '+n.people.filter(p=>p.opened).length+' okudu' })}</summary>
          ${n.people.map(p=>`<div class="set-row">${esc(targets[p.user_id])}<small>${p.confirmed?I18N.t("Onayladı"):p.opened?I18N.t("Okudu"):p.delivered?I18N.t("İletildi"):I18N.t("Bekliyor")}</small></div>`).join('')}</details>
          ${n.pending ? `<div class="bar"><button class="btn" data-act="composeNotice" data-id="${n.id}">${I18N.t("Düzenle")}</button>${btn('cancel',I18N.t("İptal et"))}</div>` : ''}`}
        </article>`;
    }).join('') || empty('chat',I18N.t("Bu bölümde duyuru yok"))}
    ${tab==='inbox' && attention.length ? `<h3>${I18N.t("İş hatırlatmaları")}</h3>`+viewList(attention) : ''}`;
}

function systemNoticeTitle(title) {
  const reminder = /^Bekleme hatırlatması · (.+)$/s.exec(title);
  return reminder ? I18N.t("Bekleme hatırlatması · {job}", { job: reminder[1] }) : I18N.t(title);
}

function systemNoticeBody(notice) {
  if (I18N.lang === 'tr') return notice.message;
  if (notice.report_id) {
    const [summary, ...groups] = notice.message.split('\n');
    return [summary.split(' · ').map(item => {
      const metric = /^(.+) (\d+)$/.exec(item);
      return metric ? I18N.t(metric[1]) + ' ' + metric[2] : item;
    }).join(' · '), ...groups.map(item => {
      const group = /^(.+): (\d+) açık iş, yarın (\d+)$/.exec(item);
      return group ? I18N.t("{team}: {n} açık iş, yarın {tomorrow}", {
        team: teamLabel(group[1]), n: group[2], tomorrow: group[3],
      }) : I18N.t(item);
    })].join('\n');
  }
  const rating = /^(.+) için düşük müşteri puanı verildi\.$/.exec(notice.message);
  if (rating) return I18N.t("{job} için düşük müşteri puanı verildi.", { job: rating[1] });
  if (notice.task_id) {
    const [reason, ...note] = notice.message.split(' · ');
    return [I18N.t(reason), ...note].join(' · ');
  }
  return I18N.t(notice.message);
}

function composeNotice(id) {
  const n = mailbox.sent.find(row=>row.id===id);
  const people = Object.entries(mailbox.targets);
  if (!people.length) { toast(I18N.t("Duyuru gönderebileceğin aktif kullanıcı yok.")); return; }
  const dialog = document.createElement('dialog');
  dialog.className = 'task-dialog';
  dialog.setAttribute('aria-label',I18N.t("Duyuru oluştur"));
  const date = n && new Date(n.due*1000);
  const when = date ? dayStr(date)+'T'+pad(date.getHours())+':'+pad(date.getMinutes()) : '';
  dialog.innerHTML = `<form class="stack"><h2>${n?I18N.t("Duyuruyu düzenle"):I18N.t("Yeni duyuru")}</h2>
    <label class="field">${I18N.t("Başlık")}<input required maxlength="100" class="input" name="title" value="${esc(n?.title)}"></label>
    <label class="field">${I18N.t("Mesaj")}<textarea class="input" required name="message" maxlength="3000">${esc(n?.message)}</textarea></label>
    <fieldset class="audience"><legend>${I18N.t("Alıcılar")}</legend>
      <label><input type="checkbox" name="everyone"> ${I18N.t("Tüm alt kullanıcılar")}</label>
      ${people.map(([uid,name])=>`<label><input type="checkbox" name="users" value="${uid}" ${n?.people.some(p=>p.user_id===uid)?'checked':''}> ${esc(name)}</label>`).join('')}</fieldset>
    <label class="field">${I18N.t("Gönderim zamanı · Boşsa hemen")}<input class="input" type="datetime-local" name="due" value="${when}"></label>
    <label><input type="checkbox" name="ack" ${n?.require_ack?'checked':''}> ${I18N.t("Okuma onayı iste")}</label>
    <span role="alert"></span><div class="bar"><button type="button" class="btn">${I18N.t("Vazgeç")}</button><button type="submit" class="btn primary">${I18N.t("Gönder")}</button></div></form>`;
  document.body.append(dialog);
  const form = dialog.querySelector('form');
  const send = form.querySelector('[type=submit]');
  const update = () => { send.textContent = form.elements.due.value ? I18N.t("Planla") : I18N.t("Gönder"); };
  update();
  form.elements.due.onchange = update;
  form.elements.everyone.onchange = e => form.querySelectorAll('[name=users]').forEach(x=>x.checked=e.target.checked);
  form.querySelector('button').onclick = () => dialog.close();
  form.onsubmit = async e => {
    e.preventDefault();
    const d = new FormData(form);
    const due = d.get('due') ? Math.floor(new Date(d.get('due')).getTime()/1000) : null;
    send.disabled = true;
    try {
      if (!d.getAll('users').length) throw new Error(I18N.t("En az bir alıcı seç."));
      await api('POST','/api/notices',{title:d.get('title'),message:d.get('message'),users:d.getAll('users'),due,ack:d.has('ack'),replace:id});
      dialog.close();
      S.mailTab = due && due*1000>Date.now() ? 'pending' : 'sent';
      await syncMail();
      toast(S.mailTab==='pending'?I18N.t("Duyuru planlandı"):I18N.t("Duyuru gönderildi"));
    } catch (err) { form.querySelector('[role=alert]').textContent = err.message; send.disabled=false; }
  };
  dialog.onclose = () => dialog.remove();
  dialog.showModal();
}

let VIEW_T;
function renderHeader() {
  if (!S.me) return;
  const showProj = ['board', 'gallery'].includes(S.view) && S.projects.length > 1;
  $('#hdr').innerHTML = `<h1><span class="mark brand-s">${ic('camera')}</span><span>${VIEW_T[S.view] || 'FotoTakip'}</span></h1>
    ${showProj ? `<label class="vh" for="hdr-proj">${I18N.t("Müşteri")}</label><select id="hdr-proj" class="select hdr-sel" data-change="hdrProj">
      <option value="all"${S.project === 'all' ? ' selected' : ''}>${I18N.t("Tüm müşteriler")}</option>
      ${S.projects.map(p => `<option value="${p.id}"${S.project === p.id ? ' selected' : ''}>${esc(p.client || p.name)}</option>`).join('')}</select>` : ''}
    ${offline() ? `<span class="ib warn" role="img" aria-label="${esc(I18N.t("Çevrimdışı"))}" title="${esc(I18N.t("Çevrimdışı"))}">${ic('cloudoff')}</span>` : ''}
    ${S.queueCount ? `<button class="ib warn" data-act="flush" aria-label="${esc(I18N.t("{n} gönderim kuyrukta, şimdi yükle", { n: S.queueCount }))}" title="${esc(I18N.t("Şimdi yükle"))}">${ic('upload')}<span class="dotb">${S.queueCount}</span></button>` : ''}
    <button class="ib mail-bell" data-act="go" data-view="notices" aria-label="${esc(I18N.t("Duyurular"))}">${ic('bell')}${unread() ? `<span class="dotb">${unread()}</span>` : ''}</button>
    <button class="ib top-me" data-act="go" data-view="profile" aria-label="${esc(I18N.t("Profil"))}" title="${esc(S.me.name)}"><span class="me">${esc(S.me.short)}</span></button>`;
}
function renderDock() {
  if (!S.me) return;
  const fifth = canDispatch() ? ['admin', I18N.t("Yönetim"), 'shield'] : ['profile', I18N.t("Profil"), 'user'];
  const items = [['board', I18N.t("İşler"), 'board'], ['gallery', I18N.t("Galeri"), 'gallery'], ['camera', I18N.t("Kamera"), 'camera'], ['map', I18N.t("Harita"), 'map'], fifth];
  const cur = v => (S.view === v || (v === 'profile' && S.view === 'report')) ? ' aria-current="page"' : '';
  $('#dock').innerHTML = `<div class="nav-brand"><span class="mark">${ic('camera')}</span><span class="hide-m">FotoTakip</span></div>`
    + items.map(([v, l, i]) => `<button class="nav ${v === 'camera' ? 'cam' : ''}" data-act="${v === 'camera' && S.view === 'board' && !S.pending.length && S.projects.length ? 'quickShot' : 'go'}" data-view="${v}"${cur(v)}><span class="pillbg">${ic(i)}</span><span>${l}</span>${v === 'camera' && S.queueCount ? `<span class="dotb">${S.queueCount}</span>` : ''}</button>`).join('')
    + `<button class="nav-me" data-act="go" data-view="profile" aria-label="${esc(I18N.t("Profil"))}"${S.view === 'profile' ? ' aria-current="page"' : ''}><span class="me">${esc(S.me.short)}</span><span class="hide-m">${esc(S.me.name)}</span></button>`;
}

/* ---------- işler ---------- */
function workPanel(active, groups) {
  const filter = (key, label) => `<button class="work-filter" data-act="heroCol" data-col="${key}" aria-pressed="${S.quick === key}">${esc(label)} <b>${groups[key].length}</b></button>`;
  const dispatch = canDispatch();
  const people = dispatch ? S.users.filter(u => groups['person-' + u.id]?.length)
    .sort((a,b) => groups['person-' + b.id].length - groups['person-' + a.id].length) : [];
  const top = people.length ? groups['person-' + people[0].id].length : 1;
  return `<section class="work-panel">
    <div class="work-line">
      <button class="work-toggle" data-act="workToggle" aria-expanded="${!!S.workOpen}">
        ${ic(dispatch ? 'users' : 'board', 's')}${dispatch ? I18N.t("Ekip iş yükü") : I18N.t("İşlerim")} · ${active.length}${ic('chevron','xs')}
      </button>
      ${groups.paused.length ? filter('paused',I18N.t("Bekleyen")) : ''}${filter('urgent',I18N.t("Acil"))}${dispatch ? filter('pool',I18N.t("Havuz")) : filter('returned',I18N.t("Revizyon"))}
    </div>
    ${S.workOpen ? `<div class="work-detail">
      ${dispatch ? people.map(u => {
        const key = 'person-' + u.id;
        return `<button class="work-person" data-act="heroCol" data-col="${key}" aria-pressed="${S.quick === key}">
          <span>${esc(u.name)}</span><progress max="${top}" value="${groups[key].length}"></progress><b>${groups[key].length}</b></button>`;
      }).join('') || `<span class="muted">${I18N.t("Atanmış aktif iş yok")}</span>` :
        filter('progress',I18N.t("Devam eden")) + filter('upcoming',I18N.t("Yaklaşan")) + filter('done',I18N.t("Biten")) +
        `<button class="btn" data-act="go" data-view="camera">${I18N.t("Fotoğraf çek")}</button>`}
    </div>` : ''}
  </section>`;
}

function taskPermissions() {
  const labels = { due: I18N.t("Son tarih değiştirme"), priority: I18N.t("Öncelik değiştirme"),
    review: I18N.t("Onay, ret, kapatma ve yeniden açma"), delete: I18N.t("İş silme") };
  return `<section class="panel stack"><h3>${I18N.t("İş yetkileri")}</h3>
    <span class="muted">${I18N.t("Değişiklikler aynı roldeki herkes için geçerli olur. Kayıt erişimi değişmez.")}</span>
    ${Object.entries(S.settings.task_rights || {}).map(([role, rules]) => `<details class="role-rules">
      <summary>${roleBadge(role)} ${I18N.t("· {n}/{n2} açık", { n: Object.values(rules).filter(Boolean).length, n2: Object.keys(rules).length })}</summary>
      ${Object.entries(rules).map(([action, enabled]) => `<label class="set-row">${labels[action]}
        <span class="switch"><input type="checkbox" data-change="taskRight" data-role="${role}" data-rule="${action}" ${enabled ? 'checked' : ''}><span></span></span></label>`).join('')}
    </details>`).join('')}</section>`;
}

function filtersPanel(ts) {
  const f = S.filters || {};
  const option = (k,v,name) => `<option value="${esc(v)}" ${f[k]===v?'selected':''}>${esc(name)}</option>`;
  const select = (k,label,options) => `<label class="field">${label}<select name="${k}" class="select"><option value="">${I18N.t("Tümü")}</option>${options.map(([v,name])=>option(k,v,name)).join('')}</select></label>`;
  return `<details class="panel board-extra" ${S.filtersOpen?'open':''}>
    <summary>${I18N.t("Filtreler{value}{value2} · {n3} iş", { value: Object.values(f).some(Boolean)?' · Etkin':'', value2: canDispatch()?I18N.t(" ve toplu işlemler"):'', n3: ts.length })}</summary>
    <form class="stack" data-form="filters">
      <div class="facts">
      ${select('status',I18N.t("Durum"),STATUSES.map(s=>[s.id,s.name]))}
      ${select('hold',I18N.t("Bekleme nedeni"),Object.entries(S.holdReasons).map(([id, name]) => [id, I18N.t(name)]))}
      ${select('person',I18N.t("Personel"),S.users.map(u=>[u.id,u.name]))}
      ${select('skill',I18N.t("Yetenek"),S.skills.map(k=>[k.id,k.name]))}
      ${select('priority',I18N.t("Öncelik"),[['high',I18N.t("Acil")],['normal',I18N.t("Normal")]])}
      ${select('photo',I18N.t("Fotoğraf"),[['yes',I18N.t("Var")],['no',I18N.t("Yok")]])}
      ${select('archive',I18N.t("Kayıtlar"),[['archived',I18N.t("Yalnız arşiv")]])}
      <label class="field">${I18N.t("İlk tarih")}<input class="input" type="date" name="from" value="${esc(f.from)}"></label>
      <label class="field">${I18N.t("Son tarih")}<input class="input" type="date" name="until" value="${esc(f.until)}"></label>
      </div>
      <div class="bar"><button class="btn primary">${I18N.t("Uygula")}</button>
      <button class="btn" type="button" data-act="resetFilters">${I18N.t("Temizle")}</button>
      <button class="btn" type="button" data-act="savedFilters">${I18N.t("Kayıtlı filtre")}</button>
      <label><input type="checkbox" name="save"> ${I18N.t("Filtreyi sakla")}</label></div>
    </form>
    ${canDispatch() && ts.length ? `<form class="stack" data-form="bulk">
      <fieldset class="audience"><legend>${I18N.t("İş seç · En fazla 100")}</legend>
      <label><input type="checkbox" data-change="allTasks"> ${I18N.t("Tümünü seç")}</label>
      ${ts.map(t=>`<label><input type="checkbox" name="ids" value="${t.id}" data-version="${t.version}">${esc(t.no_label)} · ${esc(I18N.jobTitle(t.title, t.untitled))}</label>`).join('')}</fieldset>
      <div class="bar"><select class="select grow" name="field" aria-label="${esc(I18N.t("Toplu işlem"))}" data-change="bulkField">
        <option value="assignee_id">${I18N.t("Personel ata")}</option>
        ${right('priority')?`<option value="priority">${I18N.t("Öncelik değiştir")}</option>`:''}
        ${right('due')?`<option value="due">${I18N.t("Son tarihi değiştir")}</option>`:''}
        ${right('delete')?`<option value="archived">${f.archive?I18N.t("Arşivden çıkar"):I18N.t("Tamamlananları arşivle")}</option>`:''}
        <option value="report">${I18N.t("Seçili işleri yazdır")}</option>
      </select>
      <div class="bulk-value">${bulkValue('assignee_id')}</div>
      <button class="btn" type="submit">${I18N.t("Seçime uygula")}</button></div>
    </form>` : ''}
  </details>`;
}

function bulkValue(key) {
  if (key==='assignee_id') return `<select name="value" class="select" aria-label="${esc(I18N.t("Personel"))}" required><option value="">${I18N.t("Personel seç")}</option>${assignable().map(u=>`<option value="${u.id}">${esc(u.name)} · ${esc(availability[u.availability])}</option>`).join('')}</select>`;
  if (key==='priority') return `<select class="select" name="value" aria-label="${esc(I18N.t("Öncelik"))}"><option value="high">${I18N.t("Acil")}</option><option value="normal">${I18N.t("Normal")}</option></select>`;
  if (key==='due') return `<input class="input" type="date" name="value" aria-label="${esc(I18N.t("Son tarih"))}" required>`;
  return '';
}

function planPanel(t) {
  const children = subtasks(t.id);
  const parent = task(t.parent_id);
  const previous = S.tasks.filter(x=>x.id!==t.id && x.project_id===t.project_id && x.warranty>=todayStr() && x.status==='done');
  const links = items => items.filter(Boolean).map(x=>`<button class="btn" data-act="open" data-id="${x.id}">${esc(x.no_label)} · ${stName(x.status)}</button>`).join('');
  return `${previous.length?`<div class="note bar">${I18N.t("Garantisi süren işler {value}", { value: links(previous) })}</div>`:''}
    ${parent?`<div class="bar">${I18N.t("Ana iş {value}", { value: links([parent]) })}</div>`:''}
    ${children.length || (canDispatch() && t.status !== 'done') ? `<div class="stack">
      <div class="bar"><b class="grow">${I18N.t("Alt görevler {n}", { n: children.length ? '· '+children.filter(c=>c.status==='done').length+'/'+children.length : '' })}</b>
        ${canDispatch() && t.status !== 'done' ? `<button class="btn" data-act="childTask">${I18N.t("Alt görev ekle")}</button>` : ''}</div>
      ${children.map(c=>`<button class="ucard" data-act="open" data-id="${c.id}">${ic('board','s')}
        <span><b>${esc(c.no_label)} · ${esc(I18N.jobTitle(c.title, c.untitled))}</b><span class="sub">${esc(c.assignee_id ? nameOf(c.assignee_id) : I18N.t("Atanmamış"))}</span></span>${stPill(c.status)}</button>`).join('')}</div>` : ''}
    ${canDispatch() ? `<details class="delivery-fields"><summary>${I18N.t("Bakım ve garanti")}</summary>
      <button class="btn" data-act="cloneTask">${I18N.t("İşi kopyala")}</button>
      <form class="stack" data-form="planning">
        <label class="field">${I18N.t("Garanti sonu")}<input class="input" name="warranty" type="date" value="${esc(t.warranty)}"></label>
        <label class="field">${I18N.t("Bakım sıklığı")}<select class="select" name="days">${[0,1,7,30,90,365].map(d=>`<option value="${d}" ${d===t.repeat_days?'selected':''}>${d?I18N.t("{n} günde bir", { n: d }):I18N.t("Kapalı")}</option>`).join('')}</select></label>
        <label class="field">${I18N.t("Sonraki bakım")}<input class="input" name="repeat" type="date" value="${esc(t.repeat_on)}"></label>
        ${right('review')?`<label><input type="checkbox" name="strict" ${t.strict_close?'checked':''}> ${I18N.t("Kapatırken önce ve sonra fotoğrafları, kontroller ve imza zorunlu")}</label>`:''}
        <button class="btn primary">${I18N.t("Planı kaydet")}</button>
      </form></details>` : ''}`;
}

async function duplicateJob(subtask) {
  const t = task(S.open);
  const fields = fld('copy-title', I18N.t("Başlık"), 'pen', 'name="title" required maxlength="160" autofocus', subtask ? '' : t.title)
    + (subtask ? assigneeField() : '');
  const data = await taskDialog(subtask ? I18N.t("Alt görev") : I18N.t("Aynı müşteriye yeni iş"), fields, I18N.t("Oluştur"), form => {
    const title = requiredText(form.elements.title);
    if (title) return {title, assignee_id: form.elements.assignee_id?.value || null};
  });
  if (!data) return;
  const r = await run(()=>api('POST','/api/tasks',{...data,source:t.id,subtask,project_id:t.project_id,location_id:t.location_id}));
  if (r) acts.open({dataset:{id:r.id}});
}
function viewBoard() {
  const f = S.filters || {};
  const tasks = visibleTasks().filter(t=> !!t.archived===!!f.archive &&
    (!f.person || f.person===t.assignee_id) && (!f.skill || f.skill===t.skill_id) &&
    (!f.status || f.status===t.status) && (!f.priority || f.priority===t.priority) &&
    (!f.hold || (t.status==='hold' && f.hold===t.hold_reason)) &&
    (!f.photo || (f.photo==='yes')===!!t.photos.length) && (!f.from || t.due>=f.from) && (!f.until || t.due<=f.until));
  const mine = tasks.filter(t => canDispatch() || t.assignee_id === S.me.id);
  const groups = {
    today: mine.filter(t => t.status !== 'done' && t.due === todayStr()),
    late: mine.filter(isLate),
    review: mine.filter(t => t.status === 'review'),
  };
  const active = mine.filter(t => t.status !== 'done');
  groups.paused = active.filter(t => t.status === 'hold');
  groups.urgent = active.filter(t => t.priority === 'high');
  groups.pool = active.filter(isPool);
  groups.returned = active.filter(t => t.rejected_reason);
  groups.progress = active.filter(t => t.status === 'progress');
  groups.upcoming = active.filter(t => t.due > todayStr());
  groups.done = mine.filter(t => t.status === 'done');
  for (const t of active) {
    if (t.assignee_id) (groups['person-' + t.assignee_id] ??= []).push(t);
  }
  const ts = S.quick ? groups[S.quick] || [] : tasks;
  const summary = hero(groups);
  const shortcuts = S.projects.length ? `<div class="launch">
    <button class="btn" data-act="quickGallery">${ic('image','s')}${I18N.t("Galeriden seç")}</button>
    ${canDispatch() ? `<button class="btn primary" data-act="newTask">${ic('plus','s')}${I18N.t("Yeni iş")}</button>` : ''}
    <button class="btn" data-act="go" data-view="report">${ic('report','s')}${I18N.t("Raporlar")}</button>
  </div>` : '';
  const modes = [['kanban', 'board', I18N.t("Pano")], ['list', 'list', I18N.t("Liste")], ['calendar', 'calendar', I18N.t("Takvim")]];
  const head = `<div class="board-controls">${shortcuts}<div class="bar board-tools">
    <div class="search">${ic('search', 's')}<label class="vh" for="q">${I18N.t("İşlerde ara")}</label><input id="q" class="input" type="search" placeholder="${esc(I18N.t("İşlerde ara"))}" value="${esc(S.q)}" data-input="search" autocomplete="off"></div>
    <div class="seg" role="group" aria-label="${esc(I18N.t("Görünüm"))}">${modes.map(([m, i, l]) => `<button data-act="mode" data-mode="${m}" aria-pressed="${(S.quick ? 'list' : S.boardMode) === m}" aria-label="${l}" title="${l}">${ic(i, 's')}</button>`).join('')}</div>
  </div></div>${S.tasks.length ? workPanel(active, groups) : ''}${filtersPanel(ts)}`;
  if (!S.projects.length && canCust()) return head + empty('building', I18N.t("Henüz müşteri yok"), `<button class="btn primary" data-act="admNew" data-kind="customer">${ic('plus', 's')}${I18N.t("Müşteri ekle")}</button>`);
  if (!S.tasks.length) return head + empty('board', canDispatch() ? I18N.t("Henüz iş yok") : I18N.t("Sana atanmış iş yok"),
    canDispatch() ? `<button class="btn primary" data-act="newTask">${ic('plus', 's')}${I18N.t("İş aç")}</button>` : '');
  if (S.quick) return summary + head + `<button class="btn clear-quick" data-act="heroCol" data-col="">${ic('x', 's')}${I18N.t("Hızlı filtreyi kaldır")}</button>` + viewList(ts);
  if (S.boardMode === 'list') return summary + head + viewList(ts);
  if (S.boardMode === 'calendar') return summary + head + viewCalendar(ts);
  const cols = STATUSES.map(s => {
    const items = ts.filter(t => t.status === s.id);
    return `<section class="col ${S.mcol === s.id ? 'active' : ''}" data-status="${s.id}" aria-label="${s.name}">
      <div class="col-head">${stPill(s.id)}<span class="count">${items.length}</span></div>
      ${items.length ? items.map(card).join('') : `<div class="empty"><span class="st ${s.id}">${ST_ICON[s.id]}</span></div>`}
    </section>`;
  }).join('');
  return summary + head + `
    <div class="seg coltabs" role="group" aria-label="${esc(I18N.t("Durum"))}">${STATUSES.map(s => `<button data-act="mcol" data-col="${s.id}" aria-pressed="${S.mcol === s.id}"><span class="st ${s.id}">${ST_ICON[s.id]}</span><span class="state-label">${s.short}</span><b class="num">${ts.filter(t => t.status === s.id).length}</b></button>`).join('')}</div>
    <div class="board">${cols}</div>`;
}
/* Karşılama bandı: selam, meslek, bugünün üç sayısı. Sayılar kişinin gördüğü işlerden. */
function hero(groups) {
  const h = new Date().getHours();
  const date = new Date().toLocaleDateString(I18N.lang, {weekday:'short', day:'numeric', month:'short'});
  const hi = h < 6 ? I18N.t("İyi geceler") : h < 12 ? I18N.t("Günaydın") : h < 18 ? I18N.t("İyi günler") : I18N.t("İyi akşamlar");
  const prof = professionBg();
  const { today: { length: today }, late: { length: late }, review: { length: rev } } = groups;
  const k = (n, l, i, c, col) => `<button class="hk ${c}" data-act="heroCol" aria-pressed="${S.quick === col}" data-col="${col}" title="${l}"><span>${ic(i, 'xs')}<b class="num">${n}</b></span><small>${l}</small></button>`;
  return `<section class="hero" style="--bg-tint:${prof.color}">
    <span class="hero-art" aria-hidden="true">${ic(prof.lead || prof.pal.icons[0], 'l')}</span>
    <div class="hero-t"><small>${hi} · ${esc(date)}</small><h2>${esc(S.me.name.split(' ')[0])}</h2><span class="hero-tag">${ic(prof.lead || prof.pal.icons[0], 'xs')}${esc(prof.label)}</span></div>
    <div class="hero-k">${k(today, I18N.t("Bugün"), 'calendar', today ? 'warn' : '', 'today')}${k(late, I18N.t("Geciken"), 'alert', late ? 'bad' : '', 'late')}${k(rev, I18N.t("Onayda"), 'clock', '', 'review')}</div>
  </section>`;
}
function canAdvance(t) {
  if (t.status === 'done' || (t.status === 'review' && !right('review'))) return false;
  if (canDispatch()) return !isPool(t) || isMgr();
  return t.assignee_id === S.me.id && t.status !== 'review';
}
function taskShortcuts(t) {
  if (!mine(t)) return '';
  return `<div class="task-shortcuts">
    <button data-act="taskPhoto" data-id="${t.id}">${ic('camera','s')}${I18N.t("Fotoğraf ekle")}</button>
    <button data-act="taskNote" data-id="${t.id}">${ic('chat','s')}${I18N.t("Not ekle")}</button>
  </div>`;
}
function card(t) {
  const pid = coverPid(t), anns = annCount(t), p = proj(t.project_id), pool = isPool(t);
  const done = t.checklist.filter(c => c.done).length;
  const children = subtasks(t.id), completed = children.filter(c => c.status === 'done').length;
  return `<article class="card ${t.status}" draggable="${canAdvance(t)}" data-act="open" data-id="${t.id}" tabindex="0" aria-label="${esc(t.no_label)} ${esc(I18N.jobTitle(t.title, t.untitled))}, ${stName(t.status)}">
    <div class="cover">${pid ? `<img src="${thumb(pid)}" alt="" loading="lazy">` : ic('image', 'l')}
      <div class="ov tl">${t.rejected_reason ? `<span class="glass danger">${ic('swap', 'xs')}${I18N.t("Geri")}</span>` : ''}${t.priority === 'high' ? `<span class="glass hot">${ic('alert', 'xs')}${I18N.t("Acil")}</span>` : ''}${pool ? `<span class="glass">${ic('users', 'xs')}${I18N.t("Havuz")}</span>` : ''}</div>
      <div class="ov br"><span class="glass" title="${esc(I18N.t("Fotoğraf"))}">${ic('camera', 'xs')}${t.photos.length}</span>${anns ? `<span class="glass" title="${esc(I18N.t("İşaret"))}">${ic('pen', 'xs')}${anns}</span>` : ''}${t.checklist.length ? `<span class="glass" title="${esc(I18N.t("Kontrol listesi"))}">${ic('check', 'xs')}${done}/${t.checklist.length}</span>` : ''}${t.signature ? `<span class="glass" title="${esc(I18N.t("İmzalı"))}">${ic('sign', 'xs')}</span>` : ''}</div>
    </div>
    ${pool && canDispatch() ? `<button class="claim" data-act="claim" data-id="${t.id}" aria-label="${esc(I18N.t("Üstlen"))}" title="${esc(I18N.t("Üstlen"))}">${ic('plus', 's')}</button>` : canAdvance(t) ? `<button class="adv" data-act="advance" data-id="${t.id}" aria-label="${esc(I18N.t("Sonraki duruma taşı"))}" title="${esc(I18N.t("Sonraki duruma taşı"))}">${ic('arrow', 's')}</button>` : ''}
    <div class="card-body">
      ${t.status === 'hold' ? `<div class="job-hold">${ST_ICON.hold}<span>${esc(holdLabel(t))}</span></div>` : ''}
      ${children.length ? `<div class="job-subtasks">
        <span>${I18N.t("Alt görevler · {value}/{n2}", { value: completed, n2: children.length })}</span>
        <progress class="job-progress" max="${children.length}" value="${completed}" aria-label="${esc(I18N.t("Alt görevler"))}"></progress></div>`
        : t.checklist.length ? `<progress class="job-progress" max="${t.checklist.length}" value="${done}" aria-label="${esc(I18N.t("Kontrol listesi"))}"></progress>` : ''}
      <div class="card-heading"><h3 class="${t.untitled ? 'untitled' : ''}">${esc(I18N.jobTitle(t.title, t.untitled))}</h3>
        <button class="ib" data-act="taskMenu" data-id="${t.id}" aria-label="${esc(I18N.t("İş işlemleri: {value}", { value: esc(t.no_label) }))}">•••</button></div>
      ${t.location_name ? `<div class="job-location">${ic('pin', 'xs')}${esc(t.location_name)}</div>` : ''}
      <div class="meta">${skillChip(t.skill_id)}<span class="cust">${ic('pin', 'xs')}<span>${esc(p?.client || p?.short)}</span></span><span class="due ${dueCls(t)}">${dueLabel(t)}</span>${av(t.assignee_id)}</div>
    </div>${taskShortcuts(t)}</article>`;
}
function viewList(ts) {
  const rows = [...ts].sort((a, b) => (a.status === 'done') - (b.status === 'done') || a.due.localeCompare(b.due));
  if (!rows.length) return empty('search', I18N.t("Eşleşen iş yok"));
  return `<div class="list">${rows.map(t => `<div class="list-entry"><button class="lrow" data-act="open" data-id="${t.id}">
      ${coverPid(t) ? `<img src="${thumb(coverPid(t))}" alt="" loading="lazy">` : `<span class="ph">${ic('image', 's')}</span>`}
      <span style="min-width:0"><b class="${t.untitled ? 'muted' : ''}">${esc(I18N.jobTitle(t.title, t.untitled))}</b><span class="meta">${skillChip(t.skill_id)}<span class="no">${esc(t.no_label)}</span><span class="cust">${esc(proj(t.project_id)?.client || proj(t.project_id)?.short)}</span></span>
        ${t.location_name ? `<span class="job-location">${ic('pin', 'xs')}${esc(t.location_name)}</span>` : ''}</span>
      <span class="end">${stPill(t.status)}<span class="due ${dueCls(t)}">${dueLabel(t)}</span></span></button>${taskShortcuts(t)}</div>`).join('')}</div>`;
}
function viewCalendar(ts) {
  const { y, m } = S.cal;
  const first = new Date(y, m, 1);
  const start = new Date(y, m, 1 - (first.getDay() + 6) % 7);
  const days = Array.from({ length: 42 }, (_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return d; });
  const shown = days[35].getMonth() !== m ? days.slice(0, 35) : days;
  return `<div class="panel stack">
    <div class="bar"><b class="grow" style="font-size:20px">${MONTHS[m]} ${y}</b>
      <button class="btn icon" data-act="cal" data-d="-1" aria-label="${esc(I18N.t("Önceki ay"))}">${ic('chevl', 's')}</button><button class="btn" data-act="cal" data-d="0">${I18N.t("Bugün")}</button><button class="btn icon" data-act="cal" data-d="1" aria-label="${esc(I18N.t("Sonraki ay"))}">${ic('chevron', 's')}</button></div>
    <div class="cal">${[I18N.t("Pzt"), I18N.t("Sal"), I18N.t("Çar"), I18N.t("Per"), I18N.t("Cum"), I18N.t("Cmt"), I18N.t("Paz")].map(d => `<div class="dn">${d}</div>`).join('')}
    ${shown.map(d => { const ds = dayStr(d); const evs = ts.filter(t => t.due === ds);
      return `<div class="day ${d.getMonth() !== m ? 'out' : ''} ${ds === todayStr() ? 'today' : ''}"><span class="dnum">${d.getDate()}</span>
        ${evs.map(t => `<button class="ev ${t.status} ${isLate(t) ? 'late' : ''}" data-act="open" data-id="${t.id}" title="${esc(I18N.jobTitle(t.title, t.untitled))}" aria-label="${esc(I18N.jobTitle(t.title, t.untitled))}">${esc(I18N.jobTitle(t.title, t.untitled))}</button>`).join('')}</div>`; }).join('')}
    </div></div>`;
}

/* ---------- galeri ---------- */
function viewGallery() {
  const links = [];
  visibleTasks().forEach(t => t.photos.forEach(p => { const ph = S.photos[p.pid]; if (ph) links.push({ t, p, ph }); }));
  links.sort((a, b) => String(b.ph.taken_at).localeCompare(String(a.ph.taken_at)));
  const shown = links.filter(l => S.galType === 'all' || l.p.type === S.galType);
  const types = [['all', I18N.t("Tümü")], ...Object.entries(TYPES)];
  return `<div class="chips" role="group" aria-label="${esc(I18N.t("Fotoğraf türü"))}">${types.map(([k, l]) => `<button class="chip" data-act="gal" data-type="${k}" aria-pressed="${S.galType === k}">${ic(k === 'all' ? 'gallery' : TYPE_IC[k], 'xs')}${l} <b>${k === 'all' ? links.length : links.filter(x => x.p.type === k).length}</b></button>`).join('')}</div>
    ${shown.length ? `<div class="masonry">${shown.map(({ t, p, ph }) => `<button class="tile" data-act="open" data-id="${t.id}" data-photo="${ph.id}" aria-label="${esc(TYPES[p.type])}: ${esc(I18N.jobTitle(t.title, t.untitled))}">
      <img src="${thumb(ph.id)}" alt="" loading="lazy"><span class="glass tg ${p.type}">${ic(TYPE_IC[p.type], 'xs')}${TYPES[p.type]}</span><span class="cap">${esc(I18N.jobTitle(t.title, t.untitled))}</span></button>`).join('')}</div>`
      : empty('gallery', I18N.t("Fotoğraf yok"), `<button class="btn primary" data-act="go" data-view="camera">${ic('camera', 's')}${I18N.t("Fotoğraf çek")}</button>`)}`;
}

/* ---------- kamera ---------- */
async function warmCamGps() {
  if (!window.isSecureContext || !navigator.geolocation) return;
  S.cam.locating = true; renderMain();
  const epoch = authEpoch;
  const pos = await deviceGps();
  if (epoch !== authEpoch) return;
  S.cam.locating = false;
  if (S.view !== 'camera') return;
  if (pos) {
    S.here = pos;
    const n = nearestProject(pos);
    S.cam.near = n ? { id: n.p.id, d: n.d } : null;
    if (n && n.d <= NEAR_METERS && !S.cam.userPicked) S.cam.project = n.p.id;
  }
  render();
}
function camNearLine() {
  if (!window.isSecureContext) return '';
  if (S.cam.locating) return `<p class="near muted">${ic('target', 'xs')}${I18N.t("Konum alınıyor")}</p>`;
  const n = S.cam.near; if (!n) return '';
  const p = proj(n.id); if (!p) return '';
  const nm = esc(p.client || p.short);
  if (n.d <= NEAR_METERS) return S.cam.project === p.id
    ? `<p class="near ok">${ic('pin', 'xs')}<b>${nm}</b> ${fmtDist(n.d)}</p>`
    : `<p class="near">${ic('pin', 'xs')}${nm} ${fmtDist(n.d)} <button class="linkbtn" data-act="camPickNear">${I18N.t("Seç")}</button></p>`;
  return `<p class="near warn">${ic('pin', 'xs')}${I18N.t("Yakında müşteri yok")}${canCust() ? ` <button class="linkbtn" data-act="camNewHere">${I18N.t("Buraya ekle")}</button>` : ''}</p>`;
}
function viewCamera() {
  const f = S.cam;
  const targets = S.tasks.filter(t => t.status !== 'done' && mine(t));
  if (f.target !== 'new' && !targets.some(t => t.id === f.target)) f.target = 'new';
  if (!S.projects.length) return empty('camera', canCust() ? I18N.t("Önce bir müşteri ekle") : I18N.t("Sana atanmış iş yok"),
    canCust() ? `<button class="btn primary" data-act="admNew" data-kind="customer">${ic('plus', 's')}${I18N.t("Müşteri ekle")}</button>` : '');
  const n = S.pending.length;
  const label = f.target === 'new' ? (n > 1 ? I18N.t("{n} fotoğrafla iş aç", { n: n }) : I18N.t("İş aç")) : (n > 1 ? I18N.t("{n} fotoğrafı ekle", { n: n }) : I18N.t("İşe ekle"));
  return `<div class="cam ${n ? 'has-photos' : ''}">
    <div class="stack">
      <label class="shutter" for="cam-file"><span class="lens">${ic('camera')}</span>${I18N.t("Fotoğraf çek")}</label>
      <input id="cam-file" class="vh" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple data-change="camFile">
      <label class="btn" for="cam-gal">${ic('image', 's')}${I18N.t("Galeriden seç")}</label>
      <input id="cam-gal" class="vh" type="file" accept="image/jpeg,image/png,image/webp" multiple data-change="camFile">
      ${n ? `<div class="pending">${S.pending.map((p, i) => `<figure><img src="${p.url}" alt="${esc(I18N.t("Seçilen fotoğraf {value}", { value: i + 1 }))}"><button data-act="unpend" data-i="${i}" aria-label="${esc(I18N.t("Kaldır"))}">${ic('x', 's')}</button></figure>`).join('')}</div>` : ''}
    </div>
    <div class="panel stack">
      <div class="types" role="radiogroup" aria-label="${esc(I18N.t("Fotoğraf türü"))}">${Object.entries(TYPES).map(([k, l]) => `<label class="tg ${k}"><input type="radio" name="cam-type" id="cam-type-${k}" value="${k}" data-change="camType" ${f.type === k ? 'checked' : ''}><span>${ic(TYPE_IC[k])}${l}</span></label>`).join('')}</div>
      <label class="field"><span>${ic('board', 'xs')}${I18N.t("Nereye")}</span><select id="cam-target" class="select" data-change="camTarget">
        <option value="new"${f.target === 'new' ? ' selected' : ''}>${I18N.t("Yeni iş")}</option>
        ${targets.map(t => `<option value="${t.id}"${f.target === t.id ? ' selected' : ''}>${esc(t.no_label)} ${esc(I18N.jobTitle(t.title, t.untitled))}</option>`).join('')}</select></label>
      ${f.target === 'new' ? `<label class="field"><span>${ic('building', 'xs')}${I18N.t("Müşteri")}</span><select id="cam-project" class="select" data-change="camProject">${S.projects.map(p => `<option value="${p.id}"${f.project === p.id ? ' selected' : ''}>${esc(p.client || p.name)}</option>`).join('')}</select></label>${camNearLine()}
        ${jobLocationSelect(f.project, f.location, 'camLocation', 'cam-location')}
        <label class="field"><span>${ic('pen', 'xs')}${I18N.t("Başlık")}</span><input id="cam-title" value="${esc(store.get('camera-'+S.me.id))}" class="input" placeholder="${esc(I18N.t("İsteğe bağlı"))}" autocomplete="off" data-keep></label>` : ''}
      <button class="btn primary" data-act="camSubmit" ${n ? '' : 'disabled'}>${ic('upload', 's')}${label}</button>
      ${offline() ? `<div class="note">${ic('cloudoff', 's')}<span>${I18N.t("Çevrimdışı: fotoğraflar kuyruğa alınır.")}</span></div>` : ''}
    </div>
  </div>`;
}

/* ---------- harita ---------- */
const TYPE_COLOR = { before: '#5B6876', progress: '#A86600', after: '#1F7A48', issue: '#B8381F' };
let SRC_LABEL;
const NEAR_METERS = 300;
const M = { map: null, el: null, customers: null, photos: null, me: null, meAcc: null, temp: null, watch: null, follow: false, didFit: false, lastPanelPos: null };
const distM = (a, b, c, d) => { const R = 6371000, r = x => x * Math.PI / 180; const dp = r(c - a), dl = r(d - b); const h = Math.sin(dp / 2) ** 2 + Math.cos(r(a)) * Math.cos(r(c)) * Math.sin(dl / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); };
const fmtDist = m => m < 1000 ? `${Math.round(m).toLocaleString(I18N.locale)} m`
  : `${(m / 1000).toLocaleString(I18N.locale, { maximumFractionDigits: 1 })} km`;
const located = () => S.projects.filter(p => p.lat != null);  // arşivlenenler hariç
const openTasksOf = p => S.tasks.filter(t => t.project_id === p.id && t.status !== 'done');
const nearestProject = pos => {
  let best = null;
  for (const p of located()) { const d = distM(pos.lat, pos.lng, p.lat, p.lng); if (!best || d < best.d) best = { p, d }; }
  return best;
};
const dirUrl = p => `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
const taskPosition = (t, p = proj(t.project_id)) => t.location_lat != null
  ? { lat: t.location_lat, lng: t.location_lng } : p;

function renderMapView() {
  document.body.classList.add('mapmode');
  if (!window.L) { $('#main').innerHTML = `<div class="wrap"><div class="empty">${I18N.t("Harita kütüphanesi yüklenemedi. Sayfayı yenile.")}</div></div>`; return; }
  if (!M.el || !document.body.contains(M.el)) {
    $('#main').innerHTML = `<div class="mapview" id="mapview">
      <div id="leaf" class="leaf" aria-label="${esc(I18N.t("Müşteri haritası"))}"></div>
      <div class="map-top"><div class="search">${ic('search', 's')}<label class="vh" for="map-q">${I18N.t("Müşteri ara")}</label><input id="map-q" class="input" type="search" placeholder="${esc(I18N.t("Müşteri ara"))}" autocomplete="off" data-input="mapSearch" data-keep></div>
        <div id="map-chips" class="chips"></div></div>
      <div class="map-fabs"><button class="fab" id="fab-me" data-act="locateMe" aria-label="${esc(I18N.t("Konumuma git"))}" title="${esc(I18N.t("Konumuma git"))}">${IC.target}</button>
        ${canCust() ? `<button class="fab" data-act="pickNew" aria-label="${esc(I18N.t("Haritadan müşteri ekle"))}" title="${esc(I18N.t("Haritadan müşteri ekle"))}">${IC.plus}</button>` : ''}</div>
      <section id="map-panel" class="map-panel" aria-live="polite"></section>
    </div>`;
    initLeaflet();
  }
  renderMapChips();
  renderMapPanel();
  updateMapLayers();
}
function destroyMap() {
  document.body.classList.remove('mapmode');
  if (M.watch != null) { navigator.geolocation.clearWatch(M.watch); M.watch = null; }
  if (M.map) { M.map.remove(); }
  Object.assign(M, { map: null, el: null, customers: null, photos: null, me: null, meAcc: null, temp: null, follow: false, didFit: false });
}
function initLeaflet() {
  M.el = $('#leaf');
  const map = L.map(M.el, { zoomControl: false, attributionControl: true, tap: true }).setView([41.0082, 28.9784], 11);
  L.control.zoom({ position: 'topright' }).addTo(map);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, referrerPolicy: 'strict-origin-when-cross-origin',
    attribution: `&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> ${I18N.t("katkıda bulunanlar")}`
  }).addTo(map);
  M.customers = L.layerGroup().addTo(map);
  M.photos = L.layerGroup();
  if (S.mapLayers.photos) M.photos.addTo(map);
  map.on('click', e => onMapClick(e.latlng));
  map.on('dragstart', () => { M.follow = false; $('#fab-me')?.classList.remove('on'); });
  M.map = map;
  setTimeout(() => map.invalidateSize(), 0);
  // izin önceden verilmişse konumu hemen göster
  if (navigator.permissions?.query && window.isSecureContext) {
    navigator.permissions.query({ name: 'geolocation' }).then(r => { if (r.state === 'granted') startWatch(false); }).catch(() => {});
  }
}
function customerIcon(p, open) {
  const late = open.some(isLate);
  const sel = S.mapDetail && p.id === S.mapPick;
  return L.divIcon({
    className: 'cpin-wrap', iconSize: [0, 0], iconAnchor: [0, 0],
    html: `<div class="cpin ${late ? 'late' : ''} ${sel ? 'sel' : ''} ${open.length ? '' : 'idle'}"><b>${open.length}</b></div><span class="cpin-label">${esc(p.client || p.short)}</span>`
  });
}
function updateMapLayers() {
  if (!M.map) return;
  const q = searchKey(S.mapQ);
  const match = p => !q || [p.client, p.name, p.short, p.address].some(x => searchKey(x).includes(q));
  M.customers.clearLayers();
  const points = [];
  located().forEach(p => {
    const open = openTasksOf(p).filter(t => t.location_lat == null);
    if (!match(p) || (S.mapLayers.openOnly && !open.length)) return;
    points.push([p.lat, p.lng]);
    const m = L.marker([p.lat, p.lng], { icon: customerIcon(p, open), keyboard: true, title: p.client || p.name, riseOnHover: true, zIndexOffset: p.id === S.mapPick ? 1000 : 0 });
    m.on('click', ev => { L.DomEvent.stopPropagation(ev); S.mapPick = p.id; S.mapMode = null; removeTemp(); updateMapLayers(); renderMapPanel(); });
    m.addTo(M.customers);
  });
  const groups = new Map(), projects = new Map(S.projects.map(p => [p.id, p]));
  for (const t of S.tasks) {
    const p = projects.get(t.project_id);
    if (!p || t.location_lat == null || (S.mapLayers.openOnly && t.status === 'done')) continue;
    if (!match(p) && !match({name: t.location_name})) continue;
    if (!groups.has(t.location_id)) groups.set(t.location_id, []);
    groups.get(t.location_id).push(t);
  }
  for (const [id, tasks] of groups) {
    const t = tasks[0], pos = taskPosition(t);
    points.push([pos.lat, pos.lng]);
    const popup = document.createElement('div');
    popup.className = 'stack location-popup';
    popup.innerHTML = `<b>${esc(taskSite(t))}</b>` + tasks.map(job =>
      `<button class="btn" type="button" data-id="${esc(job.id)}">${esc(job.no_label)} · ${esc(job.title)}</button>`).join('');
    popup.onclick = e => { const button = e.target.closest('button'); if (button) acts.open(button); };
    const icon = customerIcon({id, client: t.location_name}, tasks.filter(job => job.status !== 'done'));
    L.marker([pos.lat, pos.lng], {icon, title: t.location_name, riseOnHover: true})
      .bindPopup(popup, {maxWidth: 250, maxHeight: 250}).addTo(M.customers);
  }
  M.photos.clearLayers();
  if (S.mapLayers.photos) {
    S.tasks.forEach(t => t.photos.forEach(x => {
      const ph = S.photos[x.pid];
      if (!ph || ph.lat == null || !(ph.gps_source === 'exif' || ph.gps_source === 'device')) return;
      const c = L.circleMarker([ph.lat, ph.lng], { radius: 6, color: '#FFFFFF', weight: 2, fillColor: TYPE_COLOR[x.type], fillOpacity: .95 });
      c.bindTooltip(`${esc(TYPES[x.type])} · ${esc(I18N.jobTitle(t.title, t.untitled))}`, { direction: 'top', offset: [0, -6] });
      c.on('click', ev => { L.DomEvent.stopPropagation(ev); S.open = t.id; S.active = ph.id; renderSheet(); });
      c.addTo(M.photos);
    }));
  }
  if (!M.didFit) {
    M.didFit = true;
    const wide = innerWidth >= 900;
    const pad = wide ? { paddingTopLeft: [410, 120], paddingBottomRight: [60, 40] } : { paddingTopLeft: [40, 130], paddingBottomRight: [40, 40] };
    if (points.length) M.map.fitBounds(points.length === 1 ? [points[0], points[0]] : points, { ...pad, maxZoom: 15 });
  }
}
function renderMapChips() {
  const box = $('#map-chips'); if (!box) return;
  const chip = (k, l) => `<button class="chip map-chip" data-act="mapLayer" data-k="${k}" aria-pressed="${!!S.mapLayers[k]}">${l}</button>`;
  box.innerHTML = chip('photos', I18N.t("{value}Fotoğraflar", { value: ic('camera', 'xs') })) + chip('openOnly', I18N.t("{value}Açık işler", { value: ic('board', 'xs') })) + (offline() ? `<span class="pill warn">${ic('cloudoff', 'xs')}${I18N.t("Çevrimdışı")}</span>` : '');
}
function panelHead(title, sub) { return `<div class="mp-head"><div style="min-width:0"><b class="mp-title">${title}</b>${sub ? `<div class="addr">${sub}</div>` : ''}</div><button class="ib x" data-act="panelToggle" aria-label="${S.panelMin ? I18N.t("Paneli aç") : I18N.t("Paneli küçült")}">${ic(S.panelMin ? 'plus' : 'x', 's')}</button></div>`; }
function renderMapPanel() {
  const box = $('#map-panel'); if (!box) return;
  box.classList.toggle('min', !!S.panelMin);
  const here = S.here;
  if (S.mapMode === 'new' || S.mapMode === 'move') { box.innerHTML = panelPick(); return; }
  const p = proj(S.mapPick);
  if (p && S.mapDetail) { box.innerHTML = panelCustomer(p, here); return; }
  // liste: yakınımdakiler ya da açık işe göre
  const q = searchKey(S.mapQ);
  let list = S.projects.filter(x => !q || [x.client, x.name, x.short, x.address].some(v => searchKey(v).includes(q)));
  list = list.map(x => ({ p: x, d: here && x.lat != null ? distM(here.lat, here.lng, x.lat, x.lng) : null, open: openTasksOf(x).length }));
  list.sort((a, b) => here ? ((a.d ?? 9e9) - (b.d ?? 9e9)) : (b.open - a.open));
  const noLoc = S.projects.filter(x => x.lat == null).length;
  box.innerHTML = panelHead(here ? I18N.t("Yakınımdakiler") : I18N.t("Müşteriler"), here ? `±${Math.round(here.acc ?? 0)} m` : '')
    + `<div class="mp-body">${list.length ? list.map(({ p: x, d, open }) => `<button class="mini" data-act="mapSelect" data-id="${x.id}">
        <span class="cdot ${open ? '' : 'idle'}">${open}</span>
        <span style="min-width:0"><b>${esc(x.client || x.name)}</b><span class="addr" style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.address || I18N.t("Adres yok"))}</span></span>
        <span class="muted num">${d != null ? fmtDist(d) : x.lat == null ? ic('pin', 'xs') : ''}</span></button>`).join('') : empty('search', I18N.t("Eşleşen müşteri yok"))}
      ${noLoc ? `<p class="muted row" style="font-size:13px;margin:6px 2px 0">${ic('pin', 'xs')}${I18N.t("{value} müşterinin konumu yok", { value: noLoc })}</p>` : ''}</div>`;
}
function panelCustomer(p, here) {
  const open = openTasksOf(p);
  const done = S.tasks.filter(t => t.project_id === p.id && t.status === 'done').length;
  const d = here && p.lat != null ? distM(here.lat, here.lng, p.lat, p.lng) : null;
  return panelHead(esc(p.client || p.name), esc(p.name)) + `<div class="mp-body">
    <div class="mp-addr">${p.address ? esc(p.address) : `<span class="muted">${I18N.t("Adres yok")}</span>`}${p.address_source && SRC_LABEL[p.address_source] ? ` <span class="gps-src">${SRC_LABEL[p.address_source]}</span>` : ''}</div>
    ${p.suggested_address ? `<div class="note"><b>${I18N.t("Fotoğraflardan farklı bir adres bulundu:")}</b> ${esc(p.suggested_address)}
      ${canCust() ? `<div class="row" style="margin-top:6px"><button class="btn primary" data-act="applySug" data-id="${p.id}">${I18N.t("Bu adresi kullan")}</button><button class="btn" data-act="dismissSug" data-id="${p.id}">${I18N.t("Yoksay")}</button></div>` : ''}</div>` : ''}
    ${p.contact ? `<div class="addr row">${ic('user', 'xs')}${esc(p.contact)}</div>` : ''}
    <div class="row muted num" style="font-size:12.5px">${p.lat != null ? `${coord(p.lat)}°, ${coord(p.lng)}° · ${SRC_LABEL[p.location_source] || ''}` : I18N.t("Konum yok")}${d != null ? I18N.t(" · Sana {distance}", { distance: fmtDist(d) }) : ''}</div>
    <div class="row">
      ${p.lat != null ? `<a class="btn primary" href="${dirUrl(p)}" target="_blank" rel="noopener">${ic('nav', 's')}${I18N.t("Yol tarifi")}</a>` : ''}
      ${p.phone ? `<a class="btn icon" href="tel:${esc(p.phone.replace(/[^\d+]/g, ''))}" aria-label="${esc(I18N.t("Ara"))}" title="${esc(I18N.t("Ara"))}">${ic('phone', 's')}</a>` : ''}
      <button class="btn icon" data-act="mapBack" aria-label="${esc(I18N.t("Listeye dön"))}" title="${esc(I18N.t("Listeye dön"))}">${ic('list', 's')}</button>
      ${canCust() ? `<button class="btn icon" data-act="pickMove" data-id="${p.id}" aria-label="${p.lat != null ? I18N.t("Konumu düzelt") : I18N.t("Konum ekle")}" title="${p.lat != null ? I18N.t("Konumu düzelt") : I18N.t("Konum ekle")}">${ic('target', 's')}</button>` : ''}
      <button class="btn" data-act="admEdit" data-kind="customer" data-id="${p.id}">${ic('building', 's')}${I18N.t("Müşteri profili")}</button>
    </div>
    <div class="sec-h" style="margin:8px 0 0"><h4>${ic('board', 's')}${I18N.t("Açık işler {n}", { n: open.length })}</h4><span class="muted row">${ic('check', 'xs')}${done}</span></div>
    ${open.length ? open.map(t => `<button class="mini" data-act="open" data-id="${t.id}">${coverPid(t) ? `<img src="${thumb(coverPid(t))}" alt="">` : '<span></span>'}<span style="min-width:0"><b>${esc(I18N.jobTitle(t.title, t.untitled))}</b><span class="due ${dueCls(t)}">${esc(t.location_name ? t.location_name + ' · ' : '')}${dueLabel(t)}</span></span>${stPill(t.status)}</button>`).join('') : empty('check', I18N.t("Açık iş yok"))}
  </div>`;
}
function panelPick() {
  const isNew = S.mapMode === 'new';
  const p = isNew ? null : proj(S.mapPick);
  const pk = S.pickPoint;
  const title = isNew ? I18N.t("Yeni müşteri") : I18N.t("Konum: {value}", { value: esc(p?.client || p?.name || '') });
  if (!pk) return panelHead(title, I18N.t("Haritada müşterinin yerine dokun ya da bulunduğun yeri kullan"))
    + `<div class="mp-body"><div class="row">${window.isSecureContext ? `<button class="btn primary" data-act="pickHere">${I18N.t("Bulunduğum yeri kullan")}</button>` : ''}<button class="btn" data-act="pickCancel">${I18N.t("Vazgeç")}</button></div></div>`;
  const addr = S.pickAddr;
  const addrLine = addr === undefined ? `<span class="muted">${I18N.t("Adres aranıyor…")}</span>` : addr ? esc(addr) : `<span class="muted">${I18N.t("Adres bulunamadı, elle yaz.")}</span>`;
  if (!isNew) return panelHead(title, `${coord(pk.lat)}°, ${coord(pk.lng)}°`) + `<div class="mp-body">
    <div class="mp-addr">${addrLine}</div>
    <label class="row" style="font-size:13px;gap:6px"><input type="checkbox" id="mv-addr" ${addr ? 'checked' : 'disabled'}> ${I18N.t("Adresi de bununla değiştir")}</label>
    <div class="row"><button class="btn primary" data-act="pickSaveMove">${I18N.t("Konumu kaydet")}</button><button class="btn" data-act="pickCancel">${I18N.t("Vazgeç")}</button></div></div>`;
  return panelHead(title, `${coord(pk.lat)}°, ${coord(pk.lng)}°`) + `<div class="mp-body">
    <form class="stack" data-form="mapCustomer">
      <input id="mc-client" class="input" placeholder="${esc(I18N.t("Müşteri adı"))}" required data-keep>
      <input id="mc-name" class="input" placeholder="${esc(I18N.t("Saha adı (örn. Kuzguncuk · Ev)"))}" data-keep>
      <input id="mc-contact" class="input" type="tel" placeholder="${esc(I18N.t("Telefon"))}" data-keep>
      <input id="mc-address" class="input" placeholder="${esc(I18N.t("Adres"))}" value="${esc(addr || '')}" data-addr="${esc(addr || '')}">
      <div class="row"><button class="btn primary" type="submit">${I18N.t("Müşteriyi ekle")}</button><button class="btn" type="button" data-act="pickCancel">${I18N.t("Vazgeç")}</button></div>
    </form></div>`;
}
function removeTemp() { if (M.temp) { M.temp.remove(); M.temp = null; } }
async function setPickPoint(latlng) {
  S.pickPoint = { lat: +latlng.lat.toFixed(6), lng: +latlng.lng.toFixed(6) };
  S.pickAddr = undefined;
  removeTemp();
  M.temp = L.marker([S.pickPoint.lat, S.pickPoint.lng], { draggable: true, icon: L.divIcon({ className: 'cpin-wrap', iconSize: [0, 0], html: '<div class="cpin new"><b>+</b></div>' }) }).addTo(M.map);
  M.temp.on('dragend', e => setPickPoint(e.target.getLatLng()));
  S.panelMin = false; renderMapPanel();
  if (innerWidth < 900) $('#map-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });  // telefonda form harita altında
  const want = S.pickPoint;
  try { const r = await api('GET', `/api/geocode?lat=${want.lat}&lng=${want.lng}`); if (S.pickPoint === want) S.pickAddr = r.address; }
  catch (e) { if (S.pickPoint === want) S.pickAddr = null; }
  if (S.pickPoint === want) renderMapPanel();
}
function onMapClick(latlng) {
  if (S.mapMode === 'new' || S.mapMode === 'move') { setPickPoint(latlng); return; }
  if (S.mapDetail) { S.mapDetail = false; S.mapPick = null; updateMapLayers(); renderMapPanel(); }
}
function showMe(pos, fly) {
  if (!M.map) return;
  const ll = [pos.lat, pos.lng];
  if (!M.me) {
    M.meAcc = L.circle(ll, { radius: pos.acc || 30, color: '#1A73E8', weight: 1, fillColor: '#1A73E8', fillOpacity: .12, interactive: false }).addTo(M.map);
    M.me = L.circleMarker(ll, { radius: 8, color: '#FFFFFF', weight: 3, fillColor: '#1A73E8', fillOpacity: 1 }).addTo(M.map);
    M.me.bindTooltip(I18N.t("Buradasın"), { direction: 'top', offset: [0, -8] });
  } else { M.me.setLatLng(ll); M.meAcc.setLatLng(ll).setRadius(pos.acc || 30); }
  if (fly || M.follow) M.map.flyTo(ll, Math.max(M.map.getZoom(), 16), { duration: .6 });
}
function startWatch(fly) {
  if (!window.isSecureContext || !navigator.geolocation) { toast(`${I18N.t("Konum için güvenli bağlantı gerekli: bu telefonda")} <b>http://localhost:8080</b> ${I18N.t("ya da tünel adresi.")}`); return; }
  M.follow = !!fly; $('#fab-me')?.classList.toggle('on', M.follow);
  if (S.here && fly) showMe(S.here, true);
  if (M.watch != null) return;
  M.watch = navigator.geolocation.watchPosition(p => {
    const pos = { lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6), acc: Math.round(p.coords.accuracy), t: Date.now() };
    const first = !S.here;
    S.here = pos; lastPos = pos;
    showMe(pos, first && fly);
    const moved = !M.lastPanelPos || distM(M.lastPanelPos.lat, M.lastPanelPos.lng, pos.lat, pos.lng) > 15;
    if (moved) { M.lastPanelPos = pos; renderMapPanel(); }
  }, err => {
    if (err.code === 1) {
      toast(I18N.t("Konum izni verilmedi. Tarayıcı ayarlarından bu site için konuma izin ver."));
      navigator.geolocation.clearWatch(M.watch); M.watch = null;
    } else if (!S.here) toast(I18N.t("Konum henüz alınamadı. GPS açık mı, gökyüzünü görüyor musun?"));
  }, { enableHighAccuracy: true, maximumAge: 10000, timeout: 20000 });
}

/* ---------- rapor ---------- */
let REPORT_TYPES;
const REPORT_PERIODS = ['daily', 'weekly', 'monthly'];
let WEEKDAYS;

function documentMark(doc) {
  return `<div class="document-mark"><div><b>${I18N.t("Belge no · {value}", { value: esc(doc.number) })}</b>
    <small>${dateTime(doc.issued_at)}</small></div>
    ${doc.url ? `<a href="${esc(doc.url)}" aria-label="${esc(I18N.t("Belge doğrulama QR kodu"))}" rel="noreferrer">${qrSvg(doc.url)}</a>` : ''}</div>`;
}

function reportSchedulePanel() {
  if (!isMgr()) return '';
  const schedule = S.reportSchedule;
  if (!schedule) return `<button class="btn" data-act="showReportSchedule">${I18N.t("Otomatik rapor ayarları")}</button>`;
  const options = [['off', I18N.t("Kapalı")], ['daily', I18N.t("Günlük")], ['weekly', I18N.t("Haftalık")]];
  return `<form class="panel stack" data-form="reportSchedule">
    <h3>${I18N.t("Otomatik raporlar")}</h3>
    <label class="field">${I18N.t("Gönderim sıklığı")}<select class="select" name="frequency" data-change="reportFrequency">
      ${options.map(([kind, label]) => `<option value="${kind}" ${schedule.frequency === kind ? 'selected' : ''}>${label}</option>`).join('')}
    </select></label>
    <label class="field">${I18N.t("Gönderim saati (sunucu saati)")}<input class="input" type="time" name="send_at" required value="${esc(schedule.send_at)}"></label>
    <label class="field" data-report-weekday ${schedule.frequency === 'weekly' ? '' : 'hidden'}>${I18N.t("Gönderim günü")}<select class="select" name="weekday">
      ${WEEKDAYS.map((day, i) => `<option value="${i}" ${schedule.weekday === i ? 'selected' : ''}>${day}</option>`).join('')}
    </select></label>
    <div class="bar"><button class="btn primary">${I18N.t("Kaydet")}</button><button type="button" class="btn" data-act="hideReportSchedule">${I18N.t("Kapat")}</button></div>
  </form>`;
}

function reportPicker() {
  const filters = S.reportFilters || {};
  const kind = filters.kind || 'daily';
  return `<div class="stack no-print"><form class="panel stack" data-form="generateReport">
    <label class="field">${I18N.t("Rapor türü")}<select class="select" name="kind" data-change="reportKind">
      ${Object.entries(REPORT_TYPES).map(([id, title]) => `<option value="${id}" ${id === kind ? 'selected' : ''}>${title}</option>`).join('')}
    </select></label>
    <label class="field" data-report-date ${REPORT_PERIODS.includes(kind) ? '' : 'hidden'}>${I18N.t("Rapor tarihi")}
      <input class="input" type="date" name="date" value="${esc(filters.date || todayStr())}" ${REPORT_PERIODS.includes(kind) ? 'required' : 'disabled'}>
    </label>
    <label class="field" data-report-customer ${kind === 'customer' ? '' : 'hidden'}>${I18N.t("Müşteri")}
      <select class="select" name="project_id" ${kind === 'customer' ? 'required' : 'disabled'}>
        <option value="">${I18N.t("Müşteri seç")}</option>
        ${S.allProjects.map(p => `<option value="${esc(p.id)}" ${p.id === (filters.project_id || S.repProj) ? 'selected' : ''}>${esc(p.client || p.name)}</option>`).join('')}
      </select>
    </label>
    <div class="bar"><button class="btn primary">${I18N.t("Rapor oluştur")}</button>
      <button type="button" class="btn" data-act="allReports">${I18N.t("Fotoğraflı müşteri raporu")}</button></div>
  </form>${reportSchedulePanel()}</div>`;
}

function reportTable(columns, rows) {
  return `<div class="report-table"><table><thead><tr>${columns.map(label => `<th scope="col">${esc(label)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map((value, i) => `<td data-label="${esc(columns[i])}">${esc(value === '' ? '—' : value)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}

function reportGroupRows(report) {
  return report.groups.map(group => [report.group_label === 'Ekip' ? teamLabel(group.name) : I18N.t(group.name),
    group.active, group.completed, group.tomorrow]);
}

function teamLabel(name) {
  return name.endsWith(' ekibi') ? I18N.t("{name} ekibi", { name: name.slice(0, -6) }) : I18N.t(name);
}

function reportRows(report) {
  return report.rows.map(row => row.map((value, i) => {
    switch (report.column_keys?.[i]) {
      case 'team': return teamLabel(value);
      case 'status': case 'assignee': case 'coverage': return I18N.t(value);
      case 'opened': case 'completed': case 'due': case 'warranty': return value ? I18N.date(value) : '';
      case 'events': return value.split(', ').map(label => I18N.t(label)).join(', ');
      default: return value;
    }
  }));
}

function generatedReportView({report, document: doc}) {
  const period = report.start === report.end ? I18N.date(report.end) : `${I18N.date(report.start)} – ${I18N.date(report.end)}`;
  return `<div class="bar no-print">
    <button class="btn" data-act="go" data-view="report">${I18N.t("Raporlara dön")}</button>
    <button class="btn primary" data-act="print">${I18N.t("PDF / Yazdır")}</button>
    <button class="btn" data-act="downloadReport">${I18N.t("CSV indir")}</button></div>
    <article class="report generated-report">
      <div class="rep-head"><div><h3>${esc(I18N.t(report.title))}</h3><div>${esc(report.customer || '')}</div><time>${esc(period)}</time></div>
      ${documentMark(doc)}</div>
      <div class="report-summary">${report.summary.map(item => `<div><b>${item.count}</b><span>${esc(I18N.t(item.name))}</span></div>`).join('')}</div>
      ${report.groups.length ? `<section class="stack"><h3>${I18N.t("İş yükü")}</h3>
        ${reportTable([I18N.t(report.group_label), I18N.t("Açık iş"), I18N.t("Tamamlanan"), I18N.t("Ertesi gün")], reportGroupRows(report))}</section>` : ''}
      ${report.rows.length ? reportTable(report.columns.map(label => I18N.t(label)), reportRows(report)) : `<p>${I18N.t("Bu kapsamda iş yok.")}</p>`}
    </article>`;
}

function downloadReport() {
  const {report, document: doc} = S.generatedReport;
  const lines = [
    [I18N.t("Belge no"), doc.number], [I18N.t("Düzenlenme tarihi"), doc.issued_at], [I18N.t("Rapor"), I18N.t(report.title)],
    [I18N.t("Başlangıç"), report.start], [I18N.t("Bitiş"), report.end]
  ];
  if (report.customer) lines.push([I18N.t("Müşteri"), report.customer]);
  if (doc.url) lines.push([I18N.t("Doğrulama bağlantısı"), doc.url]);
  lines.push([], report.summary.map(item => I18N.t(item.name)), report.summary.map(item => item.count));
  if (report.groups.length) {
    lines.push([], [I18N.t(report.group_label), I18N.t("Açık iş"), I18N.t("Tamamlanan"), I18N.t("Ertesi gün")]);
    for (const group of reportGroupRows(report)) lines.push(group);
  }
  lines.push([], report.columns.map(label => I18N.t(label)));
  const csvCell = value => {
    const text = String(value ?? '');
    const safe = /^[=+@-]/.test(text.trimStart()) || /^[\t\r\n]/.test(text) ? "'" + text : text;
    return '"' + safe.replace(/"/g, '""') + '"';
  };
  const csv = '\ufeff' + [...lines, ...reportRows(report)].map(row => row.map(csvCell).join(';')).join('\r\n') + '\r\n';
  const filename = `${doc.number}.csv`;
  if (window.FotoPrint?.saveReportCsv) {
    window.FotoPrint.saveReportCsv(filename, csv);
    return;
  }
  const url = URL.createObjectURL(new Blob([csv], {type: 'text/csv;charset=utf-8'}));
  const anchor = Object.assign(document.createElement('a'), {href: url, download: filename});
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

function printReportScope() {
  if (S.generatedReport) return null;
  let items, options = {kind: 'delivery'};
  if (S.reports) items = S.reports.map(task).filter(Boolean);
  else if (S.reportTask) items = [task(S.reportTask)].filter(Boolean);
  else {
    items = S.tasks.filter(t => t.project_id === S.repProj);
    options = {kind: 'customer_preview', project_id: S.repProj};
  }
  return {...options, items: items.map(t => ({id: t.id, version: t.version}))};
}

function activityText(text) {
  if (I18N.lang === 'tr') return text;
  const status = /^Durumu “([^”]+)” yaptı(: [\s\S]*)?$/.exec(text);
  if (status) return I18N.t("Durumu “{status}” yaptı{detail}", { status: I18N.t(status[1]), detail: status[2] || '' });
  const date = /^Son tarihi (\d{4}-\d{2}-\d{2}) yaptı$/.exec(text);
  if (date) return I18N.t("Son tarihi {date} yaptı", { date: I18N.date(date[1]) });
  const assigned = /^(.+) kişisine atadı$/s.exec(text);
  if (assigned) return I18N.t("{name} kişisine atadı", { name: assigned[1] });
  const photo = /^(.*?) fotoğrafı ekledi$/.exec(text);
  if (photo) return I18N.t("{type} fotoğrafı ekledi", { type: I18N.t(photo[1]) });
  const prefix = /^(Planlı bakım oluşturuldu|Bakım işi açıldı|İş şablonu uygulandı|Beklemeye aldı|Onayladı|Geri gönderdi|Kontrol maddesi ekledi|Kontrol maddesini sildi|QR ile müşteri imzası alındı|Müşteri imzası alındı|Malzeme kullandı|Son tarih|Öncelik|Arşiv|Atanan)( · |: )([\s\S]+)$/.exec(text);
  if (prefix) {
    const [, label, separator, detail] = prefix;
    const heading = I18N.t(label) + separator;
    if (/^Beklemeye aldı$/.test(label)) {
      const [reason, ...note] = detail.split(' · ');
      return heading + [I18N.t(reason), ...note].join(' · ');
    }
    if (/^(Öncelik|Arşiv)$/.test(label)) return heading + detail.split(' → ').map(part => I18N.t(part)).join(' → ');
    if (/^Son tarih$/.test(label)) return heading + detail.split(' → ').map(value => I18N.date(value)).join(' → ');
    return heading + detail;
  }
  return I18N.t(text);
}

function deliveryReport(t, mark = '') {
  const p = proj(t.project_id);
  const pictures = [firstOf(t,'before'),lastOf(t,'progress') || lastOf(t,'issue'),lastOf(t,'after')].filter(Boolean);
  const timeline = [[t.created_at,I18N.t("İş açıldı")]];
  if (t.started) timeline.push([t.started,I18N.t("Çalışma başladı")]);
  for (const a of t.activity) {
    if (/^Durumu “/.test(a.text)) timeline.push([a.at, activityText(a.text.split(':')[0])]);
    else if (/^Onayladı/.test(a.text)) timeline.push([a.at, I18N.t("Onaylandı")]);
    else if (/^Beklemeye aldı/.test(a.text)) timeline.push([a.at, I18N.t("Beklemeye alındı")]);
    else if (/^Geri gönderdi/.test(a.text)) timeline.push([a.at, I18N.t("Revizyon istendi")]);
    else if (/^Çalışmaya devam etti$/.test(a.text)) timeline.push([a.at, I18N.t("Çalışmaya devam etti")]);
  }
  timeline.sort((a,b)=>a[0].localeCompare(b[0]));
  return `<div class="bar no-print"><button class="btn" data-act="open" data-id="${t.id}">${I18N.t("İşe dön")}</button>
    <button class="btn" data-act="allReports">${I18N.t("Müşteri raporları")}</button>
    <button class="btn primary" data-act="print">${I18N.t("PDF / Yazdır")}</button></div>
    <article class="report delivery-page">
      <div class="rep-head"><div><small>${I18N.t("FotoTakip · {value} · v{value2}", { value: esc(t.no_label), value2: t.version })}</small>
      <h3>${t.status==='done'?I18N.t("Servis teslim formu"):I18N.t("Servis durum raporu")}</h3></div><b>${stName(t.status)}</b>${mark}</div>
      <h2>${esc(I18N.jobTitle(t.title, t.untitled))}</h2>
      <div class="delivery-facts"><div><small>${I18N.t("Müşteri")}</small><b>${esc(p?.client||p?.name)}</b>${esc(p?.address)}</div>
        <div><small>${I18N.t("Sorumlu")}</small><b>${esc(nameOf(t.assignee_id))}</b>${I18N.t("Hedef tarih · {value}", { value: I18N.date(t.due) })}</div></div>
      <h3>${I18N.t("İş süreci")}</h3><div class="timeline">${timeline.map(([date,event])=>`<div><time>${dateTime(date)}</time> ${esc(event)}</div>`).join('')}</div>
      <div class="delivery-images">${pictures.map(ph=>`<figure><img alt="${TYPES[ph.type]}" src="${full(ph.pid)}"><figcaption>${TYPES[ph.type]} · ${fmtTime(S.photos[ph.pid]?.taken_at)}</figcaption></figure>`).join('')}</div>
      ${[[I18N.t("Yapılan işlemler ve sonuç"),t.delivery],[I18N.t("Kullanılan malzemeler"),t.materials],[I18N.t("Öneriler, eksikler ve garanti"),t.advice]].filter(a=>a[1]).map(([label,text])=>`<section><h3>${label}</h3><p>${esc(text)}</p></section>`).join('')}
      ${t.warranty?`<b>${I18N.t("Garanti sonu · {value}", { value: I18N.date(t.warranty) })}</b>`:''}
      <div class="delivery-sign">${t.signature ? `<img alt="${esc(I18N.t("Müşteri imzası"))}" src="/files/signature/${t.id}?v=${encodeURIComponent(t.signature.at)}"><div><b>${esc(t.signature.signer)}</b><br>${dateTime(t.signature.at)}</div>` : I18N.t("Müşteri imzası alınmadı")}</div>
    </article>`;
}

function workActions(t) {
  return `<section class="panel stack">
    ${!['review','done'].includes(t.status) ? `<div class="bar">
      ${t.status === 'hold' ? `<span class="note job-hold">${ST_ICON.hold}<span>${esc(holdLabel(t))}${t.remind_on ? ` · ${fmtDate(t.remind_on)}` : ''}</span></span>` : ''}
      ${!t.started || t.status === 'hold' ? `<button class="btn" data-act="beginWork">${t.status === 'hold' ? I18N.t("Devam et") : I18N.t("Sahada başla")}</button>` : `<span>${I18N.t("Başlangıç · {value}", { value: fmtTime(t.started) })}</span>`}
      <button class="btn" data-act="pauseWork">${t.status === 'hold' ? I18N.t("Beklemeyi düzenle") : I18N.t("Beklemeye al")}</button></div>` : ''}
    ${planPanel(t)}
    <details class="delivery-fields"><summary>${I18N.t("Müşteriye teslim bilgileri")}</summary>
      <form class="stack" data-form="delivery">
      ${[['delivery',I18N.t("Yapılan işlemler ve sonuç")],['materials',I18N.t("Malzemeler")],['advice',I18N.t("Öneriler, eksikler ve garanti")]].map(([key,label])=>`<label class="field">${label}<textarea class="input" name="${key}" maxlength="1200" data-keep id="pub-${t.id}-${key}">${esc(t[key])}</textarea></label>`).join('')}
      <button class="btn primary">${I18N.t("Kaydet ve önizle")}</button></form></details>
    <button class="btn" data-act="deliveryPdf" data-id="${t.id}">${ic('report','s')}${I18N.t("Teslim PDF’i")}</button>
  </section>`;
}

function viewReport() {
  if (S.generatedReport) return generatedReportView(S.generatedReport);
  const printed = S.printedDocument;
  const mark = printed && printed.scope === JSON.stringify(printReportScope()) ? printed.mark : '';
  if (S.reports) return `<div class="bar no-print"><button class="btn primary" data-act="print">${I18N.t("Seçimi yazdır")}</button><button class="btn" data-act="go" data-view="board">${I18N.t("İşlere dön")}</button></div>` + S.reports.map(task).filter(Boolean).map(t => {
    const report = deliveryReport(t, mark);
    return report.slice(report.indexOf('<article'));
  }).join('');
  if (S.reportTask && task(S.reportTask)) return deliveryReport(task(S.reportTask), mark);
  if (S.reportMode !== 'photos') return reportPicker();
  const p = proj(S.repProj);
  if (!p) return empty('report', I18N.t("Rapor için müşteri yok"), `<button class="btn" data-act="go" data-view="report">${I18N.t("Raporlara dön")}</button>`);
  const ts = S.tasks.filter(t => t.project_id === p.id);
  const fin = ts.filter(t => t.status === 'done' || t.status === 'review');
  const withPair = fin.filter(t => firstOf(t, 'before') && lastOf(t, 'after'));
  const missing = fin.filter(t => !(firstOf(t, 'before') && lastOf(t, 'after')));
  return `<div class="bar no-print"><button class="btn" data-act="go" data-view="report">${I18N.t("Raporlara dön")}</button><label class="vh" for="rep-proj">${I18N.t("Müşteri")}</label><select id="rep-proj" class="select grow" style="flex:1 1 200px" data-change="repProj">${S.projects.map(x => `<option value="${x.id}"${x.id === p.id ? ' selected' : ''}>${esc(x.client || x.name)}</option>`).join('')}</select>
    <button class="btn primary" data-act="print">${ic('download', 's')}PDF</button></div>
  <div class="no-print bar">${ts.map(t=>`<button class="btn" data-act="deliveryPdf" data-id="${t.id}">${I18N.t("{value} · Tek iş PDF", { value: esc(t.no_label) })}</button>`).join('')}</div>
  <article class="report">
    <div class="rep-head"><div><h3>${esc(p.client || p.name)}</h3><div class="muted">${esc(p.address)}</div></div>
      <dl class="kv"><dt>${I18N.t("Rapor tarihi")}</dt><dd class="num">${fmtDate(todayStr())} ${new Date().getFullYear()}</dd><dt>${I18N.t("Hazırlayan")}</dt><dd>${esc(S.me.name)}</dd></dl>${mark}</div>
    <div class="stats"><div><b>${ts.length}</b><span>${I18N.t("iş")}</span></div><div><b>${ts.filter(t => t.status === 'done').length}</b><span>${I18N.t("tamamlandı")}</span></div><div><b>${ts.filter(t => t.status === 'review').length}</b><span>${I18N.t("onayda")}</span></div><div><b>${ts.filter(isLate).length}</b><span>${I18N.t("gecikmede")}</span></div></div>
    ${withPair.length ? withPair.map(t => { const b = S.photos[firstOf(t, 'before').pid], a = S.photos[lastOf(t, 'after').pid];
      return `<section class="pair"><div class="bar"><b class="grow">${esc(t.no_label)} ${esc(I18N.jobTitle(t.title, t.untitled))}</b>${stPill(t.status)}</div>
        <div class="pair-imgs"><figure><img src="${full(b.id)}" alt="${esc(I18N.t("Önce"))}"><span class="glass tg before">${I18N.t("Önce")}</span><figcaption class="num">${fmtTime(b.taken_at)}</figcaption></figure>
        <figure><img src="${full(a.id)}" alt="${esc(I18N.t("Sonra"))}"><span class="glass tg after">${I18N.t("Sonra")}</span><figcaption class="num">${fmtTime(a.taken_at)}</figcaption></figure></div>
        ${t.checklist.length ? `<div class="muted" style="font-size:13px">${t.checklist.map(c => `${c.done ? '✓' : '○'} ${esc(c.text)}`).join('  ')}</div>` : ''}
        ${t.signature ? `<div class="row"><img src="/files/signature/${t.id}?v=${encodeURIComponent(t.signature.at)}" alt="${esc(I18N.t("Müşteri imzası"))}" style="max-height:70px;background:#fff;border-radius:6px"><span class="muted" style="font-size:13px">${esc(t.signature.signer)}, ${fmtTime(t.signature.at)}</span></div>` : ''}</section>`; }).join('')
      : empty('image', I18N.t("Önce/sonra fotoğrafı tamamlanmış iş yok"))}
    ${missing.length ? `<div class="note">${ic('alert', 's')}<span>${I18N.t("Önce/sonra çifti eksik: {value}", { value: missing.map(t => esc(t.no_label)).join(', ') })}</span></div>` : ''}
  </article>`;
}

/* ---------- profil ---------- */
function viewProfile() {
  const secure = window.isSecureContext;
  const sw = s => `<button class="sw" data-act="theme" data-theme="${s.id}" aria-pressed="${S.theme === s.id}" style="--b:${s.b};--s:${s.s};--k:${s.k};--a:${s.a}"><span class="ph"><i></i><i></i><i></i><i class="a"></i></span>${s.name}</button>`;
  const cur = bgOf();
  return `<section class="panel me-head"><div class="me-cover bgfill ${cur.kind}" style="${bgStyle(cur)}" aria-hidden="true"></div>
    <div class="me-id"><span class="avatar big">${esc(S.me.short)}</span><div class="grow" style="min-width:0"><h2>${esc(S.me.name)}</h2><div class="row muted">${roleBadge(S.me.role)}<span>@${esc(S.me.username)}</span></div></div></div></section>
  <section class="panel"><div class="sec-h"><h4>${ic('palette', 's')}${I18N.t("Görünüm")}</h4></div><div class="styles" role="group" aria-label="${esc(I18N.t("Stil"))}">${STYLES.map(sw).join('')}</div></section>
  <label class="panel field">${I18N.t("Dil")}<select class="select" data-change="language">
    <option value="auto" ${I18N.preference === 'auto' ? 'selected' : ''}>${I18N.t("Sistem ({language})", { language: I18N.languages[I18N.system()].name })}</option>
    ${Object.entries(I18N.languages).map(([code, {name}]) =>
      `<option value="${code}" lang="${code}" ${I18N.preference === code ? 'selected' : ''}>${name}</option>`).join('')}
  </select></label>
  <label class="panel field">${I18N.t("Çalışma durumum")}<select class="select" data-change="availability">${Object.entries(availability).map(([v,label])=>`<option value="${v}" ${user(S.me.id)?.availability===v?'selected':''}>${label}</option>`).join('')}</select></label>
  ${bgPicker()}
  <section class="panel menu">
    ${canDispatch() ? `<button class="mi" data-act="go" data-view="admin">${ic('shield')}<span><b>${I18N.t("Yönetim")}</b></span>${ic('chevron', 's')}</button>` : ''}
    ${S.settings.commercial_enabled ? `<button class="mi" data-act="go" data-view="stock">${ic('archive')}<span><b>${I18N.t("Zimmet stoğum")}</b></span>${ic('chevron', 's')}</button>` : ''}
    <button class="mi" data-act="go" data-view="report">${ic('report')}<span><b>${I18N.t("Raporlar")}</b></span>${ic('chevron', 's')}</button>
    <button class="mi" data-act="qr" data-kind="user" data-id="${S.me.id}">${ic('user')}<span><b>${I18N.t("Giriş QR kodum")}</b><small>${I18N.t("Adres ve kullanıcı adı")}</small></span>${ic('chevron','s')}</button>
    <button class="mi" data-act="sessions">${ic('shield')}<span><b>${I18N.t("Açık oturumlar")}</b><small>${I18N.t("Diğer oturumları gör ve kapat")}</small></span>${ic('chevron','s')}</button>
    <button class="mi" data-act="modal" data-kind="pw">${ic('key')}<span><b>${I18N.t("Parola")}</b></span>${ic('chevron', 's')}</button>
    <button class="mi" data-act="flush" ${S.queueCount ? '' : 'disabled'}>${ic('upload')}<span><b>${I18N.t("Yükleme kuyruğu")}</b><small>${S.queueCount ? `${S.queueCount} bekliyor` : I18N.t("Boş")}</small></span>${S.queueCount ? ic('chevron', 's') : ''}</button>
    <div class="mi">${ic('cloudoff')}<span><b>${I18N.t("Çevrimdışı dene")}</b></span><label class="switch"><input type="checkbox" id="sw-off" data-change="forceOffline" ${S.forceOffline ? 'checked' : ''} aria-label="${esc(I18N.t("Çevrimdışı test modu"))}"><span></span></label></div>
    <div class="mi">${ic(secure ? 'lock' : 'alert')}<span><b>${I18N.t("Bağlantı")}</b><small>${esc(location.host)}</small></span><span class="pill ${secure ? 'ok' : 'bad'}">${secure ? I18N.t("Güvenli") : 'HTTP'}</span></div>
    <button class="mi bad" data-act="logout">${ic('logout')}<span><b>${I18N.t("Çıkış yap")}</b></span></button>
  </section>`;
}

/* Arka plan seçici: mesleğim, düz, paletler, kendi fotoğrafım. Sahibin kuralları kilitleyebilir. */
function bgPicker() {
  const st = S.settings, mine = S.me.bg || '';
  const head = `<div class="sec-h"><h4>${ic('image', 's')}${I18N.t("Arka plan")}</h4></div>`;
  if (st.bg_enabled === false) return `<section class="panel">${head}<div class="note">${ic('lock', 's')}<span>${I18N.t("Arka planlar sahip tarafından kapatıldı")}</span></div></section>`;
  if (st.bg_choice === false) { const b = professionBg(); return `<section class="panel">${head}<div class="note">${ic('lock', 's')}<span>${I18N.t("Arka planı mesleğin belirliyor:")} <b>${esc(b.label)}</b></span></div></section>`; }
  const sel = v => mine === v || (v === 'photo' && mine.startsWith('photo:'));
  const tile = (v, b, label, extra = '') => `<button class="bgt bgfill ${b.kind}" data-act="bgPick" data-bg="${v}" aria-pressed="${sel(v)}" style="${bgStyle(b)}"><span class="bgl">${extra}${esc(label)}</span></button>`;
  const prof = professionBg();
  const photo = mine.startsWith('photo:') && st.bg_upload !== false;
  return `<section class="panel">${head}
    <div class="bgs" role="group" aria-label="${esc(I18N.t("Arka plan"))}">
      ${tile('', prof, I18N.t("Mesleğim"), ic('sparkle', 'xs'))}
      ${tile('none', { kind: 'none' }, I18N.t("Düz"))}
      ${st.bg_upload !== false ? (photo
        ? `<div class="bgt-wrap">${tile('photo', bgOf(mine), I18N.t("Fotoğrafım"), ic('image', 'xs'))}<button class="ib bgx" data-act="bgDel" aria-label="${esc(I18N.t("Fotoğrafı kaldır"))}" title="${esc(I18N.t("Kaldır"))}">${ic('trash', 's')}</button></div>`
        : `<label class="bgt add">${ic('upload')}<span class="bgl">${I18N.t("Fotoğraf yükle")}</span><input class="vh" type="file" accept="image/jpeg,image/png,image/webp" data-change="bgFile"></label>`) : ''}
      ${PALS.map(p => tile('pal:' + p.id, { kind: 'pal', pal: p, color: p.color }, I18N.t(p.name))).join('')}
    </div></section>`;
}

/* ---------- yönetim paneli ---------- */
function viewAdmin() {
  if (!canDispatch()) return viewProfile();
  const activeN = S.allProjects.filter(p => !p.archived).length;
  const tabs = [['customers', I18N.t("Müşteriler"), 'building', activeN], ['team', isMgr() ? I18N.t("Ekip") : I18N.t("Ekibim"), 'users', S.users.length]];
  if (isMgr()) tabs.push(['skills', I18N.t("Yetenekler"), 'wrench', S.skills.length], ['templates', I18N.t("İş şablonları"), 'checklist', S.templates.length], ['satisfaction', I18N.t("Memnuniyet"), 'chat', null], ['system', I18N.t("Sistem"), 'gear', null]);
  if (isMgr() && S.settings.commercial_enabled) tabs.splice(2, 0, ['commercial', I18N.t("Ticari modüller"), 'archive', null]);
  if (!tabs.some(t => t[0] === S.admTab)) S.admTab = 'customers';
  return `<div class="tabs no-print" role="tablist" aria-label="${esc(I18N.t("Yönetim"))}">${tabs.map(([k, l, i, n]) => `<button role="tab" data-act="admTab" data-tab="${k}" aria-selected="${S.admTab === k}">${ic(i, 's')}${l}${n != null ? `<span class="n">${n}</span>` : ''}</button>`).join('')}</div>`
    + { customers: admCustomers, team: admTeam, skills: admSkills, templates: admTemplates, satisfaction: admSatisfaction, system: admSystem, commercial: viewCommercial }[S.admTab]();
}

function admTemplates() {
  return `<section class="panel stack">
    <div class="bar"><button class="btn primary" data-act="editTemplate">${ic('plus','s')}${I18N.t("Şablon ekle")}</button></div>
    ${S.templates.map(t => `<button class="ucard" data-act="editTemplate" data-id="${esc(t.id)}">
      ${ic(skill(t.skill_id)?.icon || 'checklist', 's')}<span><b>${esc(t.name)}</b><span class="sub">${esc(I18N.jobTitle(t.title, t.untitled))}</span></span>${ic('pen','s')}</button>`).join('')
      || empty('checklist', I18N.t("İş şablonu yok"))}
  </section>`;
}

let ratingsSeq = 0;
async function loadLowRatings() {
  if (!isMgr()) return;
  const seq = ++ratingsSeq, epoch = authEpoch;
  try {
    const data = await api('GET', '/api/admin/satisfaction');
    if (seq !== ratingsSeq || epoch !== authEpoch) return;
    S.lowRatings = data.ratings;
    S.lowRatingsError = '';
  } catch (e) {
    if (seq !== ratingsSeq || epoch !== authEpoch) return;
    if (e.status === 401) return fail(e);
    S.lowRatingsError = e.message;
  }
  const section = $('#low-ratings');
  if (section) section.outerHTML = admSatisfaction();
}

function ratingDetail(r) {
  return `<div class="bar"><b>${scoreText(r.average)}</b><time class="muted" datetime="${esc(r.updated_at)}">${dateTime(r.updated_at)}</time></div>
    <dl class="facts rating-scores">${Object.entries(SCORE_LABELS).map(([key, label]) =>
      `<div><dt class="muted">${label}</dt><dd>${r[key]} / 5</dd></div>`).join('')}</dl>
    ${r.comment ? `<p class="rating-comment">${esc(r.comment)}</p>` : ''}`;
}

function admSatisfaction() {
  return `<section id="low-ratings" class="panel stack"><div class="sec-h"><h4>${ic('chat', 's')}${I18N.t("Son düşük puanlar")}</h4></div>
    ${S.lowRatingsError ? empty('alert', esc(S.lowRatingsError), `<button class="btn" data-act="refreshRatings">${I18N.t("Tekrar dene")}</button>`)
    : S.lowRatings == null ? `<span role="status">${I18N.t("Yükleniyor…")}</span>`
    : S.lowRatings.map(r => `<article class="panel stack">
      <button class="ucard" data-act="open" data-id="${esc(r.task_id)}">${ic('board', 's')}
        <span><b>${esc(r.no_label)} · ${esc(r.title)}</b><span class="sub">${esc(r.customer)}</span></span>${ic('chevron', 's')}</button>
      ${ratingDetail(r)}</article>`).join('') || empty('check', I18N.t("Düşük puan yok"))}
  </section>`;
}

function loadAdminTab() {
  if (S.admTab === 'commercial') loadCommercial();
  if (S.admTab === 'satisfaction') loadLowRatings();
  if (S.admTab === 'system') {
    if (can('owner')) loadIntegrations();
    loadTrash();
    loadAudit();
  }
}
function admCustomers() {
  const q = searchKey(S.admQ);
  const list = S.allProjects.filter(p => (S.admArch ? p.archived : !p.archived)
    && (!q || [p.client, p.name, p.address, p.phone, p.contact].some(v => searchKey(v).includes(q))));
  const archN = S.allProjects.filter(p => p.archived).length;
  return `<div class="bar"><div class="search">${ic('search', 's')}<label class="vh" for="adm-q">${I18N.t("Müşteri ara")}</label><input id="adm-q" class="input" type="search" placeholder="${esc(I18N.t("Müşteri ara"))}" value="${esc(S.admQ)}" data-input="admQ" autocomplete="off"></div>
    ${archN ? `<button class="chip" data-act="admArch" aria-pressed="${!!S.admArch}">${ic('archive', 'xs')}${I18N.t("Arşiv")} <b>${archN}</b></button>` : ''}
    ${canCust() ? `<button class="btn primary icon" data-act="admNew" data-kind="customer" aria-label="${esc(I18N.t("Müşteri ekle"))}" title="${esc(I18N.t("Müşteri ekle"))}">${ic('plus')}</button>` : ''}</div>
    ${list.length ? `<div class="grid-cards">${list.map(custCard).join('')}</div>` : empty('building', q ? I18N.t("Eşleşen müşteri yok") : I18N.t("Müşteri yok"))}`;
}
function custCard(p) {
  const ts = S.tasks.filter(t => t.project_id === p.id);
  const open = ts.filter(t => t.status !== 'done').length, late = ts.filter(isLate).length;
  return `<div class="ucard" data-act="admEdit" data-kind="customer" data-id="${p.id}" role="button" tabindex="0" aria-label="${esc(p.client || p.name)}">
    <span class="cface" style="--c:${hue(p.id)}">${esc(initials(p.client || p.name))}</span>
    <span style="min-width:0"><b>${esc(p.client || p.name)}</b><span class="sub">${ic('pin', 'xs')}<span>${esc(p.address || p.name)}</span></span>
      <span class="kpis"><span title="${esc(I18N.t("Açık iş"))}">${ic('board', 'xs')}${open}</span>${late ? `<span class="late" title="${esc(I18N.t("Geciken iş"))}">${ic('clock', 'xs')}${late}</span>` : ''}<span title="${esc(I18N.t("Tamamlanan iş"))}">${ic('check', 'xs')}${ts.length - open}</span></span></span>
    ${p.phone ? `<a class="ib" href="tel:${esc(p.phone.replace(/[^\d+]/g, ''))}" aria-label="${esc(I18N.t("Ara: {value}", { value: esc(p.phone) }))}" title="${esc(p.phone)}">${ic('phone', 's')}</a>` : `<span class="muted">${ic('chevron', 's')}</span>`}
  </div>`;
}
function userCard(u) {
  const mineOpen = S.tasks.filter(t => t.assignee_id === u.id && t.status !== 'done');
  const late = mineOpen.filter(isLate).length;
  const edit = canManageUser(u);
  return `<div class="ucard ${u.active === false ? 'off' : ''}" ${edit ? `data-act="admEdit" data-kind="user" data-id="${u.id}" role="button" tabindex="0"` : ''} aria-label="${esc(u.name)}">
    <span class="avatar" style="width:46px;height:46px;font-size:15px">${esc(u.short)}</span>
    <span style="min-width:0"><b>${esc(u.name)}</b><span class="sub">${roleBadge(u.role)} ${esc(availability[u.availability])}${u.active === false ? `<span class="pill bad">${I18N.t("Pasif")}</span>` : ''}</span>
      ${(u.skills || []).length ? `<span class="skills">${u.skills.map(s => skillChip(s)).join('')}</span>` : ''}</span>
    <span class="kpis" style="flex-direction:column;align-items:flex-end;gap:2px"><span title="${esc(I18N.t("Açık iş"))}">${ic('board', 'xs')}${mineOpen.length}</span>${late ? `<span class="late" title="${esc(I18N.t("Geciken iş"))}">${ic('clock', 'xs')}${late}</span>` : ''}
      ${edit && u.active !== false ? `<button class="btn" data-act="qr" data-kind="user" data-id="${u.id}" aria-label="${esc(I18N.t("Giriş QR kodu: {value}", { value: esc(u.name) }))}">QR</button>` : ''}
      ${u.phone && !edit ? `<a class="ib" href="tel:${esc(u.phone.replace(/[^\d+]/g, ''))}" aria-label="${esc(I18N.t("Ara: {value}", { value: esc(u.name) }))}">${ic('phone', 's')}</a>` : ''}</span>
  </div>`;
}
function admTeam() {
  const us = S.users;
  const top = us.filter(u => u.role === 'owner' || u.role === 'manager');
  const leads = us.filter(u => u.role === 'lead');
  const free = us.filter(u => u.role === 'field' && !leads.some(l => l.id === u.lead_id));
  const count = r => us.filter(u => u.role === r).length;
  const grid = list => `<div class="grid-cards">${list.map(userCard).join('')}</div>`;
  return `<div class="bar"><div class="kpis grow">${['owner', 'manager', 'lead', 'field'].filter(count).map(r => `<span title="${ROLE[r]}">${ic(ROLE_IC[r], 's')}${count(r)}</span>`).join('')}</div>
    ${S.me.perms.roles.length ? `<button class="btn primary icon" data-act="admNew" data-kind="user" aria-label="${esc(I18N.t("Kişi ekle"))}" title="${esc(I18N.t("Kişi ekle"))}">${ic('plus')}</button>` : ''}</div>
  <div class="team">
    ${top.length && isMgr() ? `<h4>${ic('shield', 's')}${I18N.t("Yönetim")}</h4>${grid(top)}` : ''}
    ${leads.map(l => `<h4>${ic('flag', 's')}${esc(l.name)}</h4><div class="members">${grid([l, ...us.filter(u => u.lead_id === l.id)])}</div>`).join('')}
    ${free.length ? `<h4>${ic('wrench', 's')}${I18N.t("Ekipsiz")}</h4>${grid(free)}` : ''}
  </div>`;
}
function admSkills() {
  return `<div class="bar"><span class="grow"></span><button class="btn primary icon" data-act="admNew" data-kind="skill" aria-label="${esc(I18N.t("Yetenek ekle"))}" title="${esc(I18N.t("Yetenek ekle"))}">${ic('plus')}</button></div>
  ${S.skills.length ? `<div class="grid-cards">${S.skills.map(k => {
    const n = S.users.filter(u => (u.skills || []).includes(k.id)).length;
    const tn = S.tasks.filter(t => t.skill_id === k.id && t.status !== 'done').length;
    return `<div class="ucard" data-act="admEdit" data-kind="skill" data-id="${k.id}" role="button" tabindex="0" aria-label="${esc(k.name)}">${skillChip(k.id, 'lg')}
      <span style="min-width:0"><b>${esc(k.name)}</b><span class="kpis"><span title="${esc(I18N.t("Kişi"))}">${ic('users', 'xs')}${n}</span><span title="${esc(I18N.t("Açık iş"))}">${ic('board', 'xs')}${tn}</span></span></span><span class="muted">${ic('chevron', 's')}</span></div>`; }).join('')}</div>`
    : empty('wrench', I18N.t("Yetenek yok"))}`;
}
function admSystem() {
  return `<section class="panel menu">
    <div class="mi">${ic('sparkle')}<span><b>${I18N.t("Otomatik onaya taşı")}</b><small>${I18N.t("Önce ve sonra fotoğrafı, kanıtlar tamamsa")}</small></span><label class="switch"><input type="checkbox" id="sw-auto" data-change="autoRule" ${S.settings.auto_rule ? 'checked' : ''} aria-label="${esc(I18N.t("Otomatik onaya taşı"))}"><span></span></label></div>
    ${can('owner') ? `<div class="mi">${ic('archive')}<span><b>${I18N.t("Ticari modüller")}</b><small>${I18N.t("Stok, teklif ve tahsilat")}</small></span><label class="switch"><input type="checkbox" data-change="commercialSetting" ${S.settings.commercial_enabled ? 'checked' : ''} aria-label="${esc(I18N.t("Ticari modüller"))}"><span></span></label></div>
      <a class="mi" href="/api/backup">${ic('download')}<span><b>${I18N.t("Yedek indir")}</b><small>${I18N.t("Veritabanı ve fotoğraflar")}</small></span>${ic('chevron', 's')}</a>` : ''}
  </section>
  ${S.me.perms.trash ? viewTrash() : ''}
  ${S.me.perms.audit ? viewAudit() : ''}
  ${can('owner') ? taskPermissions() : ''}
  ${can('owner') ? bgRules() : ''}
  ${can('owner') ? viewIntegrations() : ''}`;
}

/* ---------- çöp kutusu (yol haritası 49) ---------- */
let trashSeq = 0;
async function loadTrash() {
  if (!S.me?.perms.trash) return;
  const seq = ++trashSeq;
  try { const d = await api('GET', '/api/trash'); if (seq === trashSeq) { S.trash = d; renderTrash(); } }
  catch (e) { if (seq === trashSeq) fail(e); }
}
function renderTrash() { const box = $('#trash'); if (box) box.outerHTML = viewTrash(); }
function viewTrash() {
  const T = S.trash;
  const head = n => `<div class="sec-h"><h4>${ic('trash', 's')}${I18N.t("Çöp kutusu{value}", { value: n ? ` · ${n}` : '' })}</h4></div>`;
  if (!T) return `<section class="panel menu" id="trash">${head(0)}<span class="muted">${I18N.t("Yükleniyor…")}</span></section>`;
  const day = d => new Date(d).toLocaleDateString(I18N.locale, {dateStyle:'medium'});
  return `<section class="panel menu" id="trash">${head(T.items.length)}
    <small class="muted">${I18N.t("Silinen işler {value} gün sonra fotoğraflarıyla birlikte kalıcı silinir. Bu sürede geri alınabilir.", { value: T.days })}</small>
    ${T.can_purge ? `<label class="set-row">${I18N.t("Saklama süresi")}<select class="select" data-change="trashDays" aria-label="${esc(I18N.t("Saklama süresi"))}">${[7, 14, 30, 60, 90].map(n => `<option value="${n}" ${n === T.days ? 'selected' : ''}>${I18N.t("{n} gün", { n: n })}</option>`).join('')}</select></label>` : ''}
    ${T.items.length ? T.items.map(t => `<div class="mi trash-row">${ic('board')}<span><b>${esc(t.no_label)} · ${esc(I18N.jobTitle(t.title, t.untitled))}</b>
      <small>${I18N.t("{value} · {value2} fotoğraf{value3} · {value4}", { value: esc(t.project), value2: t.photos, value3: t.subtasks ? ` ${I18N.t("· {value} alt görev", { value: t.subtasks })}` : '', value4: esc(t.assignee) })}</small>
      <small>${I18N.t("Silen {value} · {value2} · Kalıcı silinme {value3}", { value: esc(t.deleted_by), value2: dateTime(t.deleted_at), value3: day(t.purge_on) })}</small></span>
      <span class="trash-acts"><button class="btn" data-act="trashRestore" data-id="${t.id}">${I18N.t("Geri al")}</button>${T.can_purge ? `<button class="btn bad icon" data-act="trashPurge" data-id="${t.id}" data-label="${esc(t.no_label)}" aria-label="${esc(I18N.t("Kalıcı sil"))}" title="${esc(I18N.t("Kalıcı sil"))}">${ic('trash', 's')}</button>` : ''}</span></div>`).join('')
      : empty('trash', I18N.t("Çöp kutusu boş"))}
  </section>`;
}

/* ---------- işlem geçmişi (yol haritası 56) ---------- */
let auditSeq = 0;
const AUDIT_IC = {security: 'shield', users: 'users', settings: 'gear', customers: 'flag', tasks: 'board', data: 'download'};
async function loadAudit(more = false) {
  if (!S.me?.perms.audit) return;
  const seq = ++auditSeq, cur = S.audit || {items: [], group: ''};
  const qs = new URLSearchParams();
  if (cur.group) qs.set('group', cur.group);
  if (more && cur.items.length) qs.set('before', cur.items[cur.items.length - 1].id);
  try {
    const d = await api('GET', '/api/audit?' + qs);
    if (seq !== auditSeq) return;
    S.audit = {...d, group: cur.group, items: more ? [...cur.items, ...d.items] : d.items};
    renderAudit();
  } catch (e) { if (seq === auditSeq) fail(e); }
}
function renderAudit() { const box = $('#audit'); if (box) box.outerHTML = viewAudit(); }
function viewAudit() {
  const A = S.audit;
  const head = `<div class="sec-h"><h4>${ic('clock', 's')}${I18N.t("İşlem geçmişi")}</h4></div>`;
  if (!A) return `<section class="panel menu" id="audit">${head}<span class="muted">${I18N.t("Yükleniyor…")}</span></section>`;
  const groups = Object.entries(A.groups || {});
  return `<section class="panel menu" id="audit">${head}
    <small class="muted">${I18N.t("Kişi, yetki, ayar, bağlantı, yedek ve silme işlemleri ile hatalı girişler. Parola ve anahtarların kendisi yazılmaz. {value} günden eski kayıtlar silinir.", { value: A.keep_days })}</small>
    <label class="set-row">${I18N.t("Göster")}<select class="select" data-change="auditGroup" aria-label="${esc(I18N.t("İşlem türü"))}">
      <option value="">${I18N.t("Tümü")}</option>${groups.map(([k, n]) => `<option value="${k}" ${A.group === k ? 'selected' : ''}>${esc(I18N.t(n))}</option>`).join('')}</select></label>
    ${A.items.length ? A.items.map(a => `<div class="mi audit-row">${ic(AUDIT_IC[a.group] || 'clock')}<span>
      <b>${esc(I18N.t(a.name))}${a.label ? ` · ${esc(a.label)}` : ''}</b>
      <small>${esc(a.actor)} · ${dateTime(a.at)}</small>
      ${a.changes.length ? `<ul class="audit-changes">${a.changes.map(c => `<li><span>${esc(I18N.t(c.f))}</span> ${c.o === '—' ? '' : `<s>${esc(c.o)}</s> → `}<b>${esc(c.n)}</b></li>`).join('')}</ul>` : ''}
      ${a.reason ? `<small>${esc(I18N.t(a.reason))}</small>` : ''}</span></div>`).join('')
      : empty('clock', I18N.t("Kayıt yok"))}
    ${A.more ? `<button class="btn" data-act="auditMore">${I18N.t("Daha eski kayıtlar")}</button>` : ''}
  </section>`;
}

function bgRules() {
  const st = S.settings, on = k => st[k] !== false;
  const sw = (k, i, t, d, dis) => `<div class="mi">${ic(i)}<span><b>${t}</b><small>${d}</small></span><label class="switch"><input type="checkbox" data-change="bgRule" data-key="${k}" ${on(k) ? 'checked' : ''} ${dis ? 'disabled' : ''} aria-label="${t}"><span></span></label></div>`;
  return `<section class="panel menu"><div class="sec-h"><h4>${ic('image', 's')}${I18N.t("Arka plan kuralları")}</h4></div>
    ${sw('bg_enabled', 'palette', I18N.t("Meslek arka planları"), I18N.t("Herkese yeteneğine göre desen"), false)}
    ${sw('bg_choice', 'user', I18N.t("Kişiler değiştirebilir"), I18N.t("Kapalıysa herkes mesleğinin desenini görür"), !on('bg_enabled'))}
    ${sw('bg_upload', 'upload', I18N.t("Kendi fotoğrafı"), I18N.t("Kişi kendi resmini arka plan yapabilir"), !on('bg_enabled') || !on('bg_choice'))}
  </section>`;
}

/* ---------- formlar (alttan açılan pencere) ---------- */
function modalSessions(m) {
  const others = m.rows.filter(r => !r.current);
  return mHead(ic('shield'), I18N.t("Açık oturumlar")) + `<div class="stack session-list">
    <small>${I18N.t("Başlangıç ve geçerlilik tarihleri gösterilir. Tanımadığın oturumları kapat.")}</small>
    ${m.rows.map(r => `<div class="mi">${ic(r.current ? "lock" : "user")}<span><b>${r.current ? I18N.t("Bu oturum") : I18N.t("Diğer oturum")}</b><small>${I18N.t("Giriş · {value}", { value: dateTime(r.created) })}</small>
    <small>${I18N.t("Bitiş · {value}", { value: dateTime(r.expires) })}</small></span>${r.current ? ic('check') : `<button class="btn" data-act="revokeSession" data-id="${r.id}">${I18N.t("Kapat")}</button>`}</div>`).join('')}
    ${others.length ? `<button class="btn" data-act="revokeSession" data-id="others">${I18N.t("Diğer tüm oturumları kapat")}</button>` : ''}
  </div>`;
}
async function showSessions() {
  const uid = S.me?.id;
  try {
    const data = await api('GET', '/api/me/sessions');
    if (uid && S.me?.id === uid) { S.modal = {kind:'sessions', rows:data.sessions}; renderModal(); }
  } catch (e) { fail(e); }
}
function renderModal() {
  const box = $('#modal'), m = S.modal;
  if (!m) { box.hidden = true; box.innerHTML = ''; return; }
  const body = { customer: modalCustomer, user: modalUser, skill: modalSkill, template: modalTemplate, sessions: modalSessions, pw: modalPw,
    commercialMaterial: modalCommercialMaterial, commercialMove: modalCommercialMove, commercialWarehouse: modalCommercialWarehouse,
    commercialUsage: modalCommercialUsage, commercialQuote: modalCommercialQuote,
    commercialReceivable: modalCommercialReceivable, commercialNewReceivable: modalCommercialNewReceivable }[m.kind](m);
  const profileClass = m.kind === 'customer' && m.profile ? ' customer-profile-modal' : '';
  box.hidden = false;
  box.innerHTML = `<div class="modal-wrap" data-act="modalBg"><div class="modal${profileClass}" role="dialog" aria-modal="true" aria-labelledby="m-title">${body}</div></div>`;
  if (!m.id) box.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=radio])')?.focus({ preventScroll: true });
}
const mHead = (icon, title) => `<div class="sheet-top"><h3 id="m-title">${icon}<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${title}</span></h3><button type="button" class="ib" data-act="modalClose" aria-label="${esc(I18N.t("Kapat"))}">${ic('x')}</button></div>`;
const fld = (id, label, icon, attrs = '', val = '') => `<label class="field"><span>${ic(icon, 'xs')}${label}</span><input id="${id}" class="input" value="${esc(val)}" ${attrs}></label>`;
function templateFields(t = {}, titleRequired = false) {
  return `${fld('job-title', I18N.t("Başlık"), 'pen', 'name="title" maxlength="160"' + (titleRequired ? ' required' : ''), t.title)}
    <label class="field">${I18N.t("Açıklama")}<textarea class="input" name="description" rows="2" maxlength="1200">${esc(t.description)}</textarea></label>
    <div class="facts">
      <label class="field">${I18N.t("Yetenek")}<select class="select" name="skill_id"><option value="">${I18N.t("Belirtilmedi")}</option>
        ${S.skills.map(k => `<option value="${esc(k.id)}" ${k.id === t.skill_id ? 'selected' : ''}>${esc(k.name)}</option>`).join('')}</select></label>
      <label class="field">${I18N.t("Öncelik")}<select class="select" name="priority"><option value="normal">${I18N.t("Normal")}</option>
        <option value="high" ${t.priority === 'high' ? 'selected' : ''}>${I18N.t("Acil")}</option></select></label>
      ${fld('job-estimate', I18N.t("Tahmini süre (dakika)"), 'clock', 'name="estimate_minutes" type="number" min="1" max="525600"', t.estimate_minutes)}
    </div>
    <label class="field">${I18N.t("Kontrol listesi")}<textarea class="input" name="checklist" rows="3" maxlength="8050" placeholder="${esc(I18N.t("Her satıra bir madde"))}">${esc(t.checklist?.join('\n'))}</textarea></label>`;
}

function modalTemplate(m) {
  const t = S.templates.find(x => x.id === m.id) || {};
  return mHead(ic('checklist'), m.id ? I18N.t("İş şablonunu düzenle") : I18N.t("Yeni iş şablonu")) + `<form class="stack" data-form="taskTemplate">
    ${fld('template-name', I18N.t("Şablon adı"), 'checklist', 'name="name" required maxlength="120"', t.name)}
    ${templateFields(t, true)}
    <fieldset class="panel facts"><legend>${I18N.t("Zorunlu fotoğraflar")}</legend>
      ${Object.entries(TYPES).map(([kind, label]) => fld('template-' + kind, label, TYPE_IC[kind],
        `name="${kind}" type="number" min="0" max="100"`, t.required_photos?.[kind] || 0)).join('')}</fieldset>
    <div class="bar"><button class="btn primary">${I18N.t("Kaydet")}</button>
      ${m.id ? `<button type="button" class="btn bad" data-act="deleteTemplate">${I18N.t("Sil")}</button>` : ''}</div>
  </form>`;
}

function modalCustomer(m) {
  const p = m.profile?.project || proj(m.id) || {};
  const title = p.client || p.name || I18N.t("Müşteri profili");
  const head = mHead(`<span class="cface" style="--c:${hue(p.id || 'yeni')};width:34px;height:34px;font-size:13px;border-radius:10px">${esc(initials(p.client || p.name || '+'))}</span>`, m.id ? esc(title) : I18N.t("Yeni müşteri"));
  if (!m.id) return head + customerForm(p);
  if (!m.profile) return head + `<div class="customer-profile" role="status">${m.error
    ? empty('alert', esc(m.error), `<button class="btn" data-act="custProfileRetry">${I18N.t("Tekrar dene")}</button>`)
    : empty('clock', I18N.t("Müşteri profili yükleniyor…"))}</div>` + (m.cached && p.id ? customerForm(p, null, false) : '');

  const tabs = [['info', I18N.t("Bilgiler"), 'building'], ['tasks', I18N.t("İşler"), 'board'], ['locations', I18N.t("Lokasyonlar"), 'pin'],
    ['photos', I18N.t("Fotoğraflar"), 'gallery'], ['delivery', I18N.t("Garanti ve belgeler"), 'report']];
  const counts = [['open', I18N.t("Açık"), 'board'], ['late', I18N.t("Geciken"), 'clock'], ['done', I18N.t("Tamamlanan"), 'check'], ['total', I18N.t("Toplam"), 'list']];
  const satisfaction = m.profile.satisfaction;
  return head + `<div class="customer-profile">
    <div class="kpis">${counts.map(([key, label, icon]) => `<span${key === 'late' ? ' class="late"' : ''}>${ic(icon, 'xs')}${m.profile.stats[key]} ${label}</span>`).join('')}
      ${satisfaction?.count ? `<span>${ic('chat', 'xs')}${I18N.t("Memnuniyet {value} · {n2} değerlendirme", { value: scoreText(satisfaction.average), n2: satisfaction.count })}</span>` : ''}
      ${S.settings.commercial_enabled && isMgr() && m.profile.balance !== undefined ?
        `<span id="customer-balance">${ic('report', 'xs')}${I18N.t("Müşteri bakiyesi · {value}", { value: tradeMoney(m.profile.balance) })}</span>` : ''}</div>
    <div class="seg customer-profile-tabs" role="group" aria-label="${esc(I18N.t("Müşteri profili bölümleri"))}">
      ${tabs.map(([key, label, icon]) => `<button type="button" aria-pressed="${m.tab === key}" aria-controls="${key === 'info' ? 'customer-info' : 'customer-profile-panel'}" data-act="custProfileTab" data-tab="${key}">${ic(icon, 'xs')}${label}</button>`).join('')}
    </div>
  </div>` + customerForm(p, m.profile.stats) + '<section id="customer-profile-panel" class="customer-profile" hidden></section>';
}
async function loadCustomerProfile(m) {
  m.error = '';
  m.cached = false;
  renderModal();
  try {
    const profile = await api('GET', `/api/projects/${m.id}/profile`);
    if (m !== S.modal) return;
    m.profile = profile;
  } catch (e) {
    if (m !== S.modal) return;
    if (e.status === 401) { fail(e); return; }
    m.error = e.message;
    m.cached = e instanceof NetErr;
  }
  renderModal();
  $('#modal [aria-pressed="true"], #modal [data-act="custProfileRetry"]')?.focus({ preventScroll: true });
}
function customerForm(p, stats, editable = canCust()) {
  const readOnly = editable ? '' : 'readonly';
  return `<form id="customer-info" data-form="customer" data-id="${p.id || ''}">
      ${p.id && (p.phone || p.lat != null || p.email) ? `<div class="row">${p.phone ? `<a class="btn" href="tel:${esc(p.phone.replace(/[^\d+]/g, ''))}">${ic('phone', 's')}${I18N.t("Ara")}</a>` : ''}${p.email ? `<a class="btn" href="mailto:${esc(p.email)}">${ic('mail', 's')}${I18N.t("E-posta")}</a>` : ''}${p.lat != null ? `<a class="btn" href="${dirUrl(p)}" target="_blank" rel="noopener">${ic('nav', 's')}${I18N.t("Yol tarifi")}</a>` : ''}</div>` : ''}
      <div class="fgrid">
        ${fld('mc-client', I18N.t("Müşteri"), 'building', `required maxlength="120" autocomplete="organization" ${readOnly}`, p.client || p.name || '')}
        ${fld('mc-name', I18N.t("Saha / yer adı"), 'pin', `maxlength="120" placeholder="${esc(I18N.t("İsteğe bağlı"))}" ${readOnly}`, p.name && p.name !== p.client ? p.name : '')}
        ${fld('mc-phone', I18N.t("Telefon"), 'phone', `type="tel" maxlength="40" autocomplete="tel" ${readOnly}`, p.phone || '')}
        ${fld('mc-email', 'E-posta', 'mail', `type="email" maxlength="120" autocomplete="email" ${readOnly}`, p.email || '')}
        ${fld('mc-contact', I18N.t("Yetkili"), 'user', `maxlength="120" ${readOnly}`, p.contact || '')}
        <div class="field full"><label for="mc-address">${ic('pin', 'xs')}${I18N.t("Adres")}</label><div class="row" style="flex-wrap:nowrap"><input id="mc-address" class="input" maxlength="200" value="${esc(p.address || '')}" ${readOnly}>${!readOnly && window.isSecureContext ? `<button type="button" class="btn icon" data-act="custHere" aria-label="${esc(I18N.t("Bulunduğum yer"))}" title="${esc(I18N.t("Bulunduğum yer"))}">${ic('target', 's')}</button>` : ''}</div></div>
        <input type="hidden" id="mc-lat" value="${p.lat ?? ''}"><input type="hidden" id="mc-lng" value="${p.lng ?? ''}">
        <label class="field full"><span>${ic('chat', 'xs')}${I18N.t("Not")}</span><textarea id="mc-notes" class="input" maxlength="1000" ${readOnly || `placeholder="${esc(I18N.t("Kapı kodu, çalışma saatleri…"))}"`}>${esc(p.notes || '')}</textarea></label>
      </div>
      ${editable ? `<div class="actions">
        ${p.id ? `<button type="button" class="btn" data-act="custArchive" data-id="${p.id}">${ic('archive', 's')}${p.archived ? I18N.t("Arşivden çıkar") : I18N.t("Arşivle")}</button>` : ''}
        ${isMgr() && stats?.total === 0 ? `<button type="button" class="btn bad icon" data-act="custDelete" data-id="${p.id}" aria-label="${esc(I18N.t("Sil"))}" title="${esc(I18N.t("Sil"))}">${ic('trash', 's')}</button>` : ''}
        <button class="btn primary" type="submit">${ic('check', 's')}${I18N.t("Kaydet")}</button>
      </div>` : ''}</form>`;
}
function customerProfileSection(m) {
  const { profile, tab } = m;
  const { stats, tasks, photos, warranties, documents } = profile;
  if (tab === 'locations') return customerLocations(m);
  const row = (id, icon, title, detail, end = '', act = 'open') => `<button class="ucard" data-act="custProfileOpen" data-target="${act}" data-id="${id}">
    ${ic(icon, 's')}<span><b>${esc(title)}</b><span class="sub">${detail}</span></span>${end || ic('chevron', 's')}</button>`;
  const number = n => `İE-${String(n).padStart(4, '0')}`;
  if (tab === 'tasks') return tasks.length ? `<div class="stack">
    ${stats.total > tasks.length ? `<span class="muted">${I18N.t("Son {n} iş", { n: tasks.length })}</span>` : ''}
    ${tasks.map(t => row(t.id, 'board', t.title, [t.no_label, t.location_name, dueLabel(t)].filter(Boolean).map(esc).join(' · '), stPill(t.status))).join('')}</div>`
    : empty('board', I18N.t("İş yok"));
  if (tab === 'photos') return photos.length ? `<div class="masonry">${photos.map(p => {
    const title = task(p.task_id)?.title;
    const at = fmtTime(p.taken_at);
    return `<button class="tile" data-act="custProfileOpen" data-id="${p.task_id}" data-photo="${p.id}" aria-label="${esc(title || I18N.t("Fotoğraf"))} · ${at}">
      <img src="${esc(p.thumb)}" alt="" loading="lazy"><span class="cap">${esc(title || at)}</span></button>`;
  }).join('')}</div>` : empty('gallery', I18N.t("Fotoğraf yok"));
  return `<div class="stack">
    <div class="sec-h"><h4>${ic('shield', 's')}${I18N.t("Garantiler")}</h4></div>
    ${warranties.length ? warranties.map(w => row(w.task_id, 'shield', w.title, `${number(w.number)} · ${I18N.date(w.warranty)}`,
      `<span class="pill ${w.active ? 'ok' : 'warn'}">${w.active ? I18N.t("Aktif") : I18N.t("Bitti")}</span>`)).join('') : empty('shield', I18N.t("Garanti kaydı yok"))}
    <div class="sec-h"><h4>${ic('report', 's')}${I18N.t("Teslim belgeleri")}</h4></div>
    ${documents.length ? documents.map(d => row(d.task_id, 'report', d.title, number(d.number) + (d.closed_at ? ' · ' + fmtTime(d.closed_at) : ''),
      `<span class="pill ok">${ic('sign', 'xs')}${I18N.t("İmzalı")}</span>`, 'deliveryPdf')).join('') : empty('report', I18N.t("İmzalı teslim belgesi yok"))}
  </div>`;
}

function customerLocations(m) {
  if (m.locationsError) return empty('alert', esc(m.locationsError), `<button class="btn" data-act="custLocationsRetry">${I18N.t("Tekrar dene")}</button>`);
  if (!m.locations) return `<span role="status">${I18N.t("Lokasyonlar yükleniyor…")}</span>`;
  const editable = canCust();
  const items = locationTree(m.locations);
  return `${editable ? `<div class="bar"><button class="btn primary" data-act="custLocationEdit">${I18N.t("Lokasyon ekle")}</button></div>` : ''}
    ${editable && m.locationEdit ? locationForm(m.locations, m.locationEdit) : ''}
    ${items.map(([l, depth]) => `<article class="panel location-row" style="--depth:${Math.min(depth, 5)}">
      <div class="bar"><b class="grow">${esc(l.name)}</b><span class="pill">${I18N.t(l.kind)}</span>
      ${editable ? `<button class="ib" data-act="custLocationEdit" data-id="${l.id}" aria-label="${esc(I18N.t("Lokasyonu düzenle"))}">${ic('pen', 's')}</button>` : ''}</div>
      ${l.address ? `<div>${esc(l.address)}</div>` : ''}
      ${l.notes ? `<p class="location-notes">${esc(l.notes)}</p>` : ''}
      ${l.lat != null ? `<a class="btn" href="${dirUrl(l)}" target="_blank" rel="noopener">${ic('nav', 'xs')}${I18N.t("Yol tarifi")}</a>` : ''}
    </article>`).join('') || empty('pin', I18N.t("Lokasyon yok"))}`;
}

function locationForm(locations, l) {
  const types = [I18N.t("şube"), 'bina', 'blok', I18N.t("bölüm")];
  return `<form class="panel location-form" data-form="location">
    <h4>${l.id ? I18N.t("Lokasyonu düzenle") : I18N.t("Yeni lokasyon")}</h4>
    ${fld('location-name', I18N.t("Ad"), 'pin', 'name="name" required maxlength="120"', l.name)}
    <div class="facts">
      <label class="field">${I18N.t("Tür")}<select class="select" name="kind">${types.map(kind =>
        `<option value="${kind}"${kind === l.kind ? ' selected' : ''}>${I18N.t(kind)}</option>`).join('')}</select></label>
      <label class="field">${I18N.t("Üst lokasyon")}<select class="select" name="parent_id">
        ${locationOptions(locations, l.parent_id, I18N.t("Yok"), l.id)}</select></label>
    </div>
    ${fld('location-address', I18N.t("Adres"), 'building', 'name="address" maxlength="200"', l.address)}
    <div class="facts">
      ${fld('location-lat', I18N.t("Enlem"), 'target', 'name="lat" type="number" step="any" min="-90" max="90"', l.lat)}
      ${fld('location-lng', I18N.t("Boylam"), 'target', 'name="lng" type="number" step="any" min="-180" max="180"', l.lng)}
    </div>
    <label class="field">${I18N.t("Notlar")}<textarea class="input" name="notes" rows="2" maxlength="1000">${esc(l.notes)}</textarea></label>
    <div class="bar">
      <button class="btn primary" type="submit">${I18N.t("Kaydet")}</button>
      <button class="btn" type="button" data-act="custLocationCancel">${I18N.t("Vazgeç")}</button>
      ${l.id ? `<button class="btn bad" type="button" data-act="custLocationDelete">${ic('trash', 's')}${I18N.t("Sil")}</button>` : ''}
    </div>
  </form>`;
}

function renderCustomerLocations(m) {
  if (m === S.modal && m.tab === 'locations') $('#customer-profile-panel').innerHTML = customerLocations(m);
}

async function loadCustomerLocations(m) {
  if (m.locationsLoading) return;
  m.locationsLoading = true;
  m.locationsError = '';
  renderCustomerLocations(m);
  try {
    const data = await api('GET', `/api/projects/${m.id}/locations`);
    m.locations = data.locations;
  } catch (e) {
    if (m === S.modal && e.status === 401) return fail(e);
    m.locationsError = e.message;
  } finally {
    m.locationsLoading = false;
    renderCustomerLocations(m);
  }
}
function modalUser(m) {
  const roles = S.me.perms.roles;
  const u = m.id ? user(m.id) : { role: roles.includes('field') ? 'field' : roles[0], skills: [], active: true };
  const roleOpts = [...new Set([...(m.id ? [u.role] : []), ...roles])];
  const leads = S.users.filter(x => x.role === 'lead' && x.id !== u.id);
  return mHead(`<span class="avatar">${esc(u.short || '+')}</span>`, m.id ? esc(u.name) : I18N.t("Yeni kişi"))
    + `<form data-form="user" data-id="${u.id || ''}">
      <div class="fgrid">
        ${fld('mu-name', I18N.t("Ad soyad"), 'user', 'required maxlength="80" autocomplete="name"', u.name || '')}
        ${fld('mu-phone', I18N.t("Telefon"), 'phone', 'type="tel" maxlength="40"', u.phone || '')}
        ${m.id ? '' : fld('mu-user', I18N.t("Kullanıcı adı"), 'key', 'required autocapitalize="none" pattern="[a-z0-9._\\-]{3,32}" placeholder="kucuk.harf"')}
        ${fld('mu-pass', m.id ? I18N.t("Yeni parola") : I18N.t("Parola"), 'lock', `type="password" minlength="8" autocomplete="new-password" ${m.id ? `placeholder="${esc(I18N.t("Değiştirmeyeceksen boş bırak"))}"` : 'required'}`)}
      </div>
      <div class="field"><span>${ic('shield', 'xs')}${I18N.t("Rol")}</span><div class="skill-pick" role="radiogroup">${roleOpts.map(r => `<label><input type="radio" name="mu-role" value="${r}" data-change="muRole" ${u.role === r ? 'checked' : ''}><span style="--c:var(--accent)">${roleBadge(r)}</span></label>`).join('')}</div></div>
      <label class="field" id="mu-lead-f" ${u.role === 'field' ? '' : 'hidden'}><span>${ic('flag', 'xs')}${I18N.t("Ekip lideri")}</span><select id="mu-lead" class="select"><option value="">${I18N.t("Ekipsiz")}</option>${leads.map(l => `<option value="${l.id}"${u.lead_id === l.id ? ' selected' : ''}>${esc(l.name)}</option>`).join('')}</select></label>
      <div class="field"><span>${ic('wrench', 'xs')}${I18N.t("Yetenekler")}</span><div class="skill-pick">${S.skills.map(k => `<label><input type="checkbox" name="mu-skill" value="${k.id}" ${(u.skills || []).includes(k.id) ? 'checked' : ''}><span style="--c:${k.color}">${skillChip(k.id)}${esc(k.name)}</span></label>`).join('')}</div></div>
      ${m.id ? `<div class="menu">
        <div class="mi">${ic('user')}<span><b>${I18N.t("Hesap açık")}</b></span><label class="switch"><input type="checkbox" id="mu-active" ${u.active !== false ? 'checked' : ''} aria-label="${esc(I18N.t("Hesap açık"))}"><span></span></label></div>
        <button type="button" class="mi" data-act="muRevoke" data-id="${u.id}">${ic('logout')}<span><b>${I18N.t("Tüm oturumları kapat")}</b>${u.last_seen ? `<small>${I18N.t("Son giriş {value}", { value: fmtTime(u.last_seen) })}</small>` : ''}</span></button></div>` : ''}
      <div class="actions"><button class="btn primary" type="submit">${ic('check', 's')}${m.id ? I18N.t("Kaydet") : I18N.t("Kişiyi ekle")}</button></div>
    </form>`;
}
function modalSkill(m) {
  const k = m.id ? skill(m.id) : { icon: 'wrench', color: SKILL_COLORS[S.skills.length % SKILL_COLORS.length] };
  return mHead(m.id ? skillChip(k.id) : ic('wrench'), m.id ? esc(k.name) : I18N.t("Yeni yetenek"))
    + `<form data-form="skill" data-id="${k.id || ''}">
      ${fld('ms-name', I18N.t("Ad"), 'pen', 'required maxlength="40"', k.name || '')}
      <div class="field"><span>${I18N.t("Simge")}</span><div class="icon-pals" role="radiogroup" aria-label="${esc(I18N.t("Simge"))}">${PALS.map(p => `<div class="ipal"><b style="--c:${p.color}">${esc(I18N.t(p.name))}</b><div class="icon-pick">${p.icons.map(i => `<label title="${esc(I18N.t(p.name))}"><input type="radio" name="ms-icon" value="${i}" data-change="skIcon" data-color="${p.color}" ${k.icon === i ? 'checked' : ''} aria-label="${esc(I18N.t(p.name))}: ${i}"><span>${ic(i)}</span></label>`).join('')}</div></div>`).join('')}</div></div>
      <div class="field"><span>${I18N.t("Renk")}</span><div class="color-pick" role="radiogroup" aria-label="${esc(I18N.t("Renk"))}">${SKILL_COLORS.map(c => `<label><input type="radio" name="ms-color" value="${c}" ${k.color === c ? 'checked' : ''} aria-label="${c}"><span style="--c:${c}"></span></label>`).join('')}</div></div>
      <div class="actions">${m.id ? `<button type="button" class="btn bad icon" data-act="skillDelete" data-id="${k.id}" aria-label="${esc(I18N.t("Sil"))}" title="${esc(I18N.t("Sil"))}">${ic('trash', 's')}</button>` : ''}<button class="btn primary" type="submit">${ic('check', 's')}${I18N.t("Kaydet")}</button></div>
    </form>`;
}
function modalPw() {
  return mHead(ic('key'), I18N.t("Parola")) + `<form data-form="password">
    ${fld('pw-old', I18N.t("Mevcut parola"), 'lock', 'type="password" autocomplete="current-password" required')}
    ${fld('pw-new', I18N.t("Yeni parola"), 'key', `type="password" autocomplete="new-password" minlength="8" required placeholder="${esc(I18N.t("En az 8 karakter"))}"`)}
    <div class="actions"><button class="btn primary" type="submit">${ic('check', 's')}${I18N.t("Değiştir")}</button></div></form>`;
}

/* ---------- entegrasyonlar: dışarıdan erişim, DNS, AI ---------- */
let TUN_STATUS;
let integTimer = null;
async function loadIntegrations() {
  try { S.integ = await api('GET', '/api/admin/integrations'); } catch (e) { fail(e); return; }
  const here = () => S.view === 'admin' && S.admTab === 'system';
  if (here()) renderIntegrations();
  clearTimeout(integTimer);
  if (here() && S.integ.tunnel.run_status === 'starting') integTimer = setTimeout(loadIntegrations, 1500);
}
function renderIntegrations() { const box = $('#integ'); if (box) { const kept = keepInputs(); box.outerHTML = viewIntegrations(); restoreInputs(kept); } }
function deviceBackup(d) {
  if (!d) return '';
  const button = (action, label) => `<button class="btn" data-act="deviceBackup" data-action="${action}">${label}</button>`;
  const copies = d.copies || (d.stamp ? [{id:'daily.zip', stamp:d.stamp}] : []);
  const label = c => c.id === 'recovery.zip' ? I18N.t("Geri yükleme öncesi") : c.id === 'daily.zip' ? I18N.t("Son günlük") : I18N.t("Geçmiş");
  return `<section class="stack"><h4>${I18N.t("Yedekler")}</h4>
    <a class="mi" href="/drive-backup">${ic('upload')}<span><b>${I18N.t("Google Drive’a şifreli yedekle")}</b><small>${I18N.t("Google Drive’da hesabı ve klasörü seç")}</small></span>${ic('chevron','s')}</a>
    <a class="mi" href="/import-backup">${ic('upload')}<span><b>${I18N.t("Yedeği geri yükle")}</b><small>${I18N.t("Drive veya telefondan FTK ya da ZIP seç")}</small></span>${ic('chevron','s')}</a>
    <a class="mi" href="/service-options">${ic('shield')}<span><b>${I18N.t("Sunucu ayarları")}</b><small>${I18N.t("Otomatik başlatma, güç ve durdurma")}</small></span>${ic('chevron','s')}</a>
    <h4>${I18N.t("Telefonda günlük yedek")}</h4>
    <span>${d.stamp ? I18N.t("Son yedek · ") + new Date(d.stamp * 1000).toLocaleString(I18N.locale) : I18N.t("Henüz yedek yok")}</span>
    <small>${I18N.t("Son 7 yedekleme günü ve son geri yükleme öncesi kurtarma kopyası bu telefonda tutulur. Uygulamayı kaldırırsan yerel kopyalar silinir. Ayrıca Drive’a yedekle.")}</small>
    ${d.error ? `<strong>${esc(I18N.t(d.error))}</strong>` : ''}
    ${d.pending ? I18N.t("Sunucu ayarlarından sunucuyu durdur ve uygulamayı yeniden aç.") + button('cancel', I18N.t("Geri yüklemeyi iptal et")) :
      `<div class="bar">${button(d.enabled ? 'disable' : 'enable', d.enabled ? I18N.t("Günlük yedeği kapat") : I18N.t("Günlük yedeği aç"))}
      ${button('save', I18N.t("Şimdi yedekle"))}</div>
      ${copies.length ? `<label class="field"><span>${I18N.t("Geri yüklenecek kopya")}</span><select class="select" id="backup-copy">
      ${copies.map(c => `<option value="${esc(c.id)}">${label(c)} · ${dateTime(c.stamp * 1000)} · ${c.encrypted ? I18N.t("Şifreli") : 'ZIP'}</option>`).join('')}
      </select></label>${button('restore',I18N.t("Seçilen kopyayı geri yükle"))}` : ''}`}
  </section>`;
}
function viewIntegrations() {
  const I = S.integ;
  if (!I) return `<section class="panel" id="integ"><div class="muted">${I18N.t("Yükleniyor…")}</div></section>`;
  const T = I.tunnel, [stName2, stCls] = TUN_STATUS[T.run_status] || TUN_STATUS.stopped;
  const mode = S.integMode || T.mode;
  const demoUsers = I.demo_password_users.map(u => S.users.find(x => x.username === u)).filter(Boolean);
  const radio = (v, l, d) => `<label class="opt"><input type="radio" name="tun-mode" value="${v}" data-change="tunMode" ${mode === v ? 'checked' : ''}><span><b>${l}</b><small>${d}</small></span></label>`;
  return `<section class="panel integ" id="integ">
    <div class="sec-h"><h4>${ic('plug', 's')}${I18N.t("Bağlantılar")}</h4></div>
    ${I.lan_url != null ? `<section class="stack"><h4>${I18N.t("Yerel ağ")}</h4>
      <small>${I18N.t("Yalnızca güvenilir Wi-Fi ağında kullan. HTTP bağlantısı şifrelenmez. Uygulama yeniden açıldığında erişim kapanır.")}</small>
      <div class="bar"><button class="btn" data-act="lan">${I.lan_url ? I18N.t("Ağ erişimini kapat") : I18N.t("Ağ erişimini aç")}</button>
      ${I.lan_url ? `<button class="btn" data-act="qr" data-kind="lan">${I18N.t("Wi-Fi QR kodu")}</button>` : ''}</div>
      ${I.lan_url ? `<code>${esc(I.lan_url)}</code>` : ''}</section>` : ''}
    ${deviceBackup(I.device_backup)}
    <div class="integ-grid">
    <div class="stack" style="gap:10px">
      <div class="sec-h" style="margin:0"><h4>${ic('nav', 's')}${I18N.t("Dışarıdan erişim")}</h4><span class="pill ${stCls}">${stName2}</span></div>
      ${T.run_status === 'running' && T.run_mode === 'signature' ? `<p>${I18N.t("İş ayrıntısında imza isteği veya takip bağlantısı oluştur.")}</p>` : ''}
      ${T.run_status === 'running' && T.run_url && T.run_mode !== 'signature' ? `<button class="btn" data-act="qr" data-kind="login">${I18N.t("Bağlantı QR kodu")}</button>` : ''}
      ${T.run_url && T.run_mode !== 'signature' ? `<div class="url-box"><a href="${esc(T.run_url)}" target="_blank" rel="noopener" class="mono">${esc(T.run_url)}</a><button class="btn" data-act="copyUrl">${I18N.t("Kopyala")}</button></div>` : ''}
      ${T.run_error ? `<div class="note" style="border-color:var(--danger)"><b>${I18N.t("Sorun:")}</b> ${esc(I18N.t(T.run_error))}</div>` : ''}
      ${demoUsers.length ? `<div class="note dikey" style="border-color:var(--danger)"><span><b>${I18N.t("İnternete açmadan önce:")}</b> ${I18N.t("şu hesapların parolası hâlâ demo1234. Yeni parola ver:")}</span>
        ${demoUsers.map(u => `<form class="row" data-form="resetPw" data-uid="${u.id}" style="margin-top:6px"><span style="min-width:70px">@${esc(u.username)}</span><input id="rp-${u.id}" class="input" type="password" minlength="8" placeholder="${esc(I18N.t("En az 8 karakter"))}" data-keep autocomplete="new-password" style="flex:1 1 140px" required><button class="btn" type="submit">${I18N.t("Değiştir")}</button></form>`).join('')}</div>` : ''}
      <div class="opts">
        ${radio('off', I18N.t("Kapalı"), I18N.t("İnternet tüneli kapalı."))}
        ${radio('signature', I18N.t("İmza tüneli"), I18N.t("Müşteri imzası ve takip bağlantıları. Ekip girişi ve pano kapalı kalır."))}
        ${radio('quick', I18N.t("Hızlı tünel"), I18N.t("Ücretsiz, hesap gerekmez. Adres her başlatmada değişir."))}
        ${radio('named', I18N.t("Kendi alan adım"), I18N.t("Ücretsiz Cloudflare hesabı + Cloudflare'deki alan adın. Adres sabit."))}
      </div>
      ${mode === 'named' ? `<label class="field"><span>${I18N.t("Alan adı")}</span><input id="tn-host" class="input" placeholder="is.alanadin.com" value="${esc(T.hostname)}" data-keep autocapitalize="none"></label>
        <label class="field"><span>${I18N.t("Tünel token'ı")} ${T.token_set ? `<span class="muted">${I18N.t("(kayıtlı {value})", { value: esc(T.token_hint) })}</span>` : ''}</span><input id="tn-token" class="input" type="password" data-keep placeholder="${T.token_set ? I18N.t("Değiştirmek için yeni token yapıştır") : 'Cloudflare Zero Trust › Tunnels › token'}" autocomplete="off"></label>
        <details class="howto"><summary>${I18N.t("Token ve alan adı nasıl alınır?")}</summary><ol>
          <li>${I18N.t("Ücretsiz Cloudflare hesabı aç; alan adını Cloudflare'e ekle (alan adı ücretli olabilir, Cloudflare hesabı ücretsiz).")}</li>
          <li>Zero Trust › Networks › Tunnels › Create a tunnel › Cloudflared.</li>
          <li>${I18N.t("Gösterilen komuttaki")} <code>--token</code> ${I18N.t("sonrasındaki uzun değeri kopyala, buraya yapıştır.")}</li>
          <li>${I18N.t("Public Hostname: alan adını (ör. is.alanadin.com)")} <code>http://127.0.0.1:${I.local_port}</code> ${I18N.t("adresine yönlendir.")}</li></ol></details>` : ''}
      <div class="set-row"><div><b>${I18N.t("Açılışta başlat")}</b><p>${I18N.t("FotoTakip açılınca tünel de açılır.")}</p></div><label class="switch"><input type="checkbox" id="tn-auto" ${T.autostart ? 'checked' : ''} aria-label="${esc(I18N.t("Açılışta başlat"))}"><span></span></label></div>
      <div class="row"><button class="btn" data-act="tunSave">${I18N.t("Kaydet")}</button>
        ${T.run_status === 'running' || T.run_status === 'starting' ? `<button class="btn bad" data-act="tunStop">${I18N.t("Tüneli kapat")}</button>` : `<button class="btn primary" data-act="tunStart">${I18N.t("Tüneli başlat")}</button>`}</div>
      ${tunnelBlockers(mode, demoUsers, T).length && T.run_status !== 'running' ? `<ul class="blockers" id="tun-blockers">${tunnelBlockers(mode, demoUsers, T).map(r => `<li>${r}</li>`).join('')}</ul>` : ''}
      ${!T.run_cloudflared ? `<p class="muted" style="font-size:12.5px;margin:0">${I18N.t("Tünel bileşeni kullanılamıyor.")}</p>` : ''}
      ${T.run_log.length ? `<details class="howto"><summary>${I18N.t("Son kayıtlar")}</summary><pre class="log-pre">${esc(T.run_log.join('\n'))}</pre></details>` : ''}
      <p class="muted" style="font-size:12.5px;margin:0">${I18N.t("Bağlantı telefondan dışarıya açılır; modemde port açmak gerekmez, mobil veride de çalışır. Trafik Cloudflare üzerinden şifreli geçer.")}</p>
    </div>
    <div class="stack" style="gap:10px">
      <div class="sec-h" style="margin:0"><h4>${ic('wifi', 's')}DNS</h4><span class="muted num">${esc(I.dns.servers.join(', ') || I18N.t("Sistem"))}</span></div>
      ${I.dns.available ? `<p class="muted" style="font-size:12.5px;margin:0">${I18N.t("Termux içindeki programların (cloudflared, adres bulma) kullandığı DNS. Tünel \"lookup\" hatası verirse birini seç.")}</p>
        <div class="chips">${Object.entries(I.dns.presets).map(([k, v]) => `<button class="chip" data-act="dnsSet" data-k="${k}" aria-pressed="${I.dns.preset === k}">${esc(v.name)}</button>`).join('')}</div>`
        : `<p class="muted" style="font-size:12.5px;margin:0">${I18N.t("Cihazın DNS ayarları kullanılıyor.")}</p>`}
      <div class="sec-h" style="margin:14px 0 0"><h4>${ic('sparkle', 's')}${I18N.t("AI fotoğraf incelemesi")}</h4><span class="pill ${I.ai.enabled && I.ai.key_set ? 'ok' : ''}">${I.ai.enabled ? (I.ai.key_set ? I18N.t("Açık") : I18N.t("Anahtar yok")) : I18N.t("Kapalı")}</span></div>
      <p class="muted" style="font-size:12.5px;margin:0">${I18N.t("Fotoğraf için gözlem notu üretir, karar vermez. Fotoğraf konumsuz olarak OpenAI'ye gönderilir; kullanım OpenAI hesabından ücretlendirilir.")}</p>
      <div class="set-row"><div><b>${I18N.t("Açık")}</b></div><label class="switch"><input type="checkbox" id="ai-on" ${I.ai.enabled ? 'checked' : ''} aria-label="${esc(I18N.t("AI inceleme"))}"><span></span></label></div>
      <label class="field"><span>${I18N.t("Model")}</span><input id="ai-model" class="input" value="${esc(I.ai.model)}" autocapitalize="none"></label>
      <label class="field"><span>${I18N.t("OpenAI API anahtarı")} ${I.ai.key_set ? `<span class="muted">${I18N.t("(kayıtlı {value})", { value: esc(I.ai.key_hint) })}</span>` : ''}</span><input id="ai-key" class="input" type="password" data-keep placeholder="${I.ai.key_set ? I18N.t("Değiştirmek için yeni anahtar") : 'sk-…'}" autocomplete="off"></label>
      <div class="row"><button class="btn" data-act="aiSave">${I18N.t("Kaydet")}</button>${I.ai.key_set ? `<button class="btn bad" data-act="aiClear">${I18N.t("Anahtarı sil")}</button>` : ''}</div>
    </div>
    </div>
  </section>`;
}

/* Tünelin neden başlamayacağını önceden söyler; düğme hiçbir zaman sessizce kapalı kalmaz. */
function tunnelBlockers(mode, demoUsers, T) {
  const r = [];
  if (mode === 'off') r.push(`${I18N.t("Önce yukarıdan")} <b>${I18N.t("Hızlı tünel")}</b> ${I18N.t("ya da")} <b>${I18N.t("Kendi alan adım")}</b> ${I18N.t("seç.")}`);
  if (mode === 'named' && !T.token_set && !$('#tn-token')?.value) r.push(`${I18N.t("Kendi alan adın için Cloudflare")} <b>${I18N.t("tünel token'ı")}</b> ${I18N.t("gerekli.")}`);
  if (demoUsers.length) r.push(`${I18N.t("Şu hesapların parolası hâlâ demo1234:")} <b>${demoUsers.map(u => '@' + esc(u.username)).join(', ')}</b>${I18N.t(". Yukarıdan yeni parola ver.")}`);
  if (!T.run_cloudflared) r.push(`<b>cloudflared</b> ${I18N.t("bulunamadı. Tünel bileşenini içeren sürümü yükle.")}`);
  return r;
}

/* ---------- AI gözlem paneli ---------- */
let AI_LEVEL;
let AI_QUALITY;
function aiBlock(ph) {
  const r = ph.ai;
  if (S.aiBusy === ph.id) return `<section class="ai-box row muted">${ic('sparkle', 's')}${I18N.t("AI inceliyor…")}</section>`;
  if (!r) {
    if (ph.mime === 'image/svg+xml') return '';
    return `<section class="ai-box bar"><span class="grow row muted">${ic('sparkle', 's')}${I18N.t("AI gözlemi yok")}</span><button class="btn" data-act="aiRun">${ic('sparkle', 's')}${I18N.t("İncele")}</button></section>`;
  }
  return `<section class="ai-box"><div class="sec-h"><h4>${ic('sparkle', 's')}${I18N.t("AI gözlemi")}</h4><span class="pill">${I18N.t("Kalite: {value}", { value: AI_QUALITY[r.photo_quality] || r.photo_quality })}</span>${isMgr() ? `<button class="ib" data-act="aiRun" data-force="1" aria-label="${esc(I18N.t("Yeniden incele"))}" title="${esc(I18N.t("Yeniden incele"))}">${ic('swap', 's')}</button>` : ''}</div>
    <p style="margin:0 0 8px">${esc(r.summary)}</p>
    ${r.observations.length ? `<ul class="ai-obs">${r.observations.map(o => `<li><span class="pill ${AI_LEVEL[o.level][1]}">${AI_LEVEL[o.level][0]}</span><span><b>${esc(o.title)}</b>${o.detail ? ` <span class="muted">${esc(o.detail)}</span>` : ''}</span></li>`).join('')}</ul>` : ''}
    ${r.limitations?.length ? `<div class="muted" style="font-size:13px;margin-top:6px">${I18N.t("Sınırlar: {value}", { value: r.limitations.map(esc).join('; ') })}</div>` : ''}
    <div class="muted" style="font-size:12.5px;margin-top:6px">${I18N.t("Karar değildir; son söz inceleyen kişide. {value}, {value2}", { value: esc(r.model || ''), value2: fmtTime(r.at) })}</div></section>`;
}

/* ---------- iş ayrıntısı ---------- */
function suggestions(t) {
  if (!canDispatch() || t.status === 'done') return '';
  const load = id => S.tasks.filter(x => x.assignee_id === id && x.status !== 'done').length;
  let cands = assignable().filter(u => u.role === 'field' || u.role === 'lead');
  if (t.skill_id) cands = cands.filter(u => (u.skills || []).includes(t.skill_id));
  cands.sort((a, b) => load(a.id) - load(b.id) || a.name.localeCompare(b.name, I18N.lang)).splice(6);
  if (!cands.length) return t.skill_id ? `<div class="note">${ic('alert', 's')}<span>${I18N.t("Bu yetenekte kimse yok.")}</span></div>` : '';
  return `<div class="field"><span>${ic('sparkle', 'xs')}${I18N.t("Uygun kişiler{value}", { value: t.skill_id ? ` ${skillChip(t.skill_id)}` : '' })}</span><div class="suggest">${cands.map(u =>
    `<button class="sug" data-act="assignTo" data-uid="${u.id}" aria-pressed="${t.assignee_id === u.id}" aria-label="${esc(I18N.t("{value}, {value2} açık iş", { value: esc(u.name), value2: load(u.id) }))}">${av(u.id)}<span>${esc(u.name.split(' ')[0])}</span><small>${ic('board', 'xs')} ${load(u.id)}</small></button>`).join('')}</div></div>`;
}
function renderSheet() {
  const box = $('#sheet');
  const t = S.open && task(S.open);
  if (!t || !S.me) { box.hidden = true; box.innerHTML = ''; document.body.style.overflow = ''; return; }
  if (!S.active || !t.photos.some(p => p.pid === S.active)) S.active = t.photos[0]?.pid ?? null;
  const ph = S.photos[S.active];
  const link = t.photos.find(p => p.pid === S.active);
  const before = firstOf(t, 'before'), after = lastOf(t, 'after');
  const p = proj(t.project_id);
  const pos = taskPosition(t, p);
  const pool = isPool(t);
  const canEdit = mine(t);
  const disp = canDispatch();
  const anns = ph ? ph.annotations : [];
  const prevScroll = box.querySelector('.sheet')?.scrollTop ?? 0;
  const people = assignable();
  if (t.assignee_id && !people.some(u => u.id === t.assignee_id) && user(t.assignee_id)) people.push(user(t.assignee_id));
  box.hidden = false;
  document.body.style.overflow = 'hidden';
  box.innerHTML = `<div class="sheet-wrap" data-act="closeBg"><div class="sheet" role="dialog" aria-modal="true" aria-label="${esc(t.no_label)} ${esc(I18N.jobTitle(t.title, t.untitled))}">
    <div class="sheet-top"><span class="no">${esc(t.no_label)}</span><label class="vh" for="t-title">${I18N.t("Başlık")}</label>
      <input id="t-title" class="title-in" value="${esc(t.untitled ? '' : t.title)}" placeholder="${t.untitled ? esc(I18N.t("Başlık yaz")) : ''}" data-change="title" ${canEdit ? '' : 'disabled'}>
      <button class="ib" data-act="close" aria-label="${esc(I18N.t("Kapat"))}">${ic('x')}</button></div>
    <div class="sheet-body">
      ${pool && disp ? `<div class="note bar"><span class="grow row">${ic('users', 's')}${I18N.t("Havuzda, kimseye atanmamış")}</span><button class="btn primary" data-act="claim" data-id="${t.id}">${I18N.t("Üstlen")}</button></div>` : ''}
      ${t.rejected_reason ? `<div class="note bad">${ic('swap', 's')}<span><b>${I18N.t("Geri gönderildi:")}</b> ${esc(t.rejected_reason)}</span></div>` : ''}
      <div class="where">${ic('building', 's')}<b style="color:var(--ink)">${esc(taskSite(t, p))}</b>${p?.address && !t.location_name ? `<span>${esc(p.address)}</span>` : ''}
        ${p?.phone ? `<a href="tel:${esc(p.phone.replace(/[^\d+]/g, ''))}">${ic('phone', 'xs')}${I18N.t("Ara")}</a>` : ''}${pos?.lat != null ? `<a href="${dirUrl(pos)}" target="_blank" rel="noopener">${ic('nav', 'xs')}${I18N.t("Yol tarifi")}</a>` : ''}</div>
      ${p?.notes ? `<div class="note">${ic('chat', 's')}<span>${esc(p.notes)}</span></div>` : ''}
      <div class="facts">
        <label class="field"><span>${ST_ICON[t.status]}${I18N.t("Durum")}</span><select id="t-status" class="select" data-change="status" ${canEdit && (t.status !== 'done' || right('review')) ? '' : 'disabled'}>${STATUSES.map(s => `<option value="${s.id}"${t.status === s.id ? ' selected' : ''}${(!right('review') && s.id === 'done') || (s.id === 'hold' && ['review','done'].includes(t.status)) ? ' disabled' : ''}>${s.name}</option>`).join('')}</select></label>
        <label class="field"><span>${ic('user', 'xs')}${I18N.t("Atanan")}</span><select id="t-assignee" class="select" data-change="assignee" ${disp ? '' : 'disabled'}><option value="">${I18N.t("Havuz")}</option>${people.map(u => `<option value="${u.id}"${t.assignee_id === u.id ? ' selected' : ''}>${esc(u.name)}${u.availability?' · '+esc(availability[u.availability]):''}</option>`).join('')}</select></label>
        <label class="field"><span>${ic('wrench', 'xs')}${I18N.t("Yetenek")}</span><select id="t-skill" class="select" data-change="skill" ${disp ? '' : 'disabled'}><option value="">${I18N.t("Belirtilmedi")}</option>${S.skills.map(k => `<option value="${k.id}"${t.skill_id === k.id ? ' selected' : ''}>${esc(k.name)}</option>`).join('')}</select></label>
        <label class="field"><span>${ic('calendar', 'xs')}${I18N.t("Son tarih")}</span><input id="t-due" type="date" class="input" value="${t.due}" data-change="due" ${canEdit && right('due') ? '' : 'disabled'}></label>
        <label class="field"><span>${ic('alert', 'xs')}${I18N.t("Öncelik")}</span><select id="t-prio" class="select" data-change="priority" ${canEdit && right('priority') ? '' : 'disabled'}><option value="normal"${t.priority === 'normal' ? ' selected' : ''}>${I18N.t("Normal")}</option><option value="high"${t.priority === 'high' ? ' selected' : ''}>${I18N.t("Acil")}</option></select></label>
        ${canEdit ? jobLocationSelect(t.project_id, t.location_id, 'taskLocation', 't-location') : ''}
      </div>
      ${t.description || t.estimate_minutes || Object.keys(t.required_photos || {}).length ? `<section class="panel stack">
        ${t.description ? `<p class="job-description">${esc(t.description)}</p>` : ''}
        ${t.estimate_minutes ? `<div class="bar">${ic('clock','s')}${I18N.t("Tahmini süre · {value} dk", { value: t.estimate_minutes })}</div>` : ''}
        ${Object.keys(t.required_photos || {}).length ? `<div class="bar">${ic('camera','s')}<b>${I18N.t("Zorunlu fotoğraflar")}</b>
          ${Object.entries(t.required_photos).map(([kind, goal]) => `<span class="pill">${TYPES[kind]} ${t.photos.filter(p=>p.type===kind).length}/${goal}</span>`).join('')}</div>` : ''}
      </section>` : ''}
      ${t.ratings?.length ? `<section class="panel stack">
        <div class="sec-h"><h4>${ic('chat', 's')}${I18N.t("Müşteri memnuniyeti")}</h4><span class="no">${t.ratings.length}</span></div>
        ${t.ratings.map(r => `<div class="stack">${ratingDetail(r)}</div>`).join('')}
      </section>` : ''}
      ${suggestions(t)}
      ${canEdit ? workActions(t) : ''}

      <section class="viewer">
        ${ph ? `<div class="stage"><div class="shot ${S.annot ? 'annot' : ''}" data-act="shot">
          <img src="${full(ph.id)}" alt="${esc(I18N.t("{value} fotoğrafı", { value: esc(TYPES[link.type]) }))}" draggable="false">
          ${anns.map((a, i) => `<span class="mk" style="left:${a.x}%;top:${a.y}%" title="${esc(a.text)}">${i + 1}</span>`).join('')}
          ${S.draftPin ? `<span class="mk new" style="left:${S.draftPin.x}%;top:${S.draftPin.y}%">${anns.length + 1}</span>` : ''}
        </div></div>
        <div class="vbar"><div class="info"><span class="glass tg ${link.type}">${ic(TYPE_IC[link.type], 'xs')}${TYPES[link.type]}</span><span>${ic('clock', 'xs')}${fmtTime(ph.taken_at)}</span>${ph.lat != null ? `<span title="${esc(fmtGps(ph))}">${ic('pin', 'xs')}${GPS_SRC[ph.gps_source]}${ph.gps_accuracy ? ` ±${Math.round(ph.gps_accuracy)} m` : ''}</span>` : ''}${photoDistChip(ph, pos)}</div>
          ${canEdit ? `<div class="row"><button class="btn icon ${S.annot ? 'primary' : ''}" data-act="annot" aria-pressed="${S.annot}" aria-label="${esc(I18N.t("İşaretle"))}" title="${esc(I18N.t("İşaretle"))}">${ic(S.annot ? 'check' : 'pen', 's')}</button><button class="btn icon bad" data-act="unlink" aria-label="${esc(I18N.t("Fotoğrafı işten kaldır"))}" title="${esc(I18N.t("Kaldır"))}">${ic('trash', 's')}</button></div>` : ''}</div>
        ${ph.address ? `<div class="addr row">${ic('pin', 'xs')}${esc(ph.address)}</div>` : ''}
        ${S.annot && !S.draftPin ? `<div class="note">${ic('pen', 's')}<span>${I18N.t("Fotoğrafta noktaya dokun")}</span></div>` : ''}
        ${S.draftPin ? `<div class="ann-form"><label class="vh" for="ann-text">${I18N.t("İşaret notu")}</label><input id="ann-text" class="input" placeholder="${esc(I18N.t("İşaret {n}", { n: anns.length + 1 }))}" autocomplete="off" data-keep><button class="btn primary icon" data-act="annSave" aria-label="${esc(I18N.t("Kaydet"))}">${ic('check', 's')}</button><button class="btn icon" data-act="annCancel" aria-label="${esc(I18N.t("Vazgeç"))}">${ic('x', 's')}</button></div>` : ''}
        ${anns.length ? `<ol class="anns">${anns.map((a, i) => `<li><span class="n">${i + 1}</span><span>${esc(a.text)} <span class="muted">${esc(nameOf(a.by))}</span>${isMgr() || a.by === S.me.id ? ` <button class="linkbtn" data-act="annDel" data-aid="${a.id}" aria-label="${esc(I18N.t("İşareti sil"))}">${ic('trash', 'xs')}</button>` : ''}</span></li>`).join('')}</ol>` : ''}` : empty('camera', I18N.t("Fotoğraf yok"))}
        ${ph && S.settings.ai_enabled ? aiBlock(ph) : ''}
        <div class="thumbs">
          ${t.photos.map(x => `<button data-act="thumb" data-pid="${x.pid}" aria-current="${x.pid === S.active}" aria-label="${esc(I18N.t("{value} fotoğrafı", { value: TYPES[x.type] }))}"><img src="${thumb(x.pid)}" alt=""><span class="glass tg ${x.type}">${ic(TYPE_IC[x.type], 'xs')}</span></button>`).join('')}
          ${canEdit ? `<label class="add-photo" for="add-file" aria-label="${esc(I18N.t("Fotoğraf ekle"))}">${ic('plus')}</label>` : ''}
        </div>
        ${canEdit ? `<input id="add-file" class="vh" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple data-change="addFile">
        <div class="types" role="radiogroup" aria-label="${esc(I18N.t("Eklenecek fotoğraf türü"))}">${Object.entries(TYPES).map(([k, l]) => `<label class="tg ${k}"><input type="radio" name="add-type" value="${k}" data-change="addType" ${S.addType === k ? 'checked' : ''}><span>${ic(TYPE_IC[k], 's')}${l}</span></label>`).join('')}</div>` : ''}
      </section>

      ${before && after ? `<section class="panel"><div class="sec-h"><h4>${ic('swap', 's')}${I18N.t("Önce / sonra")}</h4><span class="muted num">${I18N.t("{value} gün", { value: Math.max(0, daysBetween(dayStr(new Date(S.photos[before.pid]?.taken_at)), dayStr(new Date(S.photos[after.pid]?.taken_at)))) })}</span></div>
        <div class="compare" id="cmp-box"><img src="${full(before.pid)}" alt="${esc(I18N.t("Önce"))}"><div class="after" id="cmp-after" style="clip-path:inset(0 0 0 50%)"><img src="${full(after.pid)}" alt="${esc(I18N.t("Sonra"))}"></div>
          <span class="cbar" id="cmp-bar" style="left:50%"></span><span class="knob" id="cmp-knob" style="left:50%">${ic('swap', 's')}</span><span class="lbl glass" style="left:10px">${I18N.t("Önce")}</span><span class="lbl glass tg after" style="right:10px">${I18N.t("Sonra")}</span>
          <label class="vh" for="cmp">${I18N.t("Karşılaştırma kaydırıcısı")}</label><input type="range" id="cmp" min="0" max="100" value="50" data-input="cmp"></div></section>` : ''}

      ${t.status === 'review' ? (right('review') ? `<section class="approve"><b class="row">${ic('shield', 's')}${I18N.t("Onay bekliyor")}</b>
        <div class="bar"><button class="btn good" data-act="approve">${ic('check', 's')}${I18N.t("Onayla")}</button><label class="vh" for="rej">${I18N.t("Geri gönderme nedeni")}</label><input id="rej" class="input grow" style="flex:1 1 180px" placeholder="${esc(I18N.t("Geri gönderme nedeni"))}" autocomplete="off" data-keep><button class="btn bad" data-act="reject">${ic('swap', 's')}${I18N.t("Geri gönder")}</button></div></section>`
        : `<div class="note">${ic('clock', 's')}<span>${I18N.t("Onay bekleniyor")}</span></div>`) : ''}

      <div class="two">
        <section class="panel"><div class="sec-h"><h4>${ic('checklist', 's')}${I18N.t("Kontrol listesi")}</h4><span class="no">${t.checklist.filter(c => c.done).length}/${t.checklist.length}</span></div>
          ${t.checklist.length ? `<ul class="check">${t.checklist.map(c => `<li><input type="checkbox" id="ck-${c.id}" data-change="check" data-cid="${c.id}" ${c.done ? 'checked' : ''} ${canEdit ? '' : 'disabled'}><label for="ck-${c.id}">${esc(c.text)}${c.require_proof ? ` <span class="req" title="${esc(I18N.t("Fotoğraf kanıtı zorunlu"))}">${ic('camera', 'xs')}</span>` : ''}</label>
            <span class="row" style="gap:4px">${c.proof ? `<img class="proof" src="${thumb(c.proof)}" alt="${esc(I18N.t("Kanıt fotoğrafı"))}" data-act="thumb" data-pid="${c.proof}">` : `${c.done && c.require_proof ? `<span class="pill bad">${ic('camera', 'xs')}${I18N.t("Yok")}</span>` : ''}${ph && canEdit ? `<button class="linkbtn" data-act="proof" data-cid="${c.id}" aria-label="${esc(I18N.t("Seçili fotoğrafı kanıt yap"))}" title="${esc(I18N.t("Seçili fotoğrafı kanıt yap"))}">${ic('image', 's')}</button>` : ''}`}${canEdit ? `<button class="linkbtn" data-act="ckDel" data-cid="${c.id}" aria-label="${esc(I18N.t("Maddeyi sil"))}">${ic('x', 's')}</button>` : ''}</span></li>`).join('')}</ul>` : ''}
          ${canEdit ? `<div class="compose" style="margin-top:10px"><label class="vh" for="ck-new">${I18N.t("Yeni madde")}</label><input id="ck-new" class="input" placeholder="${esc(I18N.t("Madde ekle"))}" autocomplete="off" data-keep><button class="btn icon" data-act="ckAdd" aria-label="${esc(I18N.t("Ekle"))}">${ic('plus', 's')}</button></div>
          <label class="row muted" style="font-size:13.5px;margin-top:8px;gap:8px;min-height:32px"><input type="checkbox" id="ck-req" style="width:20px;height:20px">${ic('camera', 'xs')}${I18N.t("Fotoğraf kanıtı zorunlu")}</label>` : ''}
        </section>
        <section class="panel"><div class="sec-h"><h4>${ic('chat', 's')}${I18N.t("Yorumlar")}</h4><span class="no">${t.comments.length}</span></div>
          <div class="comments">${t.comments.map(c => `<div class="cmt">${av(c.by)}<div><b>${esc(nameOf(c.by))}</b><time>${fmtTime(c.at)}</time><p>${esc(c.text)}</p></div></div>`).join('')}</div>
          ${canEdit ? `<div class="compose" style="margin-top:10px"><label class="vh" for="c-text">${I18N.t("Yorum")}</label><input id="c-text" class="input" placeholder="${esc(I18N.t("Yorum yaz"))}" autocomplete="off" data-keep><button class="btn primary icon" data-act="comment" aria-label="${esc(I18N.t("Gönder"))}">${ic('arrow', 's')}</button></div>` : ''}
        </section>
      </div>

      ${S.settings.commercial_enabled ? jobCommercialSection(t) : ''}
      <section class="panel sig"><div class="sec-h"><h4>${ic('sign', 's')}${I18N.t("Müşteri imzası")}</h4>${t.signature ? `<span class="muted">${esc(t.signature.signer)}, ${fmtTime(t.signature.at)}</span>` : ''}</div>
        ${t.signature ? `<img src="/files/signature/${t.id}?v=${encodeURIComponent(t.signature.at)}" alt="${esc(I18N.t("Müşteri imzası"))}">` : ''}
        <div class="bar">
          ${canEdit && !t.signature ? `<button class="btn" data-act="qr" data-kind="signature">${I18N.t("QR ile imza iste")}</button>` : ''}
          <button class="btn" data-act="taskShares">${I18N.t("Takip bağlantısı")}</button>
        </div>
        ${canEdit ? `<canvas id="sig-pad" width="800" height="240" aria-label="${esc(I18N.t("İmza alanı"))}"></canvas>
        <div class="bar"><label class="vh" for="sig-name">${I18N.t("İmzalayan")}</label><input id="sig-name" class="input grow" style="flex:1 1 180px" placeholder="${esc(I18N.t("İmzalayanın adı"))}" value="${esc(t.signature?.signer ?? '')}" data-keep>
          <button class="btn icon" data-act="sigClear" aria-label="${esc(I18N.t("Temizle"))}" title="${esc(I18N.t("Temizle"))}">${ic('x', 's')}</button><button class="btn primary" data-act="sigSave">${ic('check', 's')}${I18N.t("Kaydet")}</button></div>` : ''}
      </section>

      <section class="panel"><div class="sec-h"><h4>${ic('clock', 's')}${I18N.t("Geçmiş")}</h4>${right('delete') ? `<button class="btn bad icon" data-act="delTask" aria-label="${esc(I18N.t("İşi sil"))}" title="${esc(I18N.t("İşi sil"))}">${ic('trash', 's')}</button>` : ''}</div>
        <ul class="log">${[...t.activity].reverse().map(a => `<li><span class="num">${fmtTime(a.at)}</span><span><b style="font-weight:650">${esc(nameOf(a.by))}</b> ${esc(activityText(a.text))}</span></li>`).join('')}</ul></section>
    </div></div></div>`;
  const sh = box.querySelector('.sheet'); if (sh) sh.scrollTop = prevScroll;
  setupSignature();
  if (S.settings.commercial_enabled) loadJobCommercial(t);
}

function photoDistChip(ph, p) {
  if (!ph || ph.lat == null || !(ph.gps_source === 'exif' || ph.gps_source === 'device') || !p || p.lat == null) return '';
  const d = distM(ph.lat, ph.lng, p.lat, p.lng);
  return `<span class="gps-src ${d > 500 ? 'far' : ''}" title="${esc(I18N.t("Fotoğrafın çekildiği yer ile müşteri konumu arası"))}">${I18N.t("müşteriye {value}", { value: fmtDist(d) })}</span>`;
}

/* imza alanı */
let sigDirty = false;
function setupSignature() {
  const c = $('#sig-pad'); if (!c) return;
  sigDirty = false;
  const ctx = c.getContext('2d');
  ctx.lineWidth = 3.2; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#111';
  let drawing = false;
  const pos = e => { const r = c.getBoundingClientRect(); return [(e.clientX - r.left) * c.width / r.width, (e.clientY - r.top) * c.height / r.height]; };
  c.addEventListener('pointerdown', e => { drawing = true; c.setPointerCapture(e.pointerId); ctx.beginPath(); ctx.moveTo(...pos(e)); });
  c.addEventListener('pointermove', e => { if (!drawing) return; ctx.lineTo(...pos(e)); ctx.stroke(); sigDirty = true; });
  const end = () => { drawing = false; };
  c.addEventListener('pointerup', end); c.addEventListener('pointercancel', end);
}

/* ---------- çizim ---------- */
function keepInputs() {
  const vals = {};
  document.querySelectorAll('[data-keep][id]').forEach(el => { if (el.value) vals[el.id] = el.value; });
  const a = document.activeElement;
  const focus = a && a.id && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA') ? { id: a.id, s: a.selectionStart, e: a.selectionEnd } : null;
  return { vals, focus };
}
function restoreInputs({ vals, focus }) {
  for (const [id, v] of Object.entries(vals)) { const el = document.getElementById(id); if (el && el.hasAttribute('data-keep') && !el.value) el.value = v; }
  if (focus) { const el = document.getElementById(focus.id); if (el) { el.focus({ preventScroll: true }); try { el.setSelectionRange(focus.s, focus.e); } catch {} } }
}
function renderMain() {
  if (S.view === 'map') { renderMapView(); return; }
  if (M.el) destroyMap();
  const v = { notices: noticeBoard, board: viewBoard, gallery: viewGallery, camera: viewCamera, report: viewReport, profile: viewProfile, admin: viewAdmin, stock: viewCommercial }[S.view] || viewBoard;
  $('#main').innerHTML = `<div class="wrap">${v()}</div>`;
}
function measureChrome() {
  const r = document.documentElement.style, dock = $('.dock');
  r.setProperty('--hdr-h', ($('.top')?.offsetHeight || 57) + 'px');
  // tablet ve masaüstünde menü yanda: alttan yer kaplamaz
  r.setProperty('--dock-h', (dock && dock.offsetWidth < innerWidth / 2 ? 0 : (dock?.offsetHeight || 72)) + 'px');
}
function render() {
  if (!S.me) return;
  const kept = keepInputs();
  applyBackdrop(); renderHeader(); renderDock(); measureChrome(); renderMain();
  const tab = document.querySelector('.tabs [aria-selected="true"]');  // dar ekranda seçili sekme görünür kalsın
  if (tab) { const bar = tab.parentElement; if (tab.offsetLeft + tab.offsetWidth > bar.scrollLeft + bar.clientWidth || tab.offsetLeft < bar.scrollLeft) bar.scrollLeft = tab.offsetLeft - 16; }
  if (!(S.open && sigDirty && document.getElementById('sig-pad'))) renderSheet();
  restoreInputs(kept);
}
function applyTheme() {
  const root = document.documentElement;
  if (!S.theme || S.theme === 'auto') delete root.dataset.style; else root.dataset.style = S.theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = getComputedStyle(root).getPropertyValue('--bg').trim() || '#F3F5F8';
}

/* ---------- eylemler ---------- */
// Bağımsız diyalog, canlı pano güncellemelerinde girilen değeri korur.
function taskDialog(title, fields, submit, collect, prepare) {
  return new Promise(resolve => {
    if (document.querySelector('dialog[open]')) return resolve(null);
    const dialog = document.createElement('dialog');
    dialog.className = 'task-dialog';
    dialog.setAttribute('aria-labelledby', 'task-question');
    dialog.innerHTML = `<form class="stack">
      <h2 id="task-question">${esc(title)}</h2>
      ${fields}
      <div class="bar"><button type="button" class="btn">${I18N.t("Vazgeç")}</button>
        <button type="submit" class="btn primary">${esc(submit)}</button></div>
    </form>`;
    document.body.append(dialog);
    const form = dialog.querySelector('form');
    let result = null;
    prepare?.(form);
    dialog.querySelector('button').onclick = () => dialog.close();
    form.oninput = e => e.target.setCustomValidity?.('');
    dialog.onsubmit = e => {
      e.preventDefault();
      result = collect(form);
      if (result) dialog.close();
    };
    dialog.onclose = () => { dialog.remove(); resolve(result); };
    dialog.showModal();
  });
}

function requiredText(field) {
  const value = field.value.trim();
  if (!value) {
    field.setCustomValidity(I18N.t("Bu alanı doldur."));
    field.reportValidity();
  }
  return value;
}

function assigneeField() {
  return `<label class="field">${I18N.t("Atanan")}<select class="select" name="assignee_id"><option value="">${I18N.t("Havuz")}</option>
    ${assignable().map(u => `<option value="${esc(u.id)}">${esc(u.name)}</option>`).join('')}</select></label>`;
}

function readTemplateFields(d) {
  return {title:d.get('title'), description:d.get('description'), skill_id:d.get('skill_id') || null,
    priority:d.get('priority'), estimate_minutes:Number(d.get('estimate_minutes')) || null,
    checklist:d.get('checklist').split('\n').map(line => line.trim()).filter(Boolean)};
}

function askNewJob() {
  const fields = `<label class="field">${I18N.t("Müşteri")}<select class="select" name="project_id" required autofocus>
      <option value="" hidden>${I18N.t("Müşteri seç")}</option>
      ${S.projects.map(p => `<option value="${esc(p.id)}" ${S.project === p.id || S.projects.length === 1 ? 'selected' : ''}>${esc(p.client || p.name)}</option>`).join('')}
    </select></label>
    ${jobLocationSelect(null, null, '', 'new-task-location')}
    <label class="field" ${S.templates.length ? '' : 'hidden'}>${I18N.t("İş şablonu")}<select class="select" name="template_id">
      <option value="">${I18N.t("Şablonsuz")}</option>${S.templates.map(t => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join('')}
    </select></label>
    ${templateFields()}<small class="muted" id="new-job-photo-requirements"></small>${assigneeField()}`;
  return taskDialog(I18N.t("Yeni iş"), fields, I18N.t("İş oluştur"), form => {
    const d = new FormData(form);
    return {...readTemplateFields(d), project_id:d.get('project_id'), template_id:d.get('template_id') || null,
      location_id:form.querySelector('#new-task-location').value || null, assignee_id:d.get('assignee_id') || null};
  }, form => {
    const location = form.querySelector('#new-task-location');
    const updateLocations = () => {
      const rows = locationsOf(form.elements.project_id.value);
      location.innerHTML = locationOptions(rows);
      location.closest('label').hidden = !rows.length;
    };
    form.elements.project_id.onchange = updateLocations;
    updateLocations();
    form.elements.template_id.onchange = () => {
      const t = S.templates.find(x => x.id === form.elements.template_id.value) || {};
      for (const name of ['title','description','skill_id','estimate_minutes']) form.elements[name].value = t[name] ?? '';
      form.elements.priority.value = t.priority || 'normal';
      form.elements.checklist.value = (t.checklist || []).join('\n');
      const counts = Object.entries(t.required_photos || {}).map(([kind, n]) => `${TYPES[kind]} × ${n}`);
      form.querySelector('#new-job-photo-requirements').textContent = counts.length ? I18N.t("Zorunlu fotoğraflar · ") + counts.join(' · ') : '';
    };
  });
}

function askHold(t) {
  const fields = `<label class="field">${I18N.t("Bekleme nedeni")}<select class="select" name="hold_reason" required autofocus>
      <option value="">${I18N.t("Neden seç")}</option>${Object.entries(S.holdReasons).map(([key, label]) =>
        `<option value="${key}" ${t.hold_reason === key ? 'selected' : ''}>${esc(I18N.t(label))}</option>`).join('')}</select></label>
    <label class="field" id="hold-note">${I18N.t("Açıklama")}<textarea class="input" name="hold_note" maxlength="300">${esc(t.hold_note)}</textarea></label>
    <label class="field">${I18N.t("Hatırlatma tarihi")}<input class="input" type="date" name="remind" value="${esc(t.remind_on)}"></label>`;
  return taskDialog(I18N.t("Beklemeye al"), fields, I18N.t("Kaydet"), form => {
    const {hold_note, hold_reason} = form.elements;
    if (hold_note.required && !requiredText(hold_note)) return null;
    return {status:'hold', hold_reason:hold_reason.value, hold_note:hold_note.required ? hold_note.value.trim() : '',
      remind:form.elements.remind.value || null};
  }, form => {
    const updateNote = () => {
      const other = form.elements.hold_reason.value === 'other';
      const note = form.elements.hold_note;
      note.required = other;
      note.disabled = !other;
      note.setCustomValidity('');
      note.closest('label').hidden = !other;
    };
    form.elements.hold_reason.onchange = updateNote;
    updateNote();
  });
}

function askClosing(t) {
  return taskDialog(t.no_label + ' · ' + t.title, `<label class="field">${I18N.t("Kapanış açıklaması (zorunlu)")}
    <textarea class="input" name="reason" required maxlength="500" autofocus placeholder="${esc(I18N.t("Ne yapıldı veya iş neden kapatılıyor?"))}"></textarea>
    </label>`, I18N.t("İşi kapat"), form => requiredText(form.elements.reason));
}

async function setHold(t) {
  if (['review','done'].includes(t.status)) return;
  const data = await askHold(t);
  if (data) await run(() => api('PATCH', `/api/tasks/${t.id}`, {...data, version:t.version}), I18N.t("Bekleme kaydedildi"));
}

async function moveTask(id, to) {
  const t = task(id); if (!t || t.status === to) return;
  if (!right('review') && (to === 'done' || t.status === 'done')) {
    toast(I18N.t("Bu durum değişikliği için onay yetkisi gerekiyor."));
    return;
  }
  if (to === 'done' || to === 'hold') {
    const select = $('#t-status');
    if (select && S.open === id) select.value = t.status;
    if (to === 'hold') return setHold(t);
    const reason = await askClosing(t);
    if (!reason) return;
    return run(() => api('PATCH', `/api/tasks/${id}`, { status: to, reason, version: t.version }), I18N.t("İş kapatıldı"));
  }
  const prev = t.status; t.status = to; render();
  const ok = await run(() => api('PATCH', `/api/tasks/${id}`, { status: to, version: t.version }), `${esc(t.no_label)} → <b>${stName(to)}</b>`);
  if (ok === null && task(id)?.status === to) { task(id).status = prev; render(); }
}
function step(id, dir) {
  const t = task(id);
  if (t.status === 'hold') return moveTask(id, dir > 0 ? 'progress' : 'open');
  const states = STATUSES.filter(s => s.id !== 'hold');
  const next = states[states.findIndex(s => s.id === t.status) + dir];
  if (next) moveTask(id, next.id);
}
const patchTask = (body, msg) => { const t = task(S.open); return run(() => api('PATCH', `/api/tasks/${t.id}`, { ...body, version: t.version }), msg); };

async function submitPhotos(files, params, { openAfter = true } = {}) {
  params = { ...params, account: S.me.id };
  if (offline()) { await enqueue(files, params); toast(`${I18N.t("Çevrimdışı:")} <b>${I18N.t("{n} fotoğraf", { n: files.length })}</b> ${I18N.t("kuyruğa alındı")}`); return null; }
  try {
    const res = await uploadGroup(files, params);
    const last = res[res.length - 1];
    const dup = res.filter(r => r.duplicate).length;
    toast(params.task_id ? `${I18N.t("{n} fotoğraf", { n: res.length - dup })} <b>${esc(last.no_label)}</b>${I18N.t("’e eklendi{value}", { value: dup ? ` · ${dup} tanesi zaten ekliydi` : '' })}` : `<b>${esc(last.no_label)}</b> ${I18N.t("oluşturuldu")}`);
    const auto = res.map(r => r.automation).filter(result => result?.message).pop();
    if (auto) toast(esc(I18N.error(auto)));
    const warn = res.map(r => r.warning).filter(Boolean).pop();
    if (warn) toast(`<b>${I18N.t("Konum uyarısı:")}</b> ${esc(warn)}`);
    await reload();
    if (openAfter && !params.task_id) { S.open = last.task_id; S.active = null; renderSheet(); }
    return last;
  } catch (e) {
    if (e instanceof NetErr && e.rest) {
      await enqueue(e.rest, { ...params, task_id: e.taskId || params.task_id });
      toast(`${I18N.t("Bağlantı koptu:")} <b>${I18N.t("{n} fotoğraf", { n: e.rest.length })}</b> ${I18N.t("kuyruğa alındı")}`);
      if (e.results?.length) reload().catch(() => {});
      return null;
    }
    fail(e); return null;
  }
}

let swallowClick = false;
function qrSvg(url) {
  qrcode.stringToBytes = qrcode.stringToBytesFuncs['UTF-8'];
  const qr = qrcode(0, 'M');
  qr.addData(url);
  qr.make();
  return qr.createSvgTag(6, 24);
}
async function shareQr(kind, uid) {
  const id = S.open;
  let url, title, caption;
  try {
    if (kind === 'signature') {
      url = (await api('POST', `/api/tasks/${id}/invite`, {})).url;
      title = I18N.t("Müşteriden imza iste");
      caption = task(id).no_label + I18N.t(" · Müşteri kendi telefonuyla okutsun. Kod 10 dakika boyunca tek kullanımlıktır.");
    } else if (kind === 'user') {
      const u = await api('POST', '/api/share/login', { user_id: uid });
      url = u.url + '/#user=' + encodeURIComponent(u.username);
      title = u.name + ' · @' + u.username;
      caption = I18N.t("Kullanıcı adı doldurulur. Parola paylaşılmaz.");
    } else {
      url = kind === 'lan' ? S.integ.lan_url : S.integ.tunnel.run_url;
      title = I18N.t("Ekip bağlantısı");
      caption = I18N.t("Giriş ekranını açmak için okutun.");
    }
    if (url.startsWith('http:')) caption += I18N.t(" Yerel ağ · Şifresiz HTTP");
    const dialog = document.createElement('dialog');
    dialog.className = 'task-dialog';
    dialog.setAttribute('aria-label', title);
    dialog.innerHTML = `<div class="stack"><h2>${esc(title)}</h2>
      <div class="qr-code">${qrSvg(url)}</div>
      <p role="status">${esc(caption)}</p>
      <div class="bar"><button class="btn" type="button">${I18N.t("Kapat")}</button>
      ${kind === 'signature' ? `<button class="btn bad" type="button">${I18N.t("İsteği iptal et")}</button>` : ''}</div></div>`;
    document.body.append(dialog);
    dialog.querySelector('button').onclick = () => dialog.close();
    if (kind === 'signature') {
      dialog.querySelector('.bad').onclick = async () => {
        try {
          await api('POST', `/api/tasks/${id}/invite`, {cancel: true});
          dialog.close();
          toast(I18N.t("İstek iptal edildi"));
        } catch (e) { dialog.querySelector('p').textContent = e.message; }
      };
      const timer = setInterval(async () => {
        if (task(id)?.signature) { dialog.close(); toast(I18N.t("Müşteri imzası alındı")); return; }
        try {
          await api('POST', '/api/imza', {ticket: url.split('#')[1], preview: true});
        } catch (e) {
          if (e.status === 410) {
            clearInterval(timer);
            dialog.querySelector('.qr-code').hidden = true;
            dialog.querySelector('.bad').hidden = true;
            await reload().catch(() => {});
            dialog.querySelector('p').textContent = task(id)?.signature ? I18N.t("İmza alındı") : I18N.t("İstek sona erdi. Yeni QR kod oluştur.");
          }
        }
      }, 4000);
      dialog.onclose = () => { clearInterval(timer); dialog.remove(); };
    } else dialog.onclose = () => dialog.remove();
    dialog.showModal();
  } catch (e) { fail(e); }
}

function showTaskShares() {
  const t = task(S.open);
  const edit = mine(t);
  const dialog = document.createElement('dialog');
  dialog.className = 'task-dialog';
  dialog.dataset.tid = t.id;
  dialog.setAttribute('aria-labelledby', 'track-links-title');
  dialog.innerHTML = `<div class="stack">
    <h2 id="track-links-title">${I18N.t("Takip bağlantısı · {value}", { value: esc(t.no_label) })}</h2>
    ${edit ? `<form class="stack" data-form="shareNote">
      <label class="field">${I18N.t("Müşteriye açık açıklama")}<textarea class="input" name="public_note" rows="3" maxlength="1000"></textarea></label>
      <div class="bar"><button class="btn">${I18N.t("Açıklamayı kaydet")}</button></div>
    </form>
    <form class="bar share-options" data-form="createTaskShare">
      <label class="field">${I18N.t("Geçerlilik süresi")}<select class="select" name="days">
        <option value="1">${I18N.t("1 gün")}</option><option value="7" selected>${I18N.t("7 gün")}</option><option value="30">${I18N.t("30 gün")}</option>
      </select></label>
      <label class="row"><input type="checkbox" name="show_photos">${I18N.t("Fotoğrafları göster")}</label>
      <button class="btn primary">${I18N.t("Oluştur")}</button>
    </form>
    <div class="stack" data-share-result hidden>
      <label class="field">${I18N.t("Müşteri bağlantısı")}<input class="input" name="share_url" readonly></label>
      <div class="qr-code" role="img" aria-label="${esc(I18N.t("Takip bağlantısının QR kodu"))}"></div>
      <div class="bar"><button class="btn" data-act="copyTaskShare">${I18N.t("Kopyala")}</button>
        ${navigator.share ? `<button class="btn" data-act="nativeTaskShare">${I18N.t("Paylaş")}</button>` : ''}</div>
    </div>` : ''}
    <div class="sec-h"><h3>${I18N.t("Etkin bağlantılar")}</h3><button class="btn" data-act="refreshTaskShares">${I18N.t("Yenile")}</button></div>
    <div data-share-list aria-live="polite"></div>
    <span role="status"></span>
    <div class="bar"><button class="btn" data-act="closeTaskShares">${I18N.t("Kapat")}</button></div>
  </div>`;
  if (edit) dialog.querySelector('[name=public_note]').value = t.public_note;
  document.body.append(dialog);
  dialog.onclose = () => dialog.remove();
  dialog.showModal();
  loadTaskShares(dialog);
}

async function loadTaskShares(dialog) {
  const list = dialog.querySelector('[data-share-list]');
  list.setAttribute('aria-busy', 'true');
  try {
    const data = await api('GET', `/api/tasks/${dialog.dataset.tid}/shares`);
    const t = task(dialog.dataset.tid);
    const edit = t && mine(t);
    const active = data.shares.filter(s => s.active);
    list.innerHTML = active.length ? active.map(s => `<div class="share-row bar">
      <div class="grow"><b>${esc(s.created_by || I18N.t("Bilinmeyen kullanıcı"))}</b>
        <small>${I18N.t("Bitiş · {value}", { value: dateTime(s.expires_at) })}</small>
        <small>${I18N.t("{value} görüntülenme · {value2}", { value: s.views, value2: s.show_photos ? I18N.t("Fotoğraflar açık") : I18N.t("Fotoğraflar kapalı") })}</small>
        <small>${I18N.t("Son görülme · {value}", { value: s.last_seen_at ? dateTime(s.last_seen_at) : I18N.t("Henüz görülmedi") })}</small></div>
      ${edit ? `<button class="btn bad" data-act="revokeTaskShare" data-id="${esc(s.id)}">${I18N.t("İptal et")}</button>` : ''}
    </div>`).join('') : `<p class="muted">${I18N.t("Etkin bağlantı yok.")}</p>`;
  } catch (e) { list.textContent = e.message; }
  finally { list.removeAttribute('aria-busy'); }
}

async function createTaskShare(form) {
  const dialog = form.closest('dialog'), button = form.querySelector('button');
  const data = new FormData(form), status = dialog.querySelector('[role=status]');
  const result = dialog.querySelector('[data-share-result]');
  button.disabled = true;
  try {
    const share = await api('POST', `/api/tasks/${dialog.dataset.tid}/share`,
      { days: Number(data.get('days')), show_photos: data.has('show_photos') });
    result.dataset.id = share.id;
    result.querySelector('input').value = share.url;
    result.querySelector('.qr-code').innerHTML = qrSvg(share.url);
    result.hidden = false;
    status.textContent = I18N.t("Bağlantı oluşturuldu");
    await loadTaskShares(dialog);
  } catch (e) { status.textContent = e.message; }
  finally { button.disabled = false; }
}

async function revokeTaskShare(button) {
  const dialog = button.closest('dialog'), status = dialog.querySelector('[role=status]');
  button.disabled = true;
  try {
    await api('DELETE', `/api/shares/${button.dataset.id}`);
    const result = dialog.querySelector('[data-share-result]');
    if (result?.dataset.id === button.dataset.id) {
      result.hidden = true;
      result.querySelector('input').value = '';
      result.querySelector('.qr-code').textContent = '';
    }
    status.textContent = I18N.t("Bağlantı iptal edildi");
    await loadTaskShares(dialog);
  } catch (e) { status.textContent = e.message; }
  finally { button.disabled = false; }
}

async function saveShareNote(form) {
  const dialog = form.closest('dialog'), status = dialog.querySelector('[role=status]');
  const t = task(dialog.dataset.tid), button = form.querySelector('button');
  if (!t) { status.textContent = I18N.t("İş bulunamadı."); return; }
  button.disabled = true;
  try {
    await api('PATCH', `/api/tasks/${t.id}`, {public_note: form.elements.public_note.value, version: t.version});
    status.textContent = I18N.t("Açıklama kaydedildi");
    await reload();
  } catch (e) {
    status.textContent = e.message;
    if (e.status === 409) reload().catch(() => {});
  } finally { button.disabled = false; }
}

function focusTaskField(id, action) {
  const t = task(id);
  if (!t || !mine(t)) return;
  acts.open({dataset:{id}});
  if (action === 'delete') return acts.delTask();
  if (action === 'approve') return acts.approve();
  const el = document.getElementById(action);
  if (!el || el.disabled) return;
  if (action === 'add-file') { el.click(); return; }
  el.focus({preventScroll: true});
  el.scrollIntoView({block:'center'});
  if (el.matches('select, input[type=date]')) {
    try { el.showPicker?.(); } catch { /* Odaklanan alan elle açılabilir. */ }
  }
}
function taskMenu(id) {
  const t = task(id);
  if (!t || !mine(t) || document.querySelector('dialog[open]')) return;
  const dialog = document.createElement('dialog');
  dialog.className = 'task-dialog card-menu';
  dialog.setAttribute('aria-labelledby', 'menu-heading');
  const menu = [];
  function item(icon, label, action) {
    menu.push(`<button type="button" class="menu-action" data-option="${action}">${ic(icon,'s')}${label}</button>`);
  }
  item('pen', I18N.t("Başlığı düzenle"), 't-title');
  if (canDispatch()) {
    if (isPool(t)) item('users', I18N.t("Üstlen"), 'claim');
    item('user', isPool(t) ? I18N.t("Personel ata") : I18N.t("Atamayı değiştir"), 't-assignee');
  }
  if (t.status !== 'done' || right('review')) item('board', I18N.t("Durumu değiştir"), 't-status');
  if (right('priority')) item('flag', t.priority === 'high' ? I18N.t("Normal önceliğe al") : I18N.t("Acil olarak işaretle"), 'priority');
  if (right('due')) item('calendar', I18N.t("Son tarihi değiştir"), 't-due');
  item('camera', I18N.t("Fotoğraf ekle"), 'add-file');
  item('chat', I18N.t("Not ekle"), 'c-text');
  item('report', I18N.t("Teslim PDF’i"), 'pdf');
  if (t.status === 'review' && right('review')) {
    item('check', I18N.t("Onayla"), 'approve');
    item('swap', I18N.t("Geri gönder"), 'rej');
  }
  if (right('delete')) item('trash', I18N.t("İşi sil"), 'delete');
  dialog.innerHTML = `<div class="row"><b class="grow" id="menu-heading">${esc(t.no_label)} · ${esc(I18N.jobTitle(t.title, t.untitled))}</b>
    <button class="ib" aria-label="${esc(I18N.t("Kapat"))}" data-option="close">${ic('x')}</button></div>
    <div class="menu-items">${menu.join('')}</div>`;
  dialog.onclose = () => dialog.remove();
  dialog.onclick = e => {
    const action = e.target.closest('[data-option]')?.dataset.option;
    if (!action) { if (e.target === dialog) dialog.close(); return; }
    dialog.close();
    if (action === 'close' || !task(id)) return;
    if (action === 'pdf') return acts.deliveryPdf({dataset:{id}});
    if (action === 'claim') return acts.claim({dataset:{id}});
    if (action === 'priority') {
      const priority = t.priority === 'high' ? 'normal' : 'high';
      return run(() => api('PATCH', `/api/tasks/${id}`, {priority, version: t.version}), I18N.t("Öncelik güncellendi"));
    }
    focusTaskField(id, action);
  };
  document.body.append(dialog);
  dialog.showModal();
}

let holdTimer;
function cancelHold() { clearTimeout(holdTimer); }
document.addEventListener('pointerdown', e => {
  cancelHold();
  const card = e.target.closest('.card');
  if (!card || !e.isPrimary || e.button !== 0 || e.target.closest('button,a')) return;
  holdTimer = setTimeout(() => {
    if (!card.isConnected) return;
    sw = null;
    card.style.transform = '';
    taskMenu(card.dataset.id);
  }, 520);
  const x = e.clientX, y = e.clientY;
  const stop = new AbortController();
  const end = () => { cancelHold(); stop.abort(); };
  document.addEventListener('pointermove', p => {
    if (Math.hypot(p.clientX - x, p.clientY - y) > 10) end();
  }, {signal:stop.signal});
  for (const name of ['pointerup','pointercancel','dragstart','scroll']) {
    document.addEventListener(name, end, {signal:stop.signal, capture:true});
  }
});
document.addEventListener('contextmenu', e => {
  const card = e.target.closest('.card');
  if (card && !e.target.closest('button')) {
    e.preventDefault();
    cancelHold();
    taskMenu(card.dataset.id);
  }
});

/* ---------- ticari modüller ---------- */
let TRADE_TABS;
let TRADE_MOVE;
let TRADE_QUOTE;
let TRADE_RECEIVABLE;
let TRADE_METHOD;
let TRADE_LINE;

function newCommercialState() {
  return { tab: 'stock', query: '', filters: {}, page: null, request: 0, job: null, print: null };
}
function commercialVisible() {
  return S.settings.commercial_enabled && (S.view === 'stock' || (isMgr() && S.view === 'admin' && S.admTab === 'commercial'));
}
function tradeMoney(cents) {
  return I18N.money(cents);
}
function tradeDecimal(value, digits) {
  return (value / 10 ** digits).toLocaleString(I18N.locale, { maximumFractionDigits: digits, useGrouping: false });
}
function tradeScaled(value, digits) {
  const [whole, fraction = ''] = String(value).trim().replace(',', '.').split('.');
  return Number(whole) * 10 ** digits + Number(fraction.padEnd(digits, '0'));
}
function tradeInput(name, label, digits, value = null) {
  return `<label class="field">${label}<input class="input" type="text" inputmode="decimal" name="${name}"
    required maxlength="20" pattern="[0-9]+([.,][0-9]{1,${digits}})?" value="${value === null ? '' : tradeDecimal(value, digits)}"></label>`;
}
function tradeOptions(items, selected, prompt = '') {
  return (prompt ? `<option value="">${esc(prompt)}</option>` : '') + items.map(([id, name]) =>
    `<option value="${esc(id)}"${id === selected ? ' selected' : ''}>${esc(name)}</option>`).join('');
}
function tradeSelect(name, label, options, attrs = '') {
  return `<label class="field">${label}<select class="select" name="${name}" ${attrs}>${options}</select></label>`;
}
function tradeDate(name, label, value, attrs = '') {
  return `<label class="field">${label}<input class="input" name="${name}" type="date" value="${esc(value)}" ${attrs}></label>`;
}
const tradePercent = value => (value / 100).toLocaleString(I18N.locale, { style: 'percent', maximumFractionDigits: 2 });
const tradeDateLabel = value => I18N.date(value);
function tradeRow(title, detail, end = '') {
  return `<div class="commercial-row"><div><b>${esc(title)}</b><small class="muted">${esc(detail)}</small></div>${end}</div>`;
}
function tradeSubmit(label = I18N.t("Kaydet")) {
  return `<div class="bar"><button class="btn primary" type="submit">${esc(label)}</button></div>`;
}
function tradeFeedback(error) {
  return error ? empty('alert', esc(error), `<button class="btn" data-act="commercialReload">${I18N.t("Tekrar dene")}</button>`)
    : empty('clock', I18N.t("Yükleniyor…"));
}
const tradeCustomerOptions = (selected, prompt) =>
  tradeOptions(S.allProjects.map(p => [p.id, p.client || p.name]), selected, prompt);

async function loadCommercial(append = false) {
  if (!commercialVisible()) return;
  const trade = S.trade, tab = S.view === 'stock' ? 'stock' : trade.tab;
  const serial = ++trade.request;
  const query = new URLSearchParams(Object.entries(trade.filters).filter(([, v]) => v));
  if (append && trade.page?.before) query.set('before', trade.page.before);
  const current = () => trade === S.trade && serial === trade.request && commercialVisible()
    && tab === (S.view === 'stock' ? 'stock' : trade.tab);
  try {
    let data;
    if (tab === 'stock') data = await api('GET', '/api/commercial/stock');
    if (tab === 'moves') {
      const [payload, stock] = await Promise.all([
        api('GET', `/api/commercial/moves?${query}`),
        api('GET', '/api/commercial/stock')
      ]);
      data = {...payload, ...stock};
    }
    if (tab === 'quotes') data = await api('GET', '/api/commercial/quotes');
    if (tab === 'receivables') data = await api('GET', `/api/commercial/receivables?${query}`);
    if (!current()) return;
    if (append) data.moves = [...trade.page.moves, ...data.moves];
    trade.page = data;
    trade.pageTab = tab;
    trade.error = '';
  } catch (e) {
    if (!current()) return;
    if (e.status === 401) return fail(e);
    trade.error = e.message;
    trade.page = null;
  }
  const box = $('#commercial-content');
  if (box && !trade.print) box.innerHTML = commercialContent(tab);
}

function viewCommercial() {
  if (!S.settings.commercial_enabled) return '';
  if (S.trade.print && S.view === 'admin') return viewCommercialPrint(S.trade.print);
  const personal = S.view === 'stock', tab = personal ? 'stock' : S.trade.tab;
  return `<div class="stack commercial">
    ${personal ? '' : `<div class="seg commercial-tabs" role="group" aria-label="${esc(I18N.t("Ticari modüller"))}">
      ${Object.entries(TRADE_TABS).map(([id, label]) => `<button data-act="commercialTab" data-tab="${id}" aria-pressed="${tab === id}">${label}</button>`).join('')}
    </div>`}
    <div id="commercial-content" class="stack">${commercialContent(tab)}</div>
  </div>`;
}
function commercialContent(tab) {
  const page = S.trade.pageTab === tab && S.trade.page;
  if (!page) return tradeFeedback(S.trade.error);
  return {stock: commercialStockView, moves: commercialMovesView, quotes: commercialQuotesView,
    receivables: commercialReceivablesView}[tab](page);
}

function commercialStockView(page) {
  const management = S.view === 'admin' && isMgr();
  return `<section class="panel stack">
    <div class="bar commercial-actions">${management ? `<button class="btn primary" data-act="commercialMaterial">${I18N.t("Malzeme ekle")}</button>
      <button class="btn" data-act="commercialMove"${page.materials.length ? '' : ' disabled'}>${I18N.t("Stok hareketi")}</button>
      <button class="btn" data-act="commercialWarehouse">${I18N.t("Zimmet deposu aç")}</button>` : ''}
      <div class="search">${ic('search', 's')}<label class="vh" for="trade-query">${I18N.t("Malzeme adı veya kodu")}</label>
        <input id="trade-query" class="input" type="search" placeholder="${esc(I18N.t("Malzeme adı veya kodu"))}" value="${esc(S.trade.query)}" data-input="commercialStock" autocomplete="off"></div>
    </div>
    <div id="commercial-stock-list" class="stack">${commercialStockRows(page, management)}</div></section>`;
}
function commercialStockRows(page, management) {
  const query = searchKey(S.trade.query);
  const matches = page.materials.filter(m => (management || m.stock[page.own_warehouse])
    && [m.name, m.code].some(value => searchKey(value).includes(query)));
  return matches.map(m => {
    const quantity = management ? m.quantity : m.stock[page.own_warehouse];
    const detail = `${tradeDecimal(quantity, 3)} ${m.unit}${m.code ? ' · ' + m.code : ''}`;
    const critical = management && quantity < m.critical ? `<span class="pill warn">${I18N.t("Kritik")}</span>` : '';
    return `<article class="commercial-item stack">${tradeRow(m.name, detail, critical)}
      ${management ? `<p class="muted">${I18N.t("Alış {value} · Satış {value2} · Kritik seviye {value3} {value4}", { value: tradeMoney(m.purchase), value2: tradeMoney(m.sale), value3: tradeDecimal(m.critical, 3), value4: esc(m.unit) })}</p>
        ${Object.keys(m.stock).length ? `<ul class="commercial-list">${page.warehouses.filter(w => m.stock[w.id]).map(w =>
          `<li>${esc(I18N.t(w.name))} · ${tradeDecimal(m.stock[w.id], 3)} ${esc(m.unit)}</li>`).join('')}</ul>` : ''}
        <div class="bar commercial-actions"><button class="btn" data-act="commercialMaterial" data-id="${m.id}">${I18N.t("Düzenle")}</button>
        ${m.code ? `<button class="btn" data-act="commercialLabel" data-id="${m.id}">${I18N.t("QR etiketi")}</button>` : ''}</div>` : ''}
    </article>`;
  }).join('') || empty('archive', query ? I18N.t("Eşleşen malzeme yok") : management ? I18N.t("Malzeme kartı yok") : I18N.t("Zimmette malzeme yok"));
}
function commercialMovesView(page) {
  const storeName = id => page.warehouses.find(w => w.id === id)?.name || '—';
  return `<section class="panel stack">
    <form class="bar commercial-actions" data-form="commercialFilter">
      ${tradeSelect('material', I18N.t("Malzeme"), tradeOptions(page.materials.map(m => [m.id, m.name]), S.trade.filters.material, I18N.t("Tüm malzemeler")))}
      <button class="btn">${I18N.t("Filtrele")}</button>
    </form>
    ${page.moves.map(m => `<article class="commercial-item">${tradeRow(
      `${TRADE_MOVE[m.kind]} · ${m.name} · ${tradeDecimal(m.quantity, 3)} ${m.unit}`,
      `${storeName(m.source_id)} → ${storeName(m.destination_id)}${m.job_no ? ' · İE-' + String(m.job_no).padStart(4, '0') : ''}`)}
      <p>${esc(m.reason)}</p><small class="muted">${esc(m.actor)} · ${dateTime(m.created_at)}</small></article>`).join('') || empty('archive', I18N.t("Stok hareketi yok"))}
    ${page.before ? `<button class="btn" data-act="commercialOlder">${I18N.t("Daha eski hareketler")}</button>` : ''}
  </section>`;
}

function modalCommercialMaterial(m) {
  const item = m.item || {};
  return mHead(ic('archive', 's'), item.id ? I18N.t("Malzeme kartını düzenle") : I18N.t("Malzeme ekle")) + `<form class="stack commercial-form" data-form="commercialMaterial">
    ${fld('trade-material-name', I18N.t("Malzeme adı"), 'pen', 'name="name" maxlength="120" required', item.name)}
    ${fld('trade-material-unit', I18N.t("Birim"), 'list', `name="unit" maxlength="24" placeholder="${esc(I18N.t("Adet, metre, kg"))}" required`, item.unit)}
    ${fld('trade-material-code', I18N.t("Barkod / QR kodu"), 'archive', 'name="code" maxlength="120"', item.code)}
    <div class="commercial-fields">${tradeInput('purchase', I18N.t("Alış fiyatı (TL)"), 2, item.purchase ?? 0)}
    ${tradeInput('sale', I18N.t("Satış fiyatı (TL)"), 2, item.sale ?? 0)}</div>
    ${tradeInput('critical', I18N.t("Kritik stok seviyesi"), 3, item.critical ?? 0)}
    ${tradeSubmit()}</form>`;
}
function modalCommercialMove(m) {
  const {materials, warehouses} = m.page;
  const stores = warehouses.map(w => [w.id, I18N.t(w.name)]);
  return mHead(ic('swap', 's'), I18N.t("Stok hareketi")) + `<form class="stack commercial-form" data-form="commercialMove">
    ${tradeSelect('kind', I18N.t("Hareket türü"), tradeOptions(Object.entries(TRADE_MOVE).filter(([id]) => id !== 'use'), 'in'), 'data-change="commercialMoveKind"')}
    ${tradeSelect('material_id', I18N.t("Malzeme"), tradeOptions(materials.map(r => [r.id, r.name]), '', I18N.t("Malzeme seç")), 'required')}
    ${tradeSelect('warehouse_id', I18N.t("Depo"), tradeOptions(stores, 'central'), 'required')}
    <div data-trade-to hidden>${tradeSelect('to_id', I18N.t("Hedef depo"), tradeOptions(stores, '', I18N.t("Depo seç")), 'disabled')}</div>
    ${tradeInput('quantity', I18N.t("Miktar"), 3)}
    ${fld('trade-move-reason', I18N.t("Gerekçe"), 'pen', 'name="reason" maxlength="300" required')}
    ${tradeSubmit()}</form>`;
}
function modalCommercialWarehouse(m) {
  const available = S.users.filter(u => u.active !== false && !m.page.warehouses.some(w => w.user_id === u.id));
  return mHead(ic('archive', 's'), I18N.t("Zimmet deposu aç")) + (available.length ?
    `<form class="stack commercial-form" data-form="commercialWarehouse">
    ${tradeSelect('user_id', I18N.t("Kişi"), tradeOptions(available.map(u => [u.id, u.name]), '', I18N.t("Kişi seç")), 'required')}
    ${tradeSubmit(I18N.t("Depoyu aç"))}</form>` : empty('users', I18N.t("Aktif kişilerin zimmet deposu var")));
}

function commercialQuotesView(page) {
  return `<section class="panel stack"><div class="bar"><button class="btn primary" data-act="commercialNewQuote">${I18N.t("Teklif oluştur")}</button></div>
    ${page.quotes.map(q => `<button class="ucard commercial-card" data-act="commercialQuote" data-id="${q.id}">
      ${ic('report', 's')}<span><b>${esc(q.title)}</b><span class="sub">${esc(q.customer)} · ${tradeDateLabel(q.valid_until)}</span></span>
      <span class="pill">${TRADE_QUOTE[q.status]}</span></button>`).join('') || empty('report', I18N.t("Teklif yok"))}
  </section>`;
}
function commercialQuoteLine(line, materials) {
  const kind = line.kind || 'custom', material = kind === 'material';
  return `<fieldset class="commercial-item stack" data-trade-line><legend>${I18N.t("Teklif kalemi")}</legend>
    <div class="commercial-fields">
      ${tradeSelect('kind', I18N.t("Tür"), tradeOptions(Object.entries(TRADE_LINE), kind), 'data-change="commercialLineKind"')}
      <div data-trade-material ${material ? '' : 'hidden'}>${tradeSelect('material_id', I18N.t("Malzeme"),
        tradeOptions(materials.map(r => [r.id, r.name]), line.material_id, I18N.t("Malzeme seç")),
        'data-change="commercialLineMaterial" ' + (material ? 'required' : 'disabled'))}</div>
    </div>
    <label class="field">${I18N.t("Açıklama")}<input class="input" name="label" maxlength="160" value="${esc(line.label)}" ${material ? '' : 'required'}></label>
    <div class="commercial-fields">
      <label class="field">${I18N.t("Birim")}<input class="input" name="unit" maxlength="24" value="${esc(line.unit)}" placeholder="${esc(I18N.t("Adet"))}"></label>
      ${tradeInput('quantity', I18N.t("Miktar"), 3, line.quantity ?? 1000)}
      ${tradeInput('unit_price', I18N.t("Birim fiyat (TL)"), 2, line.unit_price ?? 0)}
      ${tradeInput('discount_rate', I18N.t("İndirim (%)"), 2, line.discount_rate ?? 0)}
      ${tradeSelect('vat_rate', I18N.t("KDV"), tradeOptions([0,1,10,20].map(v => [v, tradePercent(v)]), line.vat_rate ?? 20))}
    </div>
    <div><button class="btn" type="button" data-act="commercialRemoveLine">${I18N.t("Kalemi kaldır")}</button></div>
  </fieldset>`;
}
function commercialQuoteEdit(m) {
  const q = m.quote, lines = q?.lines || [{}];
  return `<form class="stack commercial-form" data-form="commercialQuote">
    ${fld('trade-quote-title', I18N.t("Teklif başlığı"), 'pen', 'name="title" maxlength="160" required', q?.title)}
    ${tradeSelect('project_id', I18N.t("Müşteri"), tradeCustomerOptions(q?.project_id, I18N.t("Müşteri seç")), 'required')}
    ${tradeDate('valid_until', I18N.t("Son geçerlilik tarihi"), q?.valid_until || dayStr(new Date(Date.now() + 30 * 86400000)), 'required')}
    <div id="commercial-quote-lines" class="stack">${lines.map(line => commercialQuoteLine(line, m.materials)).join('')}</div>
    <div><button class="btn" data-act="commercialAddLine" type="button">${ic('plus', 's')}${I18N.t("Kalem ekle")}</button></div>
    ${tradeSubmit(I18N.t("Taslağı kaydet"))}</form>`;
}
function commercialTotals(data) {
  return `<dl class="facts trade-totals">${[['subtotal', I18N.t("Ara toplam")], ['discount', I18N.t("İndirim")], ['vat', I18N.t("KDV")],
    ['total', I18N.t("Genel toplam")]].map(([key, title]) => `<div><dt>${title}</dt><dd>${tradeMoney(data[key])}</dd></div>`).join('')}</dl>`;
}
function commercialQuoteRows(lines) {
  const headers = [I18N.t("Kalem"), I18N.t("Miktar"), I18N.t("Birim fiyat"), I18N.t("İndirim"), I18N.t("KDV"), I18N.t("Toplam")];
  return `<div class="report-table"><table><thead><tr>${headers.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>
    ${lines.map(line => `<tr>${[`${TRADE_LINE[line.kind]} · ${line.label}`, `${tradeDecimal(line.quantity, 3)} ${line.unit}`,
      tradeMoney(line.unit_price), tradePercent(line.discount_rate / 100), tradePercent(line.vat_rate),
      tradeMoney(line.total)].map((value, i) => `<td data-label="${headers[i]}">${esc(value)}</td>`).join('')}</tr>`).join('')}
  </tbody></table></div>`;
}
function modalCommercialQuote(m) {
  const q = m.quote;
  const head = mHead(ic('report', 's'), q ? esc(q.title) : I18N.t("Yeni teklif"));
  if (m.edit) return head + commercialQuoteEdit(m);
  const actions = `<div class="bar commercial-actions">
    ${q.editable ? `<button class="btn" data-act="commercialEditQuote">${I18N.t("Taslağı düzenle")}</button>` : ''}
    ${q.status === 'draft' ? `<button class="btn" data-act="commercialQuoteStatus" data-status="sent">${I18N.t("Gönderildi olarak işaretle")}</button>` : ''}
    ${q.status === 'sent' ? `<button class="btn" data-act="commercialQuoteStatus" data-status="rejected">${I18N.t("Reddedildi olarak işaretle")}</button>` : ''}
    ${q.status === 'approved' && !q.converted_at ? `<button class="btn primary" data-act="commercialConvert">${I18N.t("İşe dönüştür")}</button>` : ''}
    ${q.task_id ? `<button class="btn" data-act="commercialConvertedJob" data-id="${q.task_id}">${I18N.t("İşi aç")}</button>` : ''}
    ${q.status === 'approved' && q.totals.total > 0 ? `<button class="btn" data-act="commercialNewReceivable" data-source="quote">${I18N.t("Alacak kaydet")}</button>` : ''}
    <button class="btn" data-act="commercialPrintQuote">${ic('report', 's')}${I18N.t("Teklif belgesi")}</button>
  </div>`;
  const links = `<div class="stack">
    ${['draft', 'sent', 'approved'].includes(q.status) && q.valid_until >= todayStr() ? `<form class="bar commercial-actions" data-form="commercialLink">
      ${tradeSelect('days', I18N.t("Bağlantı süresi"), tradeOptions([[1,I18N.t("1 gün")], [7,I18N.t("7 gün")], [30,I18N.t("30 gün")]], 7))}
      <button class="btn">${I18N.t("Bağlantı oluştur")}</button></form>` : ''}
    ${m.link ? `<div class="stack">
      ${fld('trade-link', I18N.t("Müşteri teklif bağlantısı"), 'share', 'readonly', m.link.url)}
      <div class="bar"><button class="btn" data-act="commercialCopyLink">${I18N.t("Bağlantıyı kopyala")}</button></div>
    </div>` : ''}
    ${q.links.map(link => tradeRow(link.active ? I18N.t("Etkin bağlantı") : link.revoked_at ? I18N.t("İptal edildi") : I18N.t("Kullanılamıyor"),
      I18N.t("Son kullanım · {value}", { value: dateTime(link.expires_at) }), link.active ?
        `<button class="btn" data-act="commercialRevokeLink" data-id="${link.id}">${I18N.t("İptal et")}</button>` : '')).join('')}
  </div>`;
  return head + `<div class="stack commercial-form">
    ${tradeRow(q.customer, I18N.t("Geçerlilik · {value}", { value: tradeDateLabel(q.valid_until) }), `<span class="pill">${TRADE_QUOTE[q.status]}</span>`)}
    ${q.approved_by ? `<p>${I18N.t("Onaylayan ·")} <b>${esc(q.approved_by)}</b> · ${dateTime(q.approved_at)}</p>` : ''}
    ${commercialQuoteRows(q.lines)}${commercialTotals(q.totals)}${actions}${links}</div>`;
}

function viewCommercialPrint(print) {
  const {terms, document: mark, material} = print;
  return `<div class="stack commercial">
    <div class="bar no-print commercial-actions"><button class="btn" data-act="commercialPrintClose">${I18N.t("Geri")}</button>
      <button class="btn primary" data-act="commercialPrint">${I18N.t("Yazdır / PDF")}</button></div>
    ${material ? `<article class="report trade-label"><h2>${esc(material.name)}</h2>
      <div class="qr-code">${qrSvg(material.code)}</div><p>${esc(material.code)}</p></article>`
      : `<article class="report delivery-page"><div class="rep-head">
        <div><small>FotoTakip</small><h3>${I18N.t("Teklif belgesi")}</h3></div>${documentMark(mark)}</div>
        <h2>${esc(terms.title)}</h2>
        <div class="delivery-facts"><div><small>${I18N.t("Müşteri")}</small><b>${esc(terms.customer)}</b></div>
          <div><small>${I18N.t("Son geçerlilik tarihi")}</small><b>${tradeDateLabel(terms.valid_until)}</b></div></div>
        ${commercialQuoteRows(terms.lines)}${commercialTotals(terms.totals)}</article>`}
  </div>`;
}

function commercialReceivablesView(page) {
  const f = S.trade.filters;
  return `<section class="panel stack"><form class="commercial-fields" data-form="commercialFilter">
      ${tradeSelect('status', I18N.t("Durum"), tradeOptions(Object.entries(TRADE_RECEIVABLE), f.status, I18N.t("Tüm durumlar")))}
      ${tradeSelect('customer', I18N.t("Müşteri"), tradeCustomerOptions(f.customer, I18N.t("Tüm müşteriler")))}
      ${tradeDate('due_from', I18N.t("Vade başlangıcı"), f.due_from)}
      ${tradeDate('due_to', I18N.t("Vade bitişi"), f.due_to)}
      <button class="btn">${I18N.t("Filtrele")}</button>
    </form>
    ${page.receivables.map(r => `<button class="ucard commercial-card" data-act="commercialReceivable" data-id="${r.id}">
      ${ic('report', 's')}<span><b>${esc(r.label)}</b><span class="sub">${esc(r.customer)} · ${tradeDateLabel(r.due)}</span>
      <span class="sub">${I18N.t("Kalan {value}", { value: tradeMoney(r.remaining) })}</span></span><span class="pill ${r.status === 'overdue' ? 'warn' : ''}">${TRADE_RECEIVABLE[r.status]}</span></button>`).join('') || empty('report', I18N.t("Eşleşen alacak yok"))}
  </section>`;
}
function modalCommercialReceivable(m) {
  const r = m.record;
  return mHead(ic('report', 's'), esc(r.label)) + `<div class="commercial-form stack">
    ${tradeRow(r.customer, I18N.t("Vade · {value}", { value: tradeDateLabel(r.due) }), `<span class="pill">${TRADE_RECEIVABLE[r.status]}</span>`)}
    <dl class="facts trade-totals">
      <div><dt>${I18N.t("Alacak")}</dt><dd>${tradeMoney(r.amount)}</dd></div><div><dt>${I18N.t("Ödenen")}</dt><dd>${tradeMoney(r.paid)}</dd></div>
      <div><dt>${I18N.t("Kalan")}</dt><dd>${tradeMoney(r.remaining)}</dd></div>
    </dl>
    ${r.remaining ? `<form class="stack commercial-item" data-form="commercialPayment"><h4>${I18N.t("Ödeme kaydet")}</h4>
      <div class="commercial-fields">${tradeInput('amount', I18N.t("Ödeme tutarı (TL)"), 2)}
        ${tradeDate('paid_on', I18N.t("Ödeme tarihi"), todayStr(), 'required')}
        ${tradeSelect('method', I18N.t("Yöntem"), tradeOptions(Object.entries(TRADE_METHOD), '', I18N.t("Yöntem seç")), 'required')}</div>
      ${fld('trade-payment-note', I18N.t("Not"), 'pen', 'name="note" maxlength="300"')}
      ${tradeSubmit(I18N.t("Ödemeyi kaydet"))}</form>` : ''}
    <h4>${I18N.t("Ödemeler")}</h4>
    ${r.payments.map(p => tradeRow(`${tradeMoney(p.amount)} · ${TRADE_METHOD[p.method]}`,
      [tradeDateLabel(p.paid_on), p.actor, p.note].filter(Boolean).join(' · '))).join('') || `<p class="muted">${I18N.t("Ödeme kaydı yok")}</p>`}
  </div>`;
}
function modalCommercialNewReceivable(m) {
  return mHead(ic('report', 's'), I18N.t("Fatura / alacak kaydı")) + `<form class="stack commercial-form" data-form="commercialNewReceivable">
    ${tradeRow(m.title, m.source === 'quote' ? I18N.t("Onaylı teklif") : I18N.t("İş"))}
    ${fld('trade-receivable-label', I18N.t("Fatura no veya başlık"), 'report', 'name="label" maxlength="160"', m.title)}
    ${tradeDate('due', I18N.t("Vade tarihi"), '', 'required')}
    ${m.amount == null ? tradeInput('amount', I18N.t("Alacak tutarı (TL)"), 2) : `<p>${I18N.t("Alacak tutarı ·")} <b>${tradeMoney(m.amount)}</b></p>`}
    ${tradeSubmit(I18N.t("Alacağı kaydet"))}</form>`;
}

function jobCommercialSection(t) {
  const state = S.trade.job;
  const data = state?.id === t.id && state.data;
  return `<section id="job-commercial" class="panel stack commercial">
    <div class="sec-h"><h4>${ic('archive', 's')}${I18N.t("İş malzemeleri")}</h4>
      ${mine(t) ? `<button class="btn" data-act="commercialUse">${I18N.t("Malzeme kullan")}</button>` : ''}</div>
    ${state?.id === t.id && state.error ? `<div class="bar"><span class="muted">${esc(state.error)}</span>
      <button class="btn" data-act="commercialJobRetry">${I18N.t("Tekrar dene")}</button></div>` : ''}
    ${data ? `
      ${isMgr() ? `<div class="bar commercial-actions"><b>${I18N.t("Malzeme maliyeti · {value}", { value: tradeMoney(data.cost) })}</b>
        <button class="btn" data-act="commercialNewReceivable" data-source="task">${I18N.t("Alacak kaydet")}</button></div>
        ${data.plan.length ? `<h4>${I18N.t("Tekliften gelen maliyet planı")}</h4>${commercialQuoteRows(data.plan)}` : ''}` : ''}
      ${data.usage.map(u => tradeRow(`${u.name} · ${tradeDecimal(u.quantity, 3)} ${u.unit}`,
        `${u.actor} · ${dateTime(u.created_at)} · ${u.reason}`, isMgr() ? `<b>${tradeMoney(u.cost)}</b>` : '')).join('')
        || `<p class="muted">${I18N.t("Malzeme kullanımı yok")}</p>`}` : ''}
  </section>`;
}
async function loadJobCommercial(t, retry = false) {
  if (!t || !S.settings.commercial_enabled) return;
  const trade = S.trade, old = trade.job;
  if (!retry && old?.id === t.id && old.version === t.version) return;
  const state = {id: t.id, version: t.version};
  trade.job = state;
  try { state.data = await api('GET', `/api/commercial/tasks/${t.id}/materials`); }
  catch (e) {
    if (trade !== S.trade || state !== trade.job) return;
    if (e.status === 401) return fail(e);
    state.error = e.message;
  }
  const section = $('#job-commercial');
  if (trade === S.trade && state === trade.job && S.open === t.id && section) section.outerHTML = jobCommercialSection(t);
}
function modalCommercialUsage(m) {
  return mHead(ic('archive', 's'), I18N.t("İşe malzeme kullanımı")) + (m.items.length ?
    `<form class="commercial-form stack" data-form="commercialUse">
      ${tradeSelect('material_id', I18N.t("Zimmetteki malzeme"), tradeOptions(m.items.map(r =>
        [r.id, `${r.name} · ${tradeDecimal(r.stock[m.warehouse], 3)} ${r.unit}`]), '', I18N.t("Malzeme seç")), 'required')}
      ${tradeInput('quantity', I18N.t("Kullanılan miktar"), 3)}
      ${fld('trade-use-reason', I18N.t("Gerekçe"), 'pen', 'name="reason" maxlength="300" required')}
      ${tradeSubmit(I18N.t("Kullanımı kaydet"))}</form>` : empty('archive', I18N.t("Zimmette malzeme yok")));
}

function openCommercialModal(kind, fields) {
  S.modal = {kind, ...fields};
  renderModal();
}
async function showCommercialQuote(id, edit = false) {
  const trade = S.trade, modal = S.modal;
  try {
    const [quote, stock] = await Promise.all([
      id ? api('GET', `/api/commercial/quotes/${id}`) : null,
      edit ? api('GET', '/api/commercial/stock') : null
    ]);
    if (trade === S.trade && modal === S.modal) openCommercialModal('commercialQuote', {quote, edit, materials: stock?.materials});
  } catch (e) { fail(e); }
}
async function showCommercialReceivable(id) {
  const trade = S.trade, modal = S.modal;
  try {
    const record = await api('GET', `/api/commercial/receivables/${id}`);
    if (trade === S.trade && modal === S.modal) openCommercialModal('commercialReceivable', {record});
  } catch (e) { fail(e); }
}
async function submitCommercial(form, save, update, message) {
  const button = form.querySelector('button[type=submit], button:not([type])');
  if (form.dataset.saving) return;
  form.dataset.saving = '1';
  if (button) button.disabled = true;
  const modal = S.modal;
  try {
    const result = await save(Object.fromEntries(new FormData(form)));
    if (modal === S.modal) await update(result, modal);
    if (message) toast(message);
    await loadCommercial();
  } catch (e) { fail(e); }
  finally {
    delete form.dataset.saving;
    if (button) button.disabled = false;
  }
}
function readCommercialLines(form) {
  return [...form.querySelectorAll('[data-trade-line]')].map(line => {
    const value = name => line.querySelector(`[name="${name}"]`).value;
    return {kind: value('kind'), material_id: value('material_id'), label: value('label'), unit: value('unit'),
      quantity: tradeScaled(value('quantity'), 3), unit_price: tradeScaled(value('unit_price'), 2),
      discount_rate: tradeScaled(value('discount_rate'), 2), vat_rate: Number(value('vat_rate'))};
  });
}
function setCommercialPrint(print) {
  acts.modalClose();
  S.trade.print = print;
  renderMain();
  window.scrollTo(0, 0);
}
const acts = {
  commercialTab: a => {
    Object.assign(S.trade, {tab: a.dataset.tab, page: null, error: '', filters: {}});
    renderMain();
    loadCommercial();
  },
  commercialReload: () => loadCommercial(),
  commercialOlder: () => loadCommercial(true),
  commercialMaterial: a => openCommercialModal('commercialMaterial', {item: S.trade.page.materials.find(m => m.id === a.dataset.id)}),
  commercialMove: () => openCommercialModal('commercialMove', {page: S.trade.page}),
  commercialWarehouse: () => openCommercialModal('commercialWarehouse', {page: S.trade.page}),
  commercialLabel: a => setCommercialPrint({material: S.trade.page.materials.find(m => m.id === a.dataset.id)}),
  commercialPrintClose: () => { S.trade.print = null; renderMain(); loadCommercial(); },
  commercialPrint: () => { if (window.FotoPrint) window.FotoPrint.printReport(); else window.print(); },
  commercialNewQuote: () => showCommercialQuote(null, true),
  commercialQuote: a => showCommercialQuote(a.dataset.id),
  commercialEditQuote: () => showCommercialQuote(S.modal.quote.id, true),
  commercialAddLine: () => {
    const list = $('#commercial-quote-lines');
    if (list.children.length >= 100) return toast(I18N.t("Teklifte en fazla 100 kalem olabilir."));
    list.insertAdjacentHTML('beforeend', commercialQuoteLine({}, S.modal.materials));
    list.lastElementChild.querySelector('select').focus();
  },
  commercialRemoveLine: a => {
    const row = a.closest('[data-trade-line]');
    if (row.parentElement.children.length === 1) return toast(I18N.t("Teklifte en az bir kalem olmalı."));
    row.remove();
  },
  commercialQuoteStatus: async a => {
    const m = S.modal, status = a.dataset.status;
    a.disabled = true;
    try {
      await api('POST', `/api/commercial/quotes/${m.quote.id}/status`, {status});
      if (m === S.modal) await showCommercialQuote(m.quote.id);
      loadCommercial();
    } catch (e) { fail(e); }
    finally { a.disabled = false; }
  },
  commercialCopyLink: async () => {
    const field = $('#trade-link');
    try { await navigator.clipboard.writeText(field.value); toast(I18N.t("Bağlantı kopyalandı")); }
    catch { field.focus(); field.select(); }
  },
  commercialRevokeLink: async a => {
    if (!confirm(I18N.t("Teklif bağlantısı iptal edilsin mi?"))) return;
    const m = S.modal;
    a.disabled = true;
    try {
      await api('DELETE', `/api/commercial/quotes/${m.quote.id}/links/${a.dataset.id}`);
      if (m === S.modal) await showCommercialQuote(m.quote.id);
      toast(I18N.t("Bağlantı iptal edildi"));
    } catch (e) { fail(e); }
    finally { a.disabled = false; }
  },
  commercialPrintQuote: async a => {
    const m = S.modal;
    a.disabled = true;
    try {
      const doc = await api('POST', `/api/commercial/quotes/${m.quote.id}/document`);
      if (m === S.modal) setCommercialPrint(doc);
    } catch (e) { fail(e); }
    finally { a.disabled = false; }
  },
  commercialConvert: async a => {
    const m = S.modal;
    a.disabled = true;
    try {
      const job = await api('POST', `/api/commercial/quotes/${m.quote.id}/convert`);
      await reload();
      if (m === S.modal) acts.commercialConvertedJob({dataset: {id: job.id}});
      toast(I18N.t("Tekliften iş oluşturuldu"));
    } catch (e) { fail(e); }
    finally { a.disabled = false; }
  },
  commercialConvertedJob: a => { acts.modalClose(); acts.open(a); },
  commercialReceivable: a => showCommercialReceivable(a.dataset.id),
  commercialNewReceivable: a => {
    const source = a.dataset.source;
    const q = S.modal?.quote, t = task(S.open);
    if (source === 'quote') openCommercialModal('commercialNewReceivable', {source, id:q.id, title:q.title, amount:q.totals.total});
    else {
      const plan = S.trade.job?.data?.plan;
      openCommercialModal('commercialNewReceivable', {source, id:t.id, title:t.title,
        amount: plan?.length ? plan.reduce((sum, line) => sum + line.total, 0) : null});
    }
  },
  commercialUse: async () => {
    const trade = S.trade, id = S.open, modal = S.modal;
    try {
      const stock = await api('GET', '/api/commercial/stock');
      if (trade === S.trade && id === S.open && modal === S.modal) {
        openCommercialModal('commercialUsage', {id, warehouse: stock.own_warehouse,
          items: stock.materials.filter(r => r.stock[stock.own_warehouse])});
      }
    } catch (e) { fail(e); }
  },
  commercialJobRetry: () => loadJobCommercial(task(S.open), true),
  childTask: () => duplicateJob(true),
  cloneTask: () => duplicateJob(false),
  resetFilters: () => { S.filters=null; S.quick=''; S.filtersOpen=false; renderMain(); },
  savedFilters: () => {
    try { S.filters=JSON.parse(store.get('filter-'+S.me.id)); } catch { S.filters=null; }
    if (!S.filters) { toast(I18N.t("Kayıtlı filtre yok.")); return; }
    S.mcol = S.filters.status || (S.filters.hold ? 'hold' : S.mcol);
    S.filtersOpen=true; S.quick=''; renderMain();
  },
  refreshMail: syncMail,
  mailTab: a => { S.mailTab = a.dataset.tab; renderMain(); },
  composeNotice: a => composeNotice(a.dataset.id),
  mailAction: async a => {
    const {id,mode:action} = a.dataset;
    if (action==='cancel' && !confirm(I18N.t("Planlanan duyuru iptal edilsin mi?"))) return;
    try { await api('POST','/api/notices/action',{id,action}); await syncMail(); }
    catch (err) { fail(err); }
  },
  beginWork: () => patchTask({work:'start'},I18N.t("Çalışma başladı")),
  pauseWork: () => setHold(task(S.open)),
  allReports: () => { S.reportTask = null; S.reportMode = 'photos'; renderMain(); },
  deliveryPdf: a => {
    const t = task(a.dataset.id);
    S.generatedReport = null;
    S.printedDocument = null;
    S.reports=null; S.repProj = t.project_id; S.reportTask = t.id;
    S.open = null; S.view = 'report'; render(); window.scrollTo(0,0);
  },
  showReportSchedule: async () => {
    const epoch = authEpoch;
    try {
      const data = await api('GET', '/api/reports/schedule');
      if (epoch !== authEpoch || S.view !== 'report') return;
      S.reportSchedule = data;
      renderMain();
    } catch (e) { fail(e); }
  },
  hideReportSchedule: () => { S.reportSchedule = null; renderMain(); },
  openAutoReport: async a => {
    const epoch = authEpoch;
    a.disabled = true;
    try {
      const data = await api('POST', `/api/reports/automatic/${encodeURIComponent(a.dataset.id)}`);
      if (epoch !== authEpoch || S.view !== 'notices') return;
      S.generatedReport = data;
      S.open = null; S.view = 'report';
      render(); window.scrollTo(0, 0);
    } catch (e) { fail(e); }
    finally { a.disabled = false; }
  },
  downloadReport,
  taskMenu: a => taskMenu(a.dataset.id),
  workToggle: () => { S.workOpen = !S.workOpen; renderMain(); },
  qr: a => shareQr(a.dataset.kind, a.dataset.id),
  taskShares: showTaskShares,
  closeTaskShares: a => a.closest('dialog').close(),
  refreshTaskShares: a => loadTaskShares(a.closest('dialog')),
  revokeTaskShare,
  copyTaskShare: async a => {
    const dialog = a.closest('dialog'), input = dialog.querySelector('[name=share_url]');
    const status = dialog.querySelector('[role=status]');
    try { await navigator.clipboard.writeText(input.value); status.textContent = I18N.t("Bağlantı kopyalandı"); }
    catch { input.focus(); input.select(); status.textContent = I18N.t("Seçili bağlantıyı kopyalayın."); }
  },
  nativeTaskShare: async a => {
    const dialog = a.closest('dialog');
    try { await navigator.share({ title: I18N.t("FotoTakip · İş takibi"), url: dialog.querySelector('[name=share_url]').value }); }
    catch (e) { if (e.name !== 'AbortError') dialog.querySelector('[role=status]').textContent = I18N.t("Bağlantı paylaşılamadı."); }
  },
  sessions: showSessions,
  revokeSession: async a => {
    if (!confirm(a.dataset.id === 'others' ? I18N.t("Diğer tüm oturumlar kapatılsın mı?") : I18N.t("Seçilen oturum kapatılsın mı?"))) return;
    try {
      await api('POST', '/api/me/sessions/revoke', {id:a.dataset.id});
      await showSessions();
    } catch (e) { fail(e); }
  },
  logout: async () => {
    try { await api('POST', '/api/logout'); } catch (e) {
      if (e.status !== 401) return toast(I18N.t("Çıkış doğrulanamadı. Bağlantıyı kontrol et ve tekrar dene."));
    }
    try { if (window.caches) { const ks = await caches.keys(); await Promise.all(ks.map(k => caches.open(k).then(c => c.delete('/api/bootstrap')))); } } catch {}
    es?.close(); es = null; showLogin();
  },
  go: a => { S.view = a.dataset.view; S.trade.print = null; S.reportTask = null; S.reports=null; S.generatedReport = null; S.printedDocument = null; S.reportMode = null; if (S.view === 'notices') syncMail(); S.open = null; if (S.view !== 'map') { S.mapMode = null; S.pickPoint = null; } render(); window.scrollTo(0, 0); if (S.view === 'camera' && !a.dataset.capture) warmCamGps(); if (S.view === 'admin') loadAdminTab(); if (S.view === 'stock') loadCommercial(); },
  admTab: a => { S.admTab = a.dataset.tab; S.trade.print = null; render(); loadAdminTab(); },
  refreshRatings: loadLowRatings,
  admArch: () => { S.admArch = !S.admArch; render(); },
  admNew: a => { S.modal = { kind: a.dataset.kind }; renderModal(); },
  admEdit: a => {
    const m = S.modal = { kind: a.dataset.kind, id: a.dataset.id };
    if (m.kind === 'customer') { m.tab = 'info'; return loadCustomerProfile(m); }
    renderModal();
  },
  modal: a => { S.modal = { kind: a.dataset.kind }; renderModal(); },
  modalClose: () => { S.modal = null; renderModal(); },
  modalBg: (a, e) => { if (e.target === a) acts.modalClose(); },
  custProfileRetry: () => loadCustomerProfile(S.modal),
  custProfileTab: a => {
    const m = S.modal;
    m.tab = a.dataset.tab;
    $('#customer-info').hidden = m.tab !== 'info';
    const panel = $('#customer-profile-panel');
    panel.hidden = m.tab === 'info';
    panel.innerHTML = panel.hidden ? '' : customerProfileSection(m);
    for (const button of a.parentElement.children) button.setAttribute('aria-pressed', button === a);
    if (m.tab === 'locations' && !m.locations) loadCustomerLocations(m);
  },
  custLocationsRetry: () => loadCustomerLocations(S.modal),
  custLocationEdit: a => {
    const m = S.modal;
    m.locationEdit = m.locations.find(l => l.id === a.dataset.id) || {};
    renderCustomerLocations(m);
    $('#location-name')?.focus();
    $('#location-name')?.scrollIntoView({block: 'nearest'});
  },
  custLocationCancel: () => {
    const m = S.modal;
    m.locationEdit = null;
    renderCustomerLocations(m);
  },
  custLocationDelete: async () => {
    const m = S.modal, l = m.locationEdit;
    if (!confirm(l.name + ' lokasyonu silinsin mi?')) return;
    const r = await run(() => api('DELETE', `/api/projects/${m.id}/locations/${l.id}`), I18N.t("Lokasyon silindi"));
    if (r && m === S.modal) {
      m.locationEdit = null;
      loadCustomerLocations(m);
    }
  },
  custProfileOpen: async a => {
    const m = S.modal;
    const { id, photo, target } = a.dataset;
    const available = () => {
      const t = task(id);
      return t && (!photo || t.photos.some(p => p.pid === photo)) && (target !== 'deliveryPdf' || (t.status === 'done' && t.signature));
    };
    try { if (!available()) await reload(); } catch (e) { fail(e); return; }
    if (S.modal !== m) return;
    if (!available()) { toast(I18N.t("Kayıt artık görüntülenemiyor.")); return; }
    acts.modalClose();
    if (target === 'deliveryPdf') acts.deliveryPdf(a);
    else acts.open(a);
  },
  custHere: async () => {
    const g = await deviceGps(); if (!g) { toast(I18N.t("Konum alınamadı. Konum iznini kontrol et.")); return; }
    $('#mc-lat').value = g.lat; $('#mc-lng').value = g.lng; toast(I18N.t("Konum eklendi"));
    const addr = $('#mc-address');
    if (addr && !addr.value) { try { const r = await api('GET', `/api/geocode?lat=${g.lat}&lng=${g.lng}`); if (!addr.value) addr.value = r.address; } catch {} }
  },
  custArchive: async () => { const p = S.modal.profile.project; const r = await run(() => api('PATCH', `/api/projects/${p.id}`, { archived: !p.archived }), p.archived ? I18N.t("Arşivden çıkarıldı") : I18N.t("Arşivlendi")); if (r) acts.modalClose(); },
  custDelete: async a => { if (!confirm(I18N.t("Müşteri kalıcı olarak silinsin mi?"))) return; const r = await run(() => api('DELETE', `/api/projects/${a.dataset.id}`), I18N.t("Müşteri silindi")); if (r) acts.modalClose(); },
  skillDelete: async a => { if (!confirm(I18N.t("Yetenek silinsin mi? Kişilerden ve işlerden de kalkar."))) return; const r = await run(() => api('DELETE', `/api/skills/${a.dataset.id}`), I18N.t("Yetenek silindi")); if (r) acts.modalClose(); },
  editTemplate: a => { S.modal = {kind:'template', id:a.dataset.id}; renderModal(); },
  deleteTemplate: async () => {
    const m = S.modal;
    if (!confirm(I18N.t("İş şablonu silinsin mi?"))) return;
    const r = await run(() => api('DELETE', `/api/task-templates/${m.id}`), I18N.t("Şablon silindi"));
    if (r && S.modal === m) acts.modalClose();
  },
  muRevoke: a => run(() => api('PATCH', `/api/users/${a.dataset.id}`, { revoke_sessions: true }), I18N.t("Oturumlar kapatıldı")),
  assignTo: a => { const t = task(S.open); if (t.assignee_id !== a.dataset.uid) patchTask({ assignee_id: a.dataset.uid }, I18N.t("{value} atandı", { value: esc(nameOf(a.dataset.uid)) })); },
  mode: a => { S.quick = ''; S.boardMode = a.dataset.mode; render(); },
  mcol: a => { S.mcol = a.dataset.col; render(); },
  open: a => { S.open = a.dataset.id; S.active = a.dataset.photo ?? null; S.annot = false; S.draftPin = null; renderSheet(); },
  advance: a => step(a.dataset.id, 1),
  claim: a => run(() => api('POST', `/api/tasks/${a.dataset.id}/claim`), I18N.t("İş sana atandı")),
  close: () => { S.open = null; S.annot = false; S.draftPin = null; sigDirty = false; renderSheet(); },
  closeBg: (a, e) => { if (e.target === a) acts.close(); },
  thumb: a => { S.active = a.dataset.pid; S.draftPin = null; renderSheet(); },
  annot: () => { S.annot = !S.annot; S.draftPin = null; renderSheet(); },
  shot: (a, e) => {
    if (!S.annot) return;
    const r = a.getBoundingClientRect();
    S.draftPin = { x: Math.min(100, Math.max(0, +((e.clientX - r.left) / r.width * 100).toFixed(1))), y: Math.min(100, Math.max(0, +((e.clientY - r.top) / r.height * 100).toFixed(1))) };
    renderSheet(); $('#ann-text')?.focus();
  },
  annSave: async () => {
    const el = $('#ann-text'); const v = el.value.trim(); if (!v) { toast(I18N.t("İşaret için kısa bir not yaz.")); return; }
    const pin = S.draftPin; S.draftPin = null; el.value = '';
    await run(() => api('POST', `/api/photos/${S.active}/annotations`, { task_id: S.open, x: pin.x, y: pin.y, text: v }));
  },
  annCancel: () => { S.draftPin = null; renderSheet(); },
  annDel: a => run(() => api('DELETE', `/api/annotations/${a.dataset.aid}`), I18N.t("İşaret silindi")),
  unlink: () => { if (confirm(I18N.t("Bu fotoğraf işten kaldırılsın mı?"))) run(() => api('DELETE', `/api/tasks/${S.open}/photos/${S.active}`), I18N.t("Fotoğraf kaldırıldı")); },
  comment: async () => {
    const el = $('#c-text'); const v = el.value.trim(); if (!v) return;
    el.value = ''; await run(() => api('POST', `/api/tasks/${S.open}/comments`, { text: v })); $('#c-text')?.focus();
  },
  ckAdd: async () => {
    const el = $('#ck-new'); const v = el.value.trim(); if (!v) return;
    const req = $('#ck-req')?.checked; el.value = '';
    await run(() => api('POST', `/api/tasks/${S.open}/checklist`, { text: v, require_proof: !!req }));
  },
  ckDel: a => run(() => api('DELETE', `/api/checklist/${a.dataset.cid}`)),
  proof: a => run(() => api('PATCH', `/api/checklist/${a.dataset.cid}`, { proof_photo_id: S.active, done: true }), r => r?.automation?.moved ? `${I18N.t("Kanıt bağlandı · iş")} <b>${I18N.t("Onay bekliyor")}</b>${I18N.t("’a taşındı")}` : I18N.t("Kanıt bağlandı")),
  approve: async () => {
    const id = S.open, reason = await askClosing(task(id));
    if (reason) await run(() => api('POST', `/api/tasks/${id}/review`, { decision: 'approve', reason }), I18N.t("İş onaylandı"));
  },
  reject: () => {
    const v = $('#rej').value.trim();
    if (!v) { toast(I18N.t("Geri gönderme nedeni yaz. Teknisyen neyi düzelteceğini bilmeli.")); $('#rej').focus(); return; }
    $('#rej').value = '';
    run(() => api('POST', `/api/tasks/${S.open}/review`, { decision: 'reject', reason: v }), I18N.t("İş geri gönderildi"));
  },
  sigClear: () => { const c = $('#sig-pad'); c.getContext('2d').clearRect(0, 0, c.width, c.height); sigDirty = false; },
  sigSave: () => {
    const name = $('#sig-name').value.trim();
    if (!sigDirty) { toast(I18N.t("Önce imza alanına imza atılmalı.")); return; }
    if (!name) { toast(I18N.t("İmzalayanın adını yaz.")); $('#sig-name').focus(); return; }
    $('#sig-pad').toBlob(async blob => {
      const tid = S.open;
      sigDirty = false;
      await run(() => api('POST', `/api/tasks/${tid}/signature?signer=${encodeURIComponent(name)}`, blob), I18N.t("İmza kaydedildi"));
    }, 'image/png');
  },
  delTask: () => { const t = task(S.open); if (confirm(I18N.t("{value}{n2} çöp kutusuna taşınsın mı? {value3} gün içinde geri alınabilir.", { value: t.no_label, n2: subtasks(t.id).length ? I18N.t(" ve alt görevleri") : '', value3: S.settings.trash_days || 30 }))) { S.open = null; run(() => api('DELETE', `/api/tasks/${t.id}`), `${I18N.t("{value} çöp kutusuna taşındı", { value: esc(t.no_label) })}<button class="toast-act" data-act="trashRestore" data-id="${t.id}">${I18N.t("Geri al")}</button>`); } },
  auditMore: a => { a.disabled = true; loadAudit(true); },
  trashRestore: async a => { a.disabled = true; const r = await run(() => api('POST', `/api/trash/${a.dataset.id}/restore`), I18N.t("İş geri alındı")); if (!r) a.disabled = false; },
  trashPurge: a => { if (!confirm(I18N.t("{value} kalıcı olarak silinsin mi? Fotoğrafları ve imzası da silinir. Bu işlem geri alınamaz.", { value: a.dataset.label }))) return; run(() => api('DELETE', `/api/trash/${a.dataset.id}`), I18N.t("İş kalıcı olarak silindi")); },
  quickGallery: () => acts.quickShot('gallery'),
  quickShot: source => {
    if (!S.pending.length) {
      S.cam.target = 'new';
      S.cam.type = 'before';
      if (S.project !== 'all' && proj(S.project)) {
        S.cam.project = S.project;
        S.cam.location = null;
        S.cam.userPicked = true;
      }
    }
    acts.go({dataset:{view:'camera', capture:true}});
    $(source === 'gallery' ? '#cam-gal' : '#cam-file')?.click();
  },
  taskPhoto: a => {
    S.addType = 'progress';
    focusTaskField(a.dataset.id, 'add-file');
  },
  taskNote: a => focusTaskField(a.dataset.id, 'c-text'),
  newTask: async () => {
    if (!S.projects.length) { acts.admNew({ dataset: { kind: 'customer' } }); return; }
    const body = await askNewJob();
    if (!body) return;
    const r = await run(() => api('POST', '/api/tasks', body));
    if (r) {
      if (S.project !== 'all') S.project = body.project_id;
      S.open = r.id; S.active = null; render(); setTimeout(() => $('#t-title')?.focus(), 50); }
  },
  unpend: a => { const [p] = S.pending.splice(+a.dataset.i, 1); URL.revokeObjectURL(p.url); renderMain(); },
  camSubmit: async a => {
    if (!S.pending.length) return;
    a.disabled = true;
    const epoch = authEpoch;
    const params = { type: S.cam.type, title: $('#cam-title')?.value.trim() || '' };
    if (S.cam.target === 'new') Object.assign(params, {project_id: S.cam.project, location_id: S.cam.location});
    else params.task_id = S.cam.target;
    const files = S.pending.map(p => p.blob);
    S.pending.forEach(p => URL.revokeObjectURL(p.url)); S.pending = [];
    store.set('camera-'+S.me.id,'');
    const camTitle = $('#cam-title'); if (camTitle) camTitle.value = '';
    renderMain();
    const gps = await deviceGps();
    if (epoch !== authEpoch || !S.me) return;
    Object.assign(params, {lat:gps?.lat ?? null, lng:gps?.lng ?? null, acc:gps?.acc ?? null});
    await submitPhotos(files, params);
    renderMain();
  },
  flush: () => flushQueue(),
  aiRun: async a => {
    const pid = S.active, tid = S.open; S.aiBusy = pid; renderSheet();
    try {
      const r = await api('POST', `/api/photos/${pid}/ai-review`, { task_id: tid, force: !!a.dataset.force });
      if (S.photos[pid]) S.photos[pid].ai = r;
      const crit = r.observations.filter(o => o.level === 'critical').length;
      toast(crit ? `${I18N.t("AI gözlemi hazır ·")} <b>${I18N.t("{value} kritik not", { value: crit })}</b>` : I18N.t("AI gözlemi hazır"));
    } catch (e) { fail(e); }
    S.aiBusy = null; await reload().catch(() => {}); renderSheet();
  },
  lan: async () => {
    const enabled = !S.integ.lan_url;
    if (enabled && !confirm(I18N.t("Bu ağ üzerinden parolalar ve iş bilgileri şifresiz iletilir. Güvenilir bir ağda erişim açılsın mı?"))) return;
    try {
      S.integ.lan_url = (await api('POST', '/api/admin/device-lan', {enabled})).url;
      renderIntegrations();
    } catch (e) { fail(e); }
  },
  deviceBackup: async a => {
    const action = a.dataset.action;
    const copy = $('#backup-copy')?.value;
    if (action === 'restore' && !confirm(I18N.t("Seçilen kopya mevcut kayıtların yerini alacak. Oturumlar kapanacak. Önce ayrı bir Drive yedeği almanız önerilir. Devam edilsin mi?"))) return;
    a.disabled = true;
    try {
      S.integ.device_backup = await api('POST', '/api/admin/device-backup', {action, copy});
      renderIntegrations();
    } catch (e) { a.disabled = false; fail(e); }
  },
  tunSave: () => {
    const body = { tunnel: { mode: S.integMode || S.integ.tunnel.mode, autostart: $('#tn-auto').checked } };
    if ($('#tn-host')) body.tunnel.hostname = $('#tn-host').value;
    if ($('#tn-token')?.value) body.tunnel.tunnel_token = $('#tn-token').value;
    return saveInteg(body, I18N.t("Tünel ayarı kaydedildi"));
  },
  tunStart: async () => {
    const I = S.integ, mode = S.integMode || I.tunnel.mode;
    const demoUsers = I.demo_password_users.map(u => S.users.find(x => x.username === u)).filter(Boolean);
    const blockers = tunnelBlockers(mode, demoUsers, I.tunnel);
    if (blockers.length) {
      toast(I18N.t("Tünel başlatılamadı: ") + blockers[0]);
      const el = $('#tun-blockers'); if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
      return;
    }
    if (!await acts.tunSave()) return;
    try { S.integ = await api('POST', '/api/admin/tunnel/start'); toast(I18N.t("Tünel başlatılıyor…")); } catch (e) { fail(e); } loadIntegrations(); },
  tunStop: async () => { try { S.integ = await api('POST', '/api/admin/tunnel/stop'); toast(I18N.t("Tünel kapatıldı")); } catch (e) { fail(e); } renderIntegrations(); },
  copyUrl: async () => { const u = S.integ?.tunnel.run_url; try { await navigator.clipboard.writeText(u); toast(I18N.t("Adres kopyalandı")); } catch { toast(esc(u)); } },
  dnsSet: a => saveInteg({ dns: a.dataset.k }, I18N.t("DNS ayarlandı. Tüneli yeniden başlat.")),
  aiSave: () => {
    const body = { ai: { enabled: $('#ai-on').checked, model: $('#ai-model').value } };
    if ($('#ai-key').value) body.ai.openai_key = $('#ai-key').value;
    return saveInteg(body, I18N.t("AI ayarı kaydedildi"));
  },
  aiClear: () => saveInteg({ ai: { openai_key: '' } }, I18N.t("Anahtar silindi")),
  gal: a => { S.galType = a.dataset.type; render(); },
  mapSelect: a => {
    const p = proj(a.dataset.id); if (!p) return;
    S.mapPick = p.id; S.mapDetail = true; S.mapMode = null; S.panelMin = false; removeTemp(); updateMapLayers(); renderMapPanel();
    if (p.lat != null && M.map) M.map.flyTo([p.lat, p.lng], Math.max(M.map.getZoom(), 16), { duration: .6 });
    if (innerWidth < 900 && p.lat != null) window.scrollTo({ top: 0, behavior: 'smooth' });  // telefonda listeden seçince haritaya dön
  },
  mapBack: () => { S.mapDetail = false; S.mapPick = null; updateMapLayers(); renderMapPanel(); },
  mapLayer: a => {
    const k = a.dataset.k; S.mapLayers[k] = !S.mapLayers[k];
    if (k === 'photos' && M.map) { if (S.mapLayers.photos) M.photos.addTo(M.map); else M.photos.remove(); }
    updateMapLayers(); renderMapChips(); renderMapPanel();
  },
  panelToggle: () => { S.panelMin = !S.panelMin; renderMapPanel(); },
  locateMe: () => startWatch(true),
  pickNew: () => { S.mapMode = 'new'; S.mapDetail = false; S.pickPoint = null; S.panelMin = false; removeTemp(); renderMapPanel(); toast(I18N.t("Haritada müşterinin yerine dokun.")); },
  pickMove: a => { S.mapPick = a.dataset.id; S.mapMode = 'move'; S.pickPoint = null; removeTemp(); renderMapPanel(); toast(I18N.t("Haritada müşterinin doğru yerine dokun.")); },
  pickHere: async () => { const g = S.here || await deviceGps(); if (!g) { toast(I18N.t("Konum alınamadı. Konum iznini kontrol et.")); return; } showMe(g, true); setPickPoint(g); },
  pickCancel: () => { S.mapMode = null; S.pickPoint = null; removeTemp(); renderMapPanel(); },
  pickSaveMove: async () => {
    const p = proj(S.mapPick), pk = S.pickPoint; if (!p || !pk) return;
    const body = { lat: pk.lat, lng: pk.lng, location_source: 'map' };
    if ($('#mv-addr')?.checked && S.pickAddr) body.address = S.pickAddr;
    const r = await run(() => api('PATCH', `/api/projects/${p.id}`, body), I18N.t("Konum kaydedildi"));
    if (r) { S.mapMode = null; S.mapDetail = true; S.pickPoint = null; removeTemp(); M.didFit = true; updateMapLayers(); renderMapPanel(); }
  },
  applySug: a => run(() => api('PATCH', `/api/projects/${a.dataset.id}`, { apply_suggestion: true }), I18N.t("Adres güncellendi")),
  dismissSug: a => run(() => api('PATCH', `/api/projects/${a.dataset.id}`, { dismiss_suggestion: true })),
  camPickNear: () => { if (S.cam.near) { S.cam.project = S.cam.near.id; S.cam.location = null; S.cam.userPicked = true; render(); } },
  camNewHere: () => { const g = S.here; S.view = 'map'; S.mapMode = 'new'; S.mapDetail = false; render(); if (g) { showMe(g, true); setPickPoint(g); } },
  cal: a => { const d = +a.dataset.d; if (d === 0) { const n = new Date(); S.cal = { y: n.getFullYear(), m: n.getMonth() }; } else { const n = new Date(S.cal.y, S.cal.m + d, 1); S.cal = { y: n.getFullYear(), m: n.getMonth() }; } render(); },
  theme: a => { S.theme = a.dataset.theme; store.set('ft-style', S.theme); applyTheme(); render(); api('PATCH', '/api/me', { theme: S.theme }).catch(() => {}); },
  print: async a => {
    const epoch = authEpoch;
    const scope = printReportScope();
    const unchanged = () => epoch === authEpoch && S.view === 'report' &&
      JSON.stringify(printReportScope()) === JSON.stringify(scope);
    a.disabled = true;
    try {
      let doc;
      if (scope) doc = await api('POST', '/api/documents', scope);
      if (!unchanged()) return;
      const articles = [...document.querySelectorAll('.report')];
      try { await Promise.all(articles.flatMap(article => [...article.querySelectorAll('img')]).map(i => i.decode())); }
      catch { toast(I18N.t("Görseller yüklenemedi. Bağlantıyı kontrol et.")); return; }
      if (!unchanged() || !articles.every(article => article.isConnected)) return;
      if (doc) {
        const mark = documentMark(doc);
        S.printedDocument = {scope: JSON.stringify(scope), mark};
        for (const article of articles) {
          article.querySelector('.document-mark')?.remove();
          article.querySelector('.rep-head').insertAdjacentHTML('beforeend', mark);
        }
      }
      if (window.FotoPrint) window.FotoPrint.printReport(); else window.print();
    } catch (e) {
      fail(e);
      if (e.code === 'report_stale') reload().catch(() => {});
    } finally { a.disabled = false; }
  },
  heroCol: a => { S.quick = S.quick === a.dataset.col ? '' : a.dataset.col; render(); },
  bgPick: a => { const bg = a.dataset.bg; if (bg === 'photo') return; S.me.bg = bg; bgKey = ''; render(); run(() => api('PATCH', '/api/me', { bg }), I18N.t("Arka plan değişti")); },
  bgDel: () => run(() => api('DELETE', '/api/me/background'), I18N.t("Fotoğraf kaldırıldı")),
};
async function saveInteg(body, msg) {
  try { S.integ = await api('PATCH', '/api/admin/integrations', body); S.integMode = null; toast(msg); if (body.ai) reload().catch(() => {}); }
  catch (e) { fail(e); return false; }
  renderIntegrations();
  return true;
}
const changes = {
  language: el => I18N.setLang(el.value, () => { localizeLabels(); render(); }),
  commercialSetting: async el => {
    el.disabled = true;
    const result = await run(() => api('PATCH', '/api/settings', {commercial_enabled: el.checked}),
      el.checked ? I18N.t("Ticari modüller açıldı") : I18N.t("Ticari modüller kapatıldı"));
    if (!result) { el.checked = !el.checked; el.disabled = false; }
  },
  commercialMoveKind: el => {
    const form = el.form, isTransfer = el.value === 'transfer';
    form.querySelector('[data-trade-to]').hidden = !isTransfer;
    form.elements.to_id.disabled = !isTransfer;
    form.elements.to_id.required = isTransfer;
    form.elements.quantity.closest('label').firstChild.textContent = el.value === 'adjust' ? I18N.t("Yeni stok miktarı") : I18N.t("Miktar");
  },
  commercialLineKind: el => {
    const row = el.closest('[data-trade-line]'), material = el.value === 'material';
    row.querySelector('[data-trade-material]').hidden = !material;
    row.querySelector('[name=material_id]').disabled = !material;
    row.querySelector('[name=material_id]').required = material;
    row.querySelector('[name=label]').required = !material;
  },
  commercialLineMaterial: el => {
    const material = S.modal.materials.find(r => r.id === el.value);
    if (!material) return;
    const row = el.closest('[data-trade-line]');
    row.querySelector('[name=label]').value = material.name;
    row.querySelector('[name=unit]').value = material.unit;
    row.querySelector('[name=unit_price]').value = tradeDecimal(material.sale, 2);
  },
  allTasks: el => el.form.querySelectorAll('[name=ids]').forEach(x=>x.checked=el.checked),
  bulkField: el => { el.form.querySelector('.bulk-value').innerHTML=bulkValue(el.value); },
  tunMode: el => { S.integMode = el.value; renderIntegrations(); },
  hdrProj: el => { S.project = el.value; render(); },
  camFile: el => { for (const f of el.files) S.pending.push({ blob: f, url: URL.createObjectURL(f) }); el.value = ''; renderMain(); if (!S.cam.userPicked && S.cam.target === 'new') warmCamGps(); },
  camTarget: el => { S.cam.target = el.value; renderMain(); },
  camProject: el => { S.cam.project = el.value; S.cam.location = null; S.cam.userPicked = true; renderMain(); },
  camLocation: el => { S.cam.location = el.value || null; },
  taskLocation: el => patchTask({location_id: el.value || null}, I18N.t("İş lokasyonu kaydedildi")),
  camType: el => { S.cam.type = el.value; renderMain(); },
  title: el => { const t = task(S.open); const v = el.value.trim(); if (!v || v === t.title) return; patchTask({ title: v }); },
  status: el => { const t = task(S.open); moveTask(t.id, el.value); },
  assignee: el => {
    const state = user(el.value)?.availability;
    if (['off','leave'].includes(state) && !confirm(I18N.t("Personel {status}. Yine de atansın mı?", { status: availability[state].toLocaleLowerCase(I18N.lang) }))) {
      el.value = task(S.open).assignee_id || ''; return;
    }
    return patchTask({assignee_id:el.value || null},I18N.t("Atama güncellendi"));
  },
  availability: el => run(() => api('POST','/api/me/availability',{state:el.value}), I18N.t("Çalışma durumu kaydedildi")),
  skill: el => patchTask({ skill_id: el.value || null }, I18N.t("Yetenek güncellendi")),
  muRole: el => { const f = $('#mu-lead-f'); if (f) f.hidden = el.value !== 'field'; },
  due: el => { if (el.value) patchTask({ due: el.value }); },
  priority: el => patchTask({ priority: el.value }),
  addType: el => { S.addType = el.value; },
  addFile: async el => {
    const files = [...el.files], task_id = S.open, type = S.addType, epoch = authEpoch;
    el.value = '';
    if (!files.length || !task_id) return;
    const g = await deviceGps();
    if (epoch !== authEpoch || !S.me) return;
    const r = await submitPhotos(files, {type, task_id, lat:g?.lat ?? null, lng:g?.lng ?? null, acc:g?.acc ?? null}, {openAfter:false});
    if (r?.photo_id && S.open === r.task_id) { S.active = r.photo_id; renderSheet(); }
  },
  check: el => run(() => api('PATCH', `/api/checklist/${el.dataset.cid}`, { done: el.checked }), r => r?.automation?.moved ? `${I18N.t("Tüm kanıtlar tamam · iş")} <b>${I18N.t("Onay bekliyor")}</b>${I18N.t("’a taşındı")}` : null),
  forceOffline: el => { S.forceOffline = el.checked; store.set('ft-force-offline', el.checked ? '1' : '0'); toast(el.checked ? I18N.t("Çevrimdışı test modu açık") : I18N.t("Çevrimdışı test modu kapalı")); render(); if (!el.checked) flushQueue(); },
  taskRight: async el => {
    const {role, rule: action} = el.dataset;
    el.disabled = true;
    const result = await run(() => api('PATCH', '/api/settings', {
      task_right: {role, action, enabled: el.checked}
    }), I18N.t("Yetki güncellendi"));
    if (!result) { el.checked = !el.checked; el.disabled = false; }
    const updated = document.querySelector(`[data-role="${role}"][data-rule="${action}"]`);
    if (updated) updated.closest('details').open = true;
  },
  auditGroup: el => { S.audit = {...S.audit, group: el.value, items: []}; loadAudit(); },
  trashDays: el => { run(() => api('PATCH', '/api/settings', { trash_days: Number(el.value) }), I18N.t("Saklama süresi kaydedildi")); },
  autoRule: el => run(() => api('PATCH', '/api/settings', { auto_rule: el.checked }), el.checked ? I18N.t("Otomasyon açık") : I18N.t("Otomasyon kapalı")),
  repProj: el => { S.repProj = el.value; render(); },
  reportKind: el => {
    for (const [selector, show] of [
      ['[data-report-date]', REPORT_PERIODS.includes(el.value)],
      ['[data-report-customer]', el.value === 'customer']
    ]) {
      const label = el.form.querySelector(selector);
      label.hidden = !show;
      const input = label.querySelector('input, select');
      input.disabled = !show;
      input.required = show;
    }
  },
  reportFrequency: el => { el.form.querySelector('[data-report-weekday]').hidden = el.value !== 'weekly'; },
  bgFile: el => { const f = el.files[0]; el.value = ''; if (f) run(() => api('POST', '/api/me/background', f), I18N.t("Arka plan fotoğrafı yüklendi")); },
  bgRule: el => run(() => api('PATCH', '/api/settings', { [el.dataset.key]: el.checked }), el.checked ? I18N.t("Açıldı") : I18N.t("Kapatıldı")),
  skIcon: el => { const c = el.closest('form')?.querySelector(`input[name="ms-color"][value="${el.dataset.color}"]`); if (c) c.checked = true; }
};
const forms = {
  commercialFilter: form => { S.trade.filters = Object.fromEntries(new FormData(form)); loadCommercial(); },
  commercialMaterial: form => submitCommercial(form, values => {
    const body = {...values, critical: tradeScaled(values.critical, 3),
      purchase: tradeScaled(values.purchase, 2), sale: tradeScaled(values.sale, 2)};
    const id = S.modal.item?.id;
    return id ? api('PATCH', `/api/commercial/materials/${id}`, body) : api('POST', '/api/commercial/materials', body);
  }, acts.modalClose, I18N.t("Malzeme kartı kaydedildi")),
  commercialMove: form => submitCommercial(form, values =>
    api('POST', '/api/commercial/moves', {...values, quantity: tradeScaled(values.quantity, 3)}),
    acts.modalClose, I18N.t("Stok hareketi kaydedildi")),
  commercialWarehouse: form => submitCommercial(form, values => api('POST', '/api/commercial/warehouses', values),
    acts.modalClose, I18N.t("Zimmet deposu açıldı")),
  commercialUse: form => submitCommercial(form, values =>
    api('POST', `/api/commercial/tasks/${S.modal.id}/materials`, {...values, quantity: tradeScaled(values.quantity, 3)}),
    (_, m) => { acts.modalClose(); if (S.open === m.id) loadJobCommercial(task(m.id), true); }, I18N.t("Malzeme kullanımı kaydedildi")),
  commercialQuote: form => submitCommercial(form, values => {
    const body = {title: values.title, project_id: values.project_id, valid_until: values.valid_until, lines: readCommercialLines(form)};
    const id = S.modal.quote?.id;
    return id ? api('PATCH', `/api/commercial/quotes/${id}`, body) : api('POST', '/api/commercial/quotes', body);
  }, quote => openCommercialModal('commercialQuote', {quote}), I18N.t("Teklif kaydedildi")),
  commercialLink: form => submitCommercial(form, values =>
    api('POST', `/api/commercial/quotes/${S.modal.quote.id}/links`, {days: Number(values.days)}),
    async (link, m) => {
      m.link = link;
      renderModal();
      const quote = await api('GET', `/api/commercial/quotes/${m.quote.id}`);
      if (m === S.modal) { m.quote = quote; renderModal(); $('#trade-link')?.select(); }
    }, I18N.t("Teklif bağlantısı oluşturuldu")),
  commercialNewReceivable: form => submitCommercial(form, values =>
    api('POST', '/api/commercial/receivables', {label: values.label, due: values.due, source: S.modal.source, source_id: S.modal.id,
      amount: values.amount === undefined ? undefined : tradeScaled(values.amount, 2)}),
    r => showCommercialReceivable(r.id), I18N.t("Alacak kaydedildi")),
  commercialPayment: form => submitCommercial(form, values =>
    api('POST', `/api/commercial/receivables/${S.modal.record.id}/payments`, {...values, amount: tradeScaled(values.amount, 2)}),
    (_, m) => showCommercialReceivable(m.record.id), I18N.t("Ödeme kaydedildi")),
  createTaskShare,
  shareNote: saveShareNote,
  taskTemplate: async form => {
    const m = S.modal;
    const d = new FormData(form);
    const required_photos = Object.fromEntries(Object.keys(TYPES).filter(kind => Number(d.get(kind)))
      .map(kind => [kind, Number(d.get(kind))]));
    const body = {...readTemplateFields(d), name:d.get('name'), required_photos};
    const r = await run(() => m.id
      ? api('PATCH', `/api/task-templates/${m.id}`, body)
      : api('POST', '/api/task-templates', body), I18N.t("Şablon kaydedildi"));
    if (r && S.modal === m) acts.modalClose();
  },
  location: async f => {
    const m = S.modal, l = m.locationEdit;
    const body = Object.fromEntries(new FormData(f));
    const r = await run(() => l.id
      ? api('PATCH', `/api/projects/${m.id}/locations/${l.id}`, body)
      : api('POST', `/api/projects/${m.id}/locations`, body), I18N.t("Lokasyon kaydedildi"));
    if (r && m === S.modal) {
      m.locationEdit = null;
      loadCustomerLocations(m);
    }
  },
  planning: async form => {
    const d = new FormData(form);
    const data = {warranty:d.get('warranty')};
    const t = task(S.open);
    if (+d.get('days') !== t.repeat_days || d.get('repeat') !== (t.repeat_on || '')) {
      data.repeat_days = +d.get('days');
      data.repeat_on = d.get('repeat');
      if (data.repeat_days && !data.repeat_on) { toast(I18N.t("Sonraki bakım tarihini seç.")); return; }
    }
    if (right('review')) data.strict_close = d.has('strict');
    await patchTask(data, I18N.t("Plan kaydedildi"));
  },
  filters: form => {
    const d = new FormData(form), save = d.has('save');
    d.delete('save');
    S.filters = Object.fromEntries(d);
    S.mcol = S.filters.status || (S.filters.hold ? 'hold' : S.mcol);
    if (save) store.set('filter-'+S.me.id,JSON.stringify(S.filters));
    S.quick=''; S.filtersOpen = true; renderMain();
  },
  bulk: async form => {
    const d = new FormData(form), field=d.get('field');
    const items = [...form.querySelectorAll('[name=ids]:checked')].map(e=>({id:e.value,version:+e.dataset.version}));
    if (!items.length || items.length>100) { toast(I18N.t("1 ile 100 arasında iş seç.")); return; }
    if (field==='report') {
      S.generatedReport = null;
      S.printedDocument = null;
      S.reports = items.map(i=>i.id); S.view='report'; render(); window.scrollTo(0,0); return;
    }
    if (!confirm(I18N.t("{n} iş için değişiklik uygulansın mı?", { n: items.length }))) return;
    const value = field==='archived' ? !S.filters?.archive : d.get('value');
    await run(()=>api('POST','/api/bulk-tasks',{items,field,value}),I18N.t("Seçilen işler güncellendi"));
  },

  generateReport: async form => {
    const epoch = authEpoch;
    const filters = Object.fromEntries(new FormData(form));
    S.reportFilters = {...S.reportFilters, ...filters};
    const submit = form.querySelector('button');
    submit.disabled = true;
    try {
      const data = await api('POST', '/api/reports', filters);
      if (epoch !== authEpoch || S.view !== 'report' || !form.isConnected) return;
      S.generatedReport = data;
      renderMain(); window.scrollTo(0, 0);
    } catch (e) { fail(e); }
    finally { submit.disabled = false; }
  },
  reportSchedule: async form => {
    const data = Object.fromEntries(new FormData(form));
    const epoch = authEpoch;
    const submit = form.querySelector('button');
    submit.disabled = true;
    try {
      const saved = await api('PATCH', '/api/reports/schedule', {...data, weekday: Number(data.weekday)});
      if (epoch !== authEpoch) return;
      S.reportSchedule = saved;
      toast(I18N.t("Otomatik rapor ayarları kaydedildi"));
    } catch (e) { fail(e); }
    finally { submit.disabled = false; }
  },

  delivery: async form => {
    const id = S.open;
    if (await patchTask(Object.fromEntries(new FormData(form)), I18N.t("Teslim bilgileri kaydedildi"))) acts.deliveryPdf({dataset:{id}});
  },
  resetPw: async f => { const pw = document.getElementById('rp-' + f.dataset.uid).value; try { await api('POST', `/api/admin/users/${f.dataset.uid}/password`, { password: pw }); toast(I18N.t("Parola değiştirildi")); } catch (e) { fail(e); } loadIntegrations(); },
  mapCustomer: async () => {
    const v = id => document.getElementById(id).value.trim();
    const pk = S.pickPoint; if (!pk) return;
    const client = v('mc-client'); if (!client) return;
    const addrEl = $('#mc-address');
    const fromGeo = addrEl.value.trim() && addrEl.value.trim() === addrEl.dataset.addr;
    const r = await run(() => api('POST', '/api/projects', { name: v('mc-name') || client, short: (v('mc-name') || client).split('·')[0].trim(), client, phone: v('mc-contact'),
      address: addrEl.value.trim(), address_source: fromGeo ? 'geocode' : 'manual', lat: pk.lat, lng: pk.lng, location_source: S.here && distM(S.here.lat, S.here.lng, pk.lat, pk.lng) < 5 ? 'device' : 'map' }), I18N.t("Müşteri eklendi"));
    if (r) { S.mapMode = null; S.pickPoint = null; removeTemp(); S.mapPick = r.id; S.mapDetail = true; ['mc-client', 'mc-name', 'mc-contact'].forEach(id => { const el = document.getElementById(id); if (el) el.value = ''; }); updateMapLayers(); renderMapPanel(); }
  },
  password: async () => { const r = await run(() => api('PATCH', '/api/me/password', { old: $('#pw-old').value, new: $('#pw-new').value }), I18N.t("Parola değiştirildi")); if (r) acts.modalClose(); },
  customer: async f => {
    if (!canCust() || (f.dataset.id && !S.modal?.profile)) return;
    const v = id => document.getElementById(id).value.trim();
    const client = v('mc-client'), place = v('mc-name');
    const body = { client, name: place || client, short: (place || client).split('·')[0].trim().slice(0, 40), phone: v('mc-phone'), email: v('mc-email'),
      contact: v('mc-contact'), notes: v('mc-notes') };
    const p = f.dataset.id ? S.modal.profile.project : null;
    if (!p || v('mc-address') !== (p.address || '')) body.address = v('mc-address');
    if (v('mc-lat') && (!p || +v('mc-lat') !== p.lat)) Object.assign(body, { lat: v('mc-lat'), lng: v('mc-lng'), location_source: 'device' });
    const r = await run(() => p ? api('PATCH', `/api/projects/${p.id}`, body) : api('POST', '/api/projects', body), p ? I18N.t("Müşteri kaydedildi") : I18N.t("Müşteri eklendi"));
    if (r) acts.modalClose();
  },
  user: async f => {
    const v = id => document.getElementById(id)?.value.trim() ?? '';
    const role = document.querySelector('input[name="mu-role"]:checked')?.value;
    const skills = [...document.querySelectorAll('input[name="mu-skill"]:checked')].map(x => x.value);
    const body = { name: v('mu-name'), phone: v('mu-phone'), role, lead_id: role === 'field' ? v('mu-lead') || null : null, skills };
    const pw = document.getElementById('mu-pass').value;
    let r;
    if (f.dataset.id) {
      body.active = $('#mu-active').checked;
      r = await run(async () => { await api('PATCH', `/api/users/${f.dataset.id}`, body); if (pw) await api('POST', `/api/admin/users/${f.dataset.id}/password`, { password: pw }); return true; }, I18N.t("Kişi kaydedildi"));
    } else r = await run(() => api('POST', '/api/users', { ...body, username: v('mu-user').toLowerCase(), password: pw }), I18N.t("Kişi eklendi"));
    if (r) acts.modalClose();
  },
  skill: async f => {
    const body = { name: $('#ms-name').value.trim(), icon: document.querySelector('input[name="ms-icon"]:checked')?.value, color: document.querySelector('input[name="ms-color"]:checked')?.value };
    const r = await run(() => f.dataset.id ? api('PATCH', `/api/skills/${f.dataset.id}`, body) : api('POST', '/api/skills', body), I18N.t("Yetenek kaydedildi"));
    if (r) acts.modalClose();
  }
};

/* ---------- olay dinleyiciler ---------- */
document.addEventListener('click', e => {
  if (document.querySelector('.card-menu[open]') && e.target.closest('.card')) return;
  if (swallowClick) { swallowClick = false; e.preventDefault(); return; }
  if (e.target.closest('a[href^="tel:"], a[href^="mailto:"]')) return;  // kart içindeki arama bağlantısı kartı açmasın
  const a = e.target.closest('[data-act]'); if (!a || a.tagName === 'LABEL') return;
  acts[a.dataset.act]?.(a, e);
});
document.addEventListener('change', e => { const k = e.target.dataset?.change; if (k) changes[k]?.(e.target); });
document.addEventListener('submit', e => {
  e.preventDefault();
  if (e.target.id === 'login-form') { doLogin($('#lg-user').value.trim(), $('#lg-pass').value); return; }
  if (e.target.id === 'setup-form') { doSetup(); return; }
  forms[e.target.dataset.form]?.(e.target);
});
/* Arama yalnızca oturumun görebildiği kayıtlar üzerinde çalışır. */
function searchKey(value) {
  return String(value ?? '').trim().toLowerCase().normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i').replace(/\s+/g, ' ');
}
function typoDistance(a, b, limit) {
  if (Math.abs(a.length - b.length) > limit) return Infinity;
  let older, prev = Array.from({length:b.length+1}, (_,i) => i);
  for (let i=1; i<=a.length; i++) {
    const row = [i];
    for (let j=1; j<=b.length; j++) {
      row[j] = Math.min(row[j-1]+1, prev[j]+1, prev[j-1]+(a[i-1] !== b[j-1]));
      if (i>1 && j>1 && a[i-1]===b[j-2] && a[i-2]===b[j-1]) row[j] = Math.min(row[j], older[j-2]+1);
    }
    if (Math.min(...row)>limit) return Infinity;
    older = prev; prev = row;
  }
  return prev[b.length];
}
function nearestTerms(raw, values) {
  const q = searchKey(raw);
  if (q.length < 3 || q.length > 64) return [];
  const limit = q.length < 6 ? 1 : 2;
  const found = new Map(), seen = new Set();
  for (const value of values) {
    if (!value) continue;
    const words = String(value).split(/\s+/);
    const count = q.split(' ').length;
    for (let i=0; i+count<=words.length; i++) {
      const term = words.slice(i,i+count).join(' '), key = searchKey(term);
      if (seen.has(key) || Math.abs(key.length-q.length)>limit) continue;
      seen.add(key);
      const n = typoDistance(q,key,limit);
      if (n && n<=limit) found.set(term,n);
    }
  }
  return [...found.keys()].sort((a,b)=>found.get(a)-found.get(b)).slice(0,3);
}
function showAlternatives(input, terms) {
  const parent = input?.closest('.search');
  if (!parent) return;
  parent.querySelector('.alternatives')?.remove();
  if (!terms.length) return;
  const box = document.createElement('div');
  box.className = 'alternatives';
  box.setAttribute('aria-live','polite');
  box.textContent = I18N.t("Bunu mu demek istediniz?");
  for (const term of terms) {
    const btn = document.createElement('button');
    btn.type = 'button'; btn.textContent = term;
    btn.onclick = () => {
      input.value = term;
      input.focus();
      input.dispatchEvent(new Event('input',{bubbles:true}));
    };
    box.append(btn);
  }
  parent.append(box);
}
function suggestFields(input, values) {
  const q = searchKey(input.value);
  showAlternatives(input, !q || values.some(v=>searchKey(v).includes(q)) ? [] : nearestTerms(q, values));
}
const customerSelect = 'select:is(#hdr-proj,#rep-proj,#cam-project,[name="project_id"],[name="customer"])';
function chooseCustomer(select, initial='') {
  if (select.disabled || document.querySelector('.customer-picker[open]')) return;
  const dlg = document.createElement('dialog');
  dlg.className = 'task-dialog customer-picker';
  dlg.setAttribute('aria-label',I18N.t("Müşteri seç"));
  dlg.innerHTML = `<div class="row"><input type="search" class="input grow" autocomplete="off" autofocus
    aria-label="${esc(I18N.t("Müşteri ara"))}" placeholder="${esc(I18N.t("Müşteri ara"))}">
    <button class="ib" aria-label="${esc(I18N.t("Kapat"))}">${ic('x')}</button></div>
    <div class="customer-options" aria-live="polite"></div>`;
  const input = dlg.querySelector('input'), list = dlg.lastElementChild;
  const projects = new Map(S.allProjects.map(p=>[p.id,p]));
  const rows = [...select.options].filter(o=>!o.disabled && !o.hidden).map(o=>{
    const p = projects.get(o.value);
    const fields = [o.text,p?.name,p?.short,p?.address,p?.contact,p?.phone].filter(Boolean);
    return {option:o, fields, keys:fields.map(searchKey), detail:p?.address || p?.short || ''};
  });
  function paint() {
    const q = searchKey(input.value);
    let matches = rows.filter(r=>r.keys.some(key=>key.includes(q)));
    list.replaceChildren();
    if (!matches.length) {
      const terms = nearestTerms(q, rows.flatMap(r=>r.fields));
      matches = rows.filter(r=>terms.some(t=>r.keys.some(key=>key.includes(searchKey(t)))));
      list.textContent = matches.length ? I18N.t("Bunu mu demek istediniz?") : I18N.t("Eşleşen müşteri yok");
    }
    for (const {option,detail} of matches) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.setAttribute('aria-pressed',String(option.selected));
      btn.innerHTML = `<b>${esc(option.text)}</b>${detail ? `<small>${esc(detail)}</small>` : ''}`;
      btn.onclick = () => {
        dlg.close();
        const current = select.isConnected ? select : select.id && document.getElementById(select.id);
        if (!current || current.disabled || ![...current.options].some(o=>o.value===option.value && !o.disabled)) return;
        current.value = option.value;
        current.dispatchEvent(new Event('change',{bubbles:true}));
      };
      list.append(btn);
    }
  }
  dlg.querySelector('button').onclick = () => dlg.close();
  dlg.onclose = () => dlg.remove();
  dlg.onkeydown = e => {
    if (!['ArrowDown','ArrowUp'].includes(e.key)) return;
    e.preventDefault();
    const buttons = [input,...list.querySelectorAll('button')];
    buttons[Math.max(0,Math.min(buttons.length-1,buttons.indexOf(e.target)+(e.key==='ArrowDown'?1:-1)))].focus();
  };
  input.value = initial;
  input.oninput = paint;
  document.body.append(dlg);
  paint(); dlg.showModal(); input.focus();
}
document.addEventListener('mousedown', e=>{
  if (e.button===0 && e.target.matches(customerSelect)) e.preventDefault();
},true);
document.addEventListener('click', e=>{
  if (!e.target.matches(customerSelect)) return;
  e.preventDefault(); e.stopPropagation(); chooseCustomer(e.target);
},true);
document.addEventListener('keydown', e=>{
  if (!e.target.matches(customerSelect) || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key.length!==1 && !['Enter','ArrowDown','ArrowUp'].includes(e.key)) return;
  e.preventDefault(); e.stopPropagation();
  chooseCustomer(e.target, e.key.length===1 ? e.key.trim() : '');
},true);

let searchTimer = null;
document.addEventListener('input', e => {
  if (e.target.id==='cam-title' && S.me) store.set('camera-'+S.me.id,e.target.value);
  const k = e.target.dataset?.input;
  if (k === 'cmp') { const v = e.target.value; $('#cmp-after').style.clipPath = `inset(0 0 0 ${v}%)`; $('#cmp-bar').style.left = v + '%'; $('#cmp-knob').style.left = v + '%'; }
  if (k === 'mapSearch') { S.mapQ = e.target.value; S.mapDetail = false; updateMapLayers(); renderMapPanel();
    suggestFields(e.target,S.projects.flatMap(p=>[p.client,p.name,p.short,p.address])); return;
  }
  if (k === 'admQ') {
    S.admQ = e.target.value; render();
    suggestFields($('#adm-q'),S.allProjects.filter(p=>!!p.archived===!!S.admArch).flatMap(p=>[p.client,p.name,p.address,p.contact,p.phone]));
    return;
  }
  if (k === 'commercialStock') {
    S.trade.query = e.target.value;
    suggestFields(e.target,S.trade.page.materials.filter(m=>S.view==='admin' || m.stock[S.trade.page.own_warehouse]).flatMap(m=>[m.name,m.code]));
    $('#commercial-stock-list').innerHTML = commercialStockRows(S.trade.page, S.view === 'admin');
    return;
  }
  if (k === 'search') {
    S.q = e.target.value;
    clearTimeout(searchTimer);
    showAlternatives(e.target, []);
    const raw = S.q.trim(), epoch = authEpoch;
    searchTimer = setTimeout(async () => {
      if (epoch !== authEpoch || !S.me) return;
      if (raw.length < 2) { S.searchIds = null; render(); return; }
      try {
        const r = await api('GET', '/api/search?q=' + encodeURIComponent(raw));
        if (epoch !== authEpoch || raw !== S.q.trim()) return;
        const q = searchKey(raw), terms = [];
        S.searchIds = new Set(r.ids);
        for (const t of S.tasks) {
          const p = proj(t.project_id);
          const fields = [t.title,t.no_label,t.location_name,p?.client,p?.name,...t.comments.map(c=>c.text)];
          if (fields.some(v=>searchKey(v).includes(q))) S.searchIds.add(t.id);
          if (S.project==='all' || S.project===t.project_id) terms.push(...fields);
        }
        render();
        if (!visibleTasks().length) showAlternatives($('#q'), nearestTerms(raw,terms));
      } catch (err) { if (epoch===authEpoch && raw===S.q.trim()) fail(err); }
    }, 300);
  }
});
document.addEventListener('keydown', e => {
  if (e.target.closest?.('.task-dialog')) return;
  if (e.key === 'Escape' && S.modal) { acts.modalClose(); return; }
  if (e.key === 'Escape' && S.open) { acts.close(); return; }
  if (e.key !== 'Enter') return;
  const el = e.target;
  if (el.id === 'c-text') { e.preventDefault(); acts.comment(); }
  else if (el.id === 'ann-text') { e.preventDefault(); acts.annSave(); }
  else if (el.id === 'ck-new') { e.preventDefault(); acts.ckAdd(); }
  else if (el.id === 't-title') { el.blur(); }
  else if (el.matches?.('.card, .pin, .ucard[role="button"]')) { e.preventDefault(); el.click(); }
});
/* fare ile sürükle-bırak */
document.addEventListener('dragstart', e => { const c = e.target.closest?.('.card'); if (!c) return; e.dataTransfer.setData('text/plain', c.dataset.id); e.dataTransfer.effectAllowed = 'move'; requestAnimationFrame(() => c.classList.add('dragging')); });
document.addEventListener('dragover', e => { const col = e.target.closest?.('.col'); if (!col) return; e.preventDefault(); document.querySelectorAll('.col.over').forEach(x => x !== col && x.classList.remove('over')); col.classList.add('over'); });
document.addEventListener('drop', e => { const col = e.target.closest?.('.col'); if (!col) return; e.preventDefault(); moveTask(e.dataTransfer.getData('text/plain'), col.dataset.status); });
document.addEventListener('dragend', () => document.querySelectorAll('.dragging, .over').forEach(x => x.classList.remove('dragging', 'over')));
/* dokunmatik kaydırma */
let sw = null;
document.addEventListener('pointerdown', e => {
  if (e.pointerType === 'mouse') return;
  const c = e.target.closest('.card'); if (!c || e.target.closest('button, a')) return;
  const t = task(c.dataset.id); if (!t || !canAdvance(t) && !(right('review') && t.status === 'done')) return;
  sw = { id: c.dataset.id, x: e.clientX, y: e.clientY, el: c };
});
document.addEventListener('pointermove', e => { if (!sw) return; const dx = e.clientX - sw.x; if (Math.abs(e.clientY - sw.y) < 40) sw.el.style.transform = `translateX(${dx}px) rotate(${dx / 40}deg)`; });
document.addEventListener('pointerup', e => {
  if (!sw) return; const dx = e.clientX - sw.x, dy = e.clientY - sw.y; sw.el.style.transform = '';
  const id = sw.id; sw = null;
  if (Math.abs(dx) > 80 && Math.abs(dy) < 40) { swallowClick = true; setTimeout(() => { swallowClick = false; }, 400); step(id, dx > 0 ? 1 : -1); }
});
document.addEventListener('pointercancel', () => { if (sw) { sw.el.style.transform = ''; sw = null; } });
window.addEventListener('resize', () => { measureChrome(); M.map?.invalidateSize(); });
window.addEventListener('online', () => { renderHeader(); flushQueue(); reload().catch(() => {}); });
window.addEventListener('offline', () => { renderHeader(); renderMain(); });
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && S.me) { reload().catch(() => {}); flushQueue(); } });
setInterval(flushQueue, 20000);

/* ---------- açılış ---------- */
function localizeLabels() {
  MONTHS = [I18N.t("Ocak"), I18N.t("Şubat"), I18N.t("Mart"), I18N.t("Nisan"), I18N.t("Mayıs"), I18N.t("Haziran"), I18N.t("Temmuz"), I18N.t("Ağustos"), I18N.t("Eylül"), I18N.t("Ekim"), I18N.t("Kasım"), I18N.t("Aralık")];
  GPS_SRC = { exif: 'EXIF', device: I18N.t("Cihaz"), project: I18N.t("İş konumu"), none: '' };
  STATUSES = [
    { id: 'open', name: I18N.t("Açık"), short: I18N.t("Açık") }, { id: 'progress', name: I18N.t("Devam ediyor"), short: I18N.t("Devam") },
    { id: 'hold', name: I18N.t("Beklemede"), short: I18N.t("Bekle") },
    { id: 'review', name: I18N.t("Onay bekliyor"), short: I18N.t("Onay") }, { id: 'done', name: I18N.t("Tamamlandı"), short: I18N.t("Bitti") }
  ];
  TYPES = { before: I18N.t("Önce"), progress: I18N.t("Süreç"), after: I18N.t("Sonra"), issue: I18N.t("Sorun") };
  ROLE = { owner: I18N.t("Sahip"), manager: I18N.t("Yönetici"), lead: I18N.t("Ekip lideri"), field: I18N.t("Teknisyen") };
  STYLES = [
    { id: 'auto', name: I18N.t("Otomatik"), b: 'linear-gradient(135deg,#F3F5F8 50%,#0F1318 50%)', s: '#9AA7B4', k: '#5D6876', a: '#0B6E99' },
    { id: 'sade', name: I18N.t("Sade"), b: '#F3F5F8', s: '#FFFFFF', k: '#14181F', a: '#0B6E99' },
    { id: 'gece', name: I18N.t("Gece"), b: '#0F1318', s: '#1F262E', k: '#E8EDF2', a: '#4CB8E6' },
    { id: 'saha', name: I18N.t("Saha"), b: '#FFFFFF', s: '#F1F1F1', k: '#000000', a: '#FFD400' },
    { id: 'okyanus', name: I18N.t("Okyanus"), b: '#E7EFF6', s: '#FFFFFF', k: '#0E2235', a: '#2160E0' },
    { id: 'orman', name: I18N.t("Orman"), b: '#ECF0EA', s: '#FBFCFA', k: '#17241C', a: '#1F6B4A' }
  ];
  SCORE_LABELS = {service: I18N.t("Hizmet"), staff: I18N.t("Personel"), timeliness: I18N.t("Zamanında teslim"), overall: I18N.t("Genel deneyim")};
  availability = {available:I18N.t("Müsait"),working:I18N.t("İş başında"),travel:I18N.t("Yolda"),break:I18N.t("Molada"),busy:I18N.t("Meşgul"),leave:I18N.t("İzinli"),off:I18N.t("Mesai dışında")};
  VIEW_T = { notices: I18N.t("Duyurular"), board: I18N.t("İşler"), gallery: I18N.t("Galeri"), camera: I18N.t("Kamera"), map: I18N.t("Harita"), admin: I18N.t("Yönetim"), profile: I18N.t("Profil"), report: I18N.t("Rapor"), stock: I18N.t("Zimmet stoğum") };
  SRC_LABEL = { photo: I18N.t("Fotoğraftan"), geocode: I18N.t("Adres servisinden"), manual: I18N.t("Elle girildi"), map: I18N.t("Haritadan"), device: I18N.t("Cihaz konumu"), none: '' };
  REPORT_TYPES = {
    daily: I18N.t("Günlük personel"), weekly: I18N.t("Haftalık yönetim"), monthly: I18N.t("Aylık işletme"),
    late: I18N.t("Gecikme"), customer: I18N.t("Müşteri"), warranty: I18N.t("Garanti")
  };
  WEEKDAYS = [I18N.t("Pazartesi"), I18N.t("Salı"), I18N.t("Çarşamba"), I18N.t("Perşembe"), I18N.t("Cuma"), I18N.t("Cumartesi"), I18N.t("Pazar")];
  TUN_STATUS = { stopped: [I18N.t("Kapalı"), ''], starting: [I18N.t("Başlıyor…"), 'warn'], running: [I18N.t("Açık"), 'ok'], error: [I18N.t("Hata"), 'bad'] };
  AI_LEVEL = { critical: [I18N.t("Kritik"), 'bad'], attention: [I18N.t("Dikkat"), 'warn'], info: [I18N.t("Bilgi"), ''], uncertain: [I18N.t("Belirsiz"), ''] };
  AI_QUALITY = { good: I18N.t("iyi"), limited: I18N.t("sınırlı"), poor: I18N.t("zayıf") };
  TRADE_TABS = {stock: I18N.t("Stok"), moves: I18N.t("Hareketler"), quotes: I18N.t("Teklifler"), receivables: I18N.t("Tahsilat")};
  TRADE_MOVE = {in: I18N.t("Giriş"), out: I18N.t("Çıkış"), transfer: I18N.t("Transfer"), adjust: I18N.t("Düzeltme"), use: I18N.t("İşe kullanım")};
  TRADE_QUOTE = {draft: I18N.t("Taslak"), sent: I18N.t("Gönderildi"), approved: I18N.t("Onaylandı"), rejected: I18N.t("Reddedildi"), expired: I18N.t("Süresi doldu")};
  TRADE_RECEIVABLE = {pending: I18N.t("Bekliyor"), partial: I18N.t("Kısmi"), paid: I18N.t("Ödendi"), overdue: I18N.t("Vadesi geçti")};
  TRADE_METHOD = {cash: I18N.t("Nakit"), transfer: I18N.t("Havale"), card: I18N.t("Kart"), other: I18N.t("Diğer")};
  TRADE_LINE = {material: I18N.t("Malzeme"), labor: I18N.t("İşçilik"), custom: I18N.t("Serbest")};
}

async function boot() {
  await I18N.load();
  localizeLabels();
  applyTheme();
  if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => {});
  try { const h = await api('GET', '/api/health'); S.needsSetup = !!h.needs_setup; } catch {}
  await loadPalettes();
  try {
    if (!await enterWorkspace(false)) return;
    startEvents(); refreshQueueCount(); flushQueue();
  } catch (e) {
    if (e?.status === 401) showLogin();
    else if (e instanceof NetErr) { showLogin(I18N.t("Sunucuya ulaşılamıyor. FotoTakip telefonda çalışıyor mu?")); }
    else showLogin(e.message);
  }
}
boot();
})();

// Klavye WebView boyutunu veya yalnızca görünür alanı küçültebilir.
function fitKeyboard() {
  const view = window.visualViewport;
  const height = view?.height || innerHeight;
  const top = view?.offsetTop || 0;
  document.documentElement.style.setProperty('--visible-height', height + 'px');
  document.documentElement.style.setProperty('--visible-top', top + 'px');
  requestAnimationFrame(() => {
    const el = document.activeElement;
    if (!el?.matches('input:not([type=file]), textarea, select, [contenteditable=true]')) return;
    const rect = el.getBoundingClientRect();
    if (rect.bottom > top + height - 18 || rect.top < top + 64) {
      el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
    }
  });
}
window.visualViewport?.addEventListener('resize', fitKeyboard);
window.addEventListener('resize', fitKeyboard);
document.addEventListener('focusin', fitKeyboard);
fitKeyboard();
