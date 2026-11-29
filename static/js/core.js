// Ядро клієнта: API-клієнт, форматування, UI-компоненти (бейджі, модальні вікна, форми, таблиці, тости).

// ---------------- API ----------------
const TOKEN_KEY = 'fleetpilot_admin_token';
const storage = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* ignore */ } },
  del(k) { try { localStorage.removeItem(k); } catch { /* ignore */ } },
};

export const auth = {
  get token() { return storage.get(TOKEN_KEY); },
  get isAdmin() { return !!storage.get(TOKEN_KEY); },
  login(token) { storage.set(TOKEN_KEY, token); window.dispatchEvent(new Event('auth-changed')); },
  logout() { storage.del(TOKEN_KEY); window.dispatchEvent(new Event('auth-changed')); },
};

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

export async function api(path, { method = 'GET', body, query } = {}) {
  let url = path;
  if (query) {
    const q = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => { if (v !== null && v !== undefined && v !== '') q.set(k, v); });
    const s = q.toString();
    if (s) url += (url.includes('?') ? '&' : '?') + s;
  }
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`;
  const res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && auth.isAdmin) auth.logout();
    const detail = data?.detail;
    throw new ApiError(res.status, typeof detail === 'string' ? detail : 'Помилка запиту');
  }
  return data;
}

// ---------------- Довідники ----------------
export const store = { enums: {}, settings: {}, currency: 'грн' };

export async function loadMeta() {
  const [enums, settings] = await Promise.all([api('/api/meta/enums'), api('/api/settings')]);
  store.enums = enums;
  store.settings = Object.fromEntries(settings.map((s) => [s.key, s.value]));
  store.currency = store.settings.currency || 'грн';
}

export const label = (enumName, value) =>
  (store.enums[enumName] || []).find((o) => o.value === value)?.label ?? value ?? '—';
export const options = (enumName) => store.enums[enumName] || [];

// ---------------- Форматування ----------------
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = new Intl.NumberFormat('uk-UA');
const nf2 = new Intl.NumberFormat('uk-UA', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
export const fmtNum = (n) => (n === null || n === undefined || n === '' ? '—' : nf.format(n));
export const fmtMoney = (n, withCur = true) => (n === null || n === undefined ? '—' : `${nf2.format(Math.round(n * 100) / 100)}${withCur ? ' ' + store.currency : ''}`);
export const fmtKm = (n) => (n === null || n === undefined ? '—' : `${nf.format(n)} км`);
export function fmtDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso.length === 10 ? iso + 'T00:00:00' : iso);
  return d.toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit', year: 'numeric' });
}
export function fmtDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return `${d.toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit' })} ${d.toLocaleTimeString('uk-UA', { hour: '2-digit', minute: '2-digit' })}`;
}
export const isoDate = (d) => {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return z.toISOString().slice(0, 10);
};
export const isoLocal = (d) => {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return z.toISOString().slice(0, 16);
};
export function daysLeft(iso) {
  if (!iso) return null;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  return Math.round((new Date(iso + 'T00:00:00') - today) / 86400000);
}

// ---------------- Бейджі та статуси ----------------
export function badge(text, tone = 'gray', dot = true) {
  return `<span class="badge tone-${tone}">${dot ? '<span class="dot"></span>' : ''}${esc(text)}</span>`;
}

export const TONES = {
  vehicle_status: { available: 'green', on_trip: 'blue', maintenance: 'amber', decommissioned: 'gray' },
  vehicle_condition: { excellent: 'green', good: 'green', fair: 'amber', needs_repair: 'red', out_of_service: 'red' },
  driver_status: { active: 'green', on_leave: 'amber', dismissed: 'gray' },
  trip_status: { planned: 'violet', in_progress: 'blue', completed: 'green', cancelled: 'gray' },
  maintenance_status: { planned: 'violet', in_progress: 'amber', completed: 'green', cancelled: 'gray' },
  severity: { critical: 'red', warning: 'amber', info: 'blue' },
  expense_category: { fuel: 'blue', maintenance: 'green', repair: 'amber', insurance: 'violet', other: 'gray' },
};
export const statusBadge = (enumName, value) => badge(label(enumName, value), TONES[enumName]?.[value] || 'gray');

