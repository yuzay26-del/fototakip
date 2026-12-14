(async () => {
'use strict';
await I18N.load();
const ticket = location.hash.slice(1);
history.replaceState(null, '', location.pathname);
const form = document.querySelector('form'), pad = form.querySelector('canvas');
const title = document.querySelector('h1'), note = document.querySelector('p');
const ctx = pad.getContext('2d'), strokes = [];
ctx.lineWidth = 3;
ctx.lineCap = 'round';
let pointer = null;
function point(e) {
  const box = pad.getBoundingClientRect();
  return [Math.max(0, Math.min(799, Math.floor((e.clientX - box.left) * 800 / box.width))),
          Math.max(0, Math.min(239, Math.floor((e.clientY - box.top) * 240 / box.height)))];
}
pad.onpointerdown = e => {
  if (pointer !== null) return;
  pointer = e.pointerId;
  pad.setPointerCapture(pointer);
  strokes.push([point(e)]);
  ctx.beginPath();
  ctx.moveTo(...point(e));
};
pad.onpointermove = e => {
  if (e.pointerId !== pointer) return;
  const xy = point(e);
  strokes[strokes.length - 1].push(xy);
  ctx.lineTo(...xy);
  ctx.stroke();
};
pad.onlostpointercapture = () => { pointer = null; };
form.querySelector('button').onclick = () => {
  strokes.length = 0;
  ctx.clearRect(0, 0, pad.width, pad.height);
};
async function send(body) {
  const response = await fetch('/api/imza', { method: 'POST', credentials: 'omit',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ticket, ...body}) });
  const result = await response.json();
  if (!response.ok) throw new Error(I18N.error(result.error, I18N.t("Sunucu yanıtı alınamadı. Tekrar deneyin.")));
  return result;
}
send({preview: true}).then(data => {
  title.textContent = data.no + ' · ' + I18N.jobTitle(data.title, data.untitled);
  form.hidden = false;
}).catch(e => { title.textContent = I18N.t("İmza isteği açılamadı"); note.textContent = e.message; });
form.onsubmit = async e => {
  e.preventDefault();
  const button = form.querySelector('[type=submit]');
  button.disabled = true;
  try {
    await send({signer: form.querySelector('input').value.trim(), strokes});
    form.hidden = true;
    note.textContent = I18N.t("İmzanız kaydedildi. Bu sayfayı kapatabilirsiniz.");
  } catch (err) { note.textContent = err.message; }
  finally { button.disabled = false; }
};

})();
