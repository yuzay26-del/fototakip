'use strict';

const ticket = location.hash.slice(1);
const byId = id => document.getElementById(id);
const message = byId('message');

async function loadTracking() {
  if (!ticket) {
    message.textContent = 'Geçerli bir takip bağlantısı açın.';
    return;
  }
  try {
    const response = await fetch('/api/takip', {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ticket })
    });
    const data = await response.json();
    if (!response.ok) {
      message.textContent = data.error.message;
      return;
    }
    byId('title').textContent = data.no + ' · ' + data.title;
    byId('customer').textContent = [...new Set([data.client, data.site].filter(Boolean))].join(' · ');
    byId('status').textContent = data.status;
    byId('due').textContent = data.due
      ? new Date(data.due + 'T00:00:00').toLocaleDateString('tr-TR', { dateStyle: 'long' })
      : 'Belirtilmedi';
    byId('public-note').textContent = data.public_note;
    byId('note').hidden = !data.public_note;
    const gallery = byId('gallery');
    for (const [index, url] of data.photos.entries()) {
      const img = document.createElement('img');
      img.alt = 'İş fotoğrafı ' + (index + 1);
      img.loading = 'lazy';
      img.onerror = () => {
        img.remove();
        gallery.querySelector('.photo-error').hidden = false;
      };
      img.src = url;
      gallery.querySelector('.photos').append(img);
    }
    gallery.hidden = data.photos.length === 0;
    if (data.delivery_url) {
      const link = byId('delivery');
      link.href = data.delivery_url;
      link.onclick = event => {
        event.preventDefault();
        window.print();
      };
      byId('teslim-belgesi').hidden = false;
      link.hidden = false;
    }
    byId('details').hidden = false;
    message.hidden = true;
  } catch {
    message.textContent = 'Takip bilgileri yüklenemedi. Bağlantınızı kontrol edip sayfayı yenileyin.';
  }
}

// Aynı sekmede başka bir bağlantı açılırsa (yalnızca # değişir) sayfayı baştan yükle.
addEventListener('hashchange', () => location.reload());
loadTracking();
