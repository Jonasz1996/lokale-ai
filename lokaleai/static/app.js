// Lokale AI shell: login, navigation, i18n, plugin loader and shared UI helpers.
const $ = (s, r = document) => r.querySelector(s);
const main = $('#main');
const nav = $('#nav');

// ---------------------------------------------------------------- i18n --
const LANGS = ['en', 'nl'];
let lang = localStorage.getItem('lai.lang') || ((navigator.language || 'en').toLowerCase().startsWith('nl') ? 'nl' : 'en');
let dict = {};
async function loadLang() {
  dict = await (await fetch(`/i18n/${lang}.json`)).json();
  document.documentElement.lang = lang;
}
const t = (k, vars) => {
  let s = dict[k] ?? k;
  for (const [a, b] of Object.entries(vars || {})) s = s.replace(`{${a}}`, b);
  return s;
};
const L = (obj) => (obj && (obj[lang] || obj.en)) || '';

// ------------------------------------------------------------- helpers --
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = {
  bytes(n) {
    if (n == null) return '–';
    const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0; n = Number(n);
    while (n >= 1000 && i < u.length - 1) { n /= 1000; i++; }
    return `${n.toFixed(n < 10 && i ? 1 : 0)} ${u[i]}`;
  },
  num(n) { return n == null ? '–' : Number(n).toLocaleString(lang === 'nl' ? 'nl-BE' : 'en-GB'); },
  ms(n) { if (n == null) return '–'; return n < 1000 ? `${Math.round(n)} ms` : n < 60000 ? `${(n / 1000).toFixed(1)} s` : `${(n / 60000).toFixed(1)} min`; },
  time(ts) { if (!ts) return '–'; const d = typeof ts === 'number' ? new Date(ts * 1000) : new Date(ts); return d.toLocaleString(lang === 'nl' ? 'nl-BE' : 'en-GB', { dateStyle: 'short', timeStyle: 'short' }); },
  ago(ts) { if (!ts) return '–'; const s = Math.max(0, Date.now() / 1000 - ts); return s < 90 ? t('just_now') : s < 5400 ? t('min_ago', { n: Math.round(s / 60) }) : s < 172800 ? t('h_ago', { n: Math.round(s / 3600) }) : t('d_ago', { n: Math.round(s / 86400) }); },
};

export class ApiError extends Error { constructor(status, detail) { super(detail); this.status = status; this.detail = detail; } }
async function api(path, opts = {}) {
  const init = { method: opts.method || (opts.body !== undefined || opts.form ? 'POST' : 'GET'), headers: { 'X-LAI': '1' }, credentials: 'same-origin' };
  if (opts.form) init.body = opts.form;
  else if (opts.body !== undefined) { init.body = JSON.stringify(opts.body); init.headers['Content-Type'] = 'application/json'; }
  let res;
  try { res = await fetch(path, init); } catch { throw new ApiError(0, 'network'); }
  let data = null;
  try { data = await res.json(); } catch { /* empty */ }
  if (!res.ok) {
    // Validation errors (422) come as a list: show them as one translated message.
    const detail = (data && (typeof data.detail === 'string' ? data.detail : res.status === 422 ? 'invalid_input' : JSON.stringify(data.detail))) || (res.status === 404 ? 'not_found' : res.statusText);
    if (res.status === 401 && !opts.quiet) { location.hash = '#/login'; }
    throw new ApiError(res.status, detail);
  }
  return data;
}

let toastTimer;
function toast(msg) {
  const el = $('#toast'); el.textContent = msg; el.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (el.hidden = true), 4000);
}
function errText(e) {
  const d = String(e?.detail ?? '');
  const i = d.indexOf(':');
  const code = i < 0 ? d : d.slice(0, i);
  const arg = i < 0 ? '' : d.slice(i + 1).trim();
  if (/^[a-z_0-9]+$/.test(code) && t('err.' + code) !== 'err.' + code) {
    const tpl = t('err.' + code);
    // Codes with a free-form tail (installer output, an error from Ollama): translated text, then the tail.
    return tpl.includes('{key}') ? t('err.' + code, { key: arg }) : arg ? `${tpl}: ${arg}` : tpl;
  }
  return d || String(e);
}

