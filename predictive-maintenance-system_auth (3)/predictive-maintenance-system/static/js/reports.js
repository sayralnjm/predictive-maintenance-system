/* =========================================================================
   Reports page: table, row selection, Select All / Deselect All, conditional
   Export Selected / Delete Selected buttons, Delete All, per-row CSV download
   and delete, and the "View Details" modal.
   Owner: Member 5 — Data Visualization & Reports Specialist
   ========================================================================= */
import { api } from "./api.js";
import { driverText, featureLabel, levelLabel, recommendationText, t } from "./i18n.js";
import { statusBadge } from "./charts.js";
import { $, $$, confirmDialog, emit, escapeHtml, fmt, pct, toast, toastError } from "./utils.js";

const FEATURES = ["temperature", "vibration", "pressure", "humidity", "hours", "load", "speed"];

let records = [];              // newest first, as returned by /api/history
const selected = new Set();    // selected record ids survive re-renders

/* --------------------------------------------------------------- render */
export function renderReports(history) {
    if (history) records = history;
    const ids = new Set(records.map((r) => r.id));
    [...selected].forEach((id) => { if (!ids.has(id)) selected.delete(id); });

    $("#reports-empty").hidden = records.length > 0;
    $("#reports-table").innerHTML = records.map((r, i) => `
        <tr class="${selected.has(r.id) ? "selected" : ""}" data-id="${r.id}">
            <td class="center"><input type="checkbox" class="row-check" value="${r.id}" ${selected.has(r.id) ? "checked" : ""} aria-label="${escapeHtml(r.rep_id)}"></td>
            <td class="center muted">${i + 1}</td>
            <td class="mono"><b>${escapeHtml(r.rep_id)}</b></td>
            <td>${escapeHtml(r.device_name)}</td>
            <td>${escapeHtml(r.model_used)}</td>
            <td class="mono muted">${escapeHtml(r.created_at)}</td>
            <td>${statusBadge(r)}</td>
            <td class="mono">${pct(r.risk_probability)}</td>
            <td class="mono">${pct(r.confidence)}</td>
            <td><div class="row-actions">
                <button class="btn btn-primary btn-xs" data-row-action="view">${escapeHtml(t("reports.view"))}</button>
                <button class="btn btn-ghost btn-xs" data-row-action="download">${escapeHtml(t("reports.download"))}</button>
                <button class="btn btn-danger btn-xs" data-row-action="delete">${escapeHtml(t("reports.delete"))}</button>
            </div></td>
        </tr>`).join("");
    updateSelectionUi();
}

/** Show Export/Delete Selected only when something is selected; sync Select All label + header box. */
function updateSelectionUi() {
    const n = selected.size;
    const all = records.length > 0 && n === records.length;
    $("#btn-export-selected").hidden = n === 0;
    $("#btn-delete-selected").hidden = n === 0;
    $("#selection-count").textContent = n ? t("reports.selected", { n }) : "";
    $("#btn-select-all").textContent = t(all ? "reports.deselectAll" : "reports.selectAll");
    $("#btn-select-all").disabled = records.length === 0;
    const header = $("#chk-header");
    header.checked = all;
    header.indeterminate = n > 0 && !all;
    $$("#reports-table tr").forEach((tr) => tr.classList.toggle("selected", selected.has(Number(tr.dataset.id))));
}

function toggleSelectAll() {
    const all = records.length > 0 && selected.size === records.length;
    selected.clear();
    if (!all) records.forEach((r) => selected.add(r.id));
    $$(".row-check").forEach((cb) => { cb.checked = !all; });
    updateSelectionUi();
}

/* ------------------------------------------------------------------ CSV */
const csvCell = (value) => {
    let s = String(value ?? "");
    if (typeof value === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`; // block spreadsheet formula injection
    return `"${s.replaceAll('"', '""')}"`;
};

function downloadCsv(rows, filename) {
    const header = ["Report ID", "Device", "Model", "Created At", "Status", "Risk Level", "Risk Probability (%)", "Confidence (%)",
        ...FEATURES.map((f) => f[0].toUpperCase() + f.slice(1)), "Recommendation"];
    const lines = rows.map((r) => [r.rep_id, r.device_name, r.model_used, r.created_at, r.status, r.risk_level,
        r.risk_probability, r.confidence, ...FEATURES.map((f) => r[f]), r.recommendation].map(csvCell).join(","));
    const blob = new Blob(["﻿" + [header.map(csvCell).join(","), ...lines].join("\r\n")], { type: "text/csv;charset=utf-8" });
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: filename });
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function exportSelected() {
    const rows = records.filter((r) => selected.has(r.id));
    if (!rows.length) return;
    downloadCsv(rows, `maintenance_reports_${new Date().toISOString().slice(0, 10)}.csv`);
    toast(t("reports.exported", { n: rows.length }), "success");
}

