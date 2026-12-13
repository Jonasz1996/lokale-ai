// Services on this box (read-only status) + discovery for admins.
async function draw(el, c, compact) {
  const d = await c.api('/status');
  if (!d.services.length) { el.innerHTML = `<p class="muted">${c.esc(c.t('none'))}</p>`; return d; }
  if (compact) { el.innerHTML = d.services.map((s) => `<div class="row"><span class="dot ${s.up ? 'ok' : 'bad'}"></span>${c.esc(s.name)}<span class="spacer"></span><span class="muted">${s.uptime == null ? '' : s.uptime + '%'}</span></div>`).join(''); return d; }
  el.innerHTML = `<table><tr><th></th><th>Name</th><th>${c.esc(c.t('http'))}</th><th>${c.esc(c.t('unit'))}</th><th class="num">${c.esc(c.t('latency'))}</th><th class="num">${c.esc(c.t('uptime'))}</th><th class="num">${c.esc(c.t('requests_24h'))}</th><th>${c.esc(c.t('models'))}</th></tr>${d.services.map((s) => `<tr><td><span class="dot ${s.up ? 'ok' : 'bad'}"></span></td><td>${c.esc(s.name)}</td><td>${s.http ?? '–'}</td><td>${c.esc(s.unit ?? '–')}</td><td class="num">${c.fmt.ms(s.latency_ms)}</td><td class="num">${s.uptime == null ? '–' : s.uptime + '%'}</td><td class="num">${c.fmt.num(s.requests_24h)}</td><td>${s.models.map((m) => `<span class="chip">${c.esc(m)}</span>`).join('')}</td></tr>`).join('')}</table>`;
  return d;
}

async function detect(box, c, onAdded) {
  box.innerHTML = `<p class="muted">…</p>`;
  const d = await c.api('/detect');
  if (!d.found.length) { box.innerHTML = `<p class="muted">${c.esc(c.t('nothing_found'))}</p>`; return; }
  box.innerHTML = `<h2>${c.esc(c.t('found'))}</h2><table><tr><th></th><th>Name</th><th>${c.esc(c.t('source'))}</th><th>URL</th><th>${c.esc(c.t('unit'))}</th></tr>${d.found.map((f, i) => `<tr><td><input type="checkbox" data-i="${i}" ${f.unknown ? '' : 'checked'}></td><td><input data-n="${i}" value="${c.esc(f.name)}"></td><td>${f.source.map((s) => `<span class="chip">${c.esc(s)}</span>`).join('')}${f.remote ? ` <span class="chip">${c.esc(c.t('remote'))}</span>` : ''}</td><td class="mono">${c.esc(f.url || '–')}</td><td class="mono">${c.esc(f.unit || '–')}</td></tr>`).join('')}</table><p><button class="primary">${c.esc(c.t('add_selected'))}</button></p>`;
  box.querySelector('button.primary').onclick = async () => {
    const services = [];
    box.querySelectorAll('[data-i]').forEach((cb) => {
      if (!cb.checked) return;
      const f = d.found[+cb.dataset.i];
      const name = box.querySelector(`[data-n="${cb.dataset.i}"]`).value.trim() || f.name;
      services.push({ name, url: f.url || '', unit: f.unit || '', client: f.client || '' });
    });
    if (!services.length) return;
    try { await c.api('/add', { body: { services } }); box.innerHTML = ''; onAdded(); } catch (e) { c.toast(c.errText(e)); }
  };
}

export default {
  async overview(el, c) { await draw(el, c, true); },
  async render(root, c) {
    root.innerHTML = `<div class="card" id="s"></div>${c.isAdmin ? `<div class="card"><div class="row"><button id="det">${c.esc(c.t('detect'))}</button><span class="muted">${c.esc(c.t('detect_hint'))}</span></div><div id="found"></div></div>` : ''}`;
    const el = root.querySelector('#s');
    const d = await draw(el, c, false);
    c.every(30000, () => draw(el, c, false).catch(() => {}));
    if (!c.isAdmin) return;
    const box = root.querySelector('#found');
    const run = () => detect(box, c, () => draw(el, c, false)).catch((e) => (box.textContent = c.errText(e)));
    root.querySelector('#det').onclick = run;
    if (!d.services.length) run();
  },
};
