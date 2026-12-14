'use strict';

globalThis.I18N = (() => {
  const languages = {
    tr: { name: 'Türkçe', locale: 'tr-TR' },
    en: { name: 'English', locale: 'en-GB' },
    de: { name: 'Deutsch', locale: 'de-DE' },
    nl: { name: 'Nederlands', locale: 'nl-NL' },
  };
  const supported = code => Object.prototype.hasOwnProperty.call(languages, code);
  const date = (value, options = { dateStyle: 'medium' }) =>
    value ? new Date(value + 'T00:00:00').toLocaleDateString(languages[lang].locale, options) : '—';
  const money = cents => (cents / 100).toLocaleString(languages[lang].locale, { style: 'currency', currency: 'TRY' });
  let temporaryPreference;
  const pref = () => {
    if (temporaryPreference !== undefined) return temporaryPreference;
    try { return localStorage.getItem('ft-lang'); } catch { return null; }
  };
  const system = () => {
    for (const tag of navigator.languages?.length ? navigator.languages : [navigator.language]) {
      const code = tag?.toLowerCase().split('-')[0];
      if (supported(code)) return code;
    }
    return 'en';
  };
  const detect = () => {
    const saved = pref();
    return supported(saved) ? saved : system();
  };
  let lang = detect();
  let messages = {};
  let revision = 0;
  const dictionaries = new Map();

  function t(source, vars = {}) {
    const message = Object.prototype.hasOwnProperty.call(messages, source) ? messages[source] : source;
    return String(message ?? '').replace(/\{(\w+)\}/g, (token, key) =>
      Object.prototype.hasOwnProperty.call(vars, key) ? String(vars[key]) : token);
  }

  function jobTitle(title, untitled) {
    if (!untitled) return title;
    const time = title.match(/\b(\d{2}):(\d{2})$/);
    if (!time) return t("Başlıksız iş");
    const local = new Date(2000, 0, 1, Number(time[1]), Number(time[2]));
    return t("Başlıksız iş · {time}", { time: local.toLocaleTimeString(languages[lang].locale,
      { hour: '2-digit', minute: '2-digit' }) });
  }

  function error(detail, fallback) {
    if (!detail?.message) return fallback;
    if (!detail.message_key) return t(detail.message);
    if (lang === 'tr' || !Object.prototype.hasOwnProperty.call(messages, detail.message_key)) return detail.message;
    const labels = detail.message_labels || [];
    const vars = Object.fromEntries(Object.entries(detail.message_vars || {}).map(([key, value]) => {
      if (!Array.isArray(value)) return [key, labels.includes(key) ? t(value) : value];
      return [key, value.map(item => {
        if (!labels.includes(key)) return item;
        const photo = /^(\d+) (önce|süreç|sonra|sorun) fotoğrafı$/.exec(item);
        return photo ? t("{type} fotoğrafı: {n}", { type: t(photo[2]), n: photo[1] }) : t(item);
      }).join(', ')];
    }));
    return t(detail.message_key, vars);
  }

  function localize(root = document) {
    for (const node of root.querySelectorAll('[data-i18n]')) node.textContent = t(node.dataset.i18n);
    for (const node of root.querySelectorAll('[data-i18n-aria]')) node.setAttribute('aria-label', t(node.dataset.i18nAria));
  }

  async function load(code = detect()) {
    if (!supported(code)) code = detect();
    const request = ++revision;
    if (code !== 'tr' && !dictionaries.has(code)) {
      try {
        const response = await fetch('/i18n/' + code + '.json');
        if (response.ok) dictionaries.set(code, await response.json());
      } catch { /* Çevrimdışıyken sözlük yoksa kaynak metin gösterilir. */ }
    }
    if (request !== revision) return false;
    lang = code;
    messages = dictionaries.get(code) || {};
    document.documentElement.lang = lang;
    localize();
    return true;
  }

  async function setLang(code, redraw = () => location.reload()) {
    if (code !== 'auto' && !supported(code)) return;
    try {
      if (code === 'auto') localStorage.removeItem('ft-lang');
      else localStorage.setItem('ft-lang', code);
      temporaryPreference = undefined;
    } catch { temporaryPreference = code === 'auto' ? null : code; }
    if (await load(code === 'auto' ? system() : code)) redraw();
  }

  return {
    detect, system, load, setLang, t, error, date, money, jobTitle,
    get lang() { return lang; },
    get locale() { return languages[lang].locale; },
    get preference() {
      const saved = pref();
      return supported(saved) ? saved : 'auto';
    },
    languages,
  };
})();
