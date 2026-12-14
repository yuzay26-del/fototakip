(async () => {
'use strict';
await I18N.load();

const byId = id => document.getElementById(id);
const ticket = location.hash.slice(1);
const form = byId('approve');
const unavailable = I18N.t("Bu teklif bağlantısı artık kullanılamıyor.");
const decimal = new Intl.NumberFormat(I18N.locale, { maximumFractionDigits: 3 });
const percent = new Intl.NumberFormat(I18N.locale, { style: 'percent', maximumFractionDigits: 2 });
const kinds = { material: I18N.t("Malzeme"), labor: I18N.t("İşçilik"), custom: I18N.t("Serbest") };
const money = I18N.money;

async function request(path, fields) {
  const response = await fetch(path, { method: 'POST', credentials: 'omit', cache: 'no-store',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ticket, ...fields}) });
  const payload = await response.json();
  if (!response.ok) {
    const error = new Error([404, 410].includes(response.status) ? unavailable :
      I18N.error(payload.error, I18N.t("Sunucu yanıtı alınamadı. Tekrar deneyin.")));
    error.unavailable = [404, 410].includes(response.status);
    throw error;
  }
  return payload;
}

function showApproval(approved) {
  byId('approved').hidden = !approved;
  form.hidden = approved;
}

function appendLine(line) {
  const item = document.createElement('li');
  const title = document.createElement('b');
  const detail = document.createElement('small');
  title.textContent = `${line.label} · ${money(line.total)}`;
  detail.textContent = I18N.t("{kind} · {quantity} {unit} × {price} · İndirim {discount} · KDV {vat}", {
    kind: kinds[line.kind], quantity: decimal.format(line.quantity / 1000), unit: line.unit, price: money(line.unit_price),
    discount: percent.format(line.discount_rate / 10000), vat: percent.format(line.vat_rate / 100),
  });
  item.append(title, detail);
  byId('lines').append(item);
}

async function loadQuote() {
  try {
    const data = await request('/api/teklif');
    byId('title').textContent = data.title;
    byId('customer').textContent = data.customer;
    byId('valid-until').textContent = I18N.date(data.valid_until);
    data.lines.forEach(appendLine);
    for (const [field, value] of Object.entries(data.totals)) byId(field).textContent = money(value);
    showApproval(data.approved);
    byId('message').hidden = true;
    byId('details').hidden = false;
  } catch (error) {
    byId('message').textContent = error instanceof TypeError ? I18N.t("Sunucuya ulaşılamadı. Sayfayı yenileyin.") : error.message;
  }
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const submit = form.querySelector('button');
  const message = byId('approval-message');
  if (submit.disabled) return;
  submit.disabled = true;
  message.textContent = '';
  try {
    await request('/api/teklif/onay', {approve: form.elements.consent.checked, name: form.elements.name.value});
    form.reset();
    showApproval(true);
  } catch (error) {
    if (error.unavailable) {
      byId('details').hidden = true;
      byId('message').textContent = unavailable;
      byId('message').hidden = false;
    } else {
      message.textContent = error instanceof TypeError ? I18N.t("Sunucuya ulaşılamadı. Tekrar deneyin.") : error.message;
    }
  } finally { submit.disabled = false; }
});

loadQuote();

})();