function confirmTyped(message, expected) {
  return new Promise((resolve) => {
    const d = document.createElement('dialog');
    d.innerHTML = `<p>${esc(message)}</p><p><code>${esc(expected)}</code></p><input class="mono" autocomplete="off"><div class="row"><span class="spacer"></span><button data-x="no">${esc(t('cancel'))}</button><button class="danger" data-x="yes" disabled>${esc(t('confirm'))}</button></div>`;
    document.body.append(d);
    const inp = $('input', d); const yes = $('[data-x=yes]', d);
    inp.addEventListener('input', () => (yes.disabled = inp.value.trim() !== expected));
    d.addEventListener('click', (ev) => { const x = ev.target.dataset.x; if (x) { d.close(); d.remove(); resolve(x === 'yes'); } });
    d.addEventListener('cancel', () => { d.remove(); resolve(false); });
    d.showModal(); inp.focus();
  });
}

// ---------------------------------------------------------------- chart --
const COLORS = ['#1f6feb', '#e36209', '#1a7f37', '#8250df', '#cf222e', '#0598bc', '#bf8700', '#d63384', '#57606a', '#2da44e'];
export function color(i) { return COLORS[i % COLORS.length]; }
function chart(el, series, opts = {}) {
  // series: {name: [[ts, avg, max], ...]}
  const names = Object.keys(series);
  const W = 800, H = 220, P = { l: 46, r: 10, t: 10, b: 24 };
  if (!names.length || names.every((n) => !series[n].length)) { el.innerHTML = `<p class="muted">${esc(t('no_data'))}</p>`; return; }
  let x0 = Infinity, x1 = -Infinity, y1 = opts.max ?? 0;
  for (const n of names) for (const [x, , m] of series[n]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); if (opts.max == null) y1 = Math.max(y1, m); }
  if (opts.since) x0 = opts.since; if (opts.until) x1 = opts.until;
  if (x1 <= x0) x1 = x0 + 1; if (y1 <= 0) y1 = 1;
  const X = (x) => P.l + ((x - x0) / (x1 - x0)) * (W - P.l - P.r);
  const Y = (y) => H - P.b - (y / y1) * (H - P.t - P.b);
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"><g class="grid">`;
  for (let i = 0; i <= 4; i++) { const y = (y1 * i) / 4; svg += `<line x1="${P.l}" x2="${W - P.r}" y1="${Y(y)}" y2="${Y(y)}"/><text x="${P.l - 6}" y="${Y(y) + 4}" text-anchor="end">${esc(opts.yfmt ? opts.yfmt(y) : +y.toFixed(1))}</text>`; }
  for (let i = 0; i <= 4; i++) { const x = x0 + ((x1 - x0) * i) / 4; svg += `<text x="${X(x)}" y="${H - 6}" text-anchor="${i === 0 ? 'start' : i === 4 ? 'end' : 'middle'}">${esc(new Date(x * 1000).toLocaleString(lang === 'nl' ? 'nl-BE' : 'en-GB', (x1 - x0) > 172800 ? { day: '2-digit', month: '2-digit' } : { hour: '2-digit', minute: '2-digit' }))}</text>`; }
  svg += '</g>';
  names.forEach((n, i) => {
    const pts = series[n].map(([x, a]) => `${X(x).toFixed(1)},${Y(a).toFixed(1)}`).join(' ');
    svg += `<polyline fill="none" stroke="${color(i)}" stroke-width="2" vector-effect="non-scaling-stroke" points="${pts}"><title>${esc(n)}</title></polyline>`;
    // Dots (zero-length round lines keep their shape with preserveAspectRatio=none) for sparse series.
    if (series[n].length <= 40) svg += series[n].map(([x, a]) => `<line x1="${X(x).toFixed(1)}" x2="${X(x).toFixed(1)}" y1="${Y(a).toFixed(1)}" y2="${Y(a).toFixed(1)}" stroke="${color(i)}" stroke-width="6" stroke-linecap="round" vector-effect="non-scaling-stroke"><title>${esc(n)}: ${esc(+a.toFixed(2))}</title></line>`).join('');
  });
  svg += '</svg>';
  const leg = names.map((n, i) => `<span><i data-c="${i}"></i>${esc(opts.label ? opts.label(n) : n)}</span>`).join('');
  el.innerHTML = svg + `<div class="legend">${leg}</div>`;
  el.querySelectorAll('.legend i').forEach((i) => (i.style.background = color(+i.dataset.c)));
}

