// Описи полів форм для основних сутностей (використовуються і клієнтською частиною, і адмін-панеллю).
import { api, isoDate, isoLocal, store } from './core.js';

const year = new Date().getFullYear();

export const vehicleFields = [
  { name: 'brand', label: 'Марка', required: true, placeholder: 'Renault' },
  { name: 'model', label: 'Модель', required: true, placeholder: 'Master' },
  { name: 'year', label: 'Рік випуску', type: 'number', required: true, min: 1980, max: year + 1, default: year },
  { name: 'plate_number', label: 'Держномер', required: true, placeholder: 'BC 1234 HA' },
  { name: 'vin', label: 'VIN', required: true, span: 2, maxlength: 17, placeholder: '17 символів, без I, O, Q', hint: 'Ідентифікаційний номер транспортного засобу' },
  { name: 'vehicle_type', label: 'Тип', type: 'select', enum: 'vehicle_type', required: true, default: 'car' },
  { name: 'fuel_type', label: 'Пальне', type: 'select', enum: 'fuel_type', required: true, default: 'diesel' },
  { name: 'color', label: 'Колір' },
  { name: 'fuel_consumption', label: 'Норма витрати, л/100 км', type: 'number', step: '0.1', min: 0 },
  { name: 'mileage', label: 'Поточний пробіг, км', type: 'number', min: 0, required: true, default: 0 },
  { name: 'condition', label: 'Технічний стан', type: 'select', enum: 'vehicle_condition', required: true, default: 'good' },
  { name: 'status', label: 'Статус', type: 'select', enum: 'vehicle_status', required: true, default: 'available' },
  { name: 'insurance_expiry', label: 'Страховка дійсна до', type: 'date' },
  { name: 'inspection_expiry', label: 'Техогляд дійсний до', type: 'date' },
  { name: 'last_service_date', label: 'Дата останнього ТО', type: 'date' },
  { name: 'last_service_mileage', label: 'Пробіг на останньому ТО, км', type: 'number', min: 0, default: 0 },
  { name: 'notes', label: 'Примітки', type: 'textarea', span: 2 },
];

export const driverFields = [
  { name: 'full_name', label: 'ПІБ', required: true, span: 2 },
  { name: 'phone', label: 'Телефон', placeholder: '+380…' },
  { name: 'email', label: 'E-mail', type: 'email' },
  { name: 'license_number', label: 'Номер посвідчення', required: true },
  { name: 'license_categories', label: 'Категорії', required: true, default: 'B', placeholder: 'B, C' },
  { name: 'license_expiry', label: 'Посвідчення дійсне до', type: 'date', required: true },
  { name: 'driving_since', label: 'Водійський стаж з', type: 'date', required: true },
  { name: 'medical_check_date', label: 'Дата медогляду', type: 'date' },
  { name: 'medical_valid_until', label: 'Медогляд дійсний до', type: 'date' },
  { name: 'status', label: 'Статус', type: 'select', enum: 'driver_status', required: true, default: 'active' },
  { name: 'notes', label: 'Примітки', type: 'textarea', span: 2 },
];

export const tripCreateFields = () => {
  const dep = new Date(); dep.setMinutes(0, 0, 0); dep.setHours(dep.getHours() + 1);
  return [
    { name: 'vehicle_id', label: 'Автомобіль', type: 'select', source: 'vehicles', required: true, span: 2 },
    { name: 'driver_id', label: 'Водій', type: 'select', source: 'drivers', required: true, span: 2 },
    { name: 'departure_at', label: 'Дата і час виїзду', type: 'datetime', required: true, default: isoLocal(dep) },
    { name: 'return_at', label: 'Плановане повернення', type: 'datetime' },
    { name: 'route_from', label: 'Звідки', required: true, default: 'Львів, склад' },
    { name: 'route_to', label: 'Куди', required: true },
    { name: 'purpose', label: 'Мета поїздки', span: 2 },
    { name: 'start_mileage', label: 'Пробіг на виїзді, км', type: 'number', min: 0, hint: 'Порожньо — поточний пробіг авто' },
    { name: 'notes', label: 'Примітки', type: 'textarea', span: 2, rows: 2 },
  ];
};

