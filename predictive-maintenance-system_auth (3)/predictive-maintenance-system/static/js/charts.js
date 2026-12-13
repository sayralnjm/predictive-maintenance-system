/* =========================================================================
   Data visualisation: dashboard stat cards, status doughnut, risk trend,
   recent-predictions table, model metrics table and feature-importance chart.
   Owner: Member 5 — Data Visualization & Reports Specialist
   ========================================================================= */
import { featureLabel, getLang, levelLabel, statusLabel, t } from "./i18n.js";
import { $, emit, escapeHtml, fmt, pct } from "./utils.js";

const COLORS = {
    ok: "#19f29b", risk: "#ff3d6e", warn: "#ffb020", neon: "#00e5ff",
    neonSoft: "rgba(0, 229, 255, .15)", muted: "#7f8faa", grid: "rgba(28, 43, 74, .7)", panel: "#0d1528",
};
const MODEL_COLORS = { "Random Forest": COLORS.neon, "Decision Tree": "#b388ff" };

const charts = { status: null, trend: null, importance: null };
let last = { history: [], stats: null, models: null, activeModel: "Random Forest" };

const hasChartJs = () => typeof window.Chart !== "undefined";
const isRtl = () => getLang() === "ar";

function applyChartDefaults() {
    const C = window.Chart;
    C.defaults.color = COLORS.muted;
    C.defaults.borderColor = COLORS.grid;
    C.defaults.font.family = getLang() === "ar" ? "'IBM Plex Sans Arabic', sans-serif" : "'Space Grotesk', sans-serif";
    C.defaults.plugins.tooltip.backgroundColor = "#111c33";
    C.defaults.plugins.tooltip.borderColor = "#26406b";
    C.defaults.plugins.tooltip.borderWidth = 1;
    C.defaults.plugins.tooltip.padding = 10;
}

export function initCharts() {
    if (!hasChartJs()) {
        console.warn("Chart.js not loaded — charts disabled (offline?)");
        return;
    }
    applyChartDefaults();

    charts.status = new Chart($("#chart-status"), {
        type: "doughnut",
        data: { labels: [], datasets: [{ data: [0, 0], backgroundColor: [COLORS.ok, COLORS.risk], borderColor: COLORS.panel, borderWidth: 4, hoverOffset: 6 }] },
        options: { responsive: true, maintainAspectRatio: false, cutout: "68%", plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } } },
    });

    charts.trend = new Chart($("#chart-trend"), {
        type: "line",
        data: { labels: [], datasets: [
            { label: "", data: [], borderColor: COLORS.neon, backgroundColor: COLORS.neonSoft, fill: true, tension: .35, pointRadius: 4, pointBorderWidth: 0 },
            { label: "", data: [], borderColor: COLORS.warn, borderDash: [6, 6], borderWidth: 1.5, pointRadius: 0, fill: false },
        ] },
        options: {
            responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
            scales: { y: { min: 0, max: 100, ticks: { callback: (v) => `${v}%` } }, x: { ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 8 } } },
            plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } },
        },
    });

    charts.importance = new Chart($("#chart-importance"), {
        type: "bar",
        data: { labels: [], datasets: [] },
        options: {
            indexAxis: "y", responsive: true, maintainAspectRatio: false,
            scales: { x: { beginAtZero: true, ticks: { callback: (v) => `${v}%` } }, y: { grid: { display: false } } },
            plugins: { legend: { position: "bottom", labels: { usePointStyle: true, padding: 18 } } },
            borderRadius: 4,
        },
    });
}

/* ------------------------------------------------------------- dashboard */
export function renderDashboard({ history, stats, models, activeModel }) {
    last = { history: history ?? last.history, stats: stats ?? last.stats, models: models ?? last.models, activeModel: activeModel ?? last.activeModel };
    const s = last.stats || { total: 0, at_risk: 0, normal: 0, avg_confidence: null, devices: 0 };

    $("#stat-total").textContent = fmt(s.total, 0);
    $("#stat-devices").textContent = fmt(s.devices, 0);
    $("#stat-risk").textContent = fmt(s.at_risk, 0);
    $("#stat-normal").textContent = fmt(s.normal, 0);
    $("#stat-risk-pct").textContent = t("stats.ofTotal", { pct: s.total ? fmt((s.at_risk / s.total) * 100, 0) : 0 });
    $("#stat-normal-pct").textContent = t("stats.ofTotal", { pct: s.total ? fmt((s.normal / s.total) * 100, 0) : 0 });
    $("#stat-confidence").textContent = pct(s.avg_confidence);

    const acc = $("#stat-accuracy");
    acc.innerHTML = (last.models?.models || []).map((m) =>
        `<div class="${m.name === last.activeModel ? "active" : ""}"><span>${escapeHtml(m.name)}</span><b>${pct(m.accuracy)}</b></div>`).join("");

    renderStatusChart(s);
    renderTrendChart(last.history);
    renderRecentTable(last.history);
}