function rangePicker(el, value, onChange) {
  const opts = [[1, '1h'], [6, '6h'], [24, '24h'], [168, '7d'], [720, '30d']];
  el.innerHTML = `<span class="seg">${opts.map(([h, l]) => `<button data-h="${h}" class="${h === value ? 'on' : ''}">${l}</button>`).join('')}</span>`;
  el.addEventListener('click', (e) => { const h = +e.target.dataset.h; if (!h) return; el.querySelectorAll('button').forEach((b) => b.classList.toggle('on', +b.dataset.h === h)); onChange(h); });
}

// -------------------------------------------------------------- state --
const state = { user: null, plugins: [], modules: {}, timers: [], authStatus: null };
function every(ms, fn) { state.timers.push(setInterval(fn, ms)); }
function clearTimers() { state.timers.forEach(clearInterval); state.timers = []; }

function pluginCtx(p) {
  const pt = (k, vars) => { let s = (p.i18n?.[lang] || p.i18n?.en || {})[k] ?? t(k); for (const [a, b] of Object.entries(vars || {})) s = s.replace(`{${a}}`, b); return s; };
  return { api: (path, o) => api(`/api/p/${p.id}${path}`, o), rawApi: api, t: pt, lang, esc, fmt, chart, color, rangePicker, toast, every, confirmTyped, errText, isAdmin: state.user?.role === 'admin', plugin: p };
}

async function loadModule(p) {
  if (!state.modules[p.id]) state.modules[p.id] = (await import(p.ui)).default;
  return state.modules[p.id];
}

// ---------------------------------------------------------------- nav --
function renderNav(active) {
  if (!state.user) { nav.hidden = true; return; }
  nav.hidden = false;
  const items = [['#/', t('overview')], ...state.plugins.filter((p) => p.enabled).map((p) => [`#/p/${p.id}`, L(p.name)])];
  const admin = state.user.role === 'admin' ? [['#/admin', t('admin')]] : [];
  nav.innerHTML = `<div class="brand">Lokale AI</div>${items.map(([h, l]) => `<a href="${h}" class="${active === h ? 'active' : ''}">${esc(l)}</a>`).join('')}<div class="sep"></div>${[...admin, ['#/account', t('account')], ['#/about', t('about')]].map(([h, l]) => `<a href="${h}" class="${active === h ? 'active' : ''}">${esc(l)}</a>`).join('')}<div class="foot"><span>${esc(state.user.username)}</span><span class="spacer"></span><select id="lang">${LANGS.map((l) => `<option ${l === lang ? 'selected' : ''}>${l}</option>`).join('')}</select><button id="logout">${esc(t('logout'))}</button></div>`;
  $('#lang', nav).onchange = async (e) => { lang = e.target.value; localStorage.setItem('lai.lang', lang); await loadLang(); route(); };
  $('#logout', nav).onclick = async () => { await api('/api/auth/logout', { body: {} }); state.user = null; location.hash = '#/login'; };
}

// -------------------------------------------------------------- pages --
// Language choice before login (default follows the browser language).
function langSwitch() {
  const card = $('.card.login', main); if (!card) return;
  card.insertAdjacentHTML('beforeend', `<p class="muted lang-switch">${LANGS.map((l) => (l === lang ? `<strong>${l.toUpperCase()}</strong>` : `<a href="#" data-lang="${l}">${l.toUpperCase()}</a>`)).join(' · ')}</p>`);
  card.querySelectorAll('[data-lang]').forEach((a) => (a.onclick = async (e) => { e.preventDefault(); lang = a.dataset.lang; localStorage.setItem('lai.lang', lang); await loadLang(); loginPage(); }));
}

