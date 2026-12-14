(async () => {
'use strict';
await I18N.load();

const ticket = location.hash.slice(1);
const byId = id => document.getElementById(id);
const message = byId('message');
const ratingForm = byId('rating-form');
const ratingFields = {service: I18N.t("Hizmet"), staff: I18N.t("Personel"), timeliness: I18N.t("Zamanında teslim"), overall: I18N.t("Genel deneyim")};

async function trackingRequest(path, body) {
  const response = await fetch(path, {
    method: 'POST', credentials: 'omit', cache: 'no-store',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...body, ticket })
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new Error(I18N.error(data?.error, I18N.t("Sunucu yanıtı alınamadı. Tekrar deneyin.")));
  return data;
}

function showRating(rating) {
  for (const [key, title] of Object.entries(ratingFields)) {
    const label = document.createElement('label');
    label.textContent = title;
    const select = document.createElement('select');
    select.name = key;
    select.required = true;
    select.add(new Option(I18N.t("Puan seç (1–5)"), ''));
    for (let score = 1; score <= 5; score++) select.add(new Option(score, score));
    select.value = rating?.[key] ?? '';
    label.append(select);
    byId('rating-fields').append(label);
  }
  byId('rating-comment').value = rating?.comment ?? '';
  if (rating) byId('rating-save').textContent = I18N.t("Puanı güncelle");
  ratingForm.hidden = false;
}

ratingForm.addEventListener('submit', async event => {
  event.preventDefault();
  const data = new FormData(ratingForm);
  const scores = Object.fromEntries(Object.keys(ratingFields).map(key => [key, Number(data.get(key))]));
  const submit = byId('rating-save');
  const status = byId('rating-message');
  submit.disabled = true;
  status.textContent = '';
  try {
    await trackingRequest('/api/takip/puan', {...scores, comment: data.get('comment')});
    status.textContent = I18N.t("Değerlendirmen kaydedildi.");
    submit.textContent = I18N.t("Puanı güncelle");
  } catch (error) {
    status.textContent = error instanceof TypeError ? I18N.t("Bağlantı kurulamadı. Tekrar deneyin.") : error.message;
  } finally {
    submit.disabled = false;
  }
});

function showTrackingFacts(data) {
  byId('title').textContent = data.no + ' · ' + I18N.jobTitle(data.title, data.untitled);
  byId('customer').textContent = [...new Set([data.client, data.site].filter(Boolean))].join(' · ');
  byId('location-name').textContent = data.location_name || '';
  byId('location').hidden = !data.location_name;
  byId('status').textContent = I18N.t(data.status);
  byId('due').textContent = data.due
    ? I18N.date(data.due, { dateStyle: 'long' })
    : I18N.t("Belirtilmedi");
  byId('public-note').textContent = data.public_note;
  byId('note').hidden = !data.public_note;
}

let printing = false;
async function printTrackingDocument(event) {
  event.preventDefault();
  if (printing) return;
  printing = true;
  const status = byId('delivery-message');
  status.textContent = I18N.t("Belge hazırlanıyor…");
  try {
    const data = await trackingRequest('/api/takip/belge');
    showTrackingFacts(data.details);
    const mark = byId('document-mark');
    mark.textContent = I18N.t("Belge no · ") + data.document.number;
    if (data.document.url) {
      const qr = qrcode(0, 'M');
      qr.addData(data.document.url);
      qr.make();
      mark.insertAdjacentHTML('beforeend', qr.createSvgTag(6, 24));
    }
    byId('teslim-belgesi').hidden = false;
    status.textContent = '';
    window.print();
  } catch (error) {
    status.textContent = error instanceof TypeError ? I18N.t("Bağlantı kurulamadı. Tekrar deneyin.") : error.message;
  } finally {
    printing = false;
  }
}

async function loadTracking() {
  if (!ticket) {
    message.textContent = I18N.t("Geçerli bir takip bağlantısı açın.");
    return;
  }
  try {
    const data = await trackingRequest('/api/takip');
    showTrackingFacts(data);
    const gallery = byId('gallery');
    for (const [index, url] of data.photos.entries()) {
      const img = document.createElement('img');
      img.alt = I18N.t("İş fotoğrafı {n}", { n: index + 1 });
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
      link.onclick = printTrackingDocument;
      link.hidden = false;
    }
    byId('details').hidden = false;
    if ('rating' in data) showRating(data.rating);
    message.hidden = true;
  } catch (error) {
    message.textContent = error instanceof TypeError
      ? I18N.t("Takip bilgileri yüklenemedi. Bağlantınızı kontrol edip sayfayı yenileyin.") : error.message;
  }
}

// Aynı sekmede başka bir bağlantı açılırsa (yalnızca # değişir) sayfayı baştan yükle.
addEventListener('hashchange', () => location.reload());
loadTracking();

})();
