(() => {
  "use strict";

  const ICONS = {
    utensils: '<path d="M4 3v7a2 2 0 0 0 4 0V3M6 10v11M16 3c0 5-2 7-2 9v9M20 3v18"/>',
    cart: '<circle cx="9" cy="20" r="1.5"/><circle cx="17" cy="20" r="1.5"/><path d="M3 4h2l2.4 11.2a1 1 0 0 0 1 .8h9.2a1 1 0 0 0 1-.8L20 8H6"/>',
    car: '<path d="M5 17h14M6 17l-1-5 2-5h10l2 5-1 5M7.5 14h.01M16.5 14h.01M6 17v2M18 17v2"/>',
    bolt: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    bag: '<path d="M6 8h12l1 12H5L6 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    heart: '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
    film: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 5v14M17 5v14M3 10h4M3 14h4M17 10h4M17 14h4"/>',
    book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 5.5V21.5"/>',
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    tag: '<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V4h9l8.6 8.6a1.1 1.1 0 0 1 0 1.4z"/><circle cx="7.5" cy="8.5" r="1"/>',
    coffee: '<path d="M17 8h1a3 3 0 0 1 0 6h-1"/><path d="M3 8h14v7a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V8z"/><path d="M6 2v3M10 2v3M14 2v3"/>',
    plane: '<path d="M21 16l-8-5V4a1 1 0 0 0-2 0v7l-8 5v2l8-2.5V20l-2 1.5V23l3-1 3 1v-1.5L13 20v-4.5l8 2.5z"/>',
  };

  const SWATCH_COLORS = [
    "#0f766e", "#0284c7", "#2563eb", "#d97706", "#b45309",
    "#be185d", "#059669", "#9a3412", "#475569", "#dc2626",
  ];

  const todayISO = () => {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  };

  const state = {
    period: "monthly",
    anchorDate: todayISO(),
    chartScope: "primary",
    chartType: "bar",
    filterCategoryId: "",
    filterSearch: "",
    selectedCategoryId: null,
    newCatColor: SWATCH_COLORS[0],
    newCatIcon: "tag",
    dashboard: null,
    chartHitBoxes: [],
    hoveredChartIdx: -1,
    confirmingClear: false,
  };

  const els = {};

  function cacheElements() {
    const ids = [
      "btn-categories", "btn-export", "btn-settings",
      "snap-daily", "snap-weekly", "snap-monthly", "snap-yearly",
      "snap-daily-val", "snap-weekly-val", "snap-monthly-val", "snap-yearly-val",
      "btn-prev", "btn-next", "btn-today",
      "active-period-label", "active-period-delta",
      "metric-avg-day", "metric-count", "metric-top-cat",
      "budget-banner", "budget-numbers", "budget-fill", "budget-status",
      "form-heading", "btn-cancel-edit", "expense-form", "edit-expense-id",
      "form-currency-symbol", "input-amount", "category-picker", "btn-quick-cat",
      "input-date", "input-payment", "input-note", "form-error", "btn-submit-expense",
      "trend-chart-title", "trend-chart-subtitle",
      "chart-scope-primary", "chart-scope-secondary",
      "chart-type-bar", "chart-type-line",
      "trend-chart-stage", "trend-canvas", "chart-tooltip",
      "btn-clear-cat-filter", "donut-svg", "donut-center-label", "donut-center-value",
      "category-bars", "ledger-summary", "filter-search", "filter-category", "ledger-container",
      "modal-categories", "category-form", "cat-new-name", "cat-color-swatches",
      "cat-icon-picker", "cat-form-error", "cat-manage-list",
      "modal-settings", "settings-form", "setting-currency", "setting-budget",
      "btn-seed-data", "btn-clear-data", "toast-region",
    ];
    ids.forEach((id) => {
      els[id] = document.getElementById(id);
    });
  }

  function iconSvg(name, size = 14) {
    const path = ICONS[name] || ICONS.tag;
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getLocale() {
    const code = state.dashboard?.settings?.currency_code || "INR";
    return code === "INR" ? "en-IN" : "en-US";
  }

  function getSymbol() {
    return state.dashboard?.settings?.currency_symbol || "₹";
  }

  function formatMoney(value, decimals = null) {
    const num = Number(value || 0);
    const code = state.dashboard?.settings?.currency_code || "INR";
    const frac = decimals !== null ? decimals : (Math.abs(num % 1) > 0.004 ? 2 : 0);
    if (code === "JPY") {
      return `${getSymbol()}${Math.round(num).toLocaleString("en-US")}`;
    }
    return `${getSymbol()}${num.toLocaleString(getLocale(), {
      minimumFractionDigits: frac,
      maximumFractionDigits: frac,
    })}`;
  }

  function formatCompact(value) {
    const num = Number(value || 0);
    const code = state.dashboard?.settings?.currency_code || "INR";
    if (code === "INR") {
      if (num >= 10000000) return `${getSymbol()}${(num / 10000000).toFixed(1).replace(/\.0$/, "")}Cr`;
      if (num >= 100000) return `${getSymbol()}${(num / 100000).toFixed(1).replace(/\.0$/, "")}L`;
      if (num >= 1000) return `${getSymbol()}${(num / 1000).toFixed(num >= 10000 ? 0 : 1).replace(/\.0$/, "")}k`;
    } else {
      if (num >= 1000000) return `${getSymbol()}${(num / 1000000).toFixed(1).replace(/\.0$/, "")}M`;
      if (num >= 1000) return `${getSymbol()}${(num / 1000).toFixed(num >= 10000 ? 0 : 1).replace(/\.0$/, "")}k`;
    }
    return `${getSymbol()}${Math.round(num)}`;
  }

  function formatDisplayDate(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  }

  function shiftAnchor(direction) {
    const [y, m, d] = state.anchorDate.split("-").map(Number);
    const dt = new Date(y, m - 1, d);
    if (state.period === "daily") {
      dt.setDate(dt.getDate() + direction);
    } else if (state.period === "weekly") {
      dt.setDate(dt.getDate() + direction * 7);
    } else if (state.period === "monthly") {
      dt.setDate(1);
      dt.setMonth(dt.getMonth() + direction);
    } else {
      dt.setFullYear(dt.getFullYear() + direction);
    }
    const ny = dt.getFullYear();
    const nm = String(dt.getMonth() + 1).padStart(2, "0");
    const nd = String(dt.getDate()).padStart(2, "0");
    state.anchorDate = `${ny}-${nm}-${nd}`;
  }

  function showToast(message, isError = false) {
    const node = document.createElement("div");
    node.className = `toast${isError ? " error" : ""}`;
    node.textContent = message;
    els["toast-region"].appendChild(node);
    setTimeout(() => {
      node.style.opacity = "0";
      node.style.transition = "opacity 0.2s ease";
      setTimeout(() => node.remove(), 220);
    }, 2800);
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const isJson = (res.headers.get("Content-Type") || "").includes("application/json");
    const data = isJson ? await res.json() : null;
    if (!res.ok) {
      throw new Error(data?.error || `Request failed (${res.status})`);
    }
    return data;
  }

  // -------------------------------------------------------------------
  // Load & Render Dashboard
  // -------------------------------------------------------------------
  async function loadDashboard() {
    const params = new URLSearchParams({
      period: state.period,
      date: state.anchorDate,
    });
    if (state.filterCategoryId) params.set("category_id", state.filterCategoryId);
    if (state.filterSearch.trim()) params.set("q", state.filterSearch.trim());

    try {
      const data = await api(`/api/dashboard?${params.toString()}`);
      state.dashboard = data;
      if (!state.selectedCategoryId || !data.categories.some((c) => c.id === state.selectedCategoryId)) {
        state.selectedCategoryId = data.categories[0]?.id || null;
      }
      renderAll();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderAll() {
    const d = state.dashboard;
    if (!d) return;

    // Currency prefix
    els["form-currency-symbol"].textContent = d.settings.currency_symbol;

    // Snapshot cards
    ["daily", "weekly", "monthly", "yearly"].forEach((p) => {
      els[`snap-${p}`].classList.toggle("active", state.period === p);
      els[`snap-${p}-val`].textContent = formatMoney(d.snapshots[p]);
    });

    // Navigator bar
    els["active-period-label"].textContent = d.label;
    const deltaEl = els["active-period-delta"];
    if (d.delta_percent === null) {
      deltaEl.className = "delta-badge up";
      deltaEl.textContent = "New spending";
    } else if (d.delta_percent > 0) {
      deltaEl.className = "delta-badge up";
      deltaEl.textContent = `↑ ${d.delta_percent}% vs prev`;
    } else if (d.delta_percent < 0) {
      deltaEl.className = "delta-badge down";
      deltaEl.textContent = `↓ ${Math.abs(d.delta_percent)}% vs prev`;
    } else {
      deltaEl.className = "delta-badge flat";
      deltaEl.textContent = "Same as prev";
    }

    els["metric-avg-day"].textContent = formatMoney(d.avg_per_day);
    els["metric-count"].textContent = String(d.count);
    els["metric-top-cat"].textContent = d.top_category ? d.top_category.name : "—";

    // Budget progress banner
    if (d.budget.limit > 0) {
      els["budget-banner"].classList.remove("hidden");
      els["budget-numbers"].textContent = `${formatMoney(d.budget.spent)} of ${formatMoney(d.budget.limit)}`;
      const pct = Math.min(100, Math.max(0, d.budget.percent));
      const fill = els["budget-fill"];
      fill.style.width = `${pct}%`;
      const statusEl = els["budget-status"];
      if (d.budget.percent > 100) {
        fill.className = "budget-fill over";
        statusEl.className = "budget-status over";
        statusEl.textContent = `Over by ${formatMoney(Math.abs(d.budget.remaining))} (${d.budget.percent}%)`;
      } else if (d.budget.percent >= 80) {
        fill.className = "budget-fill warn";
        statusEl.className = "budget-status warn";
        statusEl.textContent = `${formatMoney(d.budget.remaining)} left (${d.budget.percent}%)`;
      } else {
        fill.className = "budget-fill";
        statusEl.className = "budget-status";
        statusEl.textContent = `${formatMoney(d.budget.remaining)} left (${d.budget.percent}%)`;
      }
    } else {
      els["budget-banner"].classList.add("hidden");
    }

    // Category picker in Add Expense form
    renderCategoryPicker();
    renderFilterCategories();
    renderTrendChart();
    renderBreakdown();
    renderLedger();
    renderSettingsModal();
    if (!els["modal-categories"].classList.contains("hidden")) {
      renderManageCategoriesList();
    }
  }

  function renderCategoryPicker() {
    const cats = state.dashboard.categories;
    els["category-picker"].innerHTML = cats
      .map((c) => {
        const selected = c.id === state.selectedCategoryId ? "selected" : "";
        return `
          <button
            type="button"
            class="cat-option ${selected}"
            data-cat-id="${c.id}"
            role="radio"
            aria-checked="${selected ? "true" : "false"}"
            title="${escapeHtml(c.name)}"
          >
            <span class="cat-icon-dot" style="background:${escapeHtml(c.color)}">${iconSvg(c.icon, 13)}</span>
            <span class="cat-label">${escapeHtml(c.name)}</span>
          </button>
        `;
      })
      .join("");
  }

  function renderFilterCategories() {
    const current = state.filterCategoryId;
    const opts = [`<option value="">All categories</option>`];
    state.dashboard.categories.forEach((c) => {
      const sel = String(c.id) === String(current) ? "selected" : "";
      opts.push(`<option value="${c.id}" ${sel}>${escapeHtml(c.name)}</option>`);
    });
    els["filter-category"].innerHTML = opts.join("");
    els["btn-clear-cat-filter"].classList.toggle("hidden", !state.filterCategoryId);
  }

  // -------------------------------------------------------------------
  // Interactive Trend Graph (HTML5 Canvas with retina DPR scaling)
  // -------------------------------------------------------------------
  function renderTrendChart() {
    const d = state.dashboard;
    if (!d) return;

    const chartObj = d.charts[state.chartScope] || d.charts.primary;
    const series = chartObj.series || [];

    els["trend-chart-title"].textContent = chartObj.title;
    els["chart-scope-primary"].classList.toggle("active", state.chartScope === "primary");
    els["chart-scope-secondary"].classList.toggle("active", state.chartScope === "secondary");
    els["chart-type-bar"].classList.toggle("active", state.chartType === "bar");
    els["chart-type-line"].classList.toggle("active", state.chartType === "line");

    // Set clear scope button labels
    const scopeLabels = {
      daily: ["14 Days", "12 Weeks"],
      weekly: ["This Week", "12 Weeks"],
      monthly: ["Daily", "12 Months"],
      yearly: ["Months", "All Years"],
    }[state.period] || ["Current", "History"];
    els["chart-scope-primary"].textContent = scopeLabels[0];
    els["chart-scope-secondary"].textContent = scopeLabels[1];

    const stage = els["trend-chart-stage"];
    const canvas = els["trend-canvas"];
    const rect = stage.getBoundingClientRect();
    const width = Math.max(260, Math.floor(rect.width));
    const height = Math.max(190, Math.floor(rect.height));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const pad = { top: 20, right: 16, bottom: 32, left: 58 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const maxVal = Math.max(100, ...series.map((p) => p.total));
    const niceMax = computeNiceMax(maxVal);
    const ticks = 4;

    // Horizontal gridlines & Y labels
    ctx.font = "500 11px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let i = 0; i <= ticks; i++) {
      const ratio = i / ticks;
      const y = pad.top + plotH - ratio * plotH;
      const value = niceMax * ratio;

      ctx.beginPath();
      ctx.strokeStyle = i === 0 ? "#d9d2c4" : "#f0ece4";
      ctx.lineWidth = 1;
      ctx.moveTo(pad.left, Math.round(y) + 0.5);
      ctx.lineTo(width - pad.right, Math.round(y) + 0.5);
      ctx.stroke();

      ctx.fillStyle = "#6e7c85";
      ctx.fillText(i === 0 ? `${getSymbol()}0` : formatCompact(value), pad.left - 9, y);
    }

    state.chartHitBoxes = [];
    if (!series.length) return;

    const n = series.length;
    const slotW = plotW / n;
    const labelStep = n > 20 ? 3 : n > 12 ? 2 : 1;

    if (state.chartType === "bar") {
      const barW = Math.max(4, Math.min(34, slotW * 0.62));
      series.forEach((pt, idx) => {
        const cx = pad.left + slotW * idx + slotW / 2;
        const barH = pt.total > 0 ? Math.max(3, (pt.total / niceMax) * plotH) : 0;
        const x = cx - barW / 2;
        const y = pad.top + plotH - barH;
        const isHovered = idx === state.hoveredChartIdx;

        // Subtle hover column wash
        if (isHovered) {
          ctx.fillStyle = "rgba(15, 118, 110, 0.06)";
          ctx.fillRect(pad.left + slotW * idx, pad.top, slotW, plotH);
        }

        if (barH > 0) {
          const r = Math.min(5, barW / 2, barH);
          ctx.fillStyle = isHovered
            ? "#0b5f58"
            : pt.active
              ? "#0f766e"
              : "#8cc5be";
          drawRoundedTopRect(ctx, x, y, barW, barH, r);
          ctx.fill();
        } else {
          ctx.fillStyle = "#e8e3d9";
          ctx.fillRect(x, pad.top + plotH - 2, barW, 2);
        }

        state.chartHitBoxes.push({
          idx,
          x0: pad.left + slotW * idx,
          x1: pad.left + slotW * (idx + 1),
          cx,
          cy: barH > 0 ? y : pad.top + plotH - 4,
          point: pt,
        });
      });
    } else {
      const pts = series.map((pt, idx) => {
        const cx = n === 1 ? pad.left + plotW / 2 : pad.left + (plotW * idx) / (n - 1);
        const cy = pad.top + plotH - (pt.total / niceMax) * plotH;
        return { cx, cy, pt, idx };
      });

      // Area gradient fill
      const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
      grad.addColorStop(0, "rgba(15, 118, 110, 0.22)");
      grad.addColorStop(1, "rgba(15, 118, 110, 0.01)");
      ctx.beginPath();
      ctx.moveTo(pts[0].cx, pad.top + plotH);
      pts.forEach((p) => ctx.lineTo(p.cx, p.cy));
      ctx.lineTo(pts[pts.length - 1].cx, pad.top + plotH);
      ctx.closePath();
      ctx.fillStyle = grad;
      ctx.fill();

      // Stroke line
      ctx.beginPath();
      ctx.lineWidth = 2.4;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      ctx.strokeStyle = "#0f766e";
      pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.cx, p.cy) : ctx.lineTo(p.cx, p.cy)));
      ctx.stroke();

      // Hover guide line
      if (state.hoveredChartIdx >= 0 && pts[state.hoveredChartIdx]) {
        const hp = pts[state.hoveredChartIdx];
        ctx.beginPath();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = "#94a3a8";
        ctx.lineWidth = 1;
        ctx.moveTo(hp.cx, pad.top);
        ctx.lineTo(hp.cx, pad.top + plotH);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Data points
      pts.forEach(({ cx, cy, pt, idx }) => {
        const isHovered = idx === state.hoveredChartIdx;
        if (isHovered || pt.active || n <= 14) {
          ctx.beginPath();
          ctx.arc(cx, cy, isHovered ? 5.5 : pt.active ? 4.5 : 3, 0, Math.PI * 2);
          ctx.fillStyle = isHovered || pt.active ? "#0f766e" : "#ffffff";
          ctx.fill();
          ctx.lineWidth = 2;
          ctx.strokeStyle = isHovered || pt.active ? "#ffffff" : "#0f766e";
          ctx.stroke();
        }
        const half = n === 1 ? plotW / 2 : plotW / (2 * (n - 1));
        state.chartHitBoxes.push({
          idx,
          x0: cx - half,
          x1: cx + half,
          cx,
          cy,
          point: pt,
        });
      });
    }

    // X-axis labels
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    series.forEach((pt, idx) => {
      if (idx % labelStep !== 0 && idx !== n - 1 && !pt.active) return;
      const cx = state.chartHitBoxes[idx]?.cx ?? pad.left;
      ctx.fillStyle = pt.active || idx === state.hoveredChartIdx ? "#162229" : "#6e7c85";
      ctx.font = pt.active
        ? "700 11px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
        : "500 11px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
      ctx.fillText(pt.label, cx, pad.top + plotH + 10);
    });
  }

  function computeNiceMax(raw) {
    if (raw <= 0) return 100;
    const exp = Math.floor(Math.log10(raw));
    const base = Math.pow(10, exp);
    const frac = raw / base;
    let nice;
    if (frac <= 1) nice = 1;
    else if (frac <= 2) nice = 2;
    else if (frac <= 2.5) nice = 2.5;
    else if (frac <= 5) nice = 5;
    else nice = 10;
    return nice * base;
  }

  function drawRoundedTopRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x, y + h);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h);
    ctx.closePath();
  }

  function handleChartMove(e) {
    const canvas = els["trend-canvas"];
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const hit = state.chartHitBoxes.find((b) => mx >= b.x0 && mx <= b.x1);
    const tt = els["chart-tooltip"];

    if (!hit) {
      if (state.hoveredChartIdx !== -1) {
        state.hoveredChartIdx = -1;
        renderTrendChart();
      }
      tt.classList.add("hidden");
      return;
    }

    if (state.hoveredChartIdx !== hit.idx) {
      state.hoveredChartIdx = hit.idx;
      renderTrendChart();
    }

    const pt = hit.point;
    const countText = pt.count === 1 ? "1 entry" : `${pt.count} entries`;
    tt.innerHTML = `<div class="tt-sub">${escapeHtml(pt.full_label)}</div><strong>${formatMoney(pt.total)}</strong><div class="tt-sub">${countText}</div>`;
    const clampedX = Math.max(66, Math.min(rect.width - 66, hit.cx));
    const clampedY = Math.max(58, hit.cy - 10);
    tt.style.left = `${clampedX}px`;
    tt.style.top = `${clampedY}px`;
    tt.classList.remove("hidden");
  }

  function handleChartLeave() {
    els["chart-tooltip"].classList.add("hidden");
    if (state.hoveredChartIdx !== -1) {
      state.hoveredChartIdx = -1;
      renderTrendChart();
    }
  }

  function handleChartClick(e) {
    const rect = els["trend-canvas"].getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const hit = state.chartHitBoxes.find((b) => mx >= b.x0 && mx <= b.x1);
    if (!hit || !hit.point.anchor_date) return;

    state.anchorDate = hit.point.anchor_date;
    if (state.chartScope === "secondary") {
      if (state.period === "daily" || state.period === "weekly") state.period = "weekly";
      else if (state.period === "monthly") state.period = "monthly";
      else if (state.period === "yearly") state.period = "yearly";
      state.chartScope = "primary";
    } else if (state.period === "yearly") {
      state.period = "monthly";
    } else if (state.period === "monthly" || state.period === "weekly") {
      state.period = "daily";
    }
    loadDashboard();
  }

  // -------------------------------------------------------------------
  // Category Breakdown Donut & Ranked Bars
  // -------------------------------------------------------------------
  function renderBreakdown() {
    const d = state.dashboard;
    const cats = d.by_category || [];
    const total = d.total || 0;
    const svg = els["donut-svg"];
    const barsEl = els["category-bars"];

    els["donut-center-label"].textContent = "Total";
    els["donut-center-value"].textContent = formatMoney(total);

    const cx = 100;
    const cy = 100;
    const r = 74;
    const strokeW = 24;
    const circumference = 2 * Math.PI * r;

    if (!cats.length || total <= 0) {
      svg.innerHTML = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#ece8df" stroke-width="${strokeW}"></circle>`;
      barsEl.innerHTML = `<p class="breakdown-empty">No spending recorded for this period yet.</p>`;
      return;
    }

    let offset = 0;
    const slices = cats.map((cat) => {
      const frac = cat.total / total;
      const len = Math.max(0, frac * circumference);
      const active = String(state.filterCategoryId) === String(cat.category_id);
      const svgSlice = `
        <circle
          class="donut-slice"
          cx="${cx}" cy="${cy}" r="${r}"
          fill="none"
          stroke="${escapeHtml(cat.color)}"
          stroke-width="${active ? strokeW + 5 : strokeW}"
          stroke-dasharray="${len} ${circumference}"
          stroke-dashoffset="${-offset}"
          transform="rotate(-90 ${cx} ${cy})"
          data-cat-id="${cat.category_id}"
          data-cat-name="${escapeHtml(cat.name)}"
          data-cat-total="${cat.total}"
        ></circle>
      `;
      offset += len;
      return svgSlice;
    });
    svg.innerHTML = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#f0ece4" stroke-width="${strokeW}"></circle>${slices.join("")}`;

    barsEl.innerHTML = cats
      .map((cat) => {
        const isActive = String(state.filterCategoryId) === String(cat.category_id);
        return `
          <div class="cat-bar-row ${isActive ? "active" : ""}" data-cat-id="${cat.category_id}" title="Click to filter expenses by ${escapeHtml(cat.name)}">
            <div class="cat-bar-head">
              <span class="cat-icon-dot" style="background:${escapeHtml(cat.color)}">${iconSvg(cat.icon, 13)}</span>
              <span class="cat-bar-name">${escapeHtml(cat.name)}</span>
              <span class="cat-bar-count">${cat.count}</span>
            </div>
            <div class="cat-bar-amount tabular">
              ${formatMoney(cat.total)}<span class="cat-bar-share">${cat.share}%</span>
            </div>
            <div class="cat-bar-track">
              <div class="cat-bar-fill" style="width:${Math.max(2, cat.share)}%; background:${escapeHtml(cat.color)}"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // -------------------------------------------------------------------
  // Expense Ledger Table
  // -------------------------------------------------------------------
  function renderLedger() {
    const d = state.dashboard;
    const rows = d.expenses || [];
    els["ledger-summary"].textContent = `${rows.length} ${rows.length === 1 ? "entry" : "entries"} in ${d.label}`;

    if (rows.length === 0) {
      const noRecordsEver = d.total_records === 0;
      els["ledger-container"].innerHTML = noRecordsEver
        ? `
          <div class="empty-state">
            <h4>Your expense ledger is empty</h4>
            <p>Add your first daily expense using the calculator on the left, or load sample data to explore daily, weekly, monthly, and yearly graphs right away.</p>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary" id="btn-empty-seed">Load Sample Data</button>
            </div>
          </div>
        `
        : `
          <div class="empty-state">
            <h4>No expenses match this view</h4>
            <p>Try another date range, clear your search/category filter, or record a new expense for this period.</p>
          </div>
        `;
      const seedBtn = document.getElementById("btn-empty-seed");
      if (seedBtn) seedBtn.addEventListener("click", seedSampleData);
      return;
    }

    const trs = rows
      .map(
        (r) => `
        <tr>
          <td class="expense-date-cell tabular">${formatDisplayDate(r.expense_date)}</td>
          <td>
            <span class="cat-pill">
              <span class="cat-pill-dot" style="background:${escapeHtml(r.category_color)}"></span>
              ${escapeHtml(r.category_name)}
            </span>
          </td>
          <td class="expense-note-cell ${r.note ? "" : "expense-note-empty"}">
            ${r.note ? escapeHtml(r.note) : "—"}
          </td>
          <td><span class="payment-pill">${escapeHtml(r.payment_method)}</span></td>
          <td class="num expense-amount-cell tabular">${formatMoney(r.amount)}</td>
          <td>
            <div class="row-actions">
              <button type="button" class="row-btn" data-edit-id="${r.id}" title="Edit expense" aria-label="Edit expense">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
              </button>
              <button type="button" class="row-btn danger" data-delete-id="${r.id}" title="Delete expense" aria-label="Delete expense">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/></svg>
              </button>
            </div>
          </td>
        </tr>
      `
      )
      .join("");

    els["ledger-container"].innerHTML = `
      <div class="ledger-table-wrap">
        <table class="ledger-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Category</th>
              <th>Note</th>
              <th>Payment</th>
              <th class="num">Amount</th>
              <th class="num">Actions</th>
            </tr>
          </thead>
          <tbody>${trs}</tbody>
        </table>
      </div>
    `;
  }

  // -------------------------------------------------------------------
  // Expense Form (Create / Edit)
  // -------------------------------------------------------------------
  function startEditExpense(expenseId) {
    const exp = state.dashboard?.expenses?.find((r) => r.id === expenseId);
    if (!exp) return;

    els["edit-expense-id"].value = String(exp.id);
    els["input-amount"].value = String(exp.amount);
    state.selectedCategoryId = exp.category_id;
    els["input-date"].value = exp.expense_date;
    els["input-payment"].value = exp.payment_method;
    els["input-note"].value = exp.note || "";
    els["form-heading"].textContent = "Edit Expense";
    els["btn-submit-expense"].textContent = "Save Changes";
    els["btn-cancel-edit"].classList.remove("hidden");
    els["form-error"].classList.add("hidden");
    renderCategoryPicker();
    els["input-amount"].focus();
    els["input-amount"].select();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function resetExpenseForm() {
    els["edit-expense-id"].value = "";
    els["input-amount"].value = "";
    els["input-note"].value = "";
    els["input-date"].value = state.anchorDate || todayISO();
    els["form-heading"].textContent = "Add Expense";
    els["btn-submit-expense"].textContent = "Add Expense";
    els["btn-cancel-edit"].classList.add("hidden");
    els["form-error"].classList.add("hidden");
  }

  async function submitExpense(e) {
    e.preventDefault();
    const errEl = els["form-error"];
    errEl.classList.add("hidden");

    const amount = parseFloat(els["input-amount"].value);
    if (!amount || amount <= 0) {
      errEl.textContent = "Enter an amount greater than 0.";
      errEl.classList.remove("hidden");
      els["input-amount"].focus();
      return;
    }

    if (!state.selectedCategoryId) {
      errEl.textContent = "Please choose a category.";
      errEl.classList.remove("hidden");
      return;
    }

    const payload = {
      amount,
      category_id: state.selectedCategoryId,
      expense_date: els["input-date"].value || todayISO(),
      payment_method: els["input-payment"].value,
      note: els["input-note"].value.trim(),
    };

    const editId = els["edit-expense-id"].value;
    try {
      if (editId) {
        await api(`/api/expenses/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Expense updated");
      } else {
        await api("/api/expenses", { method: "POST", body: JSON.stringify(payload) });
        showToast(`Added ${formatMoney(amount)}`);
        state.anchorDate = payload.expense_date;
      }
      resetExpenseForm();
      await loadDashboard();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  async function deleteExpense(expenseId) {
    try {
      await api(`/api/expenses/${expenseId}`, { method: "DELETE" });
      if (els["edit-expense-id"].value === String(expenseId)) resetExpenseForm();
      showToast("Expense deleted");
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // -------------------------------------------------------------------
  // Categories Modal
  // -------------------------------------------------------------------
  function openModal(id) {
    els[id].classList.remove("hidden");
  }

  function closeModal(id) {
    els[id].classList.add("hidden");
    if (id === "modal-settings") {
      state.confirmingClear = false;
      els["btn-clear-data"].textContent = "Clear All Expenses";
    }
  }

  function renderCategorySwatches() {
    els["cat-color-swatches"].innerHTML = SWATCH_COLORS.map(
      (hex) => `
        <button type="button" class="swatch-btn ${hex === state.newCatColor ? "selected" : ""}"
          style="background:${hex}" data-color="${hex}" aria-label="Color ${hex}"></button>
      `
    ).join("");

    els["cat-icon-picker"].innerHTML = Object.keys(ICONS).map(
      (key) => `
        <button type="button" class="icon-btn-opt ${key === state.newCatIcon ? "selected" : ""}"
          data-icon="${key}" title="${key}" aria-label="Icon ${key}">${iconSvg(key, 15)}</button>
      `
    ).join("");
  }

  function renderManageCategoriesList() {
    const cats = state.dashboard?.categories || [];
    els["cat-manage-list"].innerHTML = cats
      .map(
        (c) => `
        <li class="cat-manage-item">
          <div class="cat-manage-left">
            <span class="cat-icon-dot" style="background:${escapeHtml(c.color)}">${iconSvg(c.icon, 13)}</span>
            <div>
              <strong>${escapeHtml(c.name)}</strong>
              <div class="cat-manage-meta tabular">${c.expense_count} ${c.expense_count === 1 ? "entry" : "entries"} · ${formatMoney(c.total_spent)}</div>
            </div>
          </div>
          <button type="button" class="row-btn danger" data-del-cat="${c.id}" title="Delete category" aria-label="Delete ${escapeHtml(c.name)}">
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/></svg>
          </button>
        </li>
      `
      )
      .join("");
  }

  async function addCategory(e) {
    e.preventDefault();
    const errEl = els["cat-form-error"];
    errEl.classList.add("hidden");
    const name = els["cat-new-name"].value.trim();
    if (!name) {
      errEl.textContent = "Enter a category name.";
      errEl.classList.remove("hidden");
      return;
    }
    try {
      const created = await api("/api/categories", {
        method: "POST",
        body: JSON.stringify({ name, color: state.newCatColor, icon: state.newCatIcon }),
      });
      els["cat-new-name"].value = "";
      state.selectedCategoryId = created.id;
      showToast(`Created category "${created.name}"`);
      await loadDashboard();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  async function removeCategory(catId) {
    const cats = state.dashboard?.categories || [];
    const target = cats.find((c) => c.id === catId);
    if (!target) return;

    let url = `/api/categories/${catId}`;
    if (target.expense_count > 0) {
      const fallback = cats.find((c) => c.id !== catId && c.name.toLowerCase() === "other") || cats.find((c) => c.id !== catId);
      if (!fallback) {
        showToast("At least one category must remain.", true);
        return;
      }
      url += `?reassign_to=${fallback.id}`;
    }

    try {
      await api(url, { method: "DELETE" });
      if (String(state.filterCategoryId) === String(catId)) state.filterCategoryId = "";
      if (state.selectedCategoryId === catId) state.selectedCategoryId = null;
      showToast(`Removed category "${target.name}"`);
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // -------------------------------------------------------------------
  // Settings & Data Tools
  // -------------------------------------------------------------------
  function renderSettingsModal() {
    const s = state.dashboard?.settings;
    if (!s) return;
    els["setting-currency"].innerHTML = s.currencies
      .map(
        (c) => `<option value="${c.code}" ${c.code === s.currency_code ? "selected" : ""}>${c.symbol} — ${c.name} (${c.code})</option>`
      )
      .join("");
    els["setting-budget"].value = s.monthly_budget > 0 ? String(s.monthly_budget) : "";
  }

  async function saveSettings(e) {
    e.preventDefault();
    try {
      await api("/api/settings", {
        method: "PUT",
        body: JSON.stringify({
          currency_code: els["setting-currency"].value,
          monthly_budget: els["setting-budget"].value || 0,
        }),
      });
      closeModal("modal-settings");
      showToast("Settings saved");
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function seedSampleData() {
    try {
      const res = await api("/api/seed", {
        method: "POST",
        body: JSON.stringify({ anchor_date: todayISO() }),
      });
      state.anchorDate = todayISO();
      closeModal("modal-settings");
      showToast(`Loaded ${res.seeded} sample expenses`);
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function clearAllExpenses() {
    if (!state.confirmingClear) {
      state.confirmingClear = true;
      els["btn-clear-data"].textContent = "Click again to confirm clear";
      return;
    }
    try {
      const res = await api("/api/reset", { method: "POST", body: "{}" });
      state.confirmingClear = false;
      els["btn-clear-data"].textContent = "Clear All Expenses";
      closeModal("modal-settings");
      showToast(`Cleared ${res.removed} expenses`);
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function exportCsv() {
    if (!state.dashboard) return;
    const params = new URLSearchParams({
      start: state.dashboard.start_date,
      end: state.dashboard.end_date,
    });
    if (state.filterCategoryId) params.set("category_id", state.filterCategoryId);
    window.location.href = `/api/export?${params.toString()}`;
  }

  // -------------------------------------------------------------------
  // Events & Bootstrap
  // -------------------------------------------------------------------
  function bindEvents() {
    // Period tabs
    ["daily", "weekly", "monthly", "yearly"].forEach((p) => {
      els[`snap-${p}`].addEventListener("click", () => {
        state.period = p;
        state.chartScope = "primary";
        state.hoveredChartIdx = -1;
        loadDashboard();
      });
    });

    // Navigator controls
    els["btn-prev"].addEventListener("click", () => { shiftAnchor(-1); loadDashboard(); });
    els["btn-next"].addEventListener("click", () => { shiftAnchor(1); loadDashboard(); });
    els["btn-today"].addEventListener("click", () => {
      state.anchorDate = todayISO();
      els["input-date"].value = state.anchorDate;
      loadDashboard();
    });

    // Quick amounts
    document.querySelectorAll(".chip-btn[data-add]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cur = parseFloat(els["input-amount"].value) || 0;
        els["input-amount"].value = String(cur + Number(btn.dataset.add));
        els["input-amount"].focus();
      });
    });

    // Category picker
    els["category-picker"].addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cat-id]");
      if (!btn) return;
      state.selectedCategoryId = Number(btn.dataset.catId);
      renderCategoryPicker();
    });

    // Expense form
    els["expense-form"].addEventListener("submit", submitExpense);
    els["btn-cancel-edit"].addEventListener("click", resetExpenseForm);

    // Chart toggles & pointer interactions
    els["chart-scope-primary"].addEventListener("click", () => { state.chartScope = "primary"; state.hoveredChartIdx = -1; renderTrendChart(); });
    els["chart-scope-secondary"].addEventListener("click", () => { state.chartScope = "secondary"; state.hoveredChartIdx = -1; renderTrendChart(); });
    els["chart-type-bar"].addEventListener("click", () => { state.chartType = "bar"; renderTrendChart(); });
    els["chart-type-line"].addEventListener("click", () => { state.chartType = "line"; renderTrendChart(); });
    els["trend-canvas"].addEventListener("mousemove", handleChartMove);
    els["trend-canvas"].addEventListener("mouseleave", handleChartLeave);
    els["trend-canvas"].addEventListener("click", handleChartClick);

    // Donut hover & click
    els["donut-svg"].addEventListener("mouseover", (e) => {
      const slice = e.target.closest(".donut-slice");
      if (!slice) return;
      els["donut-center-label"].textContent = slice.dataset.catName;
      els["donut-center-value"].textContent = formatMoney(slice.dataset.catTotal);
    });
    els["donut-svg"].addEventListener("mouseleave", () => {
      if (!state.dashboard) return;
      els["donut-center-label"].textContent = "Total";
      els["donut-center-value"].textContent = formatMoney(state.dashboard.total);
    });
    els["donut-svg"].addEventListener("click", (e) => {
      const slice = e.target.closest(".donut-slice");
      if (!slice) return;
      const cid = slice.dataset.catId;
      state.filterCategoryId = String(state.filterCategoryId) === cid ? "" : cid;
      loadDashboard();
    });

    // Category bar click-to-filter
    els["category-bars"].addEventListener("click", (e) => {
      const row = e.target.closest(".cat-bar-row");
      if (!row) return;
      const cid = row.dataset.catId;
      state.filterCategoryId = String(state.filterCategoryId) === cid ? "" : cid;
      loadDashboard();
    });
    els["btn-clear-cat-filter"].addEventListener("click", () => {
      state.filterCategoryId = "";
      loadDashboard();
    });

    // Ledger filters & row actions
    let searchTimer = null;
    els["filter-search"].addEventListener("input", (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.filterSearch = e.target.value;
        loadDashboard();
      }, 180);
    });
    els["filter-category"].addEventListener("change", (e) => {
      state.filterCategoryId = e.target.value;
      loadDashboard();
    });
    els["ledger-container"].addEventListener("click", (e) => {
      const editBtn = e.target.closest("[data-edit-id]");
      if (editBtn) {
        startEditExpense(Number(editBtn.dataset.editId));
        return;
      }
      const delBtn = e.target.closest("[data-delete-id]");
      if (delBtn) {
        deleteExpense(Number(delBtn.dataset.deleteId));
      }
    });

    // Modals & header buttons
    const openCatModal = () => {
      renderCategorySwatches();
      renderManageCategoriesList();
      els["cat-form-error"].classList.add("hidden");
      openModal("modal-categories");
    };
    els["btn-categories"].addEventListener("click", openCatModal);
    els["btn-quick-cat"].addEventListener("click", openCatModal);
    els["btn-settings"].addEventListener("click", () => openModal("modal-settings"));
    els["btn-export"].addEventListener("click", exportCsv);

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });
    document.querySelectorAll(".modal-backdrop").forEach((bd) => {
      bd.addEventListener("click", (e) => {
        if (e.target === bd) closeModal(bd.id);
      });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeModal("modal-categories");
        closeModal("modal-settings");
      }
    });

    // Category modal actions
    els["cat-color-swatches"].addEventListener("click", (e) => {
      const btn = e.target.closest("[data-color]");
      if (!btn) return;
      state.newCatColor = btn.dataset.color;
      renderCategorySwatches();
    });
    els["cat-icon-picker"].addEventListener("click", (e) => {
      const btn = e.target.closest("[data-icon]");
      if (!btn) return;
      state.newCatIcon = btn.dataset.icon;
      renderCategorySwatches();
    });
    els["category-form"].addEventListener("submit", addCategory);
    els["cat-manage-list"].addEventListener("click", (e) => {
      const btn = e.target.closest("[data-del-cat]");
      if (!btn) return;
      removeCategory(Number(btn.dataset.delCat));
    });

    // Settings modal actions
    els["settings-form"].addEventListener("submit", saveSettings);
    els["btn-seed-data"].addEventListener("click", seedSampleData);
    els["btn-clear-data"].addEventListener("click", clearAllExpenses);

    // Responsive redraw
    window.addEventListener("resize", () => {
      if (state.dashboard) renderTrendChart();
    });
  }

  function init() {
    cacheElements();
    els["input-date"].value = todayISO();
    bindEvents();
    loadDashboard();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
