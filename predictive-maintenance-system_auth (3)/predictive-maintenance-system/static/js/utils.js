/* =========================================================================
   Shared UI helpers: HTML escaping, toasts, confirm dialog, formatting.
   Owner: Member 6 — QA, Localization & System Integration Lead
   ========================================================================= */
import { t } from "./i18n.js";

/** Escape user-controlled text before inserting it with innerHTML. */
export function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

/** Western digits in both languages: sensor values are read by engineers. */
export function fmt(value, digits = 1) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    return Number(value).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}
export const pct = (value, digits = 1) => (value === null || value === undefined ? "—" : `${fmt(value, digits)}%`);

export function toast(message, type = "info", timeout = 3800) {
    const box = $("#toasts");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.setAttribute("role", type === "error" ? "alert" : "status");
    el.textContent = message;
    box.appendChild(el);
    while (box.children.length > 4) box.firstElementChild.remove(); // keep the stack short
    setTimeout(() => el.remove(), timeout);
}

/** Show an API / network error in the current language. */
export function toastError(err) {
    toast(err && err.message === "network" ? t("common.networkError") : (err?.message || String(err)), "error", 6000);
}

/** Promise-based replacement for window.confirm() that matches the theme and language. */
export function confirmDialog(message, { title = t("common.confirmTitle"), okText = t("common.confirm") } = {}) {
    const modal = $("#confirm-modal");
    $("#confirm-title").textContent = title;
    $("#confirm-message").textContent = message;
    const ok = $("#confirm-ok");
    const cancel = $("#confirm-cancel");
    ok.textContent = okText;
    modal.hidden = false;
    cancel.focus();

    return new Promise((resolve) => {
        const close = (answer) => {
            modal.hidden = true;
            ok.removeEventListener("click", onOk);
            cancel.removeEventListener("click", onCancel);
            modal.removeEventListener("click", onBackdrop);
            document.removeEventListener("keydown", onKey);
            resolve(answer);
        };
        const onOk = () => close(true);
        const onCancel = () => close(false);
        const onBackdrop = (e) => { if (e.target === modal) close(false); };
        const onKey = (e) => { if (e.key === "Escape") close(false); };
        ok.addEventListener("click", onOk);
        cancel.addEventListener("click", onCancel);
        modal.addEventListener("click", onBackdrop);
        document.addEventListener("keydown", onKey);
    });
}

/** Fire an app-wide event, e.g. emit("data:changed") after a prediction or delete. */
export const emit = (name, detail) => document.dispatchEvent(new CustomEvent(name, { detail }));
export const on = (name, handler) => document.addEventListener(name, (e) => handler(e.detail));

/* ---------------------------------------------------------------------------
   Show / hide password toggle. Markup:
     <div class="password-field">
         <input type="password" ...>
         <button type="button" class="pw-toggle" data-toggle-password aria-pressed="false"></button>
     </div>
   The eye icon shows the password; the crossed-out eye hides it again.
   --------------------------------------------------------------------------- */
const EYE_ICONS =
    '<svg class="icon-eye" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>' +
    '<svg class="icon-eye-off" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18"/><path d="M10.6 5.1A10.4 10.4 0 0 1 12 5c6.4 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.2M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a9.9 9.9 0 0 0 4.4-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';

function labelPasswordToggle(btn) {
    const label = t(btn.getAttribute("aria-pressed") === "true" ? "auth.hidePassword" : "auth.showPassword");
    btn.setAttribute("aria-label", label);
    btn.title = label;
}

export function initPasswordToggles(root = document) {
    $$("[data-toggle-password]", root).forEach((btn) => {
        if (btn.dataset.ready) return;
        btn.dataset.ready = "1";
        btn.innerHTML = EYE_ICONS;
        btn.addEventListener("mousedown", (e) => e.preventDefault());   // keep the caret in the input
        btn.addEventListener("click", () => {
            const input = btn.closest(".password-field").querySelector("input");
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            btn.setAttribute("aria-pressed", String(show));
            labelPasswordToggle(btn);
        });
        labelPasswordToggle(btn);
    });
}

/** Re-translate the toggle labels after a language switch. */
export function relabelPasswordToggles(root = document) {
    $$("[data-toggle-password]", root).forEach(labelPasswordToggle);
}

/** Mask every password again (used when a form is cleared, e.g. on logout). */
export function hidePasswords(root = document) {
    $$("[data-toggle-password]", root).forEach((btn) => {
        btn.closest(".password-field").querySelector("input").type = "password";
        btn.setAttribute("aria-pressed", "false");
        labelPasswordToggle(btn);
    });
}