function loginPage() {
  const s = state.authStatus;
  const qs = new URLSearchParams(location.hash.split('?')[1] || '');
  if (s.needs_setup) {
    main.innerHTML = `<div class="card login"><h1>${esc(t('setup_title'))}</h1><p class="muted">${esc(t('setup_text'))}</p><form><label>${esc(t('username'))}</label><input name="u" required autocomplete="username"><label>${esc(t('password'))}</label><input name="p" type="password" minlength="10" required autocomplete="new-password"><p><button class="primary">${esc(t('create_admin'))}</button></p><div class="err"></div></form></div>`;
    langSwitch();
    $('form', main).onsubmit = async (e) => { e.preventDefault(); try { await api('/api/auth/setup', { body: { username: e.target.u.value, password: e.target.p.value } }); await start(); } catch (err) { $('.err', main).textContent = errText(err); } };
    return;
  }
  if (s.mfa_pending) {
    main.innerHTML = `<div class="card login"><h1>${esc(t('mfa_title'))}</h1><form><label>${esc(t('mfa_code'))}</label><input name="c" inputmode="numeric" autocomplete="one-time-code" required autofocus><p><button class="primary">${esc(t('verify'))}</button></p><div class="err"></div></form></div>`;
    langSwitch();
    $('form', main).onsubmit = async (e) => { e.preventDefault(); try { await api('/api/auth/mfa', { body: { code: e.target.c.value }, quiet: true }); await start(); } catch (err) { $('.err', main).textContent = errText(err); } };
    return;
  }
  const sso = s.oidc.enabled ? `<p><a class="btn" href="/api/auth/oidc/start">${esc(t('login_with', { name: s.oidc.label }))}</a></p>` : '';
  main.innerHTML = `<div class="card login"><h1>Lokale AI</h1><form><label>${esc(t('username'))}</label><input name="u" required autocomplete="username" autofocus><label>${esc(t('password'))}</label><input name="p" type="password" required autocomplete="current-password"><p><button class="primary">${esc(t('login'))}</button></p><div class="err">${qs.get('error') ? esc(t('err.' + qs.get('error'))) : ''}</div></form>${sso}</div>`;
  langSwitch();
  $('form', main).onsubmit = async (e) => {
    e.preventDefault();
    try { await api('/api/auth/login', { body: { username: e.target.u.value, password: e.target.p.value }, quiet: true }); await start(); } catch (err) { $('.err', main).textContent = errText(err); }
  };
}

async function overviewPage() {
  main.innerHTML = `<h1>${esc(t('overview'))}</h1><div class="grid" id="ov"></div>`;
  const grid = $('#ov', main);
  for (const p of state.plugins.filter((x) => x.enabled)) {
    const mod = await loadModule(p).catch(() => null);
    if (!mod?.overview) continue;
    const card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = `<h2><a href="#/p/${esc(p.id)}">${esc(L(p.name))}</a></h2><div></div>`;
    grid.append(card);
    mod.overview(card.lastElementChild, pluginCtx(p)).catch((e) => (card.lastElementChild.textContent = errText(e)));
  }
}

async function pluginPage(id) {
  const p = state.plugins.find((x) => x.id === id && x.enabled);
  if (!p) { main.innerHTML = `<p>${esc(t('not_found'))}</p>`; return; }
  main.innerHTML = `<h1>${esc(L(p.name))}</h1><p class="muted">${esc(L(p.description))}</p><div id="pl"></div>`;
  const mod = await loadModule(p);
  await mod.render($('#pl', main), pluginCtx(p));
}