function renderStatusChart(s) {
    $("#chart-status-empty").hidden = s.total > 0;
    if (!charts.status) return;
    charts.status.data.labels = [statusLabel("Normal"), statusLabel("At-Risk")];
    charts.status.data.datasets[0].data = s.total ? [s.normal, s.at_risk] : [];
    charts.status.options.plugins.legend.rtl = isRtl();
    charts.status.update();
}

function renderTrendChart(history) {
    if (!charts.trend) return;
    const points = [...history].slice(0, 20).reverse(); // history is newest-first
    charts.trend.data.labels = points.map((r) => r.rep_id.split("-").pop());
    const [line, threshold] = charts.trend.data.datasets;
    line.label = t("chart.riskProbability");
    line.data = points.map((r) => r.risk_probability);
    line.pointBackgroundColor = points.map((r) => (r.status === "At-Risk" ? COLORS.risk : COLORS.ok));
    threshold.label = t("chart.threshold");
    threshold.data = points.map(() => 50);
    charts.trend.options.scales.x.reverse = isRtl();
    charts.trend.options.scales.y.position = isRtl() ? "right" : "left";
    charts.trend.options.plugins.legend.rtl = isRtl();
    charts.trend.update();
}

export function statusBadge(record) {
    const cls = record.risk_level === "critical" || record.status === "At-Risk" ? "badge-risk"
        : record.risk_level === "watch" ? "badge-warn" : "badge-ok";
    const text = record.risk_level === "critical" || record.risk_level === "watch" ? levelLabel(record.risk_level) : statusLabel(record.status);
    return `<span class="badge ${cls}">${escapeHtml(text)}</span>`;
}

function renderRecentTable(history) {
    const rows = history.slice(0, 6);
    $("#recent-table").innerHTML = rows.length
        ? rows.map((r) => `<tr>
            <td class="mono">${escapeHtml(r.rep_id)}</td>
            <td>${escapeHtml(r.device_name)}</td>
            <td>${statusBadge(r)}</td>
            <td class="mono">${pct(r.risk_probability)}</td>
            <td>${escapeHtml(r.model_used)}</td>
            <td class="mono muted">${escapeHtml(r.created_at)}</td></tr>`).join("")
        : `<tr><td colspan="6" class="empty-state">${escapeHtml(t("common.noData"))}</td></tr>`;
}

/* ----------------------------------------------------------- models page */
export function renderModels(models, activeModel) {
    if (models) last.models = models;
    if (activeModel) last.activeModel = activeModel;
    const m = last.models;
    if (!m) return;

    const source = m.source === "synthetic" ? t("models.synthetic") : m.source;
    $("#models-meta").textContent = t("models.meta", { source, train: m.train_rows, test: m.test_rows, time: m.trained_at });

    $("#models-table").innerHTML = m.models.map((row) => {
        const active = row.name === last.activeModel;
        return `<tr class="${active ? "selected" : ""}">
            <td><b>${escapeHtml(row.name)}</b></td>
            <td class="mono">${pct(row.accuracy)}</td>
            <td class="mono">${pct(row.precision)}</td>
            <td class="mono">${pct(row.recall)}</td>
            <td class="mono">${pct(row.f1_score)}</td>
            <td>${active
                ? `<span class="badge badge-ok">${escapeHtml(t("models.active"))}</span>`
                : `<button class="btn btn-ghost btn-xs" data-activate-model="${escapeHtml(row.name)}">${escapeHtml(t("models.activate"))}</button>`}</td>
        </tr>`;
    }).join("");

    $("#models-table").querySelectorAll("[data-activate-model]").forEach((btn) =>
        btn.addEventListener("click", () => emit("model:activate", btn.dataset.activateModel)));

    if (charts.importance) {
        charts.importance.data.labels = m.features.map(featureLabel);
        charts.importance.data.datasets = m.models.map((row) => ({
            label: row.name,
            data: m.features.map((f) => row.feature_importances?.[f] ?? 0),
            backgroundColor: MODEL_COLORS[row.name] || COLORS.neon,
            borderRadius: 4, barPercentage: .8, categoryPercentage: .7,
        }));
        charts.importance.options.scales.x.reverse = isRtl();
        charts.importance.options.scales.y.position = isRtl() ? "right" : "left";
        charts.importance.options.plugins.legend.rtl = isRtl();
        charts.importance.update();
    }
}

/** Re-apply fonts / labels / axis direction after a language switch. */
export function relabelCharts() {
    if (hasChartJs()) {
        applyChartDefaults();
        Object.values(charts).forEach((c) => c && (c.options.font = { family: window.Chart.defaults.font.family }));
    }
    renderDashboard({});
    renderModels();
}
