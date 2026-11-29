// Обгортка над Chart.js: єдина палітра (фіксований порядок слотів), тонкі марки, підказки при наведенні.
import { esc } from './core.js';

export const PALETTE = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#6250d6', '#e34948'];
// Колір закріплено за сутністю (категорією), а не за порядком у конкретному графіку.
export const CATEGORY_COLOR = { fuel: PALETTE[0], maintenance: PALETTE[1], repair: PALETTE[2], insurance: PALETTE[3], other: PALETTE[4] };
export const STATUS_COLOR = { available: '#17a34a', on_trip: '#2a78d6', maintenance: '#eda100', decommissioned: '#94a3b8' };

const INK = '#52514e';
const GRID = '#eef0f3';
const SURFACE = '#ffffff';
let charts = [];

export function destroyCharts() { charts.forEach((c) => c.destroy()); charts = []; }

if (window.Chart) {
  Chart.defaults.font.family = 'Inter, system-ui, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = INK;
  Chart.defaults.plugins.legend.labels.boxWidth = 10;
  Chart.defaults.plugins.legend.labels.boxHeight = 10;
  Chart.defaults.plugins.legend.labels.useBorderRadius = true;
  Chart.defaults.plugins.legend.labels.borderRadius = 3;
  Chart.defaults.plugins.tooltip.backgroundColor = '#0f172a';
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.cornerRadius = 8;
  Chart.defaults.plugins.tooltip.boxPadding = 4;
}

const nf = new Intl.NumberFormat('uk-UA', { maximumFractionDigits: 1 });

function colorFor(ds, i) {
  if (ds.key && CATEGORY_COLOR[ds.key]) return CATEGORY_COLOR[ds.key];
  return PALETTE[i % PALETTE.length];
}

/** spec: {type: bar|line|doughnut, labels, datasets:[{label,data,key?,keys?}], options:{horizontal, stacked, unit, max, fill}} */
export function renderChart(canvas, spec) {
  if (!window.Chart) { canvas.parentElement.innerHTML = '<p class="text-sm text-slate-500">Chart.js не завантажено (немає інтернету?)</p>'; return null; }
  const o = spec.options || {};
  const unit = o.unit ?? '';
  const multi = spec.datasets.length > 1;
  let config;

  if (spec.type === 'doughnut') {
    const ds = spec.datasets[0];
    const colors = (ds.keys || spec.labels).map((k, i) => CATEGORY_COLOR[k] || PALETTE[i % PALETTE.length]);
    config = {
      type: 'doughnut',
      data: { labels: spec.labels, datasets: [{ data: ds.data, backgroundColor: colors, borderColor: SURFACE, borderWidth: 2, hoverOffset: 4 }] },
      options: {
        maintainAspectRatio: false, cutout: '64%',
        plugins: {
          legend: { position: 'right' },
          tooltip: { callbacks: { label: (c) => {
            const total = c.dataset.data.reduce((a, b) => a + b, 0) || 1;
            return ` ${c.label}: ${nf.format(c.parsed)}${unit} (${Math.round((c.parsed / total) * 100)}%)`;
          } } },
        },
      },
    };
  } else {
    const horizontal = !!o.horizontal;
    const datasets = spec.datasets.map((ds, i) => {
      const color = colorFor(ds, i);
      if (spec.type === 'line') {
        return { label: ds.label, data: ds.data, borderColor: color, backgroundColor: color + '22', borderWidth: 2,
          pointRadius: 0, pointHoverRadius: 5, pointHoverBorderWidth: 2, pointHoverBorderColor: SURFACE,
          pointBackgroundColor: color, tension: 0.3, fill: !!o.fill };
      }
      return { label: ds.label, data: ds.data, backgroundColor: color, borderRadius: o.stacked ? 2 : 4,
        borderSkipped: o.stacked ? false : 'start', borderColor: SURFACE, borderWidth: o.stacked ? 1 : 0,
        maxBarThickness: horizontal ? 18 : 28, categoryPercentage: 0.75, barPercentage: 0.9 };
    });
    const valueAxis = {
      beginAtZero: true, stacked: !!o.stacked, max: o.max, grid: { color: GRID, drawTicks: false }, border: { display: false },
      ticks: { padding: 6, callback: (v) => nf.format(v) + (unit.trim() === '%' ? '%' : '') },
    };
    const catAxis = { stacked: !!o.stacked, grid: { display: false }, border: { color: '#cbd5e1' },
      ticks: { autoSkip: true, maxRotation: 0, padding: 4, callback(v) { const l = this.getLabelForValue(v); return l.length > 28 ? l.slice(0, 27) + '…' : l; } } };
    config = {
      type: spec.type,
      data: { labels: spec.labels, datasets },
      options: {
        maintainAspectRatio: false,
        indexAxis: horizontal ? 'y' : 'x',
        interaction: { mode: 'index', intersect: false, axis: horizontal ? 'y' : 'x' },
        scales: horizontal ? { x: valueAxis, y: catAxis } : { x: catAxis, y: valueAxis },
        plugins: {
          legend: { display: multi, position: 'top', align: 'end' },
          tooltip: {
            callbacks: {
              label: (c) => ` ${c.dataset.label}: ${nf.format(c.parsed[horizontal ? 'x' : 'y'])}${unit}`,
              footer: (items) => (o.stacked && items.length > 1 ? `Разом: ${nf.format(items.reduce((a, i) => a + i.parsed[horizontal ? 'x' : 'y'], 0))}${unit}` : ''),
            },
            filter: (item) => !o.stacked || item.parsed[horizontal ? 'x' : 'y'] !== 0,
          },
        },
      },
    };
    if (spec.type === 'line') config.plugins = [crosshair];
  }
  const chart = new Chart(canvas, config);
  charts.push(chart);
  return chart;
}

// вертикальна лінія-перехрестя для лінійних графіків
const crosshair = {
  id: 'crosshair',
  afterDraw(chart) {
    const active = chart.tooltip?.getActiveElements?.();
    if (!active?.length) return;
    const { ctx, chartArea } = chart;
    const x = active[0].element.x;
    ctx.save();
    ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(x, chartArea.top); ctx.lineTo(x, chartArea.bottom); ctx.stroke();
    ctx.restore();
  },
};

export function chartCard(spec, { tall = false, cls = '' } = {}) {
  return `<div class="card ${cls}"><div class="card-h"><h3>${esc(spec.title)}</h3></div>
    <div class="card-b"><div class="chart-box ${tall ? 'tall' : ''}"><canvas data-chart="${esc(spec.id)}" role="img" aria-label="${esc(spec.title)}"></canvas></div></div></div>`;
}