async function accountPage() {
  const u = state.user; const s = state.authStatus;
  main.innerHTML = `<h1>${esc(t('account'))}</h1>
  <div class="card"><h2>${esc(t('mfa_title'))}</h2><p>${u.totp_enabled ? `<span class="dot ok"></span>${esc(t('mfa_on'))}` : `<span class="dot warn"></span>${esc(t('mfa_off'))}`}</p><div id="totp"></div></div>
  <div class="card"><h2>${esc(t('password'))}</h2><form id="pw" class="row"><input name="c" type="password" placeholder="${esc(t('current_password'))}" autocomplete="current-password" required><input name="n" type="password" minlength="10" placeholder="${esc(t('new_password'))}" autocomplete="new-password" required><button>${esc(t('save'))}</button></form></div>
  ${s.oidc.enabled ? `<div class="card"><h2>${esc(s.oidc.label)}</h2><p class="muted">${esc(t('oidc_text'))}</p>${u.oidc_linked ? `<p><span class="dot ok"></span>${esc(t('oidc_linked'))} <button id="unlink">${esc(t('unlink'))}</button></p>` : `<a class="btn" href="/api/auth/oidc/start?link=1">${esc(t('oidc_link'))}</a>`}</div>` : ''}`;
  if (!u.totp_enabled) {
    const box = $('#totp', main);
    box.innerHTML = `<button class="primary">${esc(t('mfa_setup'))}</button>`;
    box.firstElementChild.onclick = async () => {
      const r = await api('/api/auth/totp/begin', { body: {} });
      box.innerHTML = `<p>${esc(t('mfa_scan'))}</p><p><code>${esc(r.secret)}</code></p><p class="mono muted">${esc(r.uri)}</p><form class="row"><input name="c" inputmode="numeric" placeholder="123456" required><button class="primary">${esc(t('verify'))}</button></form><div class="err"></div>`;
      $('form', box).onsubmit = async (e) => { e.preventDefault(); try { await api('/api/auth/totp/confirm', { body: { code: e.target.c.value } }); toast(t('mfa_on')); await start(); } catch (err) { $('.err', box).textContent = errText(err); } };
    };
  }
  $('#pw', main).onsubmit = async (e) => { e.preventDefault(); try { await api('/api/auth/password', { body: { current: e.target.c.value, new: e.target.n.value } }); toast(t('saved')); e.target.reset(); } catch (err) { toast(errText(err)); } };
  const un = $('#unlink', main); if (un) un.onclick = async () => { await api('/api/auth/oidc/unlink', { body: {} }); await start(); };
}

