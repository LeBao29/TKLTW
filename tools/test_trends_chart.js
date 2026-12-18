// Exercise chart drawing and interaction without relying on a CDN or browser binary.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname, "../apps/dashboard/static/dashboard/trends.js"), "utf8");
function run(rows) {
  const events = {};
  const coordinates = [];
  const calls = [];
  const ctx = {};
  for (const name of ["setTransform", "beginPath", "moveTo", "lineTo", "stroke", "fillText", "setLineDash", "arc", "fill"]) {
    ctx[name] = (...args) => {
      calls.push(name);
      if (["moveTo", "lineTo", "arc"].includes(name)) coordinates.push(...args.slice(0, 2));
    };
  }
  const canvas = {
    clientWidth: 650, clientHeight: 300,
    getContext: () => ctx,
    addEventListener: (name, fn) => { events[name] = fn; },
    getBoundingClientRect: () => ({ left: 0 }),
  };
  const readout = {};
  const data = { textContent: JSON.stringify({ labels: ["Ứng tuyển", "Chấp nhận", "Báo cáo"], rows }) };
  const document = { getElementById: id => ({ "trend-canvas": canvas, "trend-data": data, "trend-readout": readout })[id] };
  const window = { devicePixelRatio: 2, addEventListener: (name, fn) => { events[name] = fn; } };
  vm.runInNewContext(script, { document, window });
  assert.equal(canvas.width, 1300);
  assert(calls.includes("stroke"));
  events.pointermove({ clientX: 640 });
  assert(readout.textContent.includes(rows.at(-1)[0]));
  assert(readout.textContent.includes("Báo cáo: " + rows.at(-1)[3]));
  assert(coordinates.every(Number.isFinite));
  events.pointerleave();
  assert(readout.textContent.includes("Di chuyển chuột"));
  canvas.clientWidth = 320;
  events.resize();
  assert.equal(canvas.width, 640);
}
run([["01/12/2026", 0, 0, 0]]);
run([["01/12/2026", 4, 1, 0], ["02/12/2026", 0, 0, 3]]);
console.log("Trend chart: all assertions passed");
