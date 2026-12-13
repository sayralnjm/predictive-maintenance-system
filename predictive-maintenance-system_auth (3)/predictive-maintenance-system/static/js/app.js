/* =========================================================================
   Application shell: start-up, database-backed login/logout, SPA navigation,
   data refresh, active-model preference, profile page, password change and
   activity log. The session lives in an HttpOnly cookie set by the backend;
   on every page load GET /api/auth/me decides whether to show the app or the
   (empty) login screen.
   Owner: Member 4 — Frontend UI/UX & Layout Developer
   Integration points (reviewed by Member 6):
     "data:changed"   -> reload history + stats   (fired by predict / reports)
     "models:changed" -> reload model metrics      (fired by dataset page)
     "model:activate" -> switch active model       (fired by models table)
     "auth:expired"   -> back to the login screen  (fired by api.js on HTTP 401)
   ========================================================================= */
import { api } from "./api.js";
import { initCharts, relabelCharts, renderDashboard, renderModels } from "./charts.js";
import { initDataset } from "./dataset.js";
import { applyTranslations, getLang, onLanguageChange, setLanguage, t, toggleLanguage } from "./i18n.js";
import { initPredict, renderResult, setModelSelect } from "./predict.js";
import { initReports, renderReports } from "./reports.js";
import { $, $$, escapeHtml, hidePasswords, initPasswordToggles, on, relabelPasswordToggles, toast, toastError } from "./utils.js";

const PASSWORD_MIN_LENGTH = 8;            // mirrors backend/config.py (the server enforces it)
const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PAGES = ["dashboard", "predict", "dataset", "models", "reports", "profile"];
const store = {
    get: (k, d = null) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* ignore */ } },
    del: (k) => { try { localStorage.removeItem(k); } catch { /* ignore */ } },
};

let activeModel = store.get("pm.activeModel", "Random Forest");
let started = false;

/* ------------------------------------------------------------ navigation */
function showPage(page) {
    if (!PAGES.includes(page)) page = "dashboard";
    $$(".page").forEach((p) => p.classList.toggle("active", p.id === `page-${page}`));
    $$(".nav-item[data-page]").forEach((n) => n.classList.toggle("active", n.dataset.page === page));
    const title = $("#page-title");
    title.dataset.i18n = `nav.${page}`;
    title.textContent = t(`nav.${page}`);
    if (location.hash !== `#${page}`) history.replaceState(null, "", `#${page}`);
    if (page === "profile") { loadProfile(); loadLogs(); }
    window.scrollTo({ top: 0 });
}

/* --------------------------------------------------------------- data */
async function refreshData() {
    try {
        const [history, stats] = await Promise.all([api.history(), api.stats()]);
        renderDashboard({ history, stats, activeModel });
        renderReports(history);
    } catch (err) {
        toastError(err);
    }
}

async function refreshModels() {
    try {
        const models = await api.models();
        const pill = $("#model-status-pill");
        pill.classList.toggle("ready", models.ready);
        $("#model-status-text").textContent = t(models.ready ? "status.ready" : "status.notReady");
        // Show live accuracy inside the model <select>.
        $$("#inp-model option").forEach((opt) => {
            const m = models.models.find((x) => x.name === opt.value);
            opt.textContent = m ? `${m.name} — ${m.accuracy}%` : opt.value;
        });
        renderModels(models, activeModel);
        renderDashboard({ models, activeModel });
    } catch (err) {
        $("#model-status-pill").classList.remove("ready");
        $("#model-status-text").textContent = t("status.offline");
        if (err.message !== "network") toastError(err);
    }
}

function setActiveModel(name) {
    activeModel = name;
    store.set("pm.activeModel", name);
    setModelSelect(name);
    renderModels(null, name);
    renderDashboard({ activeModel: name });
}

/* ---------------------------------------------------- messages / errors */
let currentUser = null;

/** Translate an ApiError from the auth endpoints using its stable code. */
function authErrorText(err) {
    if (!err) return "";
    if (err.message === "network") return t("common.networkError");
    if (err.code) {
        const key = `auth.err.${err.code}`;
        const text = t(key, { minutes: err.extra?.minutes ?? 5, min: err.extra?.min_length ?? PASSWORD_MIN_LENGTH, max: err.extra?.max_length ?? 128 });
        if (text !== key) return text;
    }
    return err.message || String(err);
}

