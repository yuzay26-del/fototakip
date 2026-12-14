(async () => {
'use strict';
await I18N.load();

async function verifyDocument() {
  const status = document.getElementById('status');
  const details = document.getElementById('details');
  const ticket = location.hash.slice(1);
  if (!ticket) {
    status.textContent = I18N.t("Belgeyi doğrulamak için QR kodunu okutun.");
    return;
  }
  try {
    const response = await fetch('/api/dogrula', {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ticket})
    });
    const data = await response.json();
    status.textContent = response.ok ? I18N.t(data.status) : I18N.error(data.error, I18N.t("Belge doğrulanamadı."));
    if (!response.ok) return;
    const issued = new Date(data.issued_at).toLocaleString(I18N.locale);
    for (const [label, value] of [[I18N.t("Belge no"), data.number], [I18N.t("İş no"), data.job_no],
      [I18N.t("Başlık"), data.title], [I18N.t("Müşteri"), data.customer], [I18N.t("Düzenlenme tarihi"), issued]]) {
      if (!value) continue;
      const term = document.createElement('dt'), description = document.createElement('dd');
      term.textContent = label;
      description.textContent = value;
      details.append(term, description);
    }
    details.hidden = false;
  } catch {
    status.textContent = I18N.t("Doğrulama sunucusuna ulaşılamadı. Bağlantıyı kontrol edip tekrar deneyin.");
  }
}

addEventListener('hashchange', () => location.reload());
verifyDocument();

})();
