/* =========================================================================
   Bilingual support (English / Arabic) with LTR <-> RTL switching.
   - Static text: any element with data-i18n="key" is translated in place.
   - Dynamic text: other modules call t("key", {vars}).
   - Modules re-render on language change via onLanguageChange(cb).
   Owner: Member 6 — QA, Localization & System Integration Lead
   ========================================================================= */

const STORAGE_KEY = "pm.lang";

const DICT = {
    en: {
        "app.title": "Intelligent Predictive Maintenance",
        "app.short": "Maintenance AI",
        "lang.switch": "العربية",

        "login.subtitle": "Sign in to monitor your equipment",
        "login.username": "Username",
        "login.password": "Password",
        "login.submit": "Sign in",
        "login.error": "Invalid username or password.",
        "login.required": "Please enter your username and password.",
        "login.locked": "Too many failed attempts. Try again in {minutes} minute(s).",
        "login.signingIn": "Signing in…",
        "login.sessionExpired": "Your session has expired. Please sign in again.",
        "login.loggedOut": "You have been signed out.",
        "auth.showPassword": "Show password",
        "auth.hidePassword": "Hide password",

        "nav.dashboard": "Dashboard",
        "nav.predict": "Prediction",
        "nav.dataset": "Dataset",
        "nav.models": "Models",
        "nav.reports": "Reports",
        "nav.profile": "Profile",
        "nav.logout": "Logout",

        "status.ready": "Models ready",
        "status.notReady": "Models loading",
        "status.offline": "Server offline",

        "stats.total": "Total Predictions",
        "stats.devices": "devices",
        "stats.risk": "At-Risk",
        "stats.normal": "Normal",
        "stats.confidence": "Avg. Confidence",
        "stats.confidenceSub": "model certainty",
        "stats.accuracy": "Test Accuracy",
        "stats.ofTotal": "{pct}% of total",

        "dash.statusChart": "Equipment Status",
        "dash.trendChart": "Risk Probability — Last 20 Predictions",
        "dash.recent": "Recent Predictions",
        "dash.viewAll": "View all",
        "chart.riskProbability": "Risk probability (%)",
        "chart.threshold": "Decision threshold",

        "table.reportId": "Report ID",
        "table.device": "Device",
        "table.condition": "Condition",
        "table.risk": "Risk",
        "table.confidence": "Confidence",
        "table.model": "Model",
        "table.time": "Date & time",
        "table.actions": "Actions",

        "predict.title": "Predict Equipment Risk",
        "predict.sample": "Load sample",
        "predict.model": "Active ML model",
        "predict.device": "Device name / type",
        "predict.submit": "Predict & save",
        "predict.running": "Running model…",
        "predict.clear": "Clear",
        "predict.invalid": "Please fill in all fields with valid values.",
        "predict.saved": "Prediction {id} saved.",

        "feature.temperature": "Temperature (°C)",
        "feature.vibration": "Vibration (mm/s)",
        "feature.pressure": "Pressure (PSI)",
        "feature.humidity": "Humidity (%)",
        "feature.hours": "Operating hours",
        "feature.load": "Load (%)",
        "feature.speed": "Speed (RPM)",

        "result.empty": "Enter sensor readings and run a prediction to see the result here.",
        "result.risk": "Risk probability",
        "result.confidence": "Confidence",
        "result.model": "Model",
        "result.recommendation": "Recommendation",
        "result.viewReports": "View full reports",
        "result.driverHigh": "above normal (~{mean})",
        "result.driverLow": "below normal (~{mean})",

        "label.Normal": "Normal",
        "label.At-Risk": "At-Risk",
        "level.ok": "Normal",
        "level.watch": "Watch",
        "level.high": "At-Risk",
        "level.critical": "Critical",
        "rec.ok": "All parameters within normal operating range. No action required.",
        "rec.watch": "Operating normally but trending toward risk. Increase monitoring frequency.",
        "rec.high": "High failure risk. Schedule preventive maintenance within 72 hours.",
        "rec.critical": "Critical failure risk. Stop the equipment and perform an inspection within 24 hours.",

        "dataset.title": "Upload Training Dataset",
        "dataset.drop": "Drag & drop a CSV or Excel file here",
        "dataset.or": "or click to browse (max 10 MB)",
        "dataset.upload": "Upload & retrain",
        "dataset.uploading": "Training models…",
        "dataset.reset": "Reset to baseline",
        "dataset.resetConfirm": "Retrain both models on the built-in synthetic dataset? The current models will be replaced.",
        "dataset.resetDone": "Models retrained on the synthetic baseline.",
        "dataset.formatTitle": "Required format",
        "dataset.formatText": "One row per reading. Column names are matched case-insensitively; common aliases (e.g. rpm, temp) are accepted.",
        "dataset.column": "Column",
        "dataset.meaning": "Meaning",
        "dataset.targetMeaning": "0 = Normal, 1 = At-Risk",
        "dataset.sample": "Download sample CSV",
        "dataset.badType": "Please choose a .csv, .xlsx or .xls file.",
        "dataset.tooBig": "File is larger than 10 MB.",
        "dataset.success": "Retrained on {file}",
        "dataset.rows": "{used} of {total} rows used · {normal} Normal / {risk} At-Risk",
        "dataset.accuracyLine": "{model}: accuracy {acc}%, F1 {f1}%",

        "models.title": "Model Evaluation (held-out test set)",
        "models.meta": "Trained on {source} · {train} train / {test} test rows · {time}",
        "models.synthetic": "synthetic baseline",
        "models.name": "Model",
        "models.accuracy": "Accuracy",
        "models.precision": "Precision",
        "models.recall": "Recall",
        "models.f1": "F1-score",
        "models.action": "Status",
        "models.active": "Active",
        "models.activate": "Activate",
        "models.activated": "{model} is now the active model.",
        "models.importance": "Feature Importance",
        "models.importancePct": "Importance (%)",

        "reports.title": "Generated System Reports",
        "reports.selectAll": "Select all",
        "reports.deselectAll": "Deselect all",
        "reports.exportSelected": "Export selected",
        "reports.deleteSelected": "Delete selected",
        "reports.deleteAll": "Delete all",
        "reports.empty": "No reports yet. Run a prediction to create one.",
        "reports.selected": "{n} selected",
        "reports.view": "Details",
        "reports.download": "CSV",
        "reports.delete": "Delete",
        "reports.confirmDeleteOne": "Delete report {id}?",
        "reports.confirmDeleteSelected": "Delete {n} selected report(s)?",
        "reports.confirmDeleteAll": "Delete ALL {n} reports? This cannot be undone.",
        "reports.deleted": "{n} report(s) deleted.",
        "reports.nothing": "There are no reports to delete.",
        "reports.exported": "{n} report(s) exported.",

        "modal.title": "Prediction details",
        "modal.createdAt": "Created at",
        "modal.status": "Condition",

        "profile.details": "User details",
        "profile.fullName": "Full name",
        "profile.username": "Username",
        "profile.roleLabel": "Role",
        "profile.email": "Email address",
        "profile.department": "Department",
        "profile.lastLogin": "Last sign-in",
        "profile.save": "Save changes",
        "profile.saving": "Saving…",
        "profile.saved": "Profile updated successfully.",
        "profile.nameRequired": "Full name is required.",
        "profile.invalidEmail": "Enter a valid email address, e.g. name@company.com.",
        "profile.loadError": "Could not load your profile.",

        "password.title": "Change password",
        "password.hint": "Use at least {min} characters, including at least one letter and one digit.",
        "password.current": "Current password",
        "password.new": "New password",
        "password.confirm": "Confirm new password",
        "password.submit": "Change password",
        "password.saving": "Updating…",
        "password.changed": "Password changed. Use your new password the next time you sign in.",
        "password.required": "Fill in all three password fields.",
        "password.mismatch": "The new password and its confirmation do not match.",

        "auth.err.invalid_credentials": "Invalid username or password.",
        "auth.err.too_many_attempts": "Too many failed attempts. Try again in {minutes} minute(s).",
        "auth.err.not_authenticated": "Your session has expired. Please sign in again.",
        "auth.err.current_password_incorrect": "The current password is incorrect.",
        "auth.err.password_too_short": "The new password must be at least {min} characters long.",
        "auth.err.password_too_long": "The new password must be at most {max} characters long.",
        "auth.err.password_needs_letter_and_digit": "The new password must contain at least one letter and one digit.",
        "auth.err.password_same_as_current": "The new password must be different from the current one.",
        "profile.activity": "Recent system activity",
        "logs.time": "Time",
        "logs.level": "Level",
        "logs.event": "Event",
        "logs.message": "Message",

        "common.noData": "No predictions yet",
        "common.cancel": "Cancel",
        "common.confirm": "Confirm",
        "common.close": "Close",
        "common.confirmTitle": "Please confirm",
        "common.networkError": "Cannot reach the server. Is it running?",
        "common.serverError": "The server could not complete the request. Please try again.",
    },

    ar: {
        "app.title": "نظام الصيانة التنبؤية الذكي",
        "app.short": "الصيانة الذكية",
        "lang.switch": "English",

        "login.subtitle": "سجّل الدخول لمراقبة معداتك",
        "login.username": "اسم المستخدم",
        "login.password": "كلمة المرور",
        "login.submit": "تسجيل الدخول",
        "login.error": "اسم المستخدم أو كلمة المرور غير صحيحة.",
        "login.required": "يرجى إدخال اسم المستخدم وكلمة المرور.",
        "login.locked": "محاولات فاشلة كثيرة. حاول مرة أخرى بعد {minutes} دقيقة.",
        "login.signingIn": "جارٍ تسجيل الدخول…",
        "login.sessionExpired": "انتهت جلستك. يرجى تسجيل الدخول مرة أخرى.",
        "login.loggedOut": "تم تسجيل خروجك.",
        "auth.showPassword": "إظهار كلمة المرور",
        "auth.hidePassword": "إخفاء كلمة المرور",

        "nav.dashboard": "لوحة التحكم",
        "nav.predict": "التنبؤ",
        "nav.dataset": "البيانات",
        "nav.models": "النماذج",
        "nav.reports": "التقارير",
        "nav.profile": "الملف الشخصي",
        "nav.logout": "تسجيل الخروج",

        "status.ready": "النماذج جاهزة",
        "status.notReady": "جارٍ تحميل النماذج",
        "status.offline": "الخادم غير متصل",

        "stats.total": "إجمالي التنبؤات",
        "stats.devices": "أجهزة",
        "stats.risk": "معرّضة للخطر",
        "stats.normal": "طبيعية",
        "stats.confidence": "متوسط الثقة",
        "stats.confidenceSub": "درجة يقين النموذج",
        "stats.accuracy": "دقة الاختبار",
        "stats.ofTotal": "{pct}% من الإجمالي",

        "dash.statusChart": "حالة المعدات",
        "dash.trendChart": "احتمالية الخطر — آخر 20 تنبؤاً",
        "dash.recent": "أحدث التنبؤات",
        "dash.viewAll": "عرض الكل",
        "chart.riskProbability": "احتمالية الخطر (%)",
        "chart.threshold": "حد القرار",

        "table.reportId": "رقم التقرير",
        "table.device": "الجهاز",
        "table.condition": "الحالة",
        "table.risk": "الخطر",
        "table.confidence": "الثقة",
        "table.model": "النموذج",
        "table.time": "التاريخ والوقت",
        "table.actions": "الإجراءات",

        "predict.title": "التنبؤ بخطر تعطل المعدة",
        "predict.sample": "تحميل عينة",
        "predict.model": "نموذج التعلم الآلي النشط",
        "predict.device": "اسم / نوع الجهاز",
        "predict.submit": "تنبّأ واحفظ",
        "predict.running": "جارٍ تشغيل النموذج…",
        "predict.clear": "مسح",
        "predict.invalid": "يرجى تعبئة جميع الحقول بقيم صحيحة.",
        "predict.saved": "تم حفظ التنبؤ {id}.",

        "feature.temperature": "درجة الحرارة (°م)",
        "feature.vibration": "الاهتزاز (مم/ث)",
        "feature.pressure": "الضغط (PSI)",
        "feature.humidity": "الرطوبة (%)",
        "feature.hours": "ساعات التشغيل",
        "feature.load": "الحمل (%)",
        "feature.speed": "السرعة (دورة/دقيقة)",

        "result.empty": "أدخل قراءات الحساسات وشغّل التنبؤ لعرض النتيجة هنا.",
        "result.risk": "احتمالية الخطر",
        "result.confidence": "الثقة",
        "result.model": "النموذج",
        "result.recommendation": "التوصية",
        "result.viewReports": "عرض جميع التقارير",
        "result.driverHigh": "أعلى من الطبيعي (~{mean})",
        "result.driverLow": "أقل من الطبيعي (~{mean})",

        "label.Normal": "طبيعي",
        "label.At-Risk": "معرّض للخطر",
        "level.ok": "طبيعي",
        "level.watch": "تحت المراقبة",
        "level.high": "معرّض للخطر",
        "level.critical": "حرج",
        "rec.ok": "جميع المعاملات ضمن نطاق التشغيل الطبيعي. لا يلزم أي إجراء.",
        "rec.watch": "يعمل بشكل طبيعي لكنه يتجه نحو الخطر. زِد معدل المراقبة.",
        "rec.high": "خطر تعطل مرتفع. جدولة صيانة وقائية خلال 72 ساعة.",
        "rec.critical": "خطر تعطل حرج. أوقف المعدة وافحصها خلال 24 ساعة.",

        "dataset.title": "رفع بيانات التدريب",
        "dataset.drop": "اسحب وأفلت ملف CSV أو Excel هنا",
        "dataset.or": "أو انقر للاختيار (بحد أقصى 10 ميغابايت)",
        "dataset.upload": "رفع وإعادة التدريب",
        "dataset.uploading": "جارٍ تدريب النماذج…",
        "dataset.reset": "العودة للنموذج الأساسي",
        "dataset.resetConfirm": "إعادة تدريب النموذجين على البيانات الاصطناعية المدمجة؟ سيتم استبدال النماذج الحالية.",
        "dataset.resetDone": "تمت إعادة تدريب النماذج على البيانات الأساسية.",
        "dataset.formatTitle": "التنسيق المطلوب",
        "dataset.formatText": "صف واحد لكل قراءة. أسماء الأعمدة لا تتأثر بحالة الأحرف، وتُقبل الأسماء البديلة الشائعة (مثل rpm و temp).",
        "dataset.column": "العمود",
        "dataset.meaning": "المعنى",
        "dataset.targetMeaning": "0 = طبيعي، 1 = معرّض للخطر",
        "dataset.sample": "تنزيل ملف CSV نموذجي",
        "dataset.badType": "يرجى اختيار ملف بصيغة ‎.csv أو ‎.xlsx أو ‎.xls",
        "dataset.tooBig": "حجم الملف أكبر من 10 ميغابايت.",
        "dataset.success": "تمت إعادة التدريب على {file}",
        "dataset.rows": "استُخدم {used} من {total} صفاً · {normal} طبيعي / {risk} معرّض للخطر",
        "dataset.accuracyLine": "{model}: الدقة {acc}%، F1 {f1}%",

        "models.title": "تقييم النماذج (بيانات اختبار منفصلة)",
        "models.meta": "دُرّب على {source} · {train} تدريب / {test} اختبار · {time}",
        "models.synthetic": "البيانات الاصطناعية الأساسية",
        "models.name": "النموذج",
        "models.accuracy": "الدقة",
        "models.precision": "الضبط",
        "models.recall": "الاستدعاء",
        "models.f1": "مقياس F1",
        "models.action": "الحالة",
        "models.active": "نشط",
        "models.activate": "تفعيل",
        "models.activated": "أصبح {model} النموذج النشط.",
        "models.importance": "أهمية الخصائص",
        "models.importancePct": "الأهمية (%)",

        "reports.title": "تقارير النظام المُنشأة",
        "reports.selectAll": "تحديد الكل",
        "reports.deselectAll": "إلغاء تحديد الكل",
        "reports.exportSelected": "تصدير المحدد",
        "reports.deleteSelected": "حذف المحدد",
        "reports.deleteAll": "حذف الكل",
        "reports.empty": "لا توجد تقارير بعد. شغّل تنبؤاً لإنشاء تقرير.",
        "reports.selected": "تم تحديد {n}",
        "reports.view": "التفاصيل",
        "reports.download": "CSV",
        "reports.delete": "حذف",
        "reports.confirmDeleteOne": "حذف التقرير {id}؟",
        "reports.confirmDeleteSelected": "حذف {n} من التقارير المحددة؟",
        "reports.confirmDeleteAll": "حذف جميع التقارير ({n})؟ لا يمكن التراجع عن هذا الإجراء.",
        "reports.deleted": "تم حذف {n} تقرير.",
        "reports.nothing": "لا توجد تقارير لحذفها.",
        "reports.exported": "تم تصدير {n} تقرير.",

        "modal.title": "تفاصيل التنبؤ",
        "modal.createdAt": "تاريخ الإنشاء",
        "modal.status": "الحالة",

        "profile.details": "بيانات المستخدم",
        "profile.fullName": "الاسم الكامل",
        "profile.username": "اسم المستخدم",
        "profile.roleLabel": "المسمى الوظيفي",
        "profile.email": "البريد الإلكتروني",
        "profile.department": "القسم",
        "profile.lastLogin": "آخر تسجيل دخول",
        "profile.save": "حفظ التغييرات",
        "profile.saving": "جارٍ الحفظ…",
        "profile.saved": "تم تحديث الملف الشخصي بنجاح.",
        "profile.nameRequired": "الاسم الكامل مطلوب.",
        "profile.invalidEmail": "أدخل بريداً إلكترونياً صحيحاً، مثل name@company.com.",
        "profile.loadError": "تعذّر تحميل ملفك الشخصي.",

        "password.title": "تغيير كلمة المرور",
        "password.hint": "استخدم {min} أحرف على الأقل، منها حرف واحد ورقم واحد على الأقل.",
        "password.current": "كلمة المرور الحالية",
        "password.new": "كلمة المرور الجديدة",
        "password.confirm": "تأكيد كلمة المرور الجديدة",
        "password.submit": "تغيير كلمة المرور",
        "password.saving": "جارٍ التحديث…",
        "password.changed": "تم تغيير كلمة المرور. استخدم كلمة المرور الجديدة في تسجيل الدخول القادم.",
        "password.required": "املأ حقول كلمة المرور الثلاثة.",
        "password.mismatch": "كلمة المرور الجديدة وتأكيدها غير متطابقين.",

        "auth.err.invalid_credentials": "اسم المستخدم أو كلمة المرور غير صحيحة.",
        "auth.err.too_many_attempts": "محاولات فاشلة كثيرة. حاول مرة أخرى بعد {minutes} دقيقة.",
        "auth.err.not_authenticated": "انتهت جلستك. يرجى تسجيل الدخول مرة أخرى.",
        "auth.err.current_password_incorrect": "كلمة المرور الحالية غير صحيحة.",
        "auth.err.password_too_short": "يجب ألا تقل كلمة المرور الجديدة عن {min} أحرف.",
        "auth.err.password_too_long": "يجب ألا تزيد كلمة المرور الجديدة عن {max} حرفاً.",
        "auth.err.password_needs_letter_and_digit": "يجب أن تحتوي كلمة المرور الجديدة على حرف واحد ورقم واحد على الأقل.",
        "auth.err.password_same_as_current": "يجب أن تختلف كلمة المرور الجديدة عن الحالية.",
        "profile.activity": "أحدث نشاطات النظام",
        "logs.time": "الوقت",
        "logs.level": "المستوى",
        "logs.event": "الحدث",
        "logs.message": "الرسالة",

        "common.noData": "لا توجد تنبؤات بعد",
        "common.cancel": "إلغاء",
        "common.confirm": "تأكيد",
        "common.close": "إغلاق",
        "common.confirmTitle": "يرجى التأكيد",
        "common.networkError": "تعذّر الاتصال بالخادم. هل هو قيد التشغيل؟",
        "common.serverError": "تعذّر على الخادم إكمال الطلب. يرجى المحاولة مرة أخرى.",
    },
};

