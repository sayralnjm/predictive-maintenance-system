/* =========================================================================
   Dataset page: drag-and-drop / browse, client-side checks, upload & retrain,
   reset to the synthetic baseline. Calls Member 3's /api/upload-dataset.
   Owner: Member 4 — Frontend UI/UX & Layout Developer
   ========================================================================= */
import { api } from "./api.js";
import { t } from "./i18n.js";
import { $, confirmDialog, emit, escapeHtml, toast, toastError } from "./utils.js";

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED = /\.(csv|xlsx|xls)$/i;
let selectedFile = null;

function selectFile(file) {
    const box = $("#upload-result");
    box.hidden = true;
    if (!file) return;
    if (!ALLOWED.test(file.name)) { toast(t("dataset.badType"), "error"); return; }
    if (file.size > MAX_BYTES) { toast(t("dataset.tooBig"), "error"); return; }
    selectedFile = file;
    $("#dz-file").textContent = `${file.name} · ${(file.size / 1024).toFixed(1)} KB`;
    $("#btn-upload").disabled = false;
}

function showUploadResult(res) {
    const box = $("#upload-result");
    box.className = "upload-result";
    box.innerHTML = `<b>✓ ${escapeHtml(t("dataset.success", { file: res.filename }))}</b>
        <div class="muted small">${escapeHtml(t("dataset.rows", { used: res.used_rows, total: res.total_rows, normal: res.class_balance.Normal, risk: res.class_balance["At-Risk"] }))}</div>
        <ul>${res.models.map((m) => `<li class="mono">${escapeHtml(t("dataset.accuracyLine", { model: m.name, acc: m.accuracy, f1: m.f1_score }))}</li>`).join("")}</ul>`;
    box.hidden = false;
}

function showUploadError(message) {
    const box = $("#upload-result");
    box.className = "upload-result error";
    box.textContent = message;
    box.hidden = false;
}

async function upload() {
    if (!selectedFile) return;
    const btn = $("#btn-upload");
    btn.disabled = true;
    btn.textContent = t("dataset.uploading");
    try {
        const res = await api.uploadDataset(selectedFile);
        showUploadResult(res);
        selectedFile = null;
        $("#file-input").value = "";
        $("#dz-file").textContent = "";
        emit("models:changed");
    } catch (err) {
        if (err.status === 400 || err.status === 413) showUploadError(err.message);
        else toastError(err);
    } finally {
        btn.textContent = t("dataset.upload");
        btn.disabled = !selectedFile;
    }
}

async function resetModels() {
    if (!(await confirmDialog(t("dataset.resetConfirm")))) return;
    try {
        await api.resetModels();
        $("#upload-result").hidden = true;
        toast(t("dataset.resetDone"), "success");
        emit("models:changed");
    } catch (err) {
        toastError(err);
    }
}

export function initDataset() {
    const zone = $("#dropzone");
    const input = $("#file-input");
    zone.addEventListener("click", () => input.click());
    zone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.addEventListener("change", () => selectFile(input.files[0]));
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("dragover"); }));
    zone.addEventListener("drop", (e) => selectFile(e.dataTransfer.files[0]));
    $("[data-action='upload']").addEventListener("click", upload);
    $("[data-action='reset-models']").addEventListener("click", resetModels);
}
