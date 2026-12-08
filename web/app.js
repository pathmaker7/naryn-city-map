// Offline map: every request goes to this same local server (data/, vendor/).
import * as maplibregl from './vendor/maplibre/maplibre-gl.mjs';

const FONT = ['Klokantech Noto Sans Regular'];
const LAYERS = ['boundary', 'roads', 'buildings', 'pois', 'addresses', 'review', 'candidates', 'field_cells', 'field_roads'];
const get = (f) => fetch(`data/${f}`).then((r) => {
  if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
  return r.json();
});

const [manifest, ...sets] = await Promise.all(['manifest.json', ...LAYERS.map((l) => `${l}.geojson`)].map(get));
const data = Object.fromEntries(LAYERS.map((l, i) => [l, sets[i]]));

document.getElementById('status').textContent =
  `OSM data as of ${manifest.source.osmosis_replication_timestamp} (Geofabrik). ` +
  `Area: relation ${manifest.boundary.relation}.`;

const roadWidth = ['match', ['get', 'highway'],
  ['trunk', 'primary'], 5, ['secondary', 'tertiary'], 4,
  ['residential', 'unclassified', 'living_street'], 2.5,
  ['footway', 'path', 'steps', 'pedestrian', 'track'], 1, 1.5];

const map = new maplibregl.Map({
  container: 'map',
  hash: true, // #zoom/lat/lon deep links (used by benchmark.html)
  // Fit the city only when no deep link is given, so the hash wins.
  ...(location.hash ? {} : { bounds: manifest.boundary.bounds_wgs84, fitBoundsOptions: { padding: 40 } }),
  attributionControl: false,
  style: {
    version: 8,
    // Absolute URL built by hand: new URL() would percent-encode the {tokens}.
    glyphs: `${location.href.replace(/[^/]*$/, '')}vendor/glyphs/{fontstack}/{range}.pbf`,
    sources: Object.fromEntries(LAYERS.map((l) => [l, { type: 'geojson', data: data[l] }])),
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#f2efe9' } },
      { id: 'city', type: 'fill', source: 'boundary', paint: { 'fill-color': '#fff', 'fill-opacity': 0.5 } },
      { id: 'city-line', type: 'line', source: 'boundary', paint: { 'line-color': '#9b59b6', 'line-dasharray': [3, 2], 'line-width': 1.5 } },
      { id: 'buildings', type: 'fill', source: 'buildings', paint: { 'fill-color': '#d9d0c9', 'fill-outline-color': '#b5aaa0' } },
      { id: 'roads-path', type: 'line', source: 'roads', filter: ['in', ['get', 'highway'], ['literal', ['footway', 'path', 'steps', 'pedestrian', 'track']]],
        paint: { 'line-color': '#a67c52', 'line-width': 1, 'line-dasharray': [2, 1] } },
      { id: 'roads-casing', type: 'line', source: 'roads', filter: ['!', ['in', ['get', 'highway'], ['literal', ['footway', 'path', 'steps', 'pedestrian', 'track']]]],
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#999', 'line-width': ['+', roadWidth, 1.5] } },
      { id: 'roads', type: 'line', source: 'roads', filter: ['!', ['in', ['get', 'highway'], ['literal', ['footway', 'path', 'steps', 'pedestrian', 'track']]]],
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': ['match', ['get', 'highway'], ['trunk', 'primary'], '#f7c873', ['secondary', 'tertiary'], '#fbe7a1', '#fff'], 'line-width': roadWidth } },
      { id: 'pois', type: 'circle', source: 'pois', minzoom: 14, paint: { 'circle-radius': 4, 'circle-color': '#2e86de', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } },
      { id: 'candidates', type: 'fill', source: 'candidates', layout: { visibility: 'none' }, paint: { 'fill-color': '#f39c12', 'fill-opacity': 0.6, 'fill-outline-color': '#b9770e' } },
      { id: 'field-cells', type: 'fill', source: 'field_cells', layout: { visibility: 'none' },
        paint: { 'fill-color': ['interpolate', ['linear'], ['get', 'tasks'], 0, '#fff5eb', 80, '#fd8d3c', 170, '#a63603'], 'fill-opacity': 0.45, 'fill-outline-color': '#a63603' } },
      { id: 'field-roads', type: 'line', source: 'field_roads', layout: { visibility: 'none' },
        paint: { 'line-color': '#7b3294', 'line-width': 4, 'line-dasharray': [1, 1] } },
      { id: 'review', type: 'circle', source: 'review', layout: { visibility: 'none' }, paint: { 'circle-radius': 6, 'circle-color': '#d7191c', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } },
      { id: 'road-labels', type: 'symbol', source: 'roads', minzoom: 14,
        layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11 },
        paint: { 'text-color': '#333', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } },
      { id: 'field-rank', type: 'symbol', source: 'field_cells', layout: { visibility: 'none', 'text-field': ['concat', '#', ['to-string', ['get', 'rank']]], 'text-font': FONT, 'text-size': 12 },
        paint: { 'text-color': '#7f2704', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } },
      { id: 'poi-labels', type: 'symbol', source: 'pois', minzoom: 16,
        layout: { 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 11, 'text-offset': [0, 1], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': '#1b4f72', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } },
    ],
  },
});
map.addControl(new maplibregl.NavigationControl());
map.addControl(new maplibregl.ScaleControl());
map.addControl(new maplibregl.AttributionControl({
  compact: false,
  customAttribution: [
    'Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, ODbL',
    'ML candidates: Microsoft Global ML Building Footprints, CDLA-Permissive-2.0',
    '<a href="https://maplibre.org/">MapLibre</a>',
  ],
}));
window.__map = map; // used by the offline test

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
function popupHtml(p) {
  const rows = Object.entries(p).filter(([, v]) => v !== null && v !== '' && v !== undefined);
  return `<table>${rows.map(([k, v]) => `<tr><td><b>${esc(k)}</b></td><td>${esc(v)}</td></tr>`).join('')}</table>`;
}
for (const id of ['field-roads', 'field-cells', 'review', 'candidates', 'pois', 'roads', 'roads-path', 'buildings']) {
  map.on('click', id, (e) => {
    const f = e.features[0];
    new maplibregl.Popup().setLngLat(e.lngLat).setHTML(popupHtml(f.properties)).addTo(map);
    e.originalEvent.stopPropagation?.();
  });
  map.on('mouseenter', id, () => { map.getCanvas().style.cursor = 'pointer'; });
  map.on('mouseleave', id, () => { map.getCanvas().style.cursor = ''; });
}

const toggle = (box, layer) => document.getElementById(box).addEventListener('change', (e) =>
  map.setLayoutProperty(layer, 'visibility', e.target.checked ? 'visible' : 'none'));
toggle('t-review', 'review');
toggle('t-cand', 'candidates');
for (const l of ['field-cells', 'field-roads', 'field-rank']) toggle('t-field', l);

// Local search over names and addresses; no geocoder.
const centre = (g) => {
  const c = g.type === 'Point' ? [g.coordinates] : g.type === 'LineString' ? g.coordinates
    : g.type === 'MultiLineString' ? g.coordinates.flat() : g.coordinates.flat(2);
  return c[Math.floor(c.length / 2)];
};
const index = [];
for (const [layer, kind] of [['pois', 'place'], ['roads', 'street'], ['addresses', 'address']]) {
  for (const f of data[layer].features) {
    const p = f.properties;
    const label = layer === 'addresses'
      ? [p['addr:street'], p['addr:housenumber']].filter(Boolean).join(' ')
      : p.name;
    if (!label) continue;
    const extra = [p['name:ky'], p['name:ru'], p['name:en'], p.kind, p.highway].filter(Boolean).join(' ');
    index.push({ label, sub: `${kind}${p.kind ? `: ${p.kind}` : ''} · ${p.osm_id}`, hay: `${label} ${extra}`.toLowerCase(), at: centre(f.geometry), p });
  }
}
const seen = new Set();
const unique = index.filter((r) => { const k = `${r.label}|${r.sub.split(' · ')[0]}`; if (r.sub.startsWith('street') && seen.has(k)) return false; seen.add(k); return true; });
const results = document.getElementById('results');
document.getElementById('q').addEventListener('input', (e) => {
  const q = e.target.value.trim().toLowerCase();
  results.innerHTML = '';
  if (q.length < 2) return;
  for (const r of unique.filter((r) => r.hay.includes(q)).slice(0, 30)) {
    const li = document.createElement('li');
    li.tabIndex = 0;
    li.innerHTML = `${esc(r.label)}<br><small>${esc(r.sub)}</small>`;
    const go = () => {
      map.flyTo({ center: r.at, zoom: 17 });
      new maplibregl.Popup().setLngLat(r.at).setHTML(popupHtml(r.p)).addTo(map);
    };
    li.addEventListener('click', go);
    li.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') go(); });
    results.appendChild(li);
  }
  if (!results.children.length) results.innerHTML = '<li><small>No match in the local data.</small></li>';
});
