// Адмін-панель: вхід, CRUD основних сутностей, налаштування системи.
import {
  DataTable, ICONS, actionBtn, api, auth, confirmDialog, esc, fmtDate, fmtDateTime, fmtKm, fmtMoney, fmtNum,
  formModal, label, skeleton, statusBadge, tabsHtml, toast, loadMeta, store,
} from './core.js';
import {
  diff, driverFields, expenseCreateFields, expenseEditFields, maintenanceCreateFields, maintenanceEditFields,
  refreshBell, startMileageAutofill, tripCreateFields, tripEditFields, vehicleFields,
} from './entities.js';

// Конфігурація ресурсів (одна узагальнена CRUD-сторінка для всіх сутностей).
const RESOURCES = {
  vehicles: {
    title: 'Автомобілі', single: 'автомобіль', endpoint: '/api/vehicles', fields: vehicleFields, editFields: vehicleFields, force: true,
    search: (v) => `${v.brand} ${v.model} ${v.vin} ${v.plate_number}`,
    columns: [
      { key: 'brand', label: 'Автомобіль', render: (v) => `<div class="font-medium">${esc(v.brand)} ${esc(v.model)}</div><div class="text-xs text-slate-500">${v.year} · ${esc(label('vehicle_type', v.vehicle_type))}</div>` },
      { key: 'plate_number', label: 'Номер', render: (v) => `<span class="font-mono text-xs">${esc(v.plate_number)}</span>` },
      { key: 'vin', label: 'VIN', render: (v) => `<span class="font-mono text-xs text-slate-600">${esc(v.vin)}</span>` },
      { key: 'mileage', label: 'Пробіг', num: true, render: (v) => fmtKm(v.mileage) },
      { key: 'condition', label: 'Стан', render: (v) => statusBadge('vehicle_condition', v.condition) },
      { key: 'status', label: 'Статус', render: (v) => statusBadge('vehicle_status', v.status) },
    ],
  },
  drivers: {
    title: 'Водії', single: 'водія', endpoint: '/api/drivers', fields: driverFields, editFields: driverFields, force: true,
    search: (d) => `${d.full_name} ${d.license_number} ${d.phone}`,
    columns: [
      { key: 'full_name', label: 'ПІБ', render: (d) => `<div class="font-medium">${esc(d.full_name)}</div><div class="text-xs text-slate-500">${esc(d.phone || '')}</div>` },
      { key: 'license_number', label: 'Посвідчення', render: (d) => `<span class="font-mono text-xs">${esc(d.license_number)}</span> · ${esc(d.license_categories)}` },
      { key: 'license_expiry', label: 'Дійсне до', render: (d) => fmtDate(d.license_expiry) },
      { key: 'experience_years', label: 'Стаж', num: true, render: (d) => `${d.experience_years} р.` },
      { key: 'medical_valid_until', label: 'Медогляд до', render: (d) => fmtDate(d.medical_valid_until) },
      { key: 'status', label: 'Статус', render: (d) => statusBadge('driver_status', d.status) },
    ],
  },
  trips: {
    title: 'Поїздки', single: 'поїздку', endpoint: '/api/trips', fields: null, createFields: tripCreateFields, editFields: tripEditFields, onReady: startMileageAutofill,
    search: (t) => `${t.vehicle_name} ${t.driver_name} ${t.route}`,
    columns: [
      { key: 'id', label: '#', num: true },
      { key: 'departure_at', label: 'Виїзд', render: (t) => `<span class="whitespace-nowrap">${fmtDateTime(t.departure_at)}</span>` },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'driver_name', label: 'Водій' },
      { key: 'route', label: 'Маршрут' },
      { key: 'distance', label: 'Км', num: true, render: (t) => fmtNum(t.distance) },
      { key: 'status', label: 'Статус', render: (t) => statusBadge('trip_status', t.status) },
    ],
  },
  maintenance: {
    title: 'Технічне обслуговування', single: 'запис ТО', endpoint: '/api/maintenance', createFields: maintenanceCreateFields, editFields: maintenanceEditFields,
    search: (m) => `${m.vehicle_name} ${m.description || ''}`,
    columns: [
      { key: 'scheduled_date', label: 'Дата', render: (m) => fmtDate(m.scheduled_date) },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'maintenance_type', label: 'Вид', render: (m) => esc(label('maintenance_type', m.maintenance_type)) },
      { key: 'description', label: 'Опис', render: (m) => `<span class="text-slate-600">${esc(m.description || '—')}</span>` },
      { key: 'cost', label: 'Вартість', num: true, render: (m) => fmtMoney(m.cost) },
      { key: 'status', label: 'Статус', render: (m) => statusBadge('maintenance_status', m.status) },
    ],
  },
  expenses: {
    title: 'Витрати', single: 'витрату', endpoint: '/api/expenses', createFields: expenseCreateFields, editFields: expenseEditFields,
    search: (e) => `${e.vehicle_name} ${e.description || ''} ${e.provider || ''}`,
    columns: [
      { key: 'expense_date', label: 'Дата', render: (e) => fmtDate(e.expense_date) },
      { key: 'vehicle_name', label: 'Автомобіль' },
      { key: 'category', label: 'Категорія', render: (e) => statusBadge('expense_category', e.category) },
      { key: 'description', label: 'Опис', render: (e) => esc(e.description || '—') },
      { key: 'amount', label: 'Сума', num: true, render: (e) => fmtMoney(e.amount) },
    ],
  },
};