/** Show (or hide, when key is null) an inline message; keeps it translatable on language switch. */
function setMessage(el, key, vars = {}, rawText = null) {
    if (!key && !rawText) { el.hidden = true; el.textContent = ""; delete el.dataset.msgKey; return; }
    el.dataset.msgKey = key || "";
    el.dataset.msgVars = JSON.stringify(vars);
    el.textContent = key ? t(key, vars) : rawText;
    el.hidden = false;
}
function setErrorFrom(el, err) {
    const key = err?.code ? `auth.err.${err.code}` : null;
    if (err?.status >= 500) {
        setMessage(el, "common.serverError");
    } else if (key && t(key) !== key) {
        setMessage(el, key, { minutes: err.extra?.minutes ?? 5, min: err.extra?.min_length ?? PASSWORD_MIN_LENGTH, max: err.extra?.max_length ?? 128 });
    } else if (err?.message === "network") {
        setMessage(el, "common.networkError");
    } else {
        setMessage(el, null, {}, authErrorText(err));
    }
}
function retranslateMessages() {
    $$("[data-msg-key]").forEach((el) => {
        if (el.dataset.msgKey) el.textContent = t(el.dataset.msgKey, JSON.parse(el.dataset.msgVars || "{}"));
    });
}
function setBusy(button, busyKey) {
    button.disabled = Boolean(busyKey);
    button.setAttribute("aria-busy", String(Boolean(busyKey)));
    if (busyKey) { button.dataset.idleKey = button.dataset.i18n; button.dataset.i18n = busyKey; }
    else if (button.dataset.idleKey) { button.dataset.i18n = button.dataset.idleKey; delete button.dataset.idleKey; }
    button.textContent = t(button.dataset.i18n);
}

/* -------------------------------------------------------------- profile */
function renderUser(user) {
    currentUser = user;
    const display = user.full_name || user.username;
    const initial = (display.trim().charAt(0) || "?").toUpperCase();
    $("#user-name").textContent = display;
    $("#user-avatar").textContent = initial;
    $("#profile-avatar").textContent = initial;
    $("#profile-name").textContent = display;
    $("#profile-username").textContent = `@${user.username}`;
    $("#profile-role").textContent = user.role || "";
    $("#profile-last-login").textContent = user.last_login_at || "—";
    const f = $("#profile-form");
    f.full_name.value = user.full_name || "";
    f.username.value = user.username;
    f.role.value = user.role || "";
    f.email.value = user.email || "";
    f.department.value = user.department || "";
    $$("input", f).forEach((i) => i.classList.remove("invalid"));
}

async function loadProfile() {
    try {
        renderUser(await api.me());
    } catch (err) {
        if (err.status !== 401) toast(t("profile.loadError"), "error");
    }
}

async function saveProfile(e) {
    e.preventDefault();
    const f = $("#profile-form");
    const msg = $("#profile-error");
    const data = {
        full_name: f.full_name.value.trim(),
        role: f.role.value.trim(),
        email: f.email.value.trim(),
        department: f.department.value.trim(),
    };
    f.full_name.classList.toggle("invalid", !data.full_name);
    f.email.classList.toggle("invalid", !EMAIL_PATTERN.test(data.email));
    if (!data.full_name) return setMessage(msg, "profile.nameRequired");
    if (!EMAIL_PATTERN.test(data.email)) return setMessage(msg, "profile.invalidEmail");
    setMessage(msg, null);

    const button = $("#profile-submit");
    setBusy(button, "profile.saving");
    try {
        renderUser(await api.updateProfile(data));
        toast(t("profile.saved"), "success");
    } catch (err) {
        if (err.status === 422) setMessage(msg, "profile.invalidEmail");
        else if (err.status !== 401) setErrorFrom(msg, err);
    } finally {
        setBusy(button, null);
    }
}

