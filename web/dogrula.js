'use strict';

async function verifyDocument() {
  const status = document.getElementById('status');
  const details = document.getElementById('details');
  const ticket = location.hash.slice(1);
  if (!ticket) {
    status.textContent = 'Belgeyi doğrulamak için QR kodunu okutun.';
    return;
  }
  try {
    const response = await fetch('/api/dogrula', {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ticket})
    });
    const data = await response.json();
    status.textContent = response.ok ? data.status : data.error?.message || 'Belge doğrulanamadı.';
    if (!response.ok) return;
    const issued = new Date(data.issued_at).toLocaleString('tr-TR');
    for (const [label, value] of [['Belge no', data.number], ['İş no', data.job_no],
      ['Başlık', data.title], ['Müşteri', data.customer], ['Düzenlenme tarihi', issued]]) {
      if (!value) continue;
      const term = document.createElement('dt'), description = document.createElement('dd');
      term.textContent = label;
      description.textContent = value;
      details.append(term, description);
    }
    details.hidden = false;
  } catch {
    status.textContent = 'Doğrulama sunucusuna ulaşılamadı. Bağlantıyı kontrol edip tekrar deneyin.';
  }
}

addEventListener('hashchange', () => location.reload());
verifyDocument();