export function expiryBadge(iso, warnDays = 30) {
  const left = daysLeft(iso);
  if (left === null) return badge('немає даних', 'amber');
  if (left < 0) return badge(`${fmtDate(iso)} · прострочено`, 'red');
  if (left <= warnDays) return badge(`${fmtDate(iso)} · ${left} дн.`, 'amber');
  return `<span class="text-slate-600">${fmtDate(iso)}</span>`;
}

export const ICONS = {
  critical: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>',
  warning: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>',
  info: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
  plus: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  edit: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  trash: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>',
  play: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
  check: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M20 6 9 17l-5-5"/></svg>',
  x: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
  search: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>',
  download: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>',
  refresh: '<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/></svg>',
};

export const severityIcon = (sev) => `<span class="badge tone-${TONES.severity[sev] || 'gray'} !px-1.5" title="${esc(label('severity', sev))}">${ICONS[sev] || ''}</span>`;

// ---------------- Тости ----------------
export function toast(message, tone = 'green') {
  const root = document.getElementById('toast-root');
  const el = document.createElement('div');
  const colors = { green: 'border-emerald-200 bg-emerald-50 text-emerald-800', red: 'border-red-200 bg-red-50 text-red-800', blue: 'border-brand-100 bg-brand-50 text-brand-700' };
  el.className = `fade-in border rounded-xl px-4 py-3 text-sm shadow-card ${colors[tone] || colors.blue}`;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity .3s'; }, 3200);
  setTimeout(() => el.remove(), 3600);
}

