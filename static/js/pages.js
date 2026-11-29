// Клієнтська частина (диспетчер автопарку): огляд, авто, водії, поїздки, ТО, витрати, сповіщення, звіти.
import {
  DataTable, ICONS, actionBtn, api, auth, badge, confirmDialog, daysLeft, errorView, esc, expiryBadge, fmtDate,
  fmtDateTime, fmtKm, fmtMoney, fmtNum, formModal, isoDate, kpiCard, label, openModal, options, severityIcon,
  skeleton, statusBadge, store, tabsHtml, toast,
} from './core.js';
import { CATEGORY_COLOR, PALETTE, STATUS_COLOR, chartCard, renderChart } from './charts.js';
import {
  expenseCreateFields, maintenanceCompleteFields, maintenanceCreateFields, refreshBell, startMileageAutofill,
  tripCompleteFields, tripCreateFields,
} from './entities.js';

const S = () => store.settings;
const done = async (msg, rerender) => { toast(msg); refreshBell(); await rerender?.(); };

// =============== ОГЛЯД ===============
export async function dashboardPage(view) {
  view.innerHTML = `<div class="grid grid-cols-2 lg:grid-cols-4 gap-4">${skeleton('h-24').repeat(4)}</div>`;
  const d = await api('/api/dashboard');
  const k = d.kpi;
  const ns = d.notification_summary;
  view.innerHTML = `
    <div class="fade-in space-y-5">
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        ${kpiCard('Автомобілів у парку', fmtNum(k.vehicles_total), `${k.vehicles_available} вільних · ${k.vehicles_on_trip} у рейсі · ${k.vehicles_maintenance} на ТО`)}
        ${kpiCard('Поїздок цього місяця', fmtNum(k.trips_month), `${fmtKm(k.km_month)} пробігу`)}
        ${kpiCard('Витрати цього місяця', fmtMoney(k.expenses_month), k.km_month ? `${fmtMoney(k.expenses_month / k.km_month)} / км` : '')}
        ${kpiCard('Активні сповіщення', fmtNum(ns.total), `<span class="text-red-700">${ns.critical} критичних</span> · ${ns.warning} попереджень`)}
      </div>
      <div class="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div class="card xl:col-span-2"><div class="card-h"><h3>Витрати за останні 6 місяців</h3><a href="#/reports/costs" class="ml-auto btn-ghost text-xs">Детальний звіт →</a></div>
          <div class="card-b"><div class="chart-box"><canvas id="ch-exp"></canvas></div></div></div>
        <div class="card"><div class="card-h"><h3>Стан автопарку</h3></div>
          <div class="card-b space-y-3">
            ${d.fleet_status.map((s) => {
              const pct = k.vehicles_total ? Math.round((s.count / Math.max(1, d.fleet_status.reduce((a, b) => a + b.count, 0))) * 100) : 0;
              return `<div><div class="flex items-center justify-between text-sm mb-1"><span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm" style="background:${STATUS_COLOR[s.status]}"></span>${esc(s.label)}</span>
                <span class="font-medium tabular-nums">${s.count}</span></div>
                <div class="progress"><span style="width:${pct}%;background:${STATUS_COLOR[s.status]}"></span></div></div>`;
            }).join('')}
            <div class="pt-3 mt-1 border-t border-slate-100"><div class="text-xs text-slate-500 mb-2">Поїздки за 14 днів</div><div class="h-24"><canvas id="ch-trips"></canvas></div></div>
          </div></div>
      </div>
      <div class="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div class="card xl:col-span-2"><div class="card-h"><h3>Зараз у дорозі та найближчі виїзди</h3><a href="#/trips" class="ml-auto btn-ghost text-xs">Усі поїздки →</a></div>
          <div class="overflow-x-auto"><table class="tbl"><thead><tr><th>Автомобіль</th><th>Водій</th><th>Маршрут</th><th>Виїзд</th><th>Статус</th></tr></thead><tbody>
          ${d.active_trips.length ? d.active_trips.map((t) => `<tr><td>${esc(t.vehicle_name)}</td><td>${esc(t.driver_name)}</td><td>${esc(t.route)}</td><td class="whitespace-nowrap">${fmtDateTime(t.departure_at)}</td><td>${statusBadge('trip_status', t.status)}</td></tr>`).join('')
            : '<tr><td colspan="5" class="text-center text-slate-500 py-8">Активних поїздок немає</td></tr>'}
          </tbody></table></div></div>
        <div class="card"><div class="card-h"><h3>Потребує уваги</h3><a href="#/notifications" class="ml-auto btn-ghost text-xs">Усі →</a></div>
          <ul class="divide-y divide-slate-100">
            ${d.notifications.length ? d.notifications.map((n) => `<li class="px-4 py-3 flex gap-3">${severityIcon(n.severity)}
              <div class="min-w-0"><div class="text-sm font-medium truncate">${esc(n.title)}</div><div class="text-xs text-slate-500">${esc(n.message)}</div></div></li>`).join('')
              : '<li class="px-4 py-8 text-center text-sm text-slate-500">Усе гаразд — сповіщень немає</li>'}
          </ul></div>
      </div>
      <div class="card"><div class="card-h"><h3>Заплановане обслуговування</h3><a href="#/maintenance" class="ml-auto btn-ghost text-xs">Планування ТО →</a></div>
        <div class="overflow-x-auto"><table class="tbl"><thead><tr><th>Дата</th><th>Автомобіль</th><th>Вид робіт</th><th>Опис</th><th>Статус</th></tr></thead><tbody>
        ${d.upcoming_maintenance.length ? d.upcoming_maintenance.map((m) => `<tr><td class="whitespace-nowrap">${fmtDate(m.scheduled_date)}</td><td>${esc(m.vehicle_name)}</td><td>${esc(label('maintenance_type', m.maintenance_type))}</td><td class="text-slate-500">${esc(m.description || '')}</td><td>${statusBadge('maintenance_status', m.status)}</td></tr>`).join('')
          : '<tr><td colspan="5" class="text-center text-slate-500 py-8">Немає запланованих робіт</td></tr>'}
        </tbody></table></div></div>
    </div>`;
  renderChart(view.querySelector('#ch-exp'), { type: 'bar', labels: d.expenses_chart.labels, datasets: d.expenses_chart.datasets,
    options: { stacked: true, unit: ` ${store.currency}` } });
  renderChart(view.querySelector('#ch-trips'), { type: 'bar', labels: d.trips_chart.labels,
    datasets: [{ label: 'Поїздки', data: d.trips_chart.data }], options: {} });
}

