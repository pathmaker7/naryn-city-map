// Manual benchmark. Links open 2GIS / Yandex in a new tab; nothing is fetched from them.
// Only verdicts (same / different / missing) and counts are stored, never their data.
const bench = await (await fetch('data/benchmark.json')).json();
const KEY = `naryn-benchmark-${bench.seed}`;
const PROVIDERS = ['2gis', 'yandex'];
const VERDICTS = ['same', 'different', 'missing'];
const LABEL = { street_name: 'Street name', place: 'Place', address: 'Address', area_count: 'Area: places within 50 m' };
let answers = JSON.parse(localStorage.getItem(KEY) || '{}');
const save = () => { localStorage.setItem(KEY, JSON.stringify(answers)); render(); };

document.getElementById('meta').textContent =
  `${bench.items.length} items, fixed sample (seed ${bench.seed}) from OSM data as of ${bench.data_timestamp}.`;

const osmUrl = (id) => id && `https://www.openstreetmap.org/${{ n: 'node', w: 'way', r: 'relation' }[id[0]]}/${id.slice(1)}`;
const links = (it) => [
  ['Our map', `index.html#18/${it.lat}/${it.lon}`],
  ['2GIS', `https://2gis.kg/naryn?m=${it.lon}%2C${it.lat}%2F18`],
  ['Yandex', `https://yandex.ru/maps/?ll=${it.lon}%2C${it.lat}&z=18&pt=${it.lon}%2C${it.lat}`],
  ['OSM', osmUrl(it.osm_id)],
  ['Phone map', `geo:${it.lat},${it.lon}`],
].filter(([, u]) => u);

const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
};

function card(it) {
  const a = answers[it.id] || {};
  const done = PROVIDERS.every((p) => a[p] !== undefined && a[p] !== '');
  const box = el('div', { className: `card${done ? ' done' : ''}`, id: it.id });
  box.append(
    el('div', { className: 'cat' }, `${LABEL[it.category]} · ${it.id}${it.osm_id ? ` · ${it.osm_id}` : ''}`),
    el('div', { className: 'ours' }, it.category === 'area_count' ? `Our map shows ${it.ours} place(s)` : it.ours),
    ...(it.also ? [el('div', { className: 'cat' }, `also: ${it.also}`)] : []),
    el('div', { className: 'links' }, ...links(it).map(([t, u]) =>
      el('a', { href: u, textContent: t, target: u.startsWith('index') ? '_self' : '_blank', rel: 'noopener' }))),
  );
  for (const p of PROVIDERS) {
    const row = el('div', { className: 'row' }, el('b', {}, p === '2gis' ? '2GIS' : 'Yandex'));
    if (it.category === 'area_count') {
      const inp = el('input', { type: 'number', min: 0, value: a[p] ?? '', placeholder: 'count' });
      inp.dataset.provider = p;
      inp.addEventListener('change', () => { answers[it.id] = { ...a, [p]: inp.value === '' ? '' : Number(inp.value) }; save(); });
      row.append(inp);
    } else {
      for (const v of VERDICTS) {
        const b = el('button', { className: a[p] === v ? 'on' : '', textContent: v });
        b.dataset.provider = p;
        b.addEventListener('click', () => { answers[it.id] = { ...a, [p]: v }; save(); });
        row.append(b);
      }
    }
    box.append(row);
  }
  return box;
}

function scoreTable() {
  const t = document.getElementById('score');
  t.replaceChildren(el('tr', {}, el('th', {}, 'Category'), ...PROVIDERS.map((p) => el('th', {}, p === '2gis' ? '2GIS' : 'Yandex'))));
  for (const cat of Object.keys(LABEL)) {
    const items = bench.items.filter((i) => i.category === cat);
    const cells = PROVIDERS.map((p) => {
      const got = items.filter((i) => answers[i.id]?.[p] !== undefined && answers[i.id]?.[p] !== '');
      if (!got.length) return 'not scored yet';
      if (cat === 'area_count') {
        const ours = got.reduce((s, i) => s + i.ours, 0);
        const theirs = got.reduce((s, i) => s + answers[i.id][p], 0);
        return `ours ${ours} vs theirs ${theirs} places (${got.length}/${items.length} areas)`;
      }
      const same = got.filter((i) => answers[i.id][p] === 'same').length;
      return `${same}/${got.length} same (${Math.round((100 * same) / got.length)}%), ${got.length}/${items.length} scored`;
    });
    t.append(el('tr', {}, el('td', {}, LABEL[cat]), ...cells.map((c) => el('td', {}, c))));
  }
}

function render() {
  scoreTable();
  document.getElementById('cards').replaceChildren(...bench.items.map(card));
}

// OSM text is crowd-edited: a leading = + - @ would run as a spreadsheet formula.
const csvCell = (v) => {
  const s = String(v ?? '');
  return `"${(/^[=+\-@\t\r]/.test(s) ? `'${s}` : s).replaceAll('"', '""')}"`;
};
function download(name, rows) {
  const blob = new Blob([rows.map((r) => r.map(csvCell).join(',')).join('\n')], { type: 'text/csv' });
  el('a', { href: URL.createObjectURL(blob), download: name }).click();
}
document.getElementById('csv').addEventListener('click', () => download('benchmark_results.csv', [
  ['item_id', 'category', 'osm_id', 'ours', 'lon', 'lat', '2gis', 'yandex'],
  ...bench.items.map((i) => [i.id, i.category, i.osm_id, i.ours, i.lon, i.lat, answers[i.id]?.['2gis'], answers[i.id]?.yandex]),
]));
document.getElementById('tasks').addEventListener('click', () => download('survey_tasks.csv', [
  ['item_id', 'category', 'osm_id', 'ours', 'lat', 'lon', 'why', 'what to check on the street'],
  ...bench.items.filter((i) => {
    const a = answers[i.id] || {};
    return i.category === 'area_count'
      ? PROVIDERS.some((p) => typeof a[p] === 'number' && a[p] > i.ours)
      : PROVIDERS.some((p) => a[p] === 'different' || a[p] === 'missing');
  }).map((i) => [i.id, i.category, i.osm_id, i.ours, i.lat, i.lon,
    PROVIDERS.map((p) => `${p}: ${answers[i.id][p]}`).join('; '),
    { street_name: 'read the street sign', place: 'is it there, what is the sign name', address: 'read the house number plate', area_count: 'walk 50 m around, add every place you see' }[i.category]]),
]));
document.getElementById('reset').addEventListener('click', () => {
  if (confirm('Clear all benchmark answers in this browser?')) { answers = {}; save(); }
});
render();
