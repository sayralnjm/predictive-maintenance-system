/* =========================================================================
   The only place the frontend talks to the backend. Every endpoint in
   backend/api/ has exactly one function here, so contract changes are made
   in one file. Errors are normalised to ApiError with a readable message.
   Owner: Member 6 — QA, Localization & System Integration Lead
   ========================================================================= */

export class ApiError extends Error {
    constructor(message, status, code = null, extra = {}) {
        super(message);
        this.status = status;
        this.code = code;     // stable id from the backend, e.g. "invalid_credentials" (translated in i18n.js)
        this.extra = extra;   // e.g. { minutes: 5 } for "too_many_attempts"
    }
}

// Requests whose 401 is an expected answer, not an expired session.
const AUTH_PROBES = new Set(["/api/auth/login", "/api/auth/me", "/api/auth/logout"]);

function readableDetail(detail) {
    if (!detail) return null;
    if (typeof detail === "string") return detail;
    // FastAPI 422: [{loc: [...], msg: "..."}]
    if (Array.isArray(detail)) {
        return detail.map((d) => `${(d.loc || []).slice(1).join(".") || "input"}: ${d.msg}`).join("; ");
    }
    if (detail.message) return detail.message;   // {code, message} from the auth endpoints
    return JSON.stringify(detail);
}

async function request(path, { method = "GET", json, body, timeoutMs = 0 } = {}) {
    // credentials: "same-origin" sends the HttpOnly session cookie.
    // cache: "no-store" so a browser never answers an API call from its cache.
    const options = { method, headers: {}, credentials: "same-origin", cache: "no-store" };
    if (timeoutMs) options.signal = AbortSignal.timeout(timeoutMs);   // the UI never waits forever
    if (json !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(json);
    } else if (body !== undefined) {
        options.body = body; // FormData: browser sets the multipart boundary
    }

    let response;
    try {
        response = await fetch(path, options);
    } catch {
        throw new ApiError("network", 0);
    }

    let payload = null;
    const text = await response.text();
    if (text) {
        try { payload = JSON.parse(text); } catch { payload = text; }
    }
    if (!response.ok) {
        const detail = payload && payload.detail;
        const message = readableDetail(detail) || `HTTP ${response.status}`;
        const code = detail && typeof detail === "object" && !Array.isArray(detail) ? detail.code || null : null;
        const { code: _c, message: _m, ...extra } = (code && detail) || {};
        if (response.status === 401 && !AUTH_PROBES.has(path)) {
            document.dispatchEvent(new CustomEvent("auth:expired"));   // app.js returns to the login screen
        }
        throw new ApiError(message, response.status, code, extra);
    }
    return payload;
}

export const api = {
    // Authentication & profile (session in an HttpOnly cookie)
    login: (username, password) => request("/api/auth/login", { method: "POST", json: { username, password }, timeoutMs: 20000 }),
    me: () => request("/api/auth/me", { timeoutMs: 10000 }),
    updateProfile: (profile) => request("/api/auth/profile", { method: "PUT", json: profile }),
    changePassword: (currentPassword, newPassword) => request("/api/auth/change-password", {
        method: "POST", json: { current_password: currentPassword, new_password: newPassword },
    }),
    logout: () => request("/api/auth/logout", { method: "POST" }),

    // Member 3 — prediction & ML
    health: () => request("/api/health"),
    predict: (data) => request("/api/predict", { method: "POST", json: data }),
    uploadDataset: (file) => {
        const form = new FormData();
        form.append("file", file);
        return request("/api/upload-dataset", { method: "POST", body: form });
    },
    models: () => request("/api/models"),
    resetModels: () => request("/api/models/reset", { method: "POST" }),

    // Member 1 — history & storage
    history: () => request("/api/history"),
    stats: () => request("/api/stats"),
    deleteOne: (id) => request(`/api/delete/${encodeURIComponent(id)}`, { method: "DELETE" }),
    deleteSelected: (ids) => request("/api/delete-selected", { method: "POST", json: { ids } }),
    logs: (limit = 50) => request(`/api/logs?limit=${limit}`),
};
