// Offline map: every data and asset request goes to this same server (data/, vendor/).
// Links to openstreetmap.org (edit, note) open only when the user clicks them.
import * as maplibregl from './vendor/maplibre/maplibre-gl.mjs';

const FONT = ['Klokantech Noto Sans Regular'];
const LAYERS = ['boundary', 'landcover', 'waterways', 'roads', 'buildings', 'pois', 'addresses',
  'review', 'candidates', 'field_cells', 'field_roads'];
const get = (f) => fetch(`data/${f}`).then((r) => {
  if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
  return r.json();
});
const [manifest, ...sets] = await Promise.all(['manifest.json', ...LAYERS.map((l) => `${l}.geojson`)].map(get));
const data = Object.fromEntries(LAYERS.map((l, i) => [l, sets[i]]));

// ---------- categories ----------
const GROUPS = [
  ['food', 'Food', '#e8710a'], ['shops', 'Shops', '#1a73e8'], ['health', 'Health', '#d93025'],
  ['education', 'Education', '#8430ce'], ['money', 'Banks & ATMs', '#188038'], ['transport', 'Transport & fuel', '#5f6368'],
  ['hotels', 'Hotels', '#c5221f'], ['government', 'Government', '#174ea6'], ['leisure', 'Parks & sights', '#137333'],
  ['worship', 'Worship', '#795548'], ['utilities', 'Water & waste points', '#9aa0a6'], ['other', 'Other', '#9aa0a6'],
];
const GROUP = Object.fromEntries(GROUPS.map(([id, label, color]) => [id, { label, color }]));
const groupColor = ['match', ['get', 'group'], ...GROUPS.flatMap(([id, , c]) => [id, c]), '#9aa0a6'];
const DEFAULT_HIDDEN = ['utilities'];

// ---------- map ----------
const isPath = ['in', ['get', 'highway'], ['literal', ['footway', 'path', 'steps', 'pedestrian', 'track', 'cycleway']]];
const isMajor = ['in', ['get', 'highway'], ['literal', ['trunk', 'primary', 'trunk_link', 'primary_link']]];
const isMid = ['in', ['get', 'highway'], ['literal', ['secondary', 'tertiary', 'secondary_link', 'tertiary_link']]];
const width = (base) => ['interpolate', ['exponential', 1.6], ['zoom'], 12, ['*', base, 0.35], 15, base, 18, ['*', base, 4]];
const isWater = ['any', ['to-boolean', ['get', 'water']], ['==', ['get', 'natural'], 'water'], ['==', ['get', 'landuse'], 'reservoir']];
const roadW = ['case', isMajor, 6, isMid, 4.5, ['==', ['get', 'highway'], 'service'], 2, 3.2];
const landColor = ['match', ['coalesce', ['get', 'leisure'], ['get', 'landuse'], ['get', 'natural'], ''],
  ['park', 'grass', 'garden', 'meadow', 'recreation_ground', 'village_green', 'playground'], '#cfe8c0',
  ['wood', 'forest', 'scrub', 'tree_row'], '#b9dba6', ['cemetery'], '#d9e6d2', ['pitch', 'stadium', 'sports_centre'], '#c4e4c9',
  ['industrial', 'military', 'construction'], '#e9e4ec', ['retail', 'commercial'], '#f6e9e3', ['water', 'reservoir', 'basin'], '#a8d2f2',
  '#ecebe4'];

