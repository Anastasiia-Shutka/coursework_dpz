// Точка входу клієнта: навігація (hash-router) та оболонка застосунку.
import { auth, errorView, loadMeta, store } from './core.js';
import { destroyCharts } from './charts.js';
import { refreshBell } from './entities.js';
import {
  dashboardPage, driversPage, expensesPage, maintenancePage, notificationsPage, reportsPage, tripsPage, vehiclesPage,
} from './pages.js';
import { adminPage } from './admin.js';

const I = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;

const ROUTES = {
  '': { title: 'Огляд', subtitle: 'Ключові показники автопарку сьогодні', page: dashboardPage, icon: I('<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>') },
  vehicles: { title: 'Автомобілі', subtitle: 'Реєстр транспортних засобів, технічний стан і терміни документів', page: vehiclesPage, icon: I('<path d="M5 17h14M6 17V10l2-5h8l2 5v7M6 12h12"/><circle cx="8" cy="17" r="2"/><circle cx="16" cy="17" r="2"/>') },
  drivers: { title: 'Водії', subtitle: 'База водіїв: посвідчення, стаж, медогляди', page: driversPage, icon: I('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>') },
  trips: { title: 'Поїздки', subtitle: 'Облік використання транспорту: виїзди, водії, маршрути', page: tripsPage, icon: I('<path d="M3 12h4l3 8 4-16 3 8h4"/>') },
  maintenance: { title: 'Технічне обслуговування', subtitle: 'Планування та виконання ТО, ремонтів і техоглядів', page: maintenancePage, icon: I('<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>') },
  expenses: { title: 'Витрати', subtitle: 'Паливо, ремонт, обслуговування та страхування', page: expensesPage, icon: I('<rect x="2" y="6" width="20" height="13" rx="2"/><path d="M2 10h20M6 15h4"/>') },
  notifications: { title: 'Сповіщення', subtitle: 'Нагадування про ТО, страховку, техогляд, посвідчення і медогляди', page: notificationsPage, count: 'notifications', icon: I('<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>') },
  reports: { title: 'Звіти', subtitle: 'Завантаженість, витрати на утримання та аналітика використання', page: reportsPage, icon: I('<path d="M3 3v18h18"/><path d="M7 15v3M12 10v8M17 6v12"/>') },
  admin: { title: 'Адмін-панель', subtitle: 'Керування довідниками, записами та налаштуваннями системи', page: adminPage, icon: I('<path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5z"/>') },
};

const NAV = [
  ['Робочий простір', ['', 'vehicles', 'drivers', 'trips', 'maintenance', 'expenses']],
  ['Контроль', ['notifications', 'reports']],
  ['Адміністрування', ['admin']],
];

function renderNav(active) {
  document.getElementById('nav').innerHTML = NAV.map(([title, keys]) => `
    <div><div class="nav-title">${title}</div><div class="space-y-0.5">
      ${keys.map((k) => `<a href="#/${k}" class="nav-item ${k === active ? 'active' : ''}">${ROUTES[k].icon}<span class="flex-1">${ROUTES[k].title}</span>
        ${ROUTES[k].count ? `<span data-nav-count="${ROUTES[k].count}" class="hidden text-[11px] font-semibold bg-red-50 text-red-700 rounded-full px-1.5"></span>` : ''}
        ${k === 'admin' && !auth.isAdmin ? '<svg class="!w-3.5 !h-3.5 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>' : ''}</a>`).join('')}
    </div></div>`).join('');
  document.getElementById('admin-status').innerHTML = auth.isAdmin
    ? '<span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-emerald-500"></span>Режим адміністратора</span>'
    : '<span class="inline-flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-slate-300"></span>Режим диспетчера</span>';
}

async function router() {
  const parts = location.hash.replace(/^#\/?/, '').split('/');
  const key = ROUTES[parts[0]] ? parts[0] : '';
  const route = ROUTES[key];
  destroyCharts();
  renderNav(key);
  document.getElementById('page-title').textContent = route.title;
  document.getElementById('page-subtitle').textContent = route.subtitle;
  document.title = `${route.title} · FleetPilot`;
  closeSidebar();
  const view = document.getElementById('view');
  window.scrollTo(0, 0);
  try { await route.page(view, parts.slice(1)); } catch (e) { view.innerHTML = errorView(e); console.error(e); }
  refreshBell();
}

const sidebar = document.getElementById('sidebar');
const backdrop = document.getElementById('backdrop');
function closeSidebar() { sidebar.classList.add('-translate-x-full'); backdrop.classList.add('hidden'); }
document.getElementById('menu-btn').addEventListener('click', () => { sidebar.classList.remove('-translate-x-full'); backdrop.classList.remove('hidden'); });
backdrop.addEventListener('click', closeSidebar);

window.addEventListener('hashchange', router);
window.addEventListener('auth-changed', () => renderNav(location.hash.replace(/^#\/?/, '').split('/')[0]));

(async () => {
  try {
    await loadMeta();
    document.getElementById('company-name').textContent = store.settings.company_name;
  } catch (e) {
    document.getElementById('view').innerHTML = errorView(e);
    return;
  }
  router();
})();