export const tripEditFields = [
  { name: 'departure_at', label: 'Дата і час виїзду', type: 'datetime', required: true },
  { name: 'return_at', label: 'Повернення', type: 'datetime' },
  { name: 'route_from', label: 'Звідки', required: true },
  { name: 'route_to', label: 'Куди', required: true },
  { name: 'purpose', label: 'Мета', span: 2 },
  { name: 'start_mileage', label: 'Пробіг на виїзді', type: 'number', min: 0 },
  { name: 'end_mileage', label: 'Пробіг на поверненні', type: 'number', min: 0 },
  { name: 'notes', label: 'Примітки', type: 'textarea', span: 2, rows: 2 },
];

export const tripCompleteFields = (trip) => [
  { name: 'end_mileage', label: 'Пробіг на поверненні, км', type: 'number', required: true, min: trip.start_mileage ?? 0,
    hint: `На виїзді: ${trip.start_mileage ?? '—'} км` },
  { name: 'return_at', label: 'Час повернення', type: 'datetime', default: isoLocal(new Date()) },
  { name: 'fuel_liters', label: 'Заправлено, л (необов\'язково)', type: 'number', step: '0.1', min: 0 },
  { name: 'fuel_price', label: 'Ціна за літр', type: 'number', step: '0.01', min: 0, default: store.settings.default_fuel_price },
  { name: 'notes', label: 'Коментар', type: 'textarea', span: 2, rows: 2 },
];

export const maintenanceCreateFields = () => [
  { name: 'vehicle_id', label: 'Автомобіль', type: 'select', source: 'vehicles', required: true, span: 2 },
  { name: 'maintenance_type', label: 'Вид робіт', type: 'select', enum: 'maintenance_type', required: true, default: 'scheduled' },
  { name: 'scheduled_date', label: 'Запланована дата', type: 'date', required: true, default: isoDate(new Date(Date.now() + 3 * 86400000)) },
  { name: 'service_provider', label: 'СТО / виконавець', span: 2 },
  { name: 'cost', label: 'Орієнтовна вартість', type: 'number', min: 0, step: '0.01', default: 0 },
  { name: 'description', label: 'Опис робіт', type: 'textarea', span: 2, rows: 2 },
];

export const maintenanceEditFields = [
  { name: 'maintenance_type', label: 'Вид робіт', type: 'select', enum: 'maintenance_type', required: true },
  { name: 'status', label: 'Статус', type: 'select', enum: 'maintenance_status', required: true },
  { name: 'scheduled_date', label: 'Запланована дата', type: 'date', required: true },
  { name: 'completed_date', label: 'Дата виконання', type: 'date' },
  { name: 'mileage_at_service', label: 'Пробіг під час ТО', type: 'number', min: 0 },
  { name: 'cost', label: 'Вартість', type: 'number', min: 0, step: '0.01' },
  { name: 'service_provider', label: 'СТО / виконавець', span: 2 },
  { name: 'description', label: 'Опис робіт', type: 'textarea', span: 2, rows: 2 },
];

export const maintenanceCompleteFields = (m) => [
  { name: 'completed_date', label: 'Дата виконання', type: 'date', default: isoDate(new Date()) },
  { name: 'mileage_at_service', label: 'Пробіг, км', type: 'number', min: 0, hint: 'Порожньо — поточний пробіг авто' },
  { name: 'cost', label: 'Фактична вартість', type: 'number', min: 0, step: '0.01', default: m.cost || '',
    hint: 'Буде автоматично створено витрату' },
  { name: 'new_condition', label: 'Технічний стан після робіт', type: 'select', enum: 'vehicle_condition' },
  { name: 'description', label: 'Виконані роботи', type: 'textarea', span: 2, rows: 2, default: m.description || '' },
];