const map = new maplibregl.Map({
  container: 'map',
  hash: true, // #zoom/lat/lon deep links (used by benchmark.html)
  // Fit the city only when no deep link is given, so the hash wins.
  ...(location.hash ? {} : { bounds: manifest.boundary.bounds_wgs84, fitBoundsOptions: { padding: 30 } }),
  attributionControl: false,
  style: {
    version: 8,
    // Absolute URL built by hand: new URL() would percent-encode the {tokens}.
    glyphs: `${location.href.replace(/[#?].*$/, '').replace(/[^/]*$/, '')}vendor/glyphs/{fontstack}/{range}.pbf`,
    sources: Object.fromEntries(LAYERS.map((l) => [l, { type: 'geojson', data: data[l] }])),
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#f4f2ec' } },
      // Missing tags arrive as null properties, and ['has'] is true for null: test values instead.
      { id: 'land', type: 'fill', source: 'landcover', filter: ['!', isWater], paint: { 'fill-color': landColor } },
      { id: 'water', type: 'fill', source: 'landcover', filter: isWater, paint: { 'fill-color': '#a8d2f2' } },
      { id: 'waterways', type: 'line', source: 'waterways', paint: { 'line-color': '#8cc4ef', 'line-width': ['match', ['get', 'waterway'], 'river', 4, 1.5] } },
      { id: 'city-line', type: 'line', source: 'boundary', paint: { 'line-color': '#b39ddb', 'line-dasharray': [3, 2], 'line-width': 1.2 } },
      { id: 'buildings', type: 'fill', source: 'buildings', minzoom: 13, paint: { 'fill-color': '#e3dfd6', 'fill-outline-color': '#cbc4b6' } },
      { id: 'paths', type: 'line', source: 'roads', minzoom: 14, filter: isPath, paint: { 'line-color': '#b8a58f', 'line-width': 1, 'line-dasharray': [2, 1.5] } },
      { id: 'roads-casing', type: 'line', source: 'roads', filter: ['!', isPath], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': ['case', isMajor, '#e0a800', '#cfc8ba'], 'line-width': width(['+', roadW, 1.6]) } },
      { id: 'roads', type: 'line', source: 'roads', filter: ['!', isPath], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': ['case', isMajor, '#ffd35c', isMid, '#fff0b3', '#ffffff'], 'line-width': width(roadW) } },
      { id: 'field-cells', type: 'fill', source: 'field_cells', layout: { visibility: 'none' },
        paint: { 'fill-color': ['interpolate', ['linear'], ['get', 'tasks'], 0, '#fff5eb', 80, '#fd8d3c', 170, '#a63603'], 'fill-opacity': 0.45, 'fill-outline-color': '#a63603' } },
      { id: 'field-roads', type: 'line', source: 'field_roads', layout: { visibility: 'none' }, paint: { 'line-color': '#7b3294', 'line-width': 4, 'line-dasharray': [1, 1] } },
      { id: 'candidates', type: 'fill', source: 'candidates', layout: { visibility: 'none' }, paint: { 'fill-color': '#f39c12', 'fill-opacity': 0.6, 'fill-outline-color': '#b9770e' } },
      { id: 'road-labels', type: 'symbol', source: 'roads', minzoom: 14, filter: ['!', isPath],
        layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 12 },
        paint: { 'text-color': '#3c4043', 'text-halo-color': '#fff', 'text-halo-width': 1.6 } },
      { id: 'pois', type: 'circle', source: 'pois', minzoom: 13,
        filter: ['!', ['in', ['get', 'group'], ['literal', DEFAULT_HIDDEN]]],
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 13, 3, 17, 6.5], 'circle-color': groupColor,
                 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } },
      { id: 'poi-labels', type: 'symbol', source: 'pois', minzoom: 16,
        filter: ['all', ['has', 'name'], ['!', ['in', ['get', 'group'], ['literal', DEFAULT_HIDDEN]]]],
        layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11.5, 'text-offset': [0, 0.9], 'text-anchor': 'top',
                  'text-max-width': 9, 'text-optional': true },
        paint: { 'text-color': groupColor, 'text-halo-color': '#fff', 'text-halo-width': 1.6 } },
      { id: 'review', type: 'circle', source: 'review', layout: { visibility: 'none' }, paint: { 'circle-radius': 7, 'circle-color': '#d7191c', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2 } },
      { id: 'field-rank', type: 'symbol', source: 'field_cells', layout: { visibility: 'none', 'text-field': ['concat', '#', ['to-string', ['get', 'rank']]], 'text-font': FONT, 'text-size': 12 },
        paint: { 'text-color': '#7f2704', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } },
      { id: 'pick', type: 'circle', source: 'pois', filter: ['==', ['get', 'osm_id'], ''],
        paint: { 'circle-radius': 11, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#1a73e8', 'circle-stroke-width': 3 } },
    ],
  },
});
map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
map.addControl(new maplibregl.ScaleControl());
map.addControl(new maplibregl.AttributionControl({
  compact: matchMedia('(max-width: 720px)').matches, // phones: collapsed (i) button
  customAttribution: [
    'Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, ODbL',
    'ML candidates: Microsoft Global ML Building Footprints, CDLA-Permissive-2.0',
    '<a href="https://maplibre.org/">MapLibre</a>',
  ],
}));
window.__map = map; // used by the tests