const TABS = [['vehicles', 'Автомобілі'], ['drivers', 'Водії'], ['trips', 'Поїздки'], ['maintenance', 'ТО'], ['expenses', 'Витрати'], ['settings', 'Налаштування']];

export async function adminPage(view, params) {
  if (!auth.isAdmin) return loginView(view);
  try { await api('/api/auth/me'); } catch { return loginView(view); }
  const tab = TABS.some(([t]) => t === params[0]) ? params[0] : 'vehicles';
  view.innerHTML = `<div class="fade-in space-y-4">
    <div class="flex flex-wrap items-center gap-3">
      <div id="a-tabs">${tabsHtml(TABS, tab)}</div>
      <button id="a-logout" class="btn btn-outline sm:ml-auto">Вийти з адмін-панелі</button>
    </div>
    <div id="a-body"></div></div>`;
  view.querySelector('#a-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) location.hash = `#/admin/${b.dataset.tab}`; });
  view.querySelector('#a-logout').addEventListener('click', () => { auth.logout(); location.hash = '#/'; toast('Ви вийшли з адмін-панелі', 'blue'); });
  const body = view.querySelector('#a-body');
  if (tab === 'settings') return settingsView(body);
  return resourceView(body, RESOURCES[tab]);
}

function loginView(view) {
  view.innerHTML = `<div class="fade-in max-w-sm mx-auto mt-10 sm:mt-20">
    <div class="card p-6">
      <div class="w-12 h-12 rounded-2xl bg-brand-50 text-brand-600 grid place-items-center mb-4">
        <svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg></div>
      <h2 class="text-lg font-semibold">Вхід в адмін-панель</h2>
      <p class="text-sm text-slate-500 mt-1">Реєстрація авто та водіїв, редагування записів і налаштування системи.</p>
      <form id="login" class="mt-5 space-y-3">
        <div><label class="label" for="pw">Пароль адміністратора</label><input id="pw" type="password" class="input" autocomplete="current-password" required></div>
        <p id="login-err" class="hidden text-sm text-red-700"></p>
        <button class="btn btn-primary w-full">Увійти</button>
        <p class="text-xs text-slate-400">Демо-пароль: <code>admin</code> (змінюється змінною FLEET_ADMIN_PASSWORD)</p>
      </form>
    </div></div>`;
  view.querySelector('#pw').focus();
  view.querySelector('#login').addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = view.querySelector('#login-err');
    try {
      const r = await api('/api/auth/login', { method: 'POST', body: { password: view.querySelector('#pw').value } });
      auth.login(r.token);
      toast('Вітаємо в адмін-панелі');
      adminPage(view, location.hash.split('/').slice(2));
    } catch (ex) { err.textContent = ex.message; err.classList.remove('hidden'); }
  });
}

