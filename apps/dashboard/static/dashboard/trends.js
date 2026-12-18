(() => {
  const canvas = document.getElementById("trend-canvas");
  const data = document.getElementById("trend-data");
  const readout = document.getElementById("trend-readout");
  if (!canvas || !data || !readout) return;
  const { labels, rows } = JSON.parse(data.textContent);
  if (!rows.length) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const colors = ["#047857", "#1d4ed8", "#b45309"];
  const dashes = [[], [8, 4], [2, 4]];
  let plot = null;
  function draw(active = -1) {
    const width = canvas.clientWidth, height = canvas.clientHeight;
    if (!width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const peak = Math.max(0, ...rows.flatMap(row => row.slice(1)));
    const step = Math.max(1, Math.ceil(peak / 4));
    const max = step * 4;
    const left = Math.max(44, String(max).length * 8 + 16);
    const right = width - 16, top = 16, bottom = height - 42;
    const x = i => rows.length === 1 ? (left + right) / 2 : left + (right - left) * i / (rows.length - 1);
    const y = value => bottom - (bottom - top) * value / max;
    plot = { left, right, x };
    ctx.font = "12px system-ui, sans-serif";
    ctx.textBaseline = "middle";
    ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      ctx.strokeStyle = "#dce4e9";
      ctx.beginPath(); ctx.moveTo(left, y(i * step)); ctx.lineTo(right, y(i * step)); ctx.stroke();
      ctx.fillStyle = "#475569"; ctx.fillText(i * step, left - 8, y(i * step));
    }
    ctx.textAlign = "center";
    const stride = Math.max(1, Math.ceil(rows.length / Math.max(2, Math.floor((right - left) / 76))));
    rows.forEach((row, i) => {
      if (i % stride !== 0) return;
      const short = row[0].replace("Tuần từ ", "").replace(/\/\d{4}$/, "");
      ctx.fillText(short, x(i), bottom + 19, 74);
    });
    colors.forEach((color, series) => {
      ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 2.5; ctx.setLineDash(dashes[series]);
      ctx.beginPath();
      rows.forEach((row, i) => i ? ctx.lineTo(x(i), y(row[series + 1])) : ctx.moveTo(x(i), y(row[series + 1])));
      ctx.stroke(); ctx.setLineDash([]);
      if (rows.length <= 32) rows.forEach((row, i) => {
        ctx.beginPath(); ctx.arc(x(i), y(row[series + 1]), 3, 0, Math.PI * 2); ctx.fill();
      });
    });
    if (active >= 0) {
      ctx.strokeStyle = "#64748b"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x(active), top); ctx.lineTo(x(active), bottom); ctx.stroke();
      colors.forEach((color, i) => {
        ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x(active), y(rows[active][i + 1]), 5, 0, Math.PI * 2); ctx.fill();
      });
    }
  }
  function reset() {
    draw();
    readout.textContent = "Di chuyển chuột trên biểu đồ để xem số liệu từng kỳ.";
  }
  canvas.addEventListener("pointermove", event => {
    if (!plot) return;
    const local = event.clientX - canvas.getBoundingClientRect().left;
    const index = Math.max(0, Math.min(rows.length - 1, Math.round((local - plot.left) / Math.max(1, plot.right - plot.left) * (rows.length - 1))));
    draw(index);
    readout.textContent = rows[index][0] + " · " + labels.map((label, i) => label + ": " + rows[index][i + 1]).join(" · ");
  });
  canvas.addEventListener("pointerleave", reset);
  if (window.ResizeObserver) new ResizeObserver(() => draw()).observe(canvas);
  else window.addEventListener("resize", () => draw());
  draw();
})();
