/* =========================================================================
   Prediction form: validation, Load Sample, Clear, submit, and result card.
   Owner: Member 4 — Frontend UI/UX & Layout Developer
   ========================================================================= */
import { api } from "./api.js";
import { levelLabel, recommendationText, t } from "./i18n.js";
import { renderDrivers } from "./reports.js";
import { $, $$, emit, pct, toast, toastError } from "./utils.js";

const FIELDS = ["temperature", "vibration", "pressure", "humidity", "hours", "load", "speed"];

// Rotating presets that walk through the risk levels during a demo
// (with the baseline Random Forest: ~0% ok, ~42% watch, ~54% high, ~98% critical).
const SAMPLES = [
    { device_name: "Main Pump A1", temperature: 64.5, vibration: 0.82, pressure: 108, humidity: 41, hours: 90, load: 52, speed: 1480 },
    { device_name: "Cooling Fan C3", temperature: 71.0, vibration: 1.02, pressure: 116, humidity: 45, hours: 210, load: 59, speed: 1505 },
    { device_name: "Compressor D4", temperature: 72.0, vibration: 1.05, pressure: 118, humidity: 46, hours: 220, load: 60, speed: 1510 },
    { device_name: "Turbine Unit B2", temperature: 92.3, vibration: 1.95, pressure: 142, humidity: 58, hours: 470, load: 88, speed: 1790 },
];
let sampleIndex = 0;
let lastResult = null;

const form = () => $("#predict-form");

function showError(message) {
    const el = $("#predict-error");
    el.textContent = message;
    el.hidden = !message;
}

function readForm() {
    const f = form();
    const data = { device_name: f.device_name.value.trim(), model_type: f.model_type.value };
    let valid = Boolean(data.device_name);
    f.device_name.classList.toggle("invalid", !data.device_name);

    for (const name of FIELDS) {
        const input = f[name];
        const ok = input.value !== "" && input.checkValidity();
        input.classList.toggle("invalid", !ok);
        valid &&= ok;
        data[name] = Number(input.value);
    }
    return valid ? data : null;
}

function fillSample() {
    const sample = SAMPLES[sampleIndex];
    sampleIndex = (sampleIndex + 1) % SAMPLES.length;
    const f = form();
    f.device_name.value = sample.device_name;
    FIELDS.forEach((name) => { f[name].value = sample[name]; });
    $$(".invalid", f).forEach((el) => el.classList.remove("invalid"));
    showError("");
}

function clearForm() {
    const f = form();
    f.device_name.value = "";
    FIELDS.forEach((name) => { f[name].value = ""; });
    $$(".invalid", f).forEach((el) => el.classList.remove("invalid"));
    showError("");
    $("#result-body").hidden = true;
    $("#result-empty").hidden = false;
    lastResult = null;
    f.device_name.focus();
}

export function renderResult(record = lastResult) {
    if (!record) return;
    lastResult = record;
    $("#result-empty").hidden = true;
    $("#result-body").hidden = false;
    $("#res-rep").textContent = `${record.rep_id} · ${record.device_name}`;
    const status = $("#res-status");
    status.className = `result-status ${record.risk_level}`;
    status.textContent = levelLabel(record.risk_level);
    const gauge = $("#res-gauge");
    gauge.className = `gauge-fill ${record.risk_level}`;
    requestAnimationFrame(() => { gauge.style.width = `${Math.max(2, record.risk_probability)}%`; });
    $("#res-risk").textContent = pct(record.risk_probability);
    $("#res-confidence").textContent = pct(record.confidence);
    $("#res-model").textContent = record.model_used;
    $("#res-recommendation").textContent = recommendationText(record.risk_level);
    renderDrivers($("#res-drivers"), record.drivers);
}

async function submit(event) {
    event.preventDefault();
    const data = readForm();
    if (!data) { showError(t("predict.invalid")); return; }
    showError("");

    const btn = $("#btn-predict");
    btn.disabled = true;
    btn.textContent = t("predict.running");
    try {
        const record = await api.predict(data);
        $("#res-gauge").style.width = "0";
        renderResult(record);
        toast(t("predict.saved", { id: record.rep_id }), "success");
        emit("data:changed");
    } catch (err) {
        if (err.status === 422) showError(err.message);
        else toastError(err);
    } finally {
        btn.disabled = false;
        btn.textContent = t("predict.submit");
    }
}

export function setModelSelect(modelName) {
    form().model_type.value = modelName;
}

export function initPredict({ onModelChange }) {
    form().addEventListener("submit", submit);
    $("[data-action='load-sample']").addEventListener("click", fillSample);
    $("[data-action='clear-form']").addEventListener("click", clearForm);
    form().model_type.addEventListener("change", (e) => onModelChange(e.target.value));
    form().addEventListener("input", (e) => e.target.classList.remove("invalid"));
}