// =============== АВТОМОБІЛІ ===============
export async function vehiclesPage(view) {
  let filter = { q: '', status: '' };
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="flex flex-wrap items-center gap-3">
      <div class="relative w-full sm:w-72"><span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">${ICONS.search}</span>
        <input id="v-q" class="input !pl-9" placeholder="Марка, модель, VIN, номер…"></div>
      <div id="v-tabs"></div>
      ${auth.isAdmin ? `<a href="#/admin/vehicles" class="btn btn-primary sm:ml-auto">${ICONS.plus} Зареєструвати авто</a>` : ''}
    </div>
    <div id="v-grid" class="grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-3 gap-4">${skeleton('h-48').repeat(3)}</div></div>`;
  const all = await api('/api/vehicles');
  const grid = view.querySelector('#v-grid');
  const draw = () => {
    const counts = Object.fromEntries(options('vehicle_status').map((o) => [o.value, all.filter((v) => v.status === o.value).length]));
    view.querySelector('#v-tabs').innerHTML = tabsHtml([['', 'Усі', all.length], ...options('vehicle_status').map((o) => [o.value, o.label, counts[o.value]])], filter.status);
    const q = filter.q.toLowerCase();
    const rows = all.filter((v) => (!filter.status || v.status === filter.status)
      && (!q || `${v.brand} ${v.model} ${v.vin} ${v.plate_number}`.toLowerCase().includes(q)));
    grid.innerHTML = rows.length ? rows.map(vehicleCard).join('') : '<div class="card card-b text-center text-slate-500 md:col-span-2 2xl:col-span-3">Нічого не знайдено</div>';
  };
  draw();
  view.querySelector('#v-q').addEventListener('input', (e) => { filter.q = e.target.value; draw(); });
  view.querySelector('#v-tabs').addEventListener('click', (e) => { const t = e.target.closest('[data-tab]'); if (t) { filter.status = t.dataset.tab; draw(); } });
  grid.addEventListener('click', (e) => { const c = e.target.closest('[data-vehicle]'); if (c) vehicleDetails(Number(c.dataset.vehicle)); });
}

function serviceProgress(v) {
  const interval = S().service_interval_km || 10000;
  const pct = Math.min(100, Math.round((v.km_since_service / interval) * 100));
  const color = pct >= 100 ? '#dc2626' : pct >= 90 ? '#eda100' : '#1baf7a';
  const left = interval - v.km_since_service;
  return `<div><div class="flex justify-between text-xs text-slate-500 mb-1"><span>До планового ТО</span>
    <span class="${left <= 0 ? 'text-red-700 font-medium' : ''}">${left > 0 ? fmtKm(left) : `прострочено на ${fmtKm(-left)}`}</span></div>
    <div class="progress"><span style="width:${pct}%;background:${color}"></span></div></div>`;
}

function vehicleCard(v) {
  return `<button data-vehicle="${v.id}" class="card text-left p-4 hover:border-brand-200 hover:shadow-md transition group">
    <div class="flex items-start gap-3">
      <div class="w-11 h-11 rounded-xl bg-slate-100 grid place-items-center text-slate-500 group-hover:bg-brand-50 group-hover:text-brand-600 shrink-0">
        <svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 17h14M6 17V10l2-5h8l2 5v7M6 12h12"/><circle cx="8" cy="17" r="2"/><circle cx="16" cy="17" r="2"/></svg>
      </div>
      <div class="min-w-0 flex-1">
        <div class="font-semibold truncate">${esc(v.brand)} ${esc(v.model)}</div>
        <div class="text-xs text-slate-500 mt-0.5"><span class="font-mono bg-slate-100 rounded px-1.5 py-0.5 text-slate-700">${esc(v.plate_number)}</span> · ${v.year} · ${esc(label('vehicle_type', v.vehicle_type))}</div>
      </div>
      ${statusBadge('vehicle_status', v.status)}
    </div>
    <div class="grid grid-cols-2 gap-3 mt-4 text-sm">
      <div><div class="text-xs text-slate-500">Пробіг</div><div class="font-medium tabular-nums">${fmtKm(v.mileage)}</div></div>
      <div><div class="text-xs text-slate-500">Технічний стан</div><div>${statusBadge('vehicle_condition', v.condition)}</div></div>
      <div><div class="text-xs text-slate-500">Страховка до</div><div>${expiryBadge(v.insurance_expiry, S().insurance_warning_days)}</div></div>
      <div><div class="text-xs text-slate-500">Техогляд до</div><div>${expiryBadge(v.inspection_expiry, S().inspection_warning_days)}</div></div>
    </div>
    <div class="mt-4">${serviceProgress(v)}</div>
    <div class="mt-3 text-[11px] text-slate-400 font-mono truncate">VIN ${esc(v.vin)}</div>
  </button>`;
}

export async function vehicleDetails(id) {
  const m = openModal({ title: 'Автомобіль', size: 'lg', body: skeleton('h-64') });
  try {
    const h = await api(`/api/vehicles/${id}/history`);
    const v = h.vehicle;
    const totals = h.expense_totals;
    const total = Object.values(totals).reduce((a, b) => a + b, 0);
    m.el.querySelector('h2').textContent = `${v.brand} ${v.model} · ${v.plate_number}`;
    m.body.innerHTML = `
      <div class="space-y-5">
        <div class="flex flex-wrap gap-2">${statusBadge('vehicle_status', v.status)} ${statusBadge('vehicle_condition', v.condition)} ${badge(label('fuel_type', v.fuel_type), 'gray', false)}</div>
        <dl class="grid grid-cols-2 sm:grid-cols-4 gap-x-4 gap-y-3 text-sm">
          ${[['VIN', `<span class="font-mono text-xs">${esc(v.vin)}</span>`], ['Рік випуску', v.year], ['Пробіг', fmtKm(v.mileage)], ['Колір', esc(v.color || '—')],
             ['Норма витрати', v.fuel_consumption ? `${v.fuel_consumption} л/100 км` : '—'], ['Останнє ТО', `${fmtDate(v.last_service_date)} · ${fmtKm(v.last_service_mileage)}`],
             ['Страховка до', expiryBadge(v.insurance_expiry, S().insurance_warning_days)], ['Техогляд до', expiryBadge(v.inspection_expiry, S().inspection_warning_days)]]
             .map(([a, b]) => `<div><dt class="text-xs text-slate-500">${a}</dt><dd class="mt-0.5">${b}</dd></div>`).join('')}
        </dl>
        ${serviceProgress(v)}
        <div>
          <h4 class="text-sm font-semibold mb-2">Витрати на утримання (за весь час): ${fmtMoney(total)}</h4>
          <div class="flex h-2.5 rounded-full overflow-hidden gap-0.5 bg-slate-100">${Object.entries(totals).map(([c, s]) => `<span title="${esc(label('expense_category', c))}: ${fmtMoney(s)}" style="width:${(s / (total || 1)) * 100}%;background:${CATEGORY_COLOR[c]}"></span>`).join('')}</div>
          <div class="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-slate-600">${Object.entries(totals).map(([c, s]) => `<span class="flex items-center gap-1.5"><span class="w-2 h-2 rounded-sm" style="background:${CATEGORY_COLOR[c]}"></span>${esc(label('expense_category', c))}: ${fmtMoney(s)}</span>`).join('')}</div>
        </div>
        <div class="grid md:grid-cols-2 gap-4">
          <div><h4 class="text-sm font-semibold mb-2">Останні поїздки</h4>
            <div class="border border-slate-200 rounded-xl overflow-hidden"><table class="tbl"><tbody>
            ${h.trips.slice(0, 8).map((t) => `<tr><td class="whitespace-nowrap">${fmtDateTime(t.departure_at)}</td><td>${esc(t.route_to)}<div class="text-xs text-slate-500">${esc(t.driver_name)}</div></td><td class="num">${t.distance !== null ? fmtKm(t.distance) : statusBadge('trip_status', t.status)}</td></tr>`).join('') || '<tr><td class="text-slate-500 text-center py-6">Немає</td></tr>'}
            </tbody></table></div></div>
          <div><h4 class="text-sm font-semibold mb-2">Обслуговування</h4>
            <div class="border border-slate-200 rounded-xl overflow-hidden"><table class="tbl"><tbody>
            ${h.maintenance.slice(0, 8).map((x) => `<tr><td class="whitespace-nowrap">${fmtDate(x.completed_date || x.scheduled_date)}</td><td>${esc(label('maintenance_type', x.maintenance_type))}<div class="text-xs text-slate-500 truncate max-w-[14rem]">${esc(x.description || '')}</div></td><td class="num">${x.status === 'completed' ? fmtMoney(x.cost) : statusBadge('maintenance_status', x.status)}</td></tr>`).join('') || '<tr><td class="text-slate-500 text-center py-6">Немає</td></tr>'}
            </tbody></table></div></div>
        </div>
        ${v.notes ? `<p class="text-sm text-slate-600 bg-slate-50 rounded-lg p-3">${esc(v.notes)}</p>` : ''}
      </div>`;
  } catch (e) { m.body.innerHTML = errorView(e); }
}

// =============== ВОДІЇ ===============
export async function driversPage(view) {
  view.innerHTML = `<div class="fade-in space-y-4"><div class="grid grid-cols-2 lg:grid-cols-4 gap-4" id="d-kpi"></div><div class="card" id="d-table">${skeleton()}</div></div>`;
  const drivers = await api('/api/drivers');
  const active = drivers.filter((d) => d.status === 'active');
  const medSoon = drivers.filter((d) => d.status !== 'dismissed' && (daysLeft(d.medical_valid_until) ?? -1) <= S().medical_warning_days).length;
  const licSoon = drivers.filter((d) => d.status !== 'dismissed' && daysLeft(d.license_expiry) <= S().license_warning_days).length;
  const avgExp = active.length ? (active.reduce((a, d) => a + d.experience_years, 0) / active.length).toFixed(1) : 0;
  view.querySelector('#d-kpi').innerHTML = kpiCard('Водіїв у базі', drivers.length, `${active.length} працюють`)
    + kpiCard('Середній стаж', `${avgExp} р.`, 'серед активних')
    + kpiCard('Медогляд спливає / сплив', medSoon, `протягом ${S().medical_warning_days} дн.`)
    + kpiCard('Посвідчення спливає', licSoon, `протягом ${S().license_warning_days} дн.`);
  new DataTable(view.querySelector('#d-table'), {
    rows: drivers, pageSize: 20,
    search: (d) => `${d.full_name} ${d.license_number} ${d.phone}`,
    toolbar: auth.isAdmin ? `<a href="#/admin/drivers" class="btn btn-primary btn-sm">${ICONS.plus} Додати водія</a>` : '',
    onRowClick: (d) => driverDetails(d.id),
    columns: [
      { key: 'full_name', label: 'Водій', render: (d) => `<div class="font-medium">${esc(d.full_name)}</div><div class="text-xs text-slate-500">${esc(d.phone || '')}</div>` },
      { key: 'license_number', label: 'Посвідчення', render: (d) => `<span class="font-mono text-xs">${esc(d.license_number)}</span><div class="text-xs text-slate-500">кат. ${esc(d.license_categories)}</div>` },
      { key: 'license_expiry', label: 'Дійсне до', render: (d) => expiryBadge(d.license_expiry, S().license_warning_days) },
      { key: 'experience_years', label: 'Стаж', num: true, render: (d) => `${d.experience_years} р.` },
      { key: 'medical_valid_until', label: 'Медогляд до', render: (d) => expiryBadge(d.medical_valid_until, S().medical_warning_days) },
      { key: 'status', label: 'Статус', render: (d) => statusBadge('driver_status', d.status) },
    ],
  });
}

async function driverDetails(id) {
  const m = openModal({ title: 'Водій', size: 'lg', body: skeleton('h-48') });
  try {
    const s = await api(`/api/drivers/${id}/stats`);
    const d = s.driver;
    m.el.querySelector('h2').textContent = d.full_name;
    m.body.innerHTML = `<div class="space-y-5">
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">${kpiCard('Поїздок', s.trips_total)}${kpiCard('Пробіг', fmtKm(s.km_total))}${kpiCard('Стаж', `${d.experience_years} р.`)}${kpiCard('Категорії', esc(d.license_categories))}</div>
      <dl class="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
        ${[['Телефон', esc(d.phone || '—')], ['E-mail', esc(d.email || '—')], ['Статус', statusBadge('driver_status', d.status)],
           ['Посвідчення', `<span class="font-mono text-xs">${esc(d.license_number)}</span>`], ['Дійсне до', expiryBadge(d.license_expiry, S().license_warning_days)],
           ['Стаж з', fmtDate(d.driving_since)], ['Медогляд пройдено', fmtDate(d.medical_check_date)], ['Медогляд дійсний до', expiryBadge(d.medical_valid_until, S().medical_warning_days)]]
           .map(([a, b]) => `<div><dt class="text-xs text-slate-500">${a}</dt><dd class="mt-0.5">${b}</dd></div>`).join('')}
      </dl>
      <div><h4 class="text-sm font-semibold mb-2">Останні поїздки</h4><div class="border border-slate-200 rounded-xl overflow-x-auto"><table class="tbl"><thead><tr><th>Виїзд</th><th>Автомобіль</th><th>Маршрут</th><th class="num">Км</th><th>Статус</th></tr></thead><tbody>
        ${s.trips.map((t) => `<tr><td class="whitespace-nowrap">${fmtDateTime(t.departure_at)}</td><td>${esc(t.vehicle_name)}</td><td>${esc(t.route)}</td><td class="num">${fmtNum(t.distance)}</td><td>${statusBadge('trip_status', t.status)}</td></tr>`).join('') || '<tr><td colspan="5" class="text-center text-slate-500 py-6">Немає поїздок</td></tr>'}
      </tbody></table></div></div></div>`;
  } catch (e) { m.body.innerHTML = errorView(e); }
}

// =============== ПОЇЗДКИ ===============
export async function tripsPage(view) {
  let status = 'active';
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="flex flex-wrap items-center gap-3"><div id="t-tabs"></div>
      <button id="t-new" class="btn btn-primary sm:ml-auto">${ICONS.plus} Оформити виїзд</button></div>
    <div class="card" id="t-table">${skeleton()}</div></div>`;
  let trips = [];
  const table = new DataTable(view.querySelector('#t-table'), {
    rows: [], pageSize: 20,
    search: (t) => `${t.vehicle_name} ${t.driver_name} ${t.route} ${t.purpose || ''}`,
    columns: [
      { key: 'departure_at', label: 'Виїзд', render: (t) => `<span class="whitespace-nowrap">${fmtDateTime(t.departure_at)}</span>` },
      { key: 'return_at', label: 'Повернення', render: (t) => `<span class="whitespace-nowrap text-slate-600">${fmtDateTime(t.return_at)}</span>` },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'driver_name', label: 'Водій' },
      { key: 'route', label: 'Маршрут', render: (t) => `${esc(t.route)}${t.purpose ? `<div class="text-xs text-slate-500">${esc(t.purpose)}</div>` : ''}` },
      { key: 'distance', label: 'Км', num: true, render: (t) => fmtNum(t.distance) },
      { key: 'status', label: 'Статус', render: (t) => statusBadge('trip_status', t.status) },
    ],
    actions: (t) => ({
      planned: `<button class="btn btn-outline btn-sm" data-action="start">${ICONS.play} Виїзд</button>${actionBtn('cancel', 'x', 'Скасувати')}`,
      in_progress: `<button class="btn btn-primary btn-sm" data-action="complete">${ICONS.check} Повернення</button>${actionBtn('cancel', 'x', 'Скасувати')}`,
    }[t.status] || ''),
    onAction: async (action, t) => {
      try {
        if (action === 'start') { await api(`/api/trips/${t.id}/start`, { method: 'POST' }); await done('Поїздку розпочато', load); }
        if (action === 'cancel' && await confirmDialog({ title: 'Скасувати поїздку?', message: `${esc(t.vehicle_name)}, ${esc(t.route)}`, confirmLabel: 'Скасувати поїздку', danger: true })) {
          await api(`/api/trips/${t.id}/cancel`, { method: 'POST' }); await done('Поїздку скасовано', load);
        }
        if (action === 'complete') {
          await formModal({ title: `Завершення поїздки #${t.id}`, fields: tripCompleteFields(t), submitLabel: 'Завершити',
            intro: `<p class="text-sm text-slate-600 mb-4">${esc(t.vehicle_name)} · ${esc(t.driver_name)} · ${esc(t.route)}</p>`,
            onSubmit: async (data) => { await api(`/api/trips/${t.id}/complete`, { method: 'POST', body: data }); await done('Поїздку завершено, пробіг оновлено', load); } });
        }
      } catch (e) { toast(e.message, 'red'); }
    },
  });
  const draw = () => {
    const groups = { active: (t) => ['planned', 'in_progress'].includes(t.status), completed: (t) => t.status === 'completed', cancelled: (t) => t.status === 'cancelled', all: () => true };
    view.querySelector('#t-tabs').innerHTML = tabsHtml([['active', 'Активні', trips.filter(groups.active).length], ['completed', 'Завершені', trips.filter(groups.completed).length],
      ['cancelled', 'Скасовані', trips.filter(groups.cancelled).length], ['all', 'Усі', trips.length]], status);
    table.setRows(trips.filter(groups[status]));
  };
  const load = async () => { trips = await api('/api/trips'); draw(); };
  view.querySelector('#t-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) { status = b.dataset.tab; draw(); } });
  view.querySelector('#t-new').addEventListener('click', () => formModal({
    title: 'Оформлення виїзду', fields: tripCreateFields(), submitLabel: 'Створити поїздку', onReady: startMileageAutofill,
    onSubmit: async (data) => { await api('/api/trips', { method: 'POST', body: data }); status = 'active'; await done('Поїздку заплановано', load); },
  }).catch((e) => toast(e.message, 'red')));
  await load();
}