// ---------------- Модальні вікна ----------------
export function openModal({ title, body = '', footer = '', size = 'md', onClose } = {}) {
  const root = document.getElementById('modal-root');
  const widths = { sm: 'max-w-md', md: 'max-w-2xl', lg: 'max-w-4xl' };
  const wrap = document.createElement('div');
  wrap.className = 'fixed inset-0 z-[60] flex items-start sm:items-center justify-center p-3 sm:p-6 bg-slate-900/40 overflow-y-auto';
  wrap.innerHTML = `
    <div class="fade-in w-full ${widths[size]} bg-white rounded-2xl shadow-xl border border-slate-200 my-auto">
      <div class="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
        <h2 class="font-semibold text-base flex-1">${esc(title)}</h2>
        <button class="icon-btn" data-close aria-label="Закрити">${ICONS.x}</button>
      </div>
      <div class="modal-body px-5 py-4 max-h-[70vh] overflow-y-auto"></div>
      <div class="modal-footer px-5 py-3 border-t border-slate-100 flex flex-wrap justify-end gap-2 empty:hidden"></div>
    </div>`;
  const bodyEl = wrap.querySelector('.modal-body');
  const footEl = wrap.querySelector('.modal-footer');
  if (typeof body === 'string') bodyEl.innerHTML = body; else bodyEl.appendChild(body);
  if (typeof footer === 'string') footEl.innerHTML = footer; else footEl.appendChild(footer);
  const close = () => { wrap.remove(); document.removeEventListener('keydown', onKey); onClose?.(); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  wrap.addEventListener('mousedown', (e) => { if (e.target === wrap) close(); });
  wrap.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', close));
  root.appendChild(wrap);
  return { el: wrap, body: bodyEl, footer: footEl, close };
}

export function confirmDialog({ title = 'Підтвердження', message, confirmLabel = 'Підтвердити', danger = false, extra = '' }) {
  return new Promise((resolve) => {
    let done = false;
    const m = openModal({
      title, size: 'sm',
      body: `<p class="text-sm text-slate-600">${message}</p>${extra}`,
      footer: `<button class="btn btn-outline" data-close>Скасувати</button>
               <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-ok>${esc(confirmLabel)}</button>`,
      onClose: () => { if (!done) resolve(false); },
    });
    m.el.querySelector('[data-ok]').addEventListener('click', () => {
      done = true;
      const checks = Object.fromEntries([...m.el.querySelectorAll('input[type=checkbox][name]')].map((c) => [c.name, c.checked]));
      m.close();
      resolve(Object.keys(checks).length ? checks : true);
    });
  });
}

// ---------------- Форми ----------------
// Поле: {name, label, type: text|number|date|datetime|select|textarea|checkbox, options, source, required, span, hint, when:{field, in:[]}, step, min, placeholder}
const SOURCES = {
  vehicles: async () => (await api('/api/vehicles')).filter((v) => v.status !== 'decommissioned')
    .map((v) => ({ value: v.id, label: `${v.brand} ${v.model} · ${v.plate_number}`, data: v })),
  vehiclesAll: async () => (await api('/api/vehicles')).map((v) => ({ value: v.id, label: `${v.brand} ${v.model} · ${v.plate_number}`, data: v })),
  drivers: async () => (await api('/api/drivers', { query: { status: 'active' } }))
    .map((d) => ({ value: d.id, label: `${d.full_name} (${d.license_categories})`, data: d })),
};

async function resolveFields(fields) {
  return Promise.all(fields.map(async (f) => {
    if (f.source) return { ...f, options: await SOURCES[f.source]() };
    if (f.enum) return { ...f, options: options(f.enum) };
    return f;
  }));
}

function fieldHtml(f, value) {
  const id = `f_${f.name}`;
  const req = f.required ? 'required' : '';
  const v = value ?? f.default ?? '';
  let control;
  switch (f.type) {
    case 'select':
      control = `<select id="${id}" name="${f.name}" class="select" ${req}>
        ${f.required ? '' : '<option value="">—</option>'}
        ${(f.options || []).map((o) => `<option value="${esc(o.value)}" ${String(o.value) === String(v) ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}
      </select>`;
      break;
    case 'textarea':
      control = `<textarea id="${id}" name="${f.name}" class="textarea" rows="${f.rows || 3}" ${req} placeholder="${esc(f.placeholder || '')}">${esc(v)}</textarea>`;
      break;
    case 'checkbox':
      return `<label class="flex items-center gap-2 text-sm ${f.span === 2 ? 'sm:col-span-2' : ''}" data-field="${f.name}">
        <input type="checkbox" name="${f.name}" ${v ? 'checked' : ''} class="rounded border-slate-300"> ${esc(f.label)}</label>`;
    default: {
      const type = f.type === 'datetime' ? 'datetime-local' : (f.type || 'text');
      const val = f.type === 'datetime' && v ? String(v).slice(0, 16) : v;
      control = `<input id="${id}" name="${f.name}" type="${type}" class="input" value="${esc(val)}" ${req}
        ${f.step ? `step="${f.step}"` : ''} ${f.min !== undefined ? `min="${f.min}"` : ''} ${f.max !== undefined ? `max="${f.max}"` : ''}
        ${f.maxlength ? `maxlength="${f.maxlength}"` : ''} placeholder="${esc(f.placeholder || '')}" ${f.readonly ? 'readonly' : ''}>`;
    }
  }
  return `<div class="${f.span === 2 ? 'sm:col-span-2' : ''}" data-field="${f.name}">
    <label class="label" for="${id}">${esc(f.label)}${f.required ? ' <span class="text-red-500">*</span>' : ''}</label>
    ${control}
    ${f.hint ? `<p class="text-[11px] text-slate-500 mt-1">${esc(f.hint)}</p>` : ''}
  </div>`;
}

export function renderForm(fields, values = {}) {
  return `<form class="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-3" novalidate>
    ${fields.map((f) => fieldHtml(f, values[f.name])).join('')}
    <div class="sm:col-span-2 form-error hidden text-sm rounded-lg border border-red-200 bg-red-50 text-red-700 px-3 py-2"></div>
  </form>`;
}

export function readForm(form, fields) {
  const out = {};
  for (const f of fields) {
    const wrap = form.querySelector(`[data-field="${f.name}"]`);
    if (wrap?.classList.contains('hidden')) continue;
    const el = form.elements[f.name];
    if (!el) continue;
    if (f.type === 'checkbox') { out[f.name] = el.checked; continue; }
    const raw = el.value.trim();
    if (raw === '') { out[f.name] = null; continue; }
    if (f.type === 'number') out[f.name] = Number(raw);
    else if (f.type === 'select' && (f.source || f.numeric)) out[f.name] = Number(raw);
    else out[f.name] = raw;
  }
  return out;
}

function applyWhen(form, fields) {
  const values = Object.fromEntries(fields.map((f) => [f.name, form.elements[f.name]?.value]));
  fields.filter((f) => f.when).forEach((f) => {
    const show = f.when.in.includes(values[f.when.field]);
    form.querySelector(`[data-field="${f.name}"]`)?.classList.toggle('hidden', !show);
  });
}

/** Модальна форма: завантажує довідники, валідує обов'язкові поля, показує помилки API. */
export async function formModal({ title, fields, values = {}, submitLabel = 'Зберегти', size = 'md', onSubmit, onReady, intro = '' }) {
  const resolved = await resolveFields(fields);
  const m = openModal({
    title, size,
    body: `${intro}${renderForm(resolved, values)}`,
    footer: `<button class="btn btn-outline" data-close>Скасувати</button><button class="btn btn-primary" data-submit>${esc(submitLabel)}</button>`,
  });
  const form = m.body.querySelector('form');
  const errBox = form.querySelector('.form-error');
  const btn = m.el.querySelector('[data-submit]');
  applyWhen(form, resolved);
  form.addEventListener('change', () => applyWhen(form, resolved));
  onReady?.(form, resolved);
  const submit = async () => {
    errBox.classList.add('hidden');
    const data = readForm(form, resolved);
    const missing = resolved.filter((f) => f.required && !form.querySelector(`[data-field="${f.name}"]`)?.classList.contains('hidden')
      && (data[f.name] === null || data[f.name] === undefined));
    if (missing.length) {
      errBox.textContent = `Заповніть обов'язкові поля: ${missing.map((f) => f.label).join(', ')}`;
      errBox.classList.remove('hidden');
      return;
    }
    btn.disabled = true;
    try {
      await onSubmit(data, form);
      m.close();
    } catch (e) {
      errBox.textContent = e.message;
      errBox.classList.remove('hidden');
    } finally { btn.disabled = false; }
  };
  btn.addEventListener('click', submit);
  form.addEventListener('submit', (e) => { e.preventDefault(); submit(); });
  return m;
}