// ---------- helpers ----------
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return e;
};
const body = $('body');
const human = (s) => String(s ?? '').replaceAll('_', ' ');
const osmType = (id) => ({ n: 'node', w: 'way', r: 'relation' })[id?.[0]];
// photo_overlay=mapillary opens the OSM editor (iD) with Mapillary street photos switched on.
const editUrl = (id) => `https://www.openstreetmap.org/edit?${osmType(id)}=${id.slice(1)}#photo_overlay=mapillary`;
const viewUrl = (id) => `https://www.openstreetmap.org/${osmType(id)}/${id.slice(1)}`;
const addUrl = ([lon, lat]) => `https://www.openstreetmap.org/edit#map=19/${lat.toFixed(6)}/${lon.toFixed(6)}&photo_overlay=mapillary`;
// Mapillary is only linked, never loaded: its API needs a key and runtime calls are out of scope.
const photosUrl = ([lon, lat]) => `https://www.mapillary.com/app/?lat=${lat.toFixed(6)}&lng=${lon.toFixed(6)}&z=17`;
const noteUrl = ([lon, lat]) => `https://www.openstreetmap.org/note/new#map=19/${lat.toFixed(6)}/${lon.toFixed(6)}`;
const centre = (g) => {
  const c = g.type === 'Point' ? [g.coordinates] : g.type === 'LineString' ? g.coordinates
    : g.type === 'MultiLineString' ? g.coordinates.flat() : g.type === 'Polygon' ? g.coordinates[0] : g.coordinates.flat(2);
  return c[Math.floor(c.length / 2)];
};
// OSM website tags are free text: link only http(s), never javascript: or data: URLs.
const webUrl = (s) => {
  try { const u = new URL(s); return ['http:', 'https:'].includes(u.protocol) ? u.href : null; } catch { return null; }
};
const address = (p) => [p['addr:street'], p['addr:housenumber']].filter(Boolean).join(' ');
const link = (href, text, cls = 'btn') => el('a', { href, textContent: text, className: cls, target: '_blank', rel: 'noopener' });

$('status').textContent = `OpenStreetMap data as of ${manifest.source.osmosis_replication_timestamp.slice(0, 10)}. `
  + 'Shows what OSM contains, not verified ground truth. Not for navigation.';

// ---------- search index ----------
const index = [];
const seenStreet = new Set();
for (const f of data.pois.features) {
  const p = f.properties;
  if (!p.name) continue;
  index.push({ kind: 'place', title: p.name, sub: `${GROUP[p.group]?.label ?? 'Place'} · ${human(p.kind)}`, group: p.group,
    hay: [p.name, p['name:ky'], p['name:ru'], p['name:en'], p.kind, address(p)].filter(Boolean).join(' ').toLowerCase(), f });
}
for (const f of data.roads.features) {
  const p = f.properties;
  if (!p.name || seenStreet.has(p.name)) continue;
  seenStreet.add(p.name);
  index.push({ kind: 'street', title: p.name, sub: 'Street', hay: [p.name, p['name:ky'], p['name:ru'], p['name:en']].filter(Boolean).join(' ').toLowerCase(), f });
}
for (const f of data.addresses.features) {
  const a = address(f.properties);
  if (a) index.push({ kind: 'address', title: a, sub: 'Address', hay: a.toLowerCase(), f });
}

// ---------- views ----------
let mode = 'map';
let activeGroup = null;

function listItem(r) {
  const color = r.kind === 'place' ? GROUP[r.group]?.color : r.kind === 'street' ? '#80868b' : '#bdc1c6';
  const b = el('button', { className: 'item' }, el('i', { className: 'dot', style: `background:${color}` }),
    el('div', {}, el('b', { textContent: r.title }), el('span', { textContent: r.sub })));
  b.addEventListener('click', () => open(r.f, r.kind));
  return b;
}

function showHome() {
  activeGroup = null;
  renderChips();
  setPoiFilter(null);
  body.replaceChildren(el('div', { className: 'hint' },
    `${data.pois.features.filter((f) => f.properties.name).length} named places, ${seenStreet.size} named streets, `
    + `${data.addresses.features.length} addresses from OpenStreetMap. Pick a category or type to search.`));
}

function showResults(q) {
  const hits = index.filter((r) => r.hay.includes(q)).slice(0, 60);
  body.replaceChildren(...(hits.length ? hits.map(listItem)
    : [el('div', { className: 'hint', textContent: 'Nothing found in the OpenStreetMap data. If it exists, you can add it: open "Improve the map".' })]));
}

function showGroup(g) {
  activeGroup = g;
  renderChips();
  setPoiFilter(g);
  const items = data.pois.features.filter((f) => f.properties.group === g)
    .sort((a, b) => (b.properties.name ? 1 : 0) - (a.properties.name ? 1 : 0) || String(a.properties.name).localeCompare(String(b.properties.name)));
  body.replaceChildren(...items.map((f) => listItem({ kind: 'place', group: g, f,
    title: f.properties.name || `Unnamed ${human(f.properties.kind)}`, sub: [human(f.properties.kind), address(f.properties)].filter(Boolean).join(' · ') })));
  const b = new maplibregl.LngLatBounds();
  items.forEach((f) => b.extend(centre(f.geometry)));
  if (!b.isEmpty()) map.fitBounds(b, { padding: 60, maxZoom: 16 });
}

