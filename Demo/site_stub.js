// Runs the built page without a browser, for the tests: node site_stub.js demo.html < expressions.json
// Each expression can use everything in Demo/site and page(id), which draws a project page and returns all HTML and text it wrote.
const fs = require('fs'),
  path = require('path'),
  vm = require('vm');
const file = process.argv[2],
  html = fs.readFileSync(file, 'utf8');
const part = (start, end) => html.slice(html.indexOf(start) + start.length, html.indexOf(end, html.indexOf(start)));
let written = [];
const asked = []; // every address the page wanted to load
const lists = { '.mapui button': [{}, {}, {}, {}], figure: [{ side: '0' }, { side: '1' }], '[data-part]': [{ part: 'ov' }] }; // the lists of elements that the page code relies on
const safe = (v) => String(v).replace(/</g, '&lt;'); // a browser never reads these two as HTML
// An element that accepts everything and remembers what was written into it.
function element(dataset = {}) {
  const own = {
    style: { setProperty() {} },
    dataset,
    classList: { add() {}, remove() {}, toggle() {} },
    isConnected: true,
    clientWidth: 600,
    clientHeight: 300,
    children: [],
    textContent: '',
  };
  own.getBoundingClientRect = () => ({ left: 0, top: 0, bottom: 0, width: 600, height: 300 });
  own.querySelectorAll = (what) => (lists[what] || []).map(element);
  own.querySelector = own.closest = () => element();
  own.contains = () => false;
  for (const f of ['setAttribute', 'removeAttribute', 'addEventListener', 'append', 'focus', 'scrollIntoView']) own[f] = () => {};
  own.setAttribute = (k, v) => written.push(`${k}="${safe(v)}"`);
  return new Proxy(own, {
    set(o, k, v) {
      if (k === 'innerHTML') written.push(String(v));
      if (k === 'textContent') written.push(safe(v));
      o[k] = v;
      return true;
    },
  });
}
const byId = { evidence: { textContent: part('<script id="evidence" type="application/json">', '</script>') } };
const context = {
  console,
  URL,
  URLSearchParams,
  AbortSignal,
  Image: function () {
    return element();
  },
  fetch: (url) => (asked.push(String(url)), new Promise(() => {})),
  setTimeout,
  clearTimeout,
  setInterval,
  clearInterval,
  document: {
    documentElement: element(),
    body: element(),
    title: '',
    fonts: { ready: Promise.resolve() },
    addEventListener() {},
    getElementById: (id) => (byId[id] ??= element()),
    querySelector: element,
    querySelectorAll: () => [],
    createElement: element,
  },
  location: { hash: '#/sources', hostname: 'localhost' },
  localStorage: { getItem: () => null, setItem() {} },
  addEventListener() {},
  removeEventListener() {},
  scrollTo() {},
  innerHeight: 800,
  devicePixelRatio: 1,
  scrollY: 0,
  innerWidth: 1280,
  onresize: null,
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  requestAnimationFrame() {},
  history: { state: null, replaceState() {} },
  sessionStorage: { getItem: () => null, setItem() {} },
  ResizeObserver: class {
    observe() {}
    disconnect() {}
  },
  IntersectionObserver: class {
    observe() {}
    disconnect() {}
  },
  milestone: {
    pages: {},
    show(name, draw) {
      this.pages[name] = draw;
    },
  },
};
context.window = context;
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(path.dirname(file), 'demo-dubai.js'), 'utf8'), context);
for (const m of html.matchAll(/<script data-feature="[^"]+">([\s\S]*?)<\/script>/g)) vm.runInContext(m[1], context);
vm.runInContext(html.slice(html.indexOf("'use strict';"), html.lastIndexOf('</script>')), context);
context.drawn = (draw) => {
  written = [];
  draw();
  return written.join('\n');
};
context.asked = asked;
vm.runInContext('const page = (id) => drawn(() => detail(id)), open = (hash) => ((location.hash = hash), drawn(route));', context);
const failed = [];
context.console = { ...console, error: (...a) => failed.push(a.join(' ')) };
const results = JSON.parse(fs.readFileSync(0, 'utf8')).map((x) => vm.runInContext(x, context));
// A page that keeps a timer running must not keep the test running.
Promise.all(results).then((all) => process.stdout.write(JSON.stringify({ results: all, failed }), () => process.exit()));