/* --------------------------------------------------------------- delete */
async function deleteIds(ids, message) {
    if (!ids.length) return;
    if (!(await confirmDialog(message))) return;
    try {
        const res = ids.length === 1 ? await api.deleteOne(ids[0]) : await api.deleteSelected(ids);
        ids.forEach((id) => selected.delete(id));
        toast(t("reports.deleted", { n: res.deleted }), "success");
        emit("data:changed");
    } catch (err) {
        toastError(err);
    }
}

const deleteSelected = () => deleteIds([...selected], t("reports.confirmDeleteSelected", { n: selected.size }));

function deleteAll() {
    if (!records.length) { toast(t("reports.nothing"), "warning"); return; }
    deleteIds(records.map((r) => r.id), t("reports.confirmDeleteAll", { n: records.length }));
}

/* ---------------------------------------------------------------- modal */
export function renderDrivers(list, drivers) {
    list.innerHTML = (drivers || []).map((d) => `
        <li class="${d.direction}"><span>${escapeHtml(featureLabel(d.feature))}: <b>${fmt(d.value, 2)}</b></span>
        <span class="muted">${escapeHtml(driverText(d))}</span></li>`).join("");
}

function openDetails(record) {
    const items = [
        [t("table.reportId"), record.rep_id], [t("table.device"), record.device_name],
        [t("modal.status"), `${levelLabel(record.risk_level)} (${record.status === "At-Risk" ? t("label.At-Risk") : t("label.Normal")})`],
        [t("table.model"), record.model_used],
        [t("result.risk"), pct(record.risk_probability)], [t("result.confidence"), pct(record.confidence)],
        ...FEATURES.map((f) => [featureLabel(f), fmt(record[f], 2)]),
        [t("modal.createdAt"), record.created_at],
    ];
    $("#details-grid").innerHTML = items.map(([label, value]) =>
        `<div><label>${escapeHtml(label)}</label><span>${escapeHtml(value)}</span></div>`).join("");
    $("#details-recommendation").textContent = recommendationText(record.risk_level);
    renderDrivers($("#details-drivers"), record.drivers);
    $("#details-modal").hidden = false;
    $("#details-modal .icon-btn").focus();
}

const closeDetails = () => { $("#details-modal").hidden = true; };

/* --------------------------------------------------------------- wiring */
export function initReports() {
    $("#reports-table").addEventListener("change", (e) => {
        if (!e.target.classList.contains("row-check")) return;
        const id = Number(e.target.value);
        e.target.checked ? selected.add(id) : selected.delete(id);
        updateSelectionUi();
    });

    $("#reports-table").addEventListener("click", (e) => {
        const btn = e.target.closest("[data-row-action]");
        if (!btn) return;
        const record = records.find((r) => r.id === Number(btn.closest("tr").dataset.id));
        if (!record) return;
        if (btn.dataset.rowAction === "view") openDetails(record);
        if (btn.dataset.rowAction === "download") downloadCsv([record], `${record.rep_id}.csv`);
        if (btn.dataset.rowAction === "delete") deleteIds([record.id], t("reports.confirmDeleteOne", { id: record.rep_id }));
    });

    $("#chk-header").addEventListener("change", toggleSelectAll);
    $("[data-action='select-all']").addEventListener("click", toggleSelectAll);
    $("[data-action='export-selected']").addEventListener("click", exportSelected);
    $("[data-action='delete-selected']").addEventListener("click", deleteSelected);
    $("[data-action='delete-all']").addEventListener("click", deleteAll);

    $$("[data-action='close-modal']").forEach((b) => b.addEventListener("click", closeDetails));
    $("#details-modal").addEventListener("click", (e) => { if (e.target.id === "details-modal") closeDetails(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#details-modal").hidden) closeDetails(); });
}