async function adminPage() {
  main.innerHTML = `<h1>${esc(t('admin'))}</h1><div class="card"><h2>${esc(t('plugins'))}</h2><div id="pls"></div><div id="inst"></div></div><div class="card"><h2>${esc(t('users'))}</h2><div id="users"></div></div><div class="card"><h2>${esc(t('audit'))}</h2><div id="audit"></div></div>`;
  // Admin changes need MFA: say so up front instead of failing silently on each call.
  if (!state.user?.totp_enabled) main.insertAdjacentHTML('afterbegin', `<p class="card warn">${esc(t('err.mfa_setup_required'))} <a href="#/account">${esc(t('account'))}</a></p>`);
  let data;
  try { data = await api('/api/plugins'); } catch (e) { main.innerHTML = `<p class="err">${esc(errText(e))}</p>`; return; }
  const pls = $('#pls', main);
  for (const p of data.plugins) {
    const div = document.createElement('div');
    div.className = 'card';
    div.innerHTML = `<div class="row"><strong>${esc(L(p.name))}</strong><span class="chip">${esc(p.version)}</span>${p.builtin ? '' : `<span class="chip">${esc(t('external'))}</span>`}<span class="spacer"></span><label class="row"><input type="checkbox" ${p.enabled ? 'checked' : ''}> ${esc(t('enabled'))}</label></div><p class="muted">${esc(L(p.description))}</p><form></form>`;
    $('input[type=checkbox]', div).onchange = async (e) => { try { await api(`/api/plugins/${p.id}/enabled`, { body: { enabled: e.target.checked } }); await start(false); toast(t('saved')); } catch (err) { toast(errText(err)); e.target.checked = !e.target.checked; } };
    const form = $('form', div);
    if (p.settings_schema.length) {
      form.innerHTML = p.settings_schema.map((f) => {
        const v = p.config[f.key];
        if (f.type === 'bool') return `<label class="row"><input type="checkbox" name="${esc(f.key)}" ${v ? 'checked' : ''}> ${esc(L(f.label))}</label>`;
        if (f.type === 'json' || f.type === 'textarea') return `<label>${esc(L(f.label))}</label><textarea name="${esc(f.key)}">${esc(f.type === 'json' ? JSON.stringify(v, null, 2) : v)}</textarea>`;
        return `<label>${esc(L(f.label))}</label><input name="${esc(f.key)}" type="${f.type === 'number' ? 'number' : 'text'}" value="${esc(v)}">`;
      }).join('') + `<p><button>${esc(t('save'))}</button></p>`;
      form.onsubmit = async (e) => {
        e.preventDefault();
        const body = {};
        try {
          for (const f of p.settings_schema) {
            const el = form.elements[f.key];
            body[f.key] = f.type === 'bool' ? el.checked : f.type === 'json' ? JSON.parse(el.value || 'null') : f.type === 'number' ? Number(el.value) : el.value;
          }
          await api(`/api/plugins/${p.id}/config`, { body }); toast(t('saved'));
        } catch (err) { toast(err instanceof SyntaxError ? t('err.bad_json') : errText(err)); }
      };
    }
    pls.append(div);
  }
  const inst = $('#inst', main);
  if (data.external_allowed) {
    inst.innerHTML = `<h2>${esc(t('install_plugin'))}</h2><form class="row"><input type="file" name="f" accept=".zip" required><button>${esc(t('install'))}</button></form><p class="muted">${esc(t('install_hint'))}</p><button id="restart">${esc(t('restart'))}</button>`;
    $('form', inst).onsubmit = async (e) => { e.preventDefault(); const fd = new FormData(); fd.append('file', e.target.f.files[0]); try { const r = await api('/api/plugins/install', { form: fd }); toast(t('installed', { id: r.id })); } catch (err) { toast(errText(err)); } };
    $('#restart', inst).onclick = async () => { await api('/api/restart', { body: {} }); toast(t('restarting')); setTimeout(() => location.reload(), 4000); };
  } else inst.innerHTML = `<p class="muted">${esc(t('external_off'))}</p>`;

  const ub = $('#users', main);
  const drawUsers = async () => {
    const users = await api('/api/users');
    ub.innerHTML = `<table><tr><th>${esc(t('username'))}</th><th>${esc(t('role'))}</th><th>MFA</th><th>SSO</th><th></th></tr>${users.map((u) => `<tr><td>${esc(u.username)}</td><td>${esc(t('role_' + u.role))}</td><td>${u.totp_enabled ? '✓' : '–'}</td><td>${u.linked ? '✓' : '–'}</td><td><button class="danger" data-del="${u.id}">${esc(t('delete'))}</button></td></tr>`).join('')}</table>
    <form class="row"><input name="u" placeholder="${esc(t('username'))}" required><input name="p" type="password" minlength="10" placeholder="${esc(t('password'))}" required autocomplete="new-password"><select name="r"><option value="viewer">${esc(t('role_viewer'))}</option><option value="admin">${esc(t('role_admin'))}</option></select><button>${esc(t('add'))}</button></form>`;
    ub.querySelectorAll('[data-del]').forEach((b) => (b.onclick = async () => { try { await api(`/api/users/${b.dataset.del}`, { method: 'DELETE' }); drawUsers(); } catch (err) { toast(errText(err)); } }));
    $('form', ub).onsubmit = async (e) => { e.preventDefault(); try { await api('/api/users', { body: { username: e.target.u.value, password: e.target.p.value, role: e.target.r.value } }); drawUsers(); } catch (err) { toast(errText(err)); } };
  };
  drawUsers().catch((e) => (ub.textContent = errText(e)));
  const rows = await api('/api/audit?limit=100').catch(() => []);
  $('#audit', main).innerHTML = `<table><tr><th>${esc(t('when'))}</th><th>${esc(t('who'))}</th><th>${esc(t('action'))}</th><th></th></tr>${rows.map((r) => `<tr><td>${esc(fmt.time(r.ts))}</td><td>${esc(r.username || '')}</td><td title="${esc(r.action)}">${esc(auditText(r.action))}</td><td class="mono">${esc(r.detail || '')}</td></tr>`).join('')}</table>`;
}