function setPoiFilter(g) {
  const base = g ? ['==', ['get', 'group'], g] : ['!', ['in', ['get', 'group'], ['literal', DEFAULT_HIDDEN]]];
  map.setFilter('pois', base);
  map.setFilter('poi-labels', ['all', ['has', 'name'], base]);
}

function open(f, kind = 'place') {
  const p = f.properties;
  const at = centre(f.geometry);
  map.flyTo({ center: at, zoom: Math.max(map.getZoom(), 17) });
  map.setFilter('pick', ['==', ['get', 'osm_id'], kind === 'place' ? p.osm_id : '']);
  const rows = [
    ['Address', address(p)], ['Hours', p.opening_hours], ['Phone', p.phone || p['contact:phone']],
    ['Website', p.website && (webUrl(p.website) ? el('a', { href: webUrl(p.website), textContent: p.website, target: '_blank', rel: 'noopener' }) : p.website)],
    ['Cuisine', p.cuisine && human(p.cuisine)], ['Kyrgyz', p['name:ky']], ['Russian', p['name:ru']], ['English', p['name:en']],
    ['Road type', kind === 'street' && human(p.highway)], ['OSM object', p.osm_id && link(viewUrl(p.osm_id), p.osm_id, '')],
    ['Last edit', p.osm_timestamp && String(p.osm_timestamp).slice(0, 10)],
  ].filter(([, v]) => v);
  const title = p.name || (kind === 'address' ? address(p) : `Unnamed ${human(p.kind || p.highway || 'object')}`);
  const sub = kind === 'place' ? `${GROUP[p.group]?.label ?? 'Place'} · ${human(p.kind)}` : kind === 'street' ? 'Street' : 'Address';
  const back = el('button', { className: 'back', textContent: '← Back' });
  back.addEventListener('click', () => ($('q').value ? showResults($('q').value.trim().toLowerCase()) : activeGroup ? showGroup(activeGroup) : showHome()));
  body.replaceChildren(back, el('div', { className: 'card' },
    el('h2', { textContent: title }), el('div', { className: 'kind', textContent: sub }),
    el('dl', {}, ...rows.flatMap(([k, v]) => [el('dt', { textContent: k }), el('dd', {}, v)])),
    p.osm_id ? link(editUrl(p.osm_id), 'Fix this in OpenStreetMap', 'btn primary') : null,
    link(noteUrl(at), 'Report a problem (OSM note)'),
    link(photosUrl(at), 'Street photos here (Mapillary)'),
    el('div', { className: 'hint', style: 'padding:8px 0 0', textContent: 'Fix only what you have seen on the street. Never copy from 2GIS, Yandex or Google.' })));
}

function renderChips() {
  const counts = {};
  data.pois.features.forEach((f) => { counts[f.properties.group] = (counts[f.properties.group] || 0) + 1; });
  $('chips').replaceChildren(...GROUPS.filter(([id]) => counts[id] && id !== 'other').map(([id, label, color]) => {
    const c = el('button', { className: 'chip' }, el('i', { style: `background:${color}` }), label, el('small', { textContent: counts[id] }));
    c.dataset.group = id;
    c.setAttribute('aria-pressed', String(activeGroup === id));
    c.addEventListener('click', () => (activeGroup === id ? showHome() : showGroup(id)));
    return c;
  }));
}