// ---------------- Таблиця ----------------
/**
 * DataTable: пошук, сортування, пагінація на клієнті.
 * columns: [{key, label, render(row), sort(row) , cls, num}]
 */
export class DataTable {
  constructor(el, { columns, rows = [], pageSize = 15, search, empty = 'Немає даних', actions, onAction, onRowClick, toolbar = '' }) {
    Object.assign(this, { el, columns, rows, pageSize, search, empty, actions, onAction, onRowClick, toolbar });
    this.page = 1; this.query = ''; this.sortKey = null; this.sortDir = 1;
    this.el.addEventListener('click', (e) => this.handleClick(e));
    this.el.addEventListener('input', (e) => {
      if (e.target.matches('[data-search]')) { this.query = e.target.value.toLowerCase(); this.page = 1; this.renderBody(); }
    });
    this.render();
  }

  setRows(rows) { this.rows = rows; this.page = Math.min(this.page, Math.max(1, Math.ceil(this.filtered().length / this.pageSize))); this.renderBody(); }

  filtered() {
    let rows = this.rows;
    if (this.query && this.search) rows = rows.filter((r) => this.search(r).toLowerCase().includes(this.query));
    if (this.sortKey) {
      const col = this.columns.find((c) => c.key === this.sortKey);
      const get = col.sort || ((r) => r[col.key]);
      rows = [...rows].sort((a, b) => {
        const x = get(a); const y = get(b);
        if (x === y) return 0;
        if (x === null || x === undefined) return 1;
        if (y === null || y === undefined) return -1;
        return (x > y ? 1 : -1) * this.sortDir;
      });
    }
    return rows;
  }

  render() {
    this.el.innerHTML = `
      ${this.search || this.toolbar ? `<div class="flex flex-wrap items-center gap-2 p-3 border-b border-slate-100">
        ${this.search ? `<div class="relative w-full sm:w-72"><span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">${ICONS.search}</span>
          <input data-search class="input !pl-9" placeholder="Пошук…" value="${esc(this.query)}"></div>` : ''}
        <div class="flex flex-wrap items-center gap-2 sm:ml-auto">${this.toolbar}</div></div>` : ''}
      <div class="overflow-x-auto" data-body></div>
      <div class="flex items-center justify-between gap-2 px-4 py-2.5 text-xs text-slate-500 border-t border-slate-100" data-pager></div>`;
    this.renderBody();
  }