export const expenseCreateFields = () => [
  { name: 'vehicle_id', label: 'Автомобіль', type: 'select', source: 'vehiclesAll', required: true, span: 2 },
  { name: 'category', label: 'Категорія', type: 'select', enum: 'expense_category', required: true, default: 'fuel' },
  { name: 'expense_date', label: 'Дата', type: 'date', required: true, default: isoDate(new Date()) },
  { name: 'liters', label: 'Кількість, л', type: 'number', step: '0.1', min: 0, when: { field: 'category', in: ['fuel'] } },
  { name: 'price_per_liter', label: 'Ціна за літр', type: 'number', step: '0.01', min: 0, default: store.settings.default_fuel_price, when: { field: 'category', in: ['fuel'] } },
  { name: 'policy_number', label: 'Номер полісу', when: { field: 'category', in: ['insurance'] } },
  { name: 'valid_until', label: 'Поліс дійсний до', type: 'date', when: { field: 'category', in: ['insurance'] },
    hint: 'Автоматично продовжить дату страховки авто' },
  { name: 'amount', label: 'Сума', type: 'number', step: '0.01', min: 0, hint: 'Для пального обчислюється з літрів × ціни' },
  { name: 'odometer', label: 'Показник одометра, км', type: 'number', min: 0 },
  { name: 'provider', label: 'Постачальник / АЗС / СТО', span: 2 },
  { name: 'description', label: 'Опис', span: 2 },
];

export const expenseEditFields = [
  { name: 'expense_date', label: 'Дата', type: 'date', required: true },
  { name: 'amount', label: 'Сума', type: 'number', step: '0.01', min: 0, required: true },
  { name: 'liters', label: 'Літри', type: 'number', step: '0.1', min: 0 },
  { name: 'price_per_liter', label: 'Ціна за літр', type: 'number', step: '0.01', min: 0 },
  { name: 'odometer', label: 'Одометр', type: 'number', min: 0 },
  { name: 'policy_number', label: 'Номер полісу' },
  { name: 'valid_until', label: 'Поліс дійсний до', type: 'date' },
  { name: 'provider', label: 'Постачальник' },
  { name: 'description', label: 'Опис', span: 2 },
];

/** Залишає лише змінені поля (для PUT з exclude_unset). */
export function diff(original, data) {
  const out = {};
  Object.entries(data).forEach(([k, v]) => {
    const o = original[k];
    const norm = (x) => (x === null || x === undefined ? null : String(x).slice(0, 16));
    if (norm(o) !== norm(v)) out[k] = v;
  });
  return out;
}

export const startMileageAutofill = (form, fields) => {
  const vSel = form.elements.vehicle_id;
  const vehicles = fields.find((f) => f.name === 'vehicle_id')?.options || [];
  const hint = form.querySelector('[data-field="start_mileage"] p');
  const update = () => {
    const v = vehicles.find((o) => String(o.value) === vSel.value)?.data;
    if (v && hint) hint.textContent = `Поточний пробіг: ${v.mileage.toLocaleString('uk-UA')} км · статус: ${v.status === 'available' ? 'вільний' : 'зайнятий'}`;
  };
  vSel?.addEventListener('change', update);
  update();
};

export async function refreshBell() {
  try {
    const s = await api('/api/notifications/summary');
    const el = document.getElementById('bell-badge');
    el.textContent = s.total;
    el.classList.toggle('hidden', !s.total);
    el.classList.toggle('bg-red-600', s.critical > 0);
    el.classList.toggle('bg-amber-500', !s.critical);
    document.querySelectorAll('[data-nav-count="notifications"]').forEach((n) => { n.textContent = s.total || ''; n.classList.toggle('hidden', !s.total); });
  } catch { /* ignore */ }
}