let currentLang = (() => {
    try { return localStorage.getItem(STORAGE_KEY) === "ar" ? "ar" : "en"; } catch { return "en"; }
})();
const listeners = new Set();

export function getLang() { return currentLang; }

/** Translate a key, replacing {placeholders} from vars. Falls back to English, then the key. */
export function t(key, vars = {}) {
    const template = DICT[currentLang][key] ?? DICT.en[key] ?? key;
    // In Arabic, wrap inserted values (IDs, file names, numbers) in Unicode
    // first-strong isolates so Latin text does not scramble the RTL sentence.
    const wrap = currentLang === "ar" ? (v) => `\u2068${v}\u2069` : (v) => v;
    return template.replace(/\{(\w+)\}/g, (_, name) => (name in vars ? wrap(vars[name]) : `{${name}}`));
}

export function applyTranslations(root = document) {
    root.querySelectorAll("[data-i18n]").forEach((el) => {
        el.textContent = t(el.dataset.i18n);
    });
    root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
        el.placeholder = t(el.dataset.i18nPlaceholder);
    });
}

export function setLanguage(lang) {
    currentLang = lang === "ar" ? "ar" : "en";
    try { localStorage.setItem(STORAGE_KEY, currentLang); } catch { /* storage unavailable */ }
    const html = document.documentElement;
    html.lang = currentLang;
    html.dir = currentLang === "ar" ? "rtl" : "ltr";
    document.title = t("app.title");
    applyTranslations();
    document.querySelectorAll("[data-action='toggle-lang']").forEach((btn) => { btn.textContent = t("lang.switch"); });
    listeners.forEach((cb) => cb(currentLang));
}

export function toggleLanguage() { setLanguage(currentLang === "en" ? "ar" : "en"); }

export function onLanguageChange(cb) { listeners.add(cb); }

/* ---- Domain helpers shared by several modules ---- */
export const statusLabel = (status) => t(`label.${status}`);
export const levelLabel = (level) => t(`level.${level}`);
export const featureLabel = (feature) => t(`feature.${feature}`);

/** Localised recommendation built from the backend's risk_level + drivers. */
export function recommendationText(level) { return t(`rec.${level}`); }

export function driverText(driver) {
    const key = driver.direction === "high" ? "result.driverHigh" : "result.driverLow";
    return t(key, { mean: Number(driver.normal_mean).toLocaleString("en-US", { maximumFractionDigits: 2 }) });
}