async function changePassword(e) {
    e.preventDefault();
    const f = $("#password-form");
    const error = $("#password-error");
    const success = $("#password-success");
    setMessage(success, null);
    const current = f.current_password.value;
    const next = f.new_password.value;
    const confirm = f.confirm_password.value;
    $$("input", f).forEach((i) => i.classList.remove("invalid"));

    const fail = (key, inputs, vars = {}) => { inputs.forEach((i) => i.classList.add("invalid")); setMessage(error, key, vars); };
    if (!current || !next || !confirm) {
        return fail("password.required", [f.current_password, f.new_password, f.confirm_password].filter((i) => !i.value));
    }
    if (next.length < PASSWORD_MIN_LENGTH) return fail("auth.err.password_too_short", [f.new_password], { min: PASSWORD_MIN_LENGTH });
    if (!(/[A-Za-z]/.test(next) && /\d/.test(next))) return fail("auth.err.password_needs_letter_and_digit", [f.new_password]);
    if (next !== confirm) return fail("password.mismatch", [f.confirm_password]);
    if (next === current) return fail("auth.err.password_same_as_current", [f.new_password]);
    setMessage(error, null);

    const button = $("#password-submit");
    setBusy(button, "password.saving");
    try {
        await api.changePassword(current, next);
        f.reset();
        hidePasswords(f);
        setMessage(success, "password.changed");
        toast(t("password.changed"), "success");
        loadLogs();
        loadProfile();
    } catch (err) {
        if (err.code === "current_password_incorrect") f.current_password.classList.add("invalid");
        else if (err.code && err.code.startsWith("password_")) f.new_password.classList.add("invalid");
        if (err.status !== 401) setErrorFrom(error, err);
    } finally {
        setBusy(button, null);
    }
}

function resetProfileForms() {
    $("#profile-form").reset();
    $("#password-form").reset();
    hidePasswords($("#page-profile"));
    ["#profile-error", "#password-error", "#password-success"].forEach((id) => setMessage($(id), null));
    $$("#page-profile input").forEach((i) => i.classList.remove("invalid"));
    ["#user-name", "#user-avatar", "#profile-avatar", "#profile-name", "#profile-username", "#profile-role"].forEach((id) => { $(id).textContent = ""; });
    currentUser = null;
}

async function loadLogs() {
    try {
        const logs = await api.logs(30);
        const badge = { INFO: "badge-info", WARNING: "badge-warn", ERROR: "badge-risk" };
        $("#logs-table").innerHTML = logs.map((l) => `<tr>
            <td class="mono muted">${escapeHtml(l.created_at)}</td>
            <td><span class="badge ${badge[l.level] || "badge-info"}">${escapeHtml(l.level)}</span></td>
            <td>${escapeHtml(l.event)}</td>
            <td>${escapeHtml(l.message)}</td></tr>`).join("");
    } catch (err) {
        toastError(err);
    }
}

/* ------------------------------------------------------------- session */
/** Empty login form: no pre-filled username/password, password masked, no error. */
function clearLoginForm() {
    const f = $("#login-form");
    f.reset();
    $("#login-username").value = "";
    $("#login-password").value = "";
    hidePasswords(f);
    setMessage($("#login-error"), null);
    $$("input", f).forEach((i) => i.classList.remove("invalid"));
}

function showLogin(messageKey = null) {
    $("#app").hidden = true;
    $("#login-screen").hidden = false;
    clearLoginForm();
    // Some browsers fill saved credentials shortly after load; clear them again.
    setTimeout(() => { if (!$("#login-screen").hidden && !document.activeElement?.closest("#login-form")) clearLoginForm(); }, 150);
    if (messageKey) setMessage($("#login-error"), messageKey);
    history.replaceState(null, "", location.pathname);
    $("#login-username").focus();
}

function enterApp(user) {
    safe("render user", () => renderUser(user));
    currentUser = user;
    $("#login-screen").hidden = true;
    $("#app").hidden = false;
    if (!started) {
        started = true;
        safe("charts", () => initCharts());   // e.g. Chart.js CDN unreachable: the app still works
    }
    safe("model select", () => setModelSelect(activeModel));
    safe("navigation", () => showPage(location.hash.slice(1) || "dashboard"));
    refreshModels();
    refreshData();
}