  renderBody() {
    const rows = this.filtered();
    const pages = Math.max(1, Math.ceil(rows.length / this.pageSize));
    const slice = rows.slice((this.page - 1) * this.pageSize, this.page * this.pageSize);
    const head = this.columns.map((c) => `<th class="${c.num ? 'num' : ''} ${c.nosort ? '' : 'sortable'}" data-sort="${c.key}">${esc(c.label)}${this.sortKey === c.key ? (this.sortDir > 0 ? ' ↑' : ' ↓') : ''}</th>`).join('');
    const body = slice.length ? slice.map((r) => `<tr data-id="${r.id}" class="${this.onRowClick ? 'clickable' : ''}">
        ${this.columns.map((c) => `<td class="${c.num ? 'num' : ''} ${c.cls || ''}">${c.render ? c.render(r) : esc(r[c.key] ?? '—')}</td>`).join('')}
        ${this.actions ? `<td class="text-right whitespace-nowrap">${this.actions(r)}</td>` : ''}
      </tr>`).join('')
      : `<tr><td colspan="${this.columns.length + (this.actions ? 1 : 0)}" class="text-center text-slate-500 py-10">${esc(this.empty)}</td></tr>`;
    this.el.querySelector('[data-body]').innerHTML = `<table class="tbl"><thead><tr>${head}${this.actions ? '<th></th>' : ''}</tr></thead><tbody>${body}</tbody></table>`;
    this.el.querySelector('[data-pager]').innerHTML = `
      <span>Записів: ${rows.length}</span>
      <div class="flex items-center gap-1 ${pages <= 1 ? 'invisible' : ''}">
        <button class="btn-ghost !py-1" data-page="prev" ${this.page <= 1 ? 'disabled' : ''}>‹</button>
        <span class="px-2">${this.page} / ${pages}</span>
        <button class="btn-ghost !py-1" data-page="next" ${this.page >= pages ? 'disabled' : ''}>›</button>
      </div>`;
  }

  handleClick(e) {
    const th = e.target.closest('th[data-sort]');
    if (th && th.classList.contains('sortable')) {
      const key = th.dataset.sort;
      this.sortDir = this.sortKey === key ? -this.sortDir : 1;
      this.sortKey = key; this.renderBody(); return;
    }
    const pg = e.target.closest('[data-page]');
    if (pg) { this.page += pg.dataset.page === 'next' ? 1 : -1; this.renderBody(); return; }
    const act = e.target.closest('[data-action]');
    const tr = e.target.closest('tr[data-id]');
    if (act && tr) {
      e.stopPropagation();
      const row = this.rows.find((r) => String(r.id) === tr.dataset.id);
      this.onAction?.(act.dataset.action, row);
      return;
    }
    if (tr && this.onRowClick) this.onRowClick(this.rows.find((r) => String(r.id) === tr.dataset.id));
  }
}

export const actionBtn = (action, icon, title, cls = '') => `<button class="icon-btn ${cls}" data-action="${action}" title="${esc(title)}">${ICONS[icon]}</button>`;

export function tabsHtml(items, active, attr = 'data-tab') {
  return `<div class="tabs">${items.map(([v, l, count]) => `<button class="tab ${v === active ? 'active' : ''}" ${attr}="${v}">${esc(l)}${count !== undefined ? ` <span class="text-slate-400 font-normal">${count}</span>` : ''}</button>`).join('')}</div>`;
}

export function kpiCard(labelText, value, hint = '', accent = '') {
  return `<div class="card kpi">
    <div class="k-label flex items-center gap-2">${accent ? `<span class="w-2 h-2 rounded-full" style="background:${accent}"></span>` : ''}${esc(labelText)}</div>
    <div class="k-value">${value}</div>
    ${hint ? `<div class="k-hint">${hint}</div>` : ''}
  </div>`;
}

export const skeleton = (h = 'h-40') => `<div class="skeleton ${h} w-full"></div>`;

export function errorView(e) {
  return `<div class="card card-b text-sm text-red-700 bg-red-50 border-red-200">Не вдалося завантажити дані: ${esc(e.message)}</div>`;
}
