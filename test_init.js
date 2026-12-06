// Minimal harness: execute the page script with stubbed DOM/Leaflet to catch
// initialization errors (the failure mode that made the UI look "disconnected").
const fs = require('fs'), vm = require('vm');

const code = fs.readFileSync(process.argv[2], 'utf8');

function mkEl() {
  return {
    className: '', textContent: '', value: '', innerHTML: '', dataset: {},
    style: {}, options: [], _presets: null,
  };
}

const els = {};
function getEl(id) { return els[id] || (els[id] = mkEl()); }

function chain() { return { addTo() { return this; }, setLatLng() { return this; }, remove() {} }; }

const mapStub = {
  setView() { return this; }, on() { return this; }, removeLayer() {},
  getZoom() { return 14; }, dragging: { enable() {}, disable() {} },
  addLayer() {}, zoomControl: {},
};

const L = {
  map() { return mapStub; },
  tileLayer() { return chain(); },
  polyline() { return chain(); },
  circleMarker() { return chain(); },
};

const sandbox = {
  console,
  L,
  document: { getElementById: getEl, addEventListener() {} },
  window: { addEventListener() {} },
  setInterval() { return 0; },
  setTimeout(f) { return 0; },
  fetch: async () => ({
    ok: true,
    json: async () => ({
      connected: true, playing: false, paused: false, loop: true, speed_kmh: 5,
      lat: 31.23, lng: 121.47, route: null, progress: 0, distance_m: 0,
      total_m: 0, error: null, presets: [{ name: 'p', lat: 1, lng: 2 }],
      routes: ['a.json'],
    }),
  }),
  prompt: () => 'x',
};

sandbox.globalThis = sandbox;
vm.createContext(sandbox);
try {
  vm.runInContext(code, sandbox, { filename: 'page.js' });
  // drive the public entry points the buttons call
  vm.runInContext("setMode('draw'); setMode('set'); pickPreset;", sandbox);
  console.log('INIT OK');
  console.log('setMode is function:', typeof sandbox.setMode === 'function');
  console.log('play is function:', typeof sandbox.play === 'function');
  console.log('saveRoute is function:', typeof sandbox.saveRoute === 'function');
  vm.runInContext(
    "render({connected:true,lat:31.23,lng:121.47,progress:0.1,routes:['a.json']," +
    "presets:[],distance_m:0,total_m:100,playing:true,paused:false,loop:true,route:'x'});",
    sandbox);
  console.log('conn text:', els['conn'] && els['conn'].textContent);
  console.log('pos text:', els['pos'] && els['pos'].textContent);
} catch (e) {
  console.log('INIT FAILED:', e.name, e.message);
  process.exit(1);
}