async function handleLogin(e) {
    e.preventDefault();
    const usernameInput = $("#login-username");
    const passwordInput = $("#login-password");
    const username = usernameInput.value.trim();
    const password = passwordInput.value;
    const error = $("#login-error");
    usernameInput.classList.toggle("invalid", !username);
    passwordInput.classList.toggle("invalid", !password);
    if (!username || !password) return setMessage(error, "login.required");

    const button = $("#login-submit");
    setBusy(button, "login.signingIn");
    let user = null;
    try {
        ({ user } = await api.login(username, password));
    } catch (err) {
        if (err.status === 401 || err.status === 429) {   // wrong credentials / locked: retype the password
            passwordInput.value = "";
            passwordInput.classList.add("invalid");
        }
        if (err.status === 422) setMessage(error, "login.required");
        else setErrorFrom(error, err);
        passwordInput.focus();
    } finally {
        setBusy(button, null);
    }
    if (user) {
        clearLoginForm();                 // never keep the password in the page
        enterApp(user);
    }
}

async function logout() {
    try { await api.logout(); } catch { /* the session is cleared locally anyway */ }
    resetProfileForms();
    showLogin();
    toast(t("login.loggedOut"), "info");
}

function sessionExpired() {
    if ($("#app").hidden) return;
    resetProfileForms();
    showLogin("login.sessionExpired");
}

/* ---------------------------------------------------------------- boot */
/** Run one start-up step; a failure is reported but never stops the others. */
function safe(step, fn) {
    try {
        fn();
    } catch (err) {
        console.error(`[boot] ${step} failed:`, err);
    }
}

const signedIn = () => currentUser !== null && !$("#app").hidden;

async function boot() {
    // 1. Login first: whatever happens later, "Sign in" (button click or Enter)
    //    always reaches handleLogin.
    $("#login-form").addEventListener("submit", handleLogin);
    window.__PM_APP_READY = true;   // tells the fallback script in index.html that the app loaded
    safe("language", () => { setLanguage(getLang()); applyTranslations(); });
    safe("password toggles", () => initPasswordToggles());
    safe("login form", () => clearLoginForm());

    // 2. Shell, navigation and forms.
    safe("shell", () => {
        $$("[data-action='toggle-lang']").forEach((b) => b.addEventListener("click", toggleLanguage));
        $("[data-action='logout']").addEventListener("click", logout);
        $$(".nav-item[data-page]").forEach((b) => b.addEventListener("click", () => showPage(b.dataset.page)));
        document.addEventListener("click", (e) => {
            const link = e.target.closest("[data-page-link]");
            if (link) showPage(link.dataset.pageLink);
        });
        window.addEventListener("hashchange", () => { if (signedIn()) showPage(location.hash.slice(1)); });
    });
    safe("profile forms", () => {
        $("#profile-form").addEventListener("submit", saveProfile);
        $("#password-form").addEventListener("submit", changePassword);
        $(".password-hint").textContent = t("password.hint", { min: PASSWORD_MIN_LENGTH });
    });

    // 3. Feature modules (each isolated).
    safe("prediction page", () => initPredict({ onModelChange: setActiveModel }));
    safe("reports page", () => initReports());
    safe("dataset page", () => initDataset());

    // 4. App-wide events. Data endpoints need a session, so nothing is fetched
    //    while the login screen is shown (no 401s before sign-in).
    on("auth:expired", sessionExpired);
    on("data:changed", () => { if (signedIn()) refreshData(); });
    on("models:changed", () => { if (signedIn()) refreshModels(); });
    on("model:activate", (name) => { setActiveModel(name); toast(t("models.activated", { model: name }), "success"); });
    onLanguageChange(() => {
        safe("relabel", () => {
            $("#page-title").textContent = t($("#page-title").dataset.i18n);
            relabelPasswordToggles();
            retranslateMessages();
            $(".password-hint").textContent = t("password.hint", { min: PASSWORD_MIN_LENGTH });
            relabelCharts();
            renderReports();
            renderResult();
        });
        if (signedIn()) {
            refreshModels();
            if ($("#page-profile").classList.contains("active")) loadLogs();
        }
    });

    // Older versions kept a fake session and the profile in localStorage.
    store.del("pm.session");
    store.del("pm.profile");

    // 5. Restore the session from the HttpOnly cookie (survives page refreshes).
    //    Only the "am I signed in?" request is guarded: a 401 or network error
    //    means "show the login screen"; a bug in enterApp() must not log out.
    let user = null;
    try { user = await api.me(); } catch { /* not signed in */ }
    if (user) enterApp(user);
    else showLogin();
}

boot().catch((err) => {
    console.error("[boot] start-up failed:", err);
    safe("fallback login", () => showLogin());
});