// =============== ТЕХНІЧНЕ ОБСЛУГОВУВАННЯ ===============
export async function maintenancePage(view) {
  let status = 'open';
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4" id="m-kpi"></div>
    <div class="flex flex-wrap items-center gap-3"><div id="m-tabs"></div>
      <button id="m-new" class="btn btn-primary sm:ml-auto">${ICONS.plus} Запланувати ТО</button></div>
    <div class="card" id="m-table">${skeleton()}</div>
    <div class="card"><div class="card-h"><h3>Прогноз ТО за пробігом</h3><span class="text-xs text-slate-500">інтервал ${fmtKm(S().service_interval_km)}</span></div><div id="m-forecast" class="overflow-x-auto"></div></div></div>`;
  let items = [];
  const table = new DataTable(view.querySelector('#m-table'), {
    rows: [], pageSize: 15,
    search: (m) => `${m.vehicle_name} ${m.description || ''} ${m.service_provider || ''}`,
    columns: [
      { key: 'scheduled_date', label: 'Дата', render: (m) => {
        const left = daysLeft(m.scheduled_date);
        const late = m.status === 'planned' && left < 0;
        return `<span class="whitespace-nowrap ${late ? 'text-red-700 font-medium' : ''}">${fmtDate(m.completed_date || m.scheduled_date)}</span>${late ? '<div class="text-xs text-red-700">прострочено</div>' : ''}`;
      } },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'maintenance_type', label: 'Вид робіт', render: (m) => esc(label('maintenance_type', m.maintenance_type)) },
      { key: 'description', label: 'Опис', render: (m) => `<span class="text-slate-600">${esc(m.description || '—')}</span><div class="text-xs text-slate-400">${esc(m.service_provider || '')}</div>` },
      { key: 'cost', label: 'Вартість', num: true, render: (m) => (m.cost ? fmtMoney(m.cost) : '—') },
      { key: 'status', label: 'Статус', render: (m) => statusBadge('maintenance_status', m.status) },
    ],
    actions: (m) => ({
      planned: `<button class="btn btn-outline btn-sm" data-action="start">${ICONS.play} Почати</button>${actionBtn('complete', 'check', 'Виконано')}${actionBtn('cancel', 'x', 'Скасувати')}`,
      in_progress: `<button class="btn btn-primary btn-sm" data-action="complete">${ICONS.check} Завершити</button>${actionBtn('cancel', 'x', 'Скасувати')}`,
    }[m.status] || ''),
    onAction: async (action, m) => {
      try {
        if (action === 'start') { await api(`/api/maintenance/${m.id}/start`, { method: 'POST' }); await done('Авто передано на обслуговування', load); }
        if (action === 'cancel' && await confirmDialog({ title: 'Скасувати ТО?', message: `${esc(m.vehicle_name)} · ${esc(label('maintenance_type', m.maintenance_type))}`, confirmLabel: 'Скасувати ТО', danger: true })) {
          await api(`/api/maintenance/${m.id}/cancel`, { method: 'POST' }); await done('ТО скасовано', load);
        }
        if (action === 'complete') {
          await formModal({ title: 'Завершення обслуговування', fields: maintenanceCompleteFields(m), submitLabel: 'Завершити ТО',
            intro: `<p class="text-sm text-slate-600 mb-4">${esc(m.vehicle_name)} · ${esc(label('maintenance_type', m.maintenance_type))}</p>`,
            onSubmit: async (data) => { await api(`/api/maintenance/${m.id}/complete`, { method: 'POST', body: data }); await done('ТО виконано, витрату зафіксовано', load); } });
        }
      } catch (e) { toast(e.message, 'red'); }
    },
  });
  const draw = (vehicles) => {
    const open = items.filter((m) => ['planned', 'in_progress'].includes(m.status));
    const overdue = open.filter((m) => m.status === 'planned' && daysLeft(m.scheduled_date) < 0).length;
    const yearAgo = isoDate(new Date(Date.now() - 365 * 86400000));
    const costYear = items.filter((m) => m.status === 'completed' && m.completed_date >= yearAgo).reduce((a, m) => a + m.cost, 0);
    view.querySelector('#m-kpi').innerHTML = kpiCard('Заплановано', open.filter((m) => m.status === 'planned').length, overdue ? `<span class="text-red-700">${overdue} прострочено</span>` : 'без прострочень')
      + kpiCard('Виконується зараз', open.filter((m) => m.status === 'in_progress').length)
      + kpiCard('Виконано за рік', items.filter((m) => m.status === 'completed' && m.completed_date >= yearAgo).length)
      + kpiCard('Вартість робіт за рік', fmtMoney(costYear));
    view.querySelector('#m-tabs').innerHTML = tabsHtml([['open', 'Відкриті', open.length], ['completed', 'Виконані'], ['cancelled', 'Скасовані'], ['all', 'Усі']], status);
    const f = { open: (m) => ['planned', 'in_progress'].includes(m.status), completed: (m) => m.status === 'completed', cancelled: (m) => m.status === 'cancelled', all: () => true };
    table.setRows(items.filter(f[status]));
    if (vehicles) {
      const interval = S().service_interval_km;
      const rows = vehicles.filter((v) => v.status !== 'decommissioned').sort((a, b) => b.km_since_service - a.km_since_service);
      view.querySelector('#m-forecast').innerHTML = `<table class="tbl"><thead><tr><th>Автомобіль</th><th class="num">Пробіг</th><th>Останнє ТО</th><th class="w-1/3">Використано інтервалу</th><th class="num">Залишок</th></tr></thead><tbody>
        ${rows.map((v) => { const pct = Math.min(100, Math.round((v.km_since_service / interval) * 100)); const left = interval - v.km_since_service;
          const color = pct >= 100 ? '#dc2626' : pct >= 90 ? '#eda100' : '#1baf7a';
          return `<tr><td>${esc(v.display_name)}</td><td class="num">${fmtKm(v.mileage)}</td><td class="whitespace-nowrap">${fmtDate(v.last_service_date)}</td>
          <td><div class="flex items-center gap-2"><div class="progress flex-1"><span style="width:${pct}%;background:${color}"></span></div><span class="text-xs tabular-nums w-9 text-right">${pct}%</span></div></td>
          <td class="num ${left <= 0 ? 'text-red-700 font-medium' : ''}">${left > 0 ? fmtKm(left) : '−' + fmtKm(-left)}</td></tr>`; }).join('')}
      </tbody></table>`;
    }
  };
  const load = async () => { const [m, v] = await Promise.all([api('/api/maintenance'), api('/api/vehicles')]); items = m; draw(v); };
  view.querySelector('#m-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) { status = b.dataset.tab; draw(); } });
  view.querySelector('#m-new').addEventListener('click', () => formModal({
    title: 'Планування технічного обслуговування', fields: maintenanceCreateFields(), submitLabel: 'Запланувати',
    onSubmit: async (data) => { await api('/api/maintenance', { method: 'POST', body: data }); status = 'open'; await done('ТО заплановано', load); },
  }).catch((e) => toast(e.message, 'red')));
  await load();
}

// =============== ВИТРАТИ ===============
export async function expensesPage(view) {
  const today = new Date();
  const filter = { category: '', vehicle_id: '', date_from: isoDate(new Date(today.getFullYear(), today.getMonth() - 2, 1)), date_to: isoDate(today) };
  const vehicles = await api('/api/vehicles');
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="card card-b flex flex-wrap items-end gap-3">
      <div><label class="label">Період з</label><input type="date" class="input" data-f="date_from" value="${filter.date_from}"></div>
      <div><label class="label">по</label><input type="date" class="input" data-f="date_to" value="${filter.date_to}"></div>
      <div class="min-w-[14rem]"><label class="label">Автомобіль</label><select class="select" data-f="vehicle_id"><option value="">Усі автомобілі</option>
        ${vehicles.map((v) => `<option value="${v.id}">${esc(v.display_name)}</option>`).join('')}</select></div>
      <div><label class="label">Категорія</label><select class="select" data-f="category"><option value="">Усі</option>
        ${options('expense_category').map((o) => `<option value="${o.value}">${esc(o.label)}</option>`).join('')}</select></div>
      <button id="e-new" class="btn btn-primary sm:ml-auto">${ICONS.plus} Додати витрату</button>
    </div>
    <div id="e-sum" class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4"></div>
    <div class="card" id="e-table">${skeleton()}</div></div>`;
  const table = new DataTable(view.querySelector('#e-table'), {
    rows: [], pageSize: 20,
    search: (e) => `${e.vehicle_name} ${e.description || ''} ${e.provider || ''} ${e.policy_number || ''}`,
    columns: [
      { key: 'expense_date', label: 'Дата', render: (e) => `<span class="whitespace-nowrap">${fmtDate(e.expense_date)}</span>` },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'category', label: 'Категорія', render: (e) => statusBadge('expense_category', e.category) },
      { key: 'description', label: 'Опис', render: (e) => `${esc(e.description || '—')}<div class="text-xs text-slate-500">${esc(e.provider || '')}${e.liters ? ` · ${e.liters} л × ${fmtMoney(e.price_per_liter, false)}` : ''}${e.valid_until ? ` · до ${fmtDate(e.valid_until)}` : ''}</div>` },
      { key: 'amount', label: 'Сума', num: true, render: (e) => `<span class="font-medium">${fmtMoney(e.amount)}</span>` },
    ],
  });
  const load = async () => {
    const rows = await api('/api/expenses', { query: filter });
    table.setRows(rows);
    const total = rows.reduce((a, e) => a + e.amount, 0);
    const by = Object.fromEntries(options('expense_category').map((o) => [o.value, 0]));
    rows.forEach((e) => { by[e.category] += e.amount; });
    view.querySelector('#e-sum').innerHTML = kpiCard('Разом за період', fmtMoney(total), `${rows.length} операцій`)
      + options('expense_category').map((o) => kpiCard(o.label, fmtMoney(by[o.value]), total ? `${Math.round((by[o.value] / total) * 100)}%` : '', CATEGORY_COLOR[o.value])).join('');
  };
  view.querySelectorAll('[data-f]').forEach((el) => el.addEventListener('change', () => { filter[el.dataset.f] = el.value; load(); }));
  view.querySelector('#e-new').addEventListener('click', () => formModal({
    title: 'Нова витрата', fields: expenseCreateFields(), submitLabel: 'Додати',
    onSubmit: async (data) => { await api('/api/expenses', { method: 'POST', body: data }); await done('Витрату збережено', load); },
  }).catch((e) => toast(e.message, 'red')));
  await load();
}