async function resourceView(body, res) {
  body.innerHTML = `<div class="card" id="a-table">${skeleton()}</div>`;
  const createFields = () => (res.createFields ? res.createFields() : res.fields);
  const table = new DataTable(body.querySelector('#a-table'), {
    rows: [], pageSize: 15, search: res.search, columns: res.columns,
    toolbar: `<button class="btn btn-primary btn-sm" data-new>${ICONS.plus} Додати ${esc(res.single)}</button>`,
    actions: () => `${actionBtn('edit', 'edit', 'Редагувати')}${actionBtn('delete', 'trash', 'Видалити', 'hover:!text-red-600')}`,
    onAction: async (action, row) => {
      if (action === 'edit') {
        formModal({
          title: `Редагування: ${res.single}`, fields: res.editFields, values: row, submitLabel: 'Зберегти зміни',
          onSubmit: async (data) => {
            const changes = diff(row, data);
            if (!Object.keys(changes).length) return;
            await api(`${res.endpoint}/${row.id}`, { method: 'PUT', body: changes });
            toast('Зміни збережено'); refreshBell(); await load();
          },
        }).catch((e) => toast(e.message, 'red'));
      }
      if (action === 'delete') {
        const ok = await confirmDialog({
          title: `Видалити ${res.single}?`, message: 'Дію неможливо скасувати.', confirmLabel: 'Видалити', danger: true,
          extra: res.force ? '<label class="flex items-start gap-2 mt-3 text-sm text-slate-600"><input type="checkbox" name="force" class="mt-0.5 rounded border-slate-300"> Примусово — разом з усією історією (поїздки, витрати, ТО)</label>' : '',
        });
        if (!ok) return;
        try {
          await api(`${res.endpoint}/${row.id}`, { method: 'DELETE', query: { force: ok.force ? 'true' : '' } });
          toast('Запис видалено'); refreshBell(); await load();
        } catch (e) { toast(e.message, 'red'); }
      }
    },
  });
  body.querySelector('[data-new]').addEventListener('click', () => formModal({
    title: `Додати ${res.single}`, fields: createFields(), submitLabel: 'Створити', onReady: res.onReady,
    onSubmit: async (data) => { await api(res.endpoint, { method: 'POST', body: data }); toast('Запис створено'); refreshBell(); await load(); },
  }).catch((e) => toast(e.message, 'red')));
  const load = async () => table.setRows(await api(res.endpoint));
  await load();
}

async function settingsView(body) {
  const defs = await api('/api/settings');
  const groups = [...new Set(defs.map((d) => d.group))];
  body.innerHTML = `<form id="s-form" class="space-y-4 fade-in">
    ${groups.map((g) => `<div class="card"><div class="card-h"><h3>${esc(g)}</h3></div><div class="card-b grid grid-cols-1 md:grid-cols-2 gap-4">
      ${defs.filter((d) => d.group === g).map((d) => `<div><label class="label" for="s_${d.key}">${esc(d.label)}</label>
        <input id="s_${d.key}" name="${d.key}" class="input" type="${d.type === 'str' ? 'text' : 'number'}" ${d.type === 'float' ? 'step="0.01"' : ''} ${d.min !== null ? `min="${d.min}"` : ''} value="${esc(d.value)}">
        <p class="text-[11px] text-slate-400 mt-1">За замовчуванням: ${esc(d.default)}</p></div>`).join('')}
    </div></div>`).join('')}
    <div class="flex items-center gap-3"><button class="btn btn-primary">Зберегти налаштування</button><span class="text-xs text-slate-500">Після збереження сповіщення буде перераховано автоматично.</span></div>
  </form>`;
  body.querySelector('#s-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const values = Object.fromEntries(defs.map((d) => {
      const raw = e.target.elements[d.key].value;
      return [d.key, d.type === 'str' ? raw : Number(raw)];
    }));
    try {
      await api('/api/settings', { method: 'PUT', body: values });
      await loadMeta();
      document.getElementById('company-name').textContent = store.settings.company_name;
      refreshBell();
      toast('Налаштування збережено');
    } catch (ex) { toast(ex.message, 'red'); }
  });
}
