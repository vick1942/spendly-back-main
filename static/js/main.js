// main.js — global vanilla JS (loaded on every page via base.html)

// ---------------------------------------------------------------- //
// Analytics: category doughnut chart (Canvas 2D, no libraries)      //
// ---------------------------------------------------------------- //
(function renderCategoryChart() {
  const canvas = document.getElementById("category-chart");
  const dataEl = document.getElementById("chart-data");
  if (!canvas || !dataEl) return; // not on the analytics page

  let data;
  try {
    data = JSON.parse(dataEl.textContent);
  } catch (e) {
    return;
  }
  if (!Array.isArray(data) || data.length === 0) return;

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  // Resolve a category's colour from the shared CSS tokens in style.css.
  const rootStyle = getComputedStyle(document.documentElement);
  function colourFor(name) {
    const key = "--cat-" + String(name).toLowerCase();
    const value = rootStyle.getPropertyValue(key).trim();
    return value || rootStyle.getPropertyValue("--cat-other").trim() || "#a0a0a0";
  }

  // Crisp rendering on high-DPI screens.
  const size = 320;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = size * dpr;
  canvas.height = size * dpr;
  canvas.style.width = size + "px";
  canvas.style.height = size + "px";
  ctx.scale(dpr, dpr);

  const cx = size / 2;
  const cy = size / 2;
  const outer = 132;
  const inner = 80;

  // Percentages are pre-computed server-side and sum to ~100.
  const totalPct = data.reduce((sum, seg) => sum + (seg.percent || 0), 0) || 100;

  let start = -Math.PI / 2; // start at 12 o'clock
  data.forEach(function (seg) {
    const angle = ((seg.percent || 0) / totalPct) * Math.PI * 2;
    if (angle <= 0) return;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, outer, start, start + angle);
    ctx.closePath();
    ctx.fillStyle = colourFor(seg.name);
    ctx.fill();
    start += angle;
  });

  // Punch a transparent hole to make it a doughnut (works on any background).
  ctx.globalCompositeOperation = "destination-out";
  ctx.beginPath();
  ctx.arc(cx, cy, inner, 0, Math.PI * 2);
  ctx.fill();
  ctx.globalCompositeOperation = "source-over";

  // Centre label: the dominant category.
  const top = data.slice().sort(function (a, b) {
    return (b.percent || 0) - (a.percent || 0);
  })[0];
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = rootStyle.getPropertyValue("--ink").trim() || "#0f0f0f";
  ctx.font = "700 26px 'DM Serif Display', Georgia, serif";
  ctx.fillText(top.percent + "%", cx, cy - 8);
  ctx.fillStyle = rootStyle.getPropertyValue("--ink-muted").trim() || "#6b6b6b";
  ctx.font = "500 12px 'DM Sans', system-ui, sans-serif";
  ctx.fillText(top.name, cx, cy + 16);
})();