function auditText(action) {
  const k = 'audit.' + action;
  return t(k) !== k ? t(k) : action;
}

async function aboutPage() {
  const a = await api('/api/about');
  const cf = a.managed_by === 'clusterforge';
  main.innerHTML = `<h1>${esc(t('about'))}</h1><div class="card"><div class="stats"><div class="stat"><div class="v">${esc(a.version)}</div><div class="l">${esc(t('version'))}</div></div><div class="stat"><div class="v">${esc(a.latest || '–')}</div><div class="l">${esc(t('latest'))}</div></div><div class="stat"><div class="v">${esc(fmt.ms(a.uptime_s * 1000))}</div><div class="l">${esc(t('uptime'))}</div></div></div>
  <div id="upd"></div></div>
  <div class="card"><p>${esc(t('about_text'))}</p><p class="muted">${esc(t('license'))}</p>${a.bmc_url ? `<p><a class="btn" href="${esc(a.bmc_url)}" target="_blank" rel="noopener">☕ ${esc(t('bmc'))}</a></p>` : ''}</div>`;
  const upd = $('#upd', main);
  if (cf) upd.innerHTML = `<p><span class="dot warn"></span>${esc(t('cf_managed'))}</p><ol class="muted"><li>${esc(t('cf_step1'))}</li><li>${esc(t('cf_step2'))}</li><li>${esc(t('cf_step3'))}</li></ol>`;
  else if (!a.update_repo) upd.innerHTML = `<p class="muted">${esc(t('no_update_repo'))}</p>`;
  else if (a.update_pending) upd.innerHTML = `<p>${esc(t('update_pending'))}</p>`;
  else if (a.update_available) {
    upd.innerHTML = `<p><span class="dot warn"></span>${esc(t('update_available', { v: a.latest }))}</p>${state.user.role === 'admin' ? `<button class="primary">${esc(t('update_now'))}</button>` : ''}`;
    const b = $('button', upd); if (b) b.onclick = async () => { try { await api('/api/about/update', { body: {} }); toast(t('update_pending')); aboutPage(); } catch (e) { toast(errText(e)); } };
  } else upd.innerHTML = `<p><span class="dot ok"></span>${esc(t('up_to_date'))}</p>`;
}

// -------------------------------------------------------------- router --
async function route() {
  clearTimers();
  const h = location.hash.split('?')[0] || '#/';
  if (!state.user) { renderNav(); loginPage(); return; }
  const active = h.startsWith('#/p/') || ['#/admin', '#/account', '#/about'].includes(h) ? h : '#/';
  renderNav(active);
  try {
    if (h.startsWith('#/p/')) await pluginPage(h.slice(4));
    else if (h === '#/admin') await adminPage();
    else if (h === '#/account') await accountPage();
    else if (h === '#/about') await aboutPage();
    else await overviewPage();
  } catch (e) {
    if (e instanceof ApiError && e.detail === 'mfa_setup_required') { main.insertAdjacentHTML('afterbegin', `<p class="card">${esc(t('err.mfa_setup_required'))} <a href="#/account">${esc(t('account'))}</a></p>`); return; }
    main.insertAdjacentHTML('beforeend', `<p class="err">${esc(errText(e))}</p>`);
  }
}

async function start(navigate = true) {
  state.authStatus = await api('/api/auth/status', { quiet: true });
  state.user = state.authStatus.user;
  if (state.user) {
    state.plugins = (await api('/api/plugins')).plugins;
    if (navigate && location.hash.startsWith('#/login')) location.hash = '#/';
  }
  await route();
}

window.addEventListener('hashchange', route);
await loadLang();
start().catch((e) => (main.textContent = String(e)));
