// Services on this box (read-only).
async function draw(el, c, compact) {
  const d = await c.api('/status');
  if (!d.services.length) { el.innerHTML = `<p class="muted">${c.esc(c.t('none'))}</p>`; return; }
  if (compact) { el.innerHTML = d.services.map((s) => `<div class="row"><span class="dot ${s.up ? 'ok' : 'bad'}"></span>${c.esc(s.name)}<span class="spacer"></span><span class="muted">${s.uptime == null ? '' : s.uptime + '%'}</span></div>`).join(''); return; }
  el.innerHTML = `<table><tr><th></th><th>Name</th><th>${c.esc(c.t('http'))}</th><th>${c.esc(c.t('unit'))}</th><th class="num">${c.esc(c.t('latency'))}</th><th class="num">${c.esc(c.t('uptime'))}</th><th class="num">${c.esc(c.t('requests_24h'))}</th><th>${c.esc(c.t('models'))}</th></tr>${d.services.map((s) => `<tr><td><span class="dot ${s.up ? 'ok' : 'bad'}"></span></td><td>${c.esc(s.name)}</td><td>${s.http ?? '–'}</td><td>${c.esc(s.unit ?? '–')}</td><td class="num">${c.fmt.ms(s.latency_ms)}</td><td class="num">${s.uptime == null ? '–' : s.uptime + '%'}</td><td class="num">${c.fmt.num(s.requests_24h)}</td><td>${s.models.map((m) => `<span class="chip">${c.esc(m)}</span>`).join('')}</td></tr>`).join('')}</table>`;
}
export default {
  async overview(el, c) { await draw(el, c, true); },
  async render(root, c) { root.innerHTML = '<div class="card" id="s"></div>'; const el = root.querySelector('#s'); await draw(el, c, false); c.every(30000, () => draw(el, c, false).catch(() => {})); },
};