// ---------- improve mode ----------
const TOGGLES = { 't-field': ['field-cells', 'field-roads', 'field-rank'], 't-review': ['review'], 't-cand': ['candidates'] };
function showImprove() {
  const toggle = (id, text) => {
    const box = el('input', { type: 'checkbox', id, checked: TOGGLES[id].some((l) => map.getLayoutProperty(l, 'visibility') === 'visible') });
    box.addEventListener('change', () => TOGGLES[id].forEach((l) => map.setLayoutProperty(l, 'visibility', box.checked ? 'visible' : 'none')));
    return el('label', {}, box, ` ${text}`);
  };
  const rule = el('div', { className: 'rule' }, el('b', { textContent: 'The one rule: ' }),
    'add or fix only what you have seen on the street (signs, house plates, shop fronts). '
    + 'Never copy from 2GIS, Yandex or Google: their terms forbid it and OpenStreetMap reverts it.');
  body.replaceChildren(rule,
    el('ol', { className: 'steps' },
      el('li', {}, el('b', { textContent: 'Measure. ' }), 'Score 60 sample items against 2GIS and Yandex: ',
        el('a', { href: 'benchmark.html', textContent: 'open the benchmark' }), '.'),
      el('li', {}, el('b', { textContent: 'Find where to walk. ' }), 'Blocks ranked #1 have the most gaps (no name, no house number). Purple dashes are unnamed roads.',
        toggle('t-field', 'Show field plan')),
      el('li', {}, el('b', { textContent: 'Fix on the street ' }), 'with free phone apps and a free OpenStreetMap account (',
        link('https://www.openstreetmap.org/user/new', 'create account', ''), '): Every Door for shops and house numbers, StreetComplete for quick questions.'),
      el('li', {}, el('b', { textContent: 'Map from street photos at home. ' }),
        'Film streets once with the free Mapillary phone app (walking or from a car). After upload, open any "Fix" or "Add" link: '
        + 'the OSM editor starts with Mapillary photos on, so you can read signs and house numbers at home. '
        + 'Mapillary terms (section 13) allow this for OpenStreetMap.'),
      el('li', {}, el('b', { textContent: 'Fix from a computer ' }), 'only what you already saw: click a place on the map for "Fix this", or click an empty spot for "Add a missing place here".'),
      el('li', {}, el('b', { textContent: 'Check warnings. ' }), toggle('t-review', 'Automated warnings (unreviewed)'),
        toggle('t-cand', 'Possible buildings missing from OSM (machine learning, unverified)')),
      el('li', {}, el('b', { textContent: 'Update this map ' }), 'the day after your edits: run ', el('code', { textContent: 'scripts/all.sh' }), ' and redeploy.')));
}

function setMode(m) {
  mode = m;
  $('tab-map').setAttribute('aria-selected', String(m === 'map'));
  $('tab-improve').setAttribute('aria-selected', String(m === 'improve'));
  $('search-box').hidden = m !== 'map';
  if (m === 'map') {
    // The normal map stays clean: improve layers only show in the Improve tab.
    Object.values(TOGGLES).flat().forEach((l) => map.setLayoutProperty(l, 'visibility', 'none'));
    showHome();
  } else showImprove();
}
$('tab-map').addEventListener('click', () => setMode('map'));
$('tab-improve').addEventListener('click', () => setMode('improve'));

$('q').addEventListener('input', (e) => {
  const q = e.target.value.trim().toLowerCase();
  if (q.length < 2) return activeGroup ? showGroup(activeGroup) : showHome();
  showResults(q);
});

// ---------- map clicks ----------
map.on('click', (e) => {
  const hit = map.queryRenderedFeatures(e.point, { layers: ['pois', 'review', 'candidates', 'field-roads', 'roads', 'buildings'] })[0];
  if (hit?.layer.id === 'pois') return open(hit, 'place');
  if (hit?.layer.id === 'roads' && mode === 'map') return open(hit, 'street');
  if (mode !== 'improve') return;
  const p = hit?.properties ?? {};
  const at = [e.lngLat.lng, e.lngLat.lat];
  const back = el('button', { className: 'back', textContent: '← Back to steps' });
  back.addEventListener('click', showImprove);
  const what = hit?.layer.id === 'review' ? `Automated warning: ${p.message}`
    : hit?.layer.id === 'candidates' ? 'Possible building missing from OSM (machine learning, unverified). Check it on the street.'
      : hit?.layer.id === 'field-roads' ? `Unnamed road. Hint to check on the sign: ${p.hint}`
        : 'Spot on the map.';
  body.replaceChildren(back, el('div', { className: 'card' }, el('h2', { textContent: 'Improve here' }),
    el('div', { className: 'kind', textContent: what }),
    p.osm_id ? link(editUrl(p.osm_id), 'Fix this object in OpenStreetMap', 'btn primary') : null,
    link(addUrl(at), 'Add a missing place here', p.osm_id ? 'btn' : 'btn primary'),
    link(noteUrl(at), 'Leave a note for local mappers'),
    link(photosUrl(at), 'Street photos here (Mapillary)'),
    el('div', { className: 'hint', style: 'padding:8px 0 0', textContent: 'Enter only what you saw yourself.' })));
});
for (const id of ['pois', 'roads', 'review', 'candidates', 'field-roads']) {
  map.on('mouseenter', id, () => { map.getCanvas().style.cursor = 'pointer'; });
  map.on('mouseleave', id, () => { map.getCanvas().style.cursor = ''; });
}

// Filters and layout changes need the style loaded first.
map.once('load', () => setMode('map'));