// =============== СПОВІЩЕННЯ ===============
export async function notificationsPage(view) {
  let sev = '';
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="flex flex-wrap items-center gap-3"><div id="n-tabs"></div>
      <div class="sm:ml-auto flex gap-2"><button id="n-refresh" class="btn btn-outline">${ICONS.refresh} Перевірити зараз</button>
      <button id="n-read" class="btn btn-outline">${ICONS.check} Позначити всі прочитаними</button></div></div>
    <div id="n-list" class="space-y-2">${skeleton('h-20').repeat(3)}</div></div>`;
  let items = [];
  const kindLink = (n) => ({ vehicle: '#/vehicles', driver: '#/drivers', maintenance: '#/maintenance' }[n.entity_type] || '#/');
  const draw = () => {
    const c = (s) => items.filter((n) => !s || n.severity === s).length;
    view.querySelector('#n-tabs').innerHTML = tabsHtml([['', 'Усі', c()], ['critical', 'Критичні', c('critical')], ['warning', 'Попередження', c('warning')], ['info', 'Інформація', c('info')]], sev);
    const rows = items.filter((n) => !sev || n.severity === sev);
    view.querySelector('#n-list').innerHTML = rows.length ? rows.map((n) => `
      <div class="card p-4 flex gap-3 items-start ${n.is_read ? 'opacity-60' : ''}" data-id="${n.id}">
        ${severityIcon(n.severity)}
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2"><span class="font-medium text-sm">${esc(n.title)}</span>${badge(label('notification_kind', n.kind), 'gray', false)}${badge(label('severity', n.severity), { critical: 'red', warning: 'amber', info: 'blue' }[n.severity])}</div>
          <p class="text-sm text-slate-600 mt-1">${esc(n.message)}</p>
          <div class="text-xs text-slate-400 mt-1">${n.due_date ? `Термін: ${fmtDate(n.due_date)} · ` : ''}оновлено ${fmtDateTime(n.updated_at)}</div>
        </div>
        <div class="flex gap-1 shrink-0"><a href="${kindLink(n)}" class="btn-ghost text-xs">Перейти</a>
          <button class="btn-ghost text-xs" data-toggle="${n.id}">${n.is_read ? 'Непрочитане' : 'Прочитано'}</button></div>
      </div>`).join('') : '<div class="card card-b text-center text-slate-500 py-12">Сповіщень немає — автопарк у порядку</div>';
  };
  const load = async () => { items = await api('/api/notifications'); draw(); refreshBell(); };
  view.querySelector('#n-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) { sev = b.dataset.tab; draw(); } });
  view.querySelector('#n-list').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-toggle]'); if (!b) return;
    const n = items.find((x) => String(x.id) === b.dataset.toggle);
    await api(`/api/notifications/${n.id}`, { method: 'PATCH', body: { is_read: !n.is_read } });
    await load();
  });
  view.querySelector('#n-refresh').addEventListener('click', async () => { const r = await api('/api/notifications/refresh', { method: 'POST' }); toast(`Перевірено: активних сповіщень — ${r.active}`, 'blue'); await load(); });
  view.querySelector('#n-read').addEventListener('click', async () => { await api('/api/notifications/read-all', { method: 'POST' }); await load(); });
  await load();
}

// =============== ЗВІТИ ===============
const PRESETS = [['30', '30 днів'], ['90', 'Квартал'], ['180', 'Пів року'], ['365', 'Рік']];

export async function reportsPage(view, params) {
  const catalog = await api('/api/reports');
  let code = params[0] && catalog.some((c) => c.code === params[0]) ? params[0] : catalog[0].code;
  const today = new Date();
  const period = { date_from: isoDate(new Date(Date.now() - 29 * 86400000)), date_to: isoDate(today), preset: '30' };
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="flex flex-wrap items-center gap-3">
      <div id="r-tabs"></div>
    </div>
    <div class="card card-b flex flex-wrap items-end gap-3">
      <div><label class="label">Швидкий вибір</label><div id="r-presets"></div></div>
      <div><label class="label">З</label><input type="date" class="input" id="r-from"></div>
      <div><label class="label">По</label><input type="date" class="input" id="r-to"></div>
      <div class="sm:ml-auto flex gap-2"><a id="r-csv" class="btn btn-outline">${ICONS.download} CSV</a><a id="r-json" class="btn btn-outline">${ICONS.download} JSON</a></div>
    </div>
    <div id="r-body"></div></div>`;
  const body = view.querySelector('#r-body');
  const syncControls = () => {
    view.querySelector('#r-tabs').innerHTML = tabsHtml(catalog.map((c) => [c.code, c.title]), code);
    view.querySelector('#r-presets').innerHTML = tabsHtml(PRESETS, period.preset, 'data-preset');
    view.querySelector('#r-from').value = period.date_from;
    view.querySelector('#r-to').value = period.date_to;
    const q = `date_from=${period.date_from}&date_to=${period.date_to}`;
    view.querySelector('#r-csv').href = `/api/reports/${code}/export?format=csv&${q}`;
    view.querySelector('#r-json').href = `/api/reports/${code}/export?format=json&${q}`;
  };
  const load = async () => {
    syncControls();
    history.replaceState(null, '', `#/reports/${code}`);
    body.innerHTML = `<div class="grid grid-cols-2 lg:grid-cols-4 gap-4">${skeleton('h-24').repeat(4)}</div>`;
    try {
      const r = await api(`/api/reports/${code}`, { query: { date_from: period.date_from, date_to: period.date_to } });
      renderReport(body, r);
    } catch (e) { body.innerHTML = errorView(e); }
  };
  view.querySelector('#r-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) { code = b.dataset.tab; load(); } });
  view.querySelector('#r-presets').addEventListener('click', (e) => {
    const b = e.target.closest('[data-preset]'); if (!b) return;
    period.preset = b.dataset.preset;
    period.date_to = isoDate(new Date());
    period.date_from = isoDate(new Date(Date.now() - (Number(b.dataset.preset) - 1) * 86400000));
    load();
  });
  ['r-from', 'r-to'].forEach((id) => view.querySelector(`#${id}`).addEventListener('change', (e) => {
    period[id === 'r-from' ? 'date_from' : 'date_to'] = e.target.value; period.preset = ''; load();
  }));
  await load();
}

function fmtCell(v, type) {
  if (v === null || v === undefined) return '—';
  if (type === 'money') return fmtMoney(v, false);
  if (type === 'percent') {
    return `<div class="flex items-center gap-2 justify-end"><div class="progress w-20"><span style="width:${Math.min(100, v)}%;background:${PALETTE[0]}"></span></div><span class="tabular-nums w-12 text-right">${v}%</span></div>`;
  }
  if (type === 'number') return fmtNum(v);
  return esc(v);
}

function renderReport(body, r) {
  const fmtMetric = (m) => (typeof m.value === 'number' ? (m.unit === store.currency ? fmtMoney(m.value) : `${fmtNum(m.value)}${m.unit ? ` <span class="text-base font-medium text-slate-500">${esc(m.unit)}</span>` : ''}`) : `<span class="text-lg">${esc(m.value)}</span>`);
  const big = r.charts.filter((c) => c.type !== 'doughnut');
  const donuts = r.charts.filter((c) => c.type === 'doughnut');
  body.innerHTML = `<div class="space-y-5 fade-in">
    <p class="text-sm text-slate-500">${esc(r.description)} Період: <b class="text-slate-700">${fmtDate(r.period.from)} — ${fmtDate(r.period.to)}</b> (${r.period.days} дн.)</p>
    <div class="grid grid-cols-2 lg:grid-cols-${Math.min(5, r.metrics.length)} gap-4">${r.metrics.map((m) => kpiCard(m.label, fmtMetric(m), esc(m.hint || ''))).join('')}</div>
    <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
      ${big.map((c) => chartCard(c, { tall: c.options?.horizontal && c.labels.length > 8 })).join('')}
      ${donuts.map((c) => chartCard(c)).join('')}
    </div>
    <div class="card"><div class="card-h"><h3>Детальні дані</h3></div><div class="overflow-x-auto"><table class="tbl">
      <thead><tr>${r.table.columns.map((c) => `<th class="${c.type !== 'text' ? 'num' : ''}">${esc(c.label)}</th>`).join('')}</tr></thead>
      <tbody>${r.table.rows.map((row) => `<tr>${r.table.columns.map((c) => `<td class="${c.type !== 'text' ? 'num' : ''}">${fmtCell(row[c.key], c.type)}</td>`).join('')}</tr>`).join('')
        || `<tr><td colspan="${r.table.columns.length}" class="text-center text-slate-500 py-8">Немає даних за період</td></tr>`}</tbody>
    </table></div></div></div>`;
  r.charts.forEach((c) => { const cv = body.querySelector(`[data-chart="${c.id}"]`); if (cv) renderChart(cv, c); });
}
