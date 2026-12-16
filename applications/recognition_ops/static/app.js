"use strict";

// Credentials remain in memory. No cookie, URL, localStorage or sessionStorage use.
const state = {
  token: "", role: null, epoch: 0, catalog: [], profiles: [], sources: [],
  records: [], summary: null, audit: null, selectedAppId: null,
  recordFields: [], policyFields: [], offset: 0, total: 0, limit: 50,
  filters: {app_id: "", status: ""}, detail: null,
  pendingRecord: null, pendingImport: null, completion: null, compatibilityLimited: false,
};

const $ = (id) => document.getElementById(id);
const dataTools = globalThis.RecognitionData;
const labels = {
  accepted: "Within configured rule",
  needs_review: "Needs review",
  insufficient_evidence: "Pending evidence",
  acknowledged: "Acknowledged",
  investigating: "Investigating",
  resolved: "Resolved",
};
const viewNames = {
  overview: "Overview", applications: "Applications", records: "Records & review",
  setup: "Sources & profiles", transfer: "Import & export",
};

class RequestError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "RequestError";
    this.status = status;
  }
}
class StaleSessionError extends Error {}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function humanize(value) {
  const text = String(value || "").replace(/[_-]/g, " ");
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : "—";
}

function number(value) {
  if (typeof value === "string" && /^-?\d+$/.test(value)) return value.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return typeof value === "number" && Number.isFinite(value) ? value.toLocaleString("en-US") : "—";
}

function utcDate(value) {
  if (!value) return "—";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toISOString().replace("T", " ").replace(/\.\d{3}Z$/, " UTC");
}

function toControlDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "";
  return parsed.toISOString().slice(0, 19);
}

function fromControlDate(value, label) {
  if (!value) return null;
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?$/.test(value)) {
    throw new Error(`${label}: use a valid UTC date and time.`);
  }
  const parsed = new Date(`${value}Z`);
  if (Number.isNaN(parsed.getTime())) throw new Error(`${label}: use a valid UTC date and time.`);
  return parsed.toISOString();
}

function showMessage(message, kind = "success") {
  const target = $("message");
  target.textContent = message;
  target.className = `message ${kind}`;
  target.hidden = false;
}

function clearMessage() { $("message").hidden = true; $("message").textContent = ""; }

function reportError(error) {
  if (error instanceof StaleSessionError) return;
  showMessage(error.message || "The request could not be completed.", "error");
}

function safeErrorMessage(data, status) {
  if (status === 401) return "The access token was rejected. Check the token and reconnect.";
  if (status === 403) return "Your current role does not allow this action.";
  if (data && data.error && typeof data.error.message === "string") {
    let message = data.error.message;
    if (typeof data.error.field === "string" && data.error.field) message += ` Field: ${data.error.field}.`;
    if (Array.isArray(data.error.fields) && data.error.fields.length) {
      message += ` Fields: ${data.error.fields.filter((item) => typeof item === "string").join(", ")}.`;
    }
    return message;
  }
  if (data && typeof data.detail === "string") return data.detail;
  return `The server returned HTTP ${status}. Review the request and try again.`;
}

async function api(path, {method = "GET", body, contentType = "application/json", requestId, rawBody = false, responseKind = "json"} = {}) {
  if (!state.token) throw new RequestError("Connect to the workspace first.", 401);
  const epoch = state.epoch;
  const headers = {Authorization: `Bearer ${state.token}`, Accept: "application/json"};
  if (body !== undefined) headers["Content-Type"] = contentType;
  if (requestId) headers["Idempotency-Key"] = requestId;
  let response;
  try {
    response = await fetch(path, {
      method, headers, body: body === undefined ? undefined : (contentType === "application/json" && !rawBody ? JSON.stringify(body) : body),
      credentials: "omit", cache: "no-store", redirect: "error",
    });
  } catch (_error) {
    if (epoch !== state.epoch) throw new StaleSessionError();
    throw new RequestError("The server could not be reached. If this was a submission, retry the same data and request ID; the first request may already have completed.");
  }
  if (epoch !== state.epoch) throw new StaleSessionError();
  if (response.ok && responseKind === "blob") {
    const blob = await dataTools.originalJSONBlob(response);
    if (epoch !== state.epoch) throw new StaleSessionError();
    return blob;
  }
  let data;
  try { data = dataTools.parseExactJSON(await response.text()); }
  catch (error) {
    if (epoch !== state.epoch) throw new StaleSessionError();
    if (response.ok && error instanceof dataTools.PrecisionError) {
      state.compatibilityLimited = true;
      updatePermissions();
      const failure = new RequestError(error.message, response.status);
      failure.code = "unsafe_integer_browser";
      throw failure;
    }
    data = null;
  }
  if (epoch !== state.epoch) throw new StaleSessionError();
  if (path === "/api/audit" && response.status === 503 && data && data.ok === false) return data;
  if (!response.ok) throw new RequestError(safeErrorMessage(data, response.status), response.status);
  if (data === null) throw new RequestError("The server returned an unexpected response.", response.status);
  return data;
}

async function withBusy(button, label, operation) {
  const previous = button.textContent;
  button.disabled = true;
  button.textContent = label;
  button.setAttribute("aria-busy", "true");
  try { return await operation(); }
  finally {
    button.textContent = previous;
    button.removeAttribute("aria-busy");
    button.disabled = false;
    updatePermissions();
  }
}

function switchView(name, focus = false) {
  const selected = Object.prototype.hasOwnProperty.call(viewNames, name) ? name : "overview";
  for (const [view, title] of Object.entries(viewNames)) {
    $(`view-${view}`).hidden = selected !== view;
    const link = document.querySelector(`[data-view="${view}"]`);
    link.classList.toggle("active", view === selected);
    if (view === selected) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
    if (view === selected) $("page-name").textContent = title;
  }
  if (focus) $("main").focus({preventScroll: true});
}

function currentApp() { return state.catalog.find((app) => app.id === state.selectedAppId); }
function appTitle(id) { return state.catalog.find((app) => app.id === id)?.title || id || "—"; }
function mayWrite() { return !state.compatibilityLimited && state.audit?.ok !== false && (state.role === "admin" || state.role === "operator"); }

function updatePermissions() {
  const connected = Boolean(state.token && state.role);
  const admin = connected && state.role === "admin";
  const adminWrites = admin && !state.compatibilityLimited && state.audit?.ok !== false;
  const writer = connected && mayWrite();
  $("refresh-button").disabled = !connected;
  $("disconnect-button").hidden = !connected;
  $("session-role").hidden = !connected;
  $("session-role").textContent = state.role ? `${humanize(state.role)} access` : "";
  $("connection-panel").hidden = connected;
  $("connection-dot").classList.toggle("connected", connected);
  $("connection-label").textContent = connected ? "Connected to workspace" : "Workspace locked";
  $("source-fields").disabled = !adminWrites;
  $("profile-fields").disabled = !adminWrites;
  $("import-fields").disabled = !writer;
  $("export-button").disabled = !admin || state.audit?.ok === false;
  $("verify-audit-button").disabled = !connected;
  $("submit-record-button").disabled = !writer || !$("record-profile").value || !currentApp();
  $("import-submit").disabled = !writer || !state.pendingImport;
  $("review-fields").disabled = !writer || !state.detail;
  $("review-role-note").textContent = writer ? `Recorded under the ${state.role} role.` : "Operator or administrator access is required.";
  $("complete-record-button").disabled = !writer;
}

async function loadWorkspace() {
  const session = await api("/api/session");
  state.role = session.role;
  updatePermissions();
  const [catalog, profiles, sources, summary, audit] = await Promise.all([
    api("/api/catalog"), api("/api/profiles"), api("/api/sources"), api("/api/summary"), api("/api/audit"),
  ]);
  state.compatibilityLimited = false;
  state.catalog = Array.isArray(catalog.applications) ? catalog.applications : [];
  state.profiles = Array.isArray(profiles.items) ? profiles.items : [];
  state.sources = Array.isArray(sources.items) ? sources.items : [];
  state.summary = summary;
  state.audit = audit;
  renderCatalog(); renderRegistry(); renderSummary(); renderAudit();
  updateProfileOptions(); updateSourceOptions(); updatePermissions();
  await loadRecords();
}

function disconnect() {
  state.epoch += 1;
  state.token = ""; state.role = null; state.catalog = []; state.profiles = []; state.sources = [];
  state.records = []; state.summary = null; state.audit = null; state.selectedAppId = null;
  state.recordFields = []; state.policyFields = []; state.detail = null; state.pendingRecord = null;
  state.pendingImport = null; state.completion = null; state.offset = 0; state.total = 0;
  state.compatibilityLimited = false;
  $("access-token").value = "";
  for (const id of ["record-form", "source-form", "profile-form", "import-form", "review-form"]) $(id).reset();
  $("record-inputs").replaceChildren(); $("profile-policy-fields").replaceChildren();
  $("application-content").hidden = true; $("application-empty").hidden = false;
  $("submission-result").replaceChildren(); $("submission-result").hidden = true;
  $("import-preview").replaceChildren(); $("import-preview").hidden = true;
  $("import-result").replaceChildren(); $("import-result").hidden = true;
  $("record-detail").replaceChildren(); $("record-dialog").close();
  $("application-search").value = "";
  state.filters = {app_id: "", status: ""}; $("filter-status").value = "";
  renderCatalog(); renderRegistry(); renderSummary(); renderAudit(); renderRecords();
  updateProfileOptions(); updateSourceOptions(); updatePermissions(); clearMessage();
}

function renderCatalog() {
  const search = $("application-search").value.trim().toLowerCase();
  const list = $("application-list");
  list.replaceChildren();
  $("nav-app-count").textContent = state.catalog.length ? String(state.catalog.length) : "—";
  const domains = new Set(state.catalog.map((app) => app.domain));
  $("catalog-summary").textContent = state.catalog.length ? `${state.catalog.length} applications · ${domains.size} domains` : "Application catalog";
  const matching = state.catalog.filter((app) => `${app.title} ${app.domain} ${app.description || ""} ${app.id}`.toLowerCase().includes(search));
  const grouped = new Map();
  for (const app of matching) {
    if (!grouped.has(app.domain)) grouped.set(app.domain, []);
    grouped.get(app.domain).push(app);
  }
  for (const [domain, applications] of grouped) {
    list.append(element("h3", domain, "application-domain-heading"));
    for (const app of applications) {
      const button = element("button", undefined, "application-option");
      button.type = "button";
      button.classList.toggle("selected", app.id === state.selectedAppId);
      button.setAttribute("aria-pressed", String(app.id === state.selectedAppId));
      button.append(element("span", app.title), element("small", app.id));
      button.addEventListener("click", () => selectApplication(app.id));
      list.append(button);
    }
  }
  if (!matching.length) list.append(element("p", state.token ? "No applications match this search." : "Connect to load the application catalog.", "empty-state"));
  const selectedProfileApp = $("profile-application").value;
  const selectedFilterApp = $("filter-application").value;
  fillAppSelect($("profile-application"), "Select an application", selectedProfileApp);
  fillAppSelect($("filter-application"), "All applications", selectedFilterApp);
}

function fillAppSelect(select, placeholder, selected) {
  select.replaceChildren(new Option(placeholder, ""));
  for (const app of state.catalog) select.add(new Option(`${app.domain} · ${app.title}`, app.id));
  select.value = selected || "";
}

function fieldList(spec) {
  if (Array.isArray(spec)) return spec;
  if (spec && typeof spec === "object") return Object.entries(spec).map(([name, options]) => ({name, ...options}));
  return [];
}

function fieldId(prefix, name) { return `${prefix}-${String(name).replace(/[^a-zA-Z0-9_-]/g, "-")}`; }

function renderFields(container, fields, prefix, values = {}, editable = null) {
  container.replaceChildren();
  for (const spec of fields) {
    const name = spec.name || spec.id;
    const labelText = spec.label || humanize(name);
    const wrapper = element("div", undefined, "form-field");
    const label = element("label", labelText + (spec.unit ? ` (${spec.unit})` : ""));
    const id = fieldId(prefix, name);
    label.htmlFor = id;
    if (spec.required && !spec.nullable) label.append(element("span", " *", "required-mark"));
    let control;
    const isBoolean = spec.type === "boolean";
    if (Array.isArray(spec.options) && spec.options.length) {
      control = element("select");
      control.add(new Option("Select explicitly", ""));
      for (const option of spec.options) {
        const item = option && typeof option === "object" ? option : {value: option, label: option};
        control.add(new Option(String(item.label ?? item.value), String(item.value)));
      }
    } else if (isBoolean) {
      control = element("select");
      control.add(new Option(spec.nullable || !spec.required ? "Not yet supplied" : "Select explicitly", ""));
      control.add(new Option("Yes / true", "true"));
      control.add(new Option("No / false", "false"));
    } else if (["number_list", "integer_list", "list", "array", "object", "json"].includes(spec.type)) {
      control = element("textarea");
      control.rows = 3;
      control.placeholder = spec.type === "number_list" ? '["12.5", "13.2"]' : (spec.type === "integer_list" ? "[12, 13]" : "JSON values");
      wrapper.classList.add("span-two");
    } else {
      control = element("input");
      control.type = spec.type === "datetime" || spec.type === "timestamp" ? "datetime-local" : "text";
      if (control.type === "datetime-local") { control.step = "1"; label.textContent += " (UTC)"; }
      if (["number", "decimal", "integer"].includes(spec.type)) control.inputMode = spec.type === "integer" ? "numeric" : "decimal";
      if (spec.type === "integer") control.pattern = "-?[0-9]+";
      control.autocomplete = "off";
    }
    control.id = id;
    control.name = name;
    control.required = Boolean(spec.required && !spec.nullable);
    control.disabled = editable !== null && !editable.includes(name);
    const value = values[name];
    if (value !== undefined && value !== null) {
      if (spec.type === "datetime" || spec.type === "timestamp") control.value = toControlDate(value);
      else if (Array.isArray(value) || (typeof value === "object" && value !== null)) control.value = JSON.stringify(value);
      else control.value = String(value);
    }
    wrapper.append(label, control);
    const help = [];
    if (spec.description) help.push(spec.description);
    if (spec.type === "number_list") help.push("Use a JSON array of quoted decimal values to retain decimal precision.");
    if (spec.type === "integer_list") help.push("Use a JSON array of integers.");
    if (control.disabled) help.push("Retained from the original record.");
    if (help.length) {
      const description = element("small", help.join(" "), "field-help");
      description.id = `${id}-help`;
      control.setAttribute("aria-describedby", description.id);
      wrapper.append(description);
    }
    container.append(wrapper);
  }
  if (!fields.length) container.append(element("p", "This contract has no configurable threshold fields.", "field-help span-two"));
}

function readFields(fields, prefix) {
  const result = {};
  for (const spec of fields) {
    const name = spec.name || spec.id;
    const control = $(fieldId(prefix, name));
    const raw = control.value.trim();
    const label = spec.label || humanize(name);
    if (raw === "") {
      if (spec.nullable || !spec.required) { result[name] = null; continue; }
      throw new Error(`${label}: provide an explicit value.`);
    }
    if (spec.type === "boolean") result[name] = raw === "true";
    else if (spec.type === "datetime" || spec.type === "timestamp") result[name] = fromControlDate(raw, label);
    else if (spec.type === "integer") {
      const value = Number(raw);
      if (!/^-?\d+$/.test(raw) || !Number.isSafeInteger(value)) throw new Error(`${label}: use an integer within the supported safe range.`);
      result[name] = value;
    } else if (["number_list", "integer_list", "list", "array", "object", "json"].includes(spec.type)) {
      let value;
      try { value = JSON.parse(raw); } catch (_error) { throw new Error(`${label}: use valid JSON.`); }
      if (spec.type === "number_list") {
        if (!Array.isArray(value) || value.some((item) => typeof item !== "string" && !(typeof item === "number" && Number.isSafeInteger(item)))) {
          throw new Error(`${label}: use an array of quoted decimal strings, such as ["12.5", "13.2"].`);
        }
        value = value.map((item) => String(item));
      }
      if (spec.type === "integer_list" && (!Array.isArray(value) || value.some((item) => !Number.isSafeInteger(item)))) {
        throw new Error(`${label}: use an array of integers within the supported safe range.`);
      }
      result[name] = value;
    } else result[name] = raw;
  }
  return result;
}

function selectApplication(id, completion = null) {
  const app = state.catalog.find((candidate) => candidate.id === id);
  if (!app) return;
  state.selectedAppId = id;
  state.completion = completion;
  state.pendingRecord = null;
  $("record-form").reset();
  $("record-supersedes").value = completion ? completion.id : "";
  $("application-empty").hidden = true; $("application-content").hidden = false;
  $("application-domain").textContent = app.domain;
  $("application-title").textContent = app.title;
  $("application-description").textContent = app.description || "Compare supplied observations under an explicit evidence contract.";
  $("application-boundary").textContent = app.evidence_boundary || app.boundary || "This check evaluates supplied records. Independent evidence is needed to establish field accuracy.";
  state.recordFields = fieldList(app.inputs);
  const fields = Array.isArray(app.completion_fields) ? app.completion_fields : [];
  renderFields($("record-inputs"), state.recordFields, "input", completion?.inputs || {}, completion ? fields : null);
  $("record-time").value = toControlDate(new Date().toISOString());
  $("record-subject").value = completion?.subject || "";
  $("record-subject").disabled = Boolean(completion);
  $("completion-notice").hidden = !completion;
  $("completion-notice").textContent = completion ? `Completing pending record ${completion.id}. Original inputs are retained; add the missing observation and its source.` : "";
  $("submission-result").replaceChildren(); $("submission-result").hidden = true;
  updateProfileOptions(completion?.profile_id);
  $("record-profile").disabled = Boolean(completion);
  updateSourceOptions(completion?.sources || []);
  const requirements = app.required_sources;
  $("source-help").textContent = Array.isArray(requirements) && requirements.length
    ? `Select registered sources of these kinds: ${requirements.map((item) => typeof item === "string" ? item : item.kind || item.name).join(", ")}.`
    : "Select the registered sources actually used for this record.";
  renderCatalog(); updatePermissions();
}

function updateProfileOptions(selected) {
  const select = $("record-profile");
  const prior = selected || select.value;
  const profiles = state.profiles.filter((profile) => profile.app_id === state.selectedAppId);
  select.replaceChildren(new Option(profiles.length ? "Select an operating profile" : "Create a profile for this application first", ""));
  for (const profile of profiles) select.add(new Option(`${profile.name} · ${profile.id}`, profile.id));
  if (prior && profiles.some((profile) => profile.id === prior)) select.value = prior;
  $("profile-help").textContent = profiles.length ? "Select the explicit profile appropriate to this record." : "An administrator must create a profile under Sources & profiles.";
  renderSelectedPolicy();
}

function renderSelectedPolicy() {
  const profile = state.profiles.find((item) => item.id === $("record-profile").value);
  const preview = $("selected-policy");
  preview.replaceChildren(); preview.hidden = !profile;
  if (!profile) return;
  preview.append(element("strong", `Retained settings · ${profile.id}`));
  const entries = Object.entries(profile.policy || {});
  if (!entries.length) preview.append(element("span", "No configurable thresholds. The contract's explicit input rules apply."));
  else {
    const list = element("ul");
    for (const [key, value] of entries) list.append(element("li", `${humanize(key)}: ${formatValue(value)}`));
    preview.append(list);
  }
}

function updateSourceOptions(selected) {
  const select = $("record-sources");
  const retained = selected || Array.from(select.selectedOptions).map((option) => option.value);
  select.replaceChildren();
  for (const source of state.sources) {
    const option = new Option(`${source.id} · ${humanize(source.kind)}${source.subject ? ` · ${source.subject}` : ""}`, source.id);
    option.selected = retained.includes(source.id);
    if (state.completion && state.completion.sources.includes(source.id)) { option.selected = true; option.disabled = true; }
    select.add(option);
  }
  if (!state.sources.length) { const option = new Option("Register a source before submitting", ""); option.disabled = true; select.add(option); }
}

function renderPolicyFields() {
  const app = state.catalog.find((item) => item.id === $("profile-application").value);
  state.policyFields = fieldList(app?.policy_fields);
  renderFields($("profile-policy-fields"), state.policyFields, "policy");
}

function formatValue(value) {
  if (value === null || value === undefined) return "Not supplied";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function badge(status) {
  const allowed = Object.prototype.hasOwnProperty.call(labels, status) ? status : "";
  return element("span", labels[status] || humanize(status), `status-badge ${allowed}`);
}

function renderSummary() {
  const data = state.summary || {};
  $("metric-records").textContent = number(data.records);
  $("metric-accepted").textContent = number(data.accepted);
  $("metric-review").textContent = number(data.needs_review);
  $("metric-pending").textContent = number(data.insufficient_evidence);
  const grid = data.grid || {};
  for (const [id, key] of [["grid-hit", "hit"], ["grid-missed", "missed_warning"], ["grid-false", "false_warning"], ["grid-quiet", "correct_quiet"], ["grid-pending", "pending"]]) $(id).textContent = number(grid[key]);
  $("grid-total").textContent = typeof grid.evaluated === "number" ? `${number(grid.evaluated)} evaluated windows` : "No evaluated windows yet";
  const precision = typeof grid.precision === "number" ? `${(grid.precision * 100).toFixed(1)}%` : "not yet defined";
  const recall = typeof grid.recall === "number" ? `${(grid.recall * 100).toFixed(1)}%` : "not yet defined";
  $("grid-rates").textContent = state.summary
    ? `Warning precision: ${precision} · Outage recall: ${recall}. Counts use current records per asset and forecast window. Missing observations stay outside the rate denominators.`
    : "Rates appear only when their denominators contain evaluated records. Missing observations remain pending.";
  const scope = $("summary-scope");
  if (scope) scope.textContent = typeof data.active_records === "number"
    ? `Check outcomes cover ${number(data.active_records)} current records. ${number(data.superseded || 0)} earlier records remain in the retained history.`
    : "Check outcomes cover current records. Earlier records remain retained when a pending observation is completed.";
}

function renderAudit() {
  const audit = state.audit;
  const status = $("audit-status");
  status.replaceChildren();
  status.classList.toggle("failed", Boolean(audit && !audit.ok));
  const dot = element("span", undefined, `mini-dot ${audit?.ok ? "accepted" : "pending"}`);
  dot.setAttribute("aria-hidden", "true");
  status.append(dot, element("span", audit ? (audit.ok ? "Stored history is consistent" : "Integrity review required") : "Connect to inspect"));
  $("audit-count").textContent = audit ? number(audit.count) : "—";
  $("audit-head").textContent = audit?.head || "—";
  if (audit && !audit.ok) showMessage("Stored history failed integrity verification. Writes are disabled; preserve the database and inspect it with the offline verifier.", "error");
  updatePermissions();
}

function renderRegistry() {
  const sources = $("source-list"); sources.replaceChildren();
  const profiles = $("profile-list"); profiles.replaceChildren();
  $("source-count").textContent = state.token ? `${state.sources.length} sources` : "—";
  $("profile-count").textContent = state.token ? `${state.profiles.length} profiles` : "—";
  for (const source of state.sources) {
    const item = element("div", undefined, "registry-item");
    item.append(element("strong", source.id), element("p", `${humanize(source.kind)}${source.subject ? ` · Scope: ${source.subject}` : ""}`), element("p", source.reference));
    if (source.digest) item.append(element("code", `SHA-256 ${source.digest}`));
    sources.append(item);
  }
  if (!state.sources.length) sources.append(element("p", state.token ? "No sources registered. Add a reference to your evidence before the first submission." : "Connect to load the source registry.", "empty-state"));
  for (const profile of state.profiles) {
    const item = element("div", undefined, "registry-item");
    item.append(element("strong", `${profile.name} · ${profile.id}`), element("p", appTitle(profile.app_id)), element("p", Object.entries(profile.policy || {}).map(([key, value]) => `${humanize(key)}: ${formatValue(value)}`).join(" · ") || "Contract input rules; no additional threshold fields."));
    profiles.append(item);
  }
  if (!state.profiles.length) profiles.append(element("p", state.token ? "No profiles created. Define an explicit operating profile for the intended application." : "Connect to load operating profiles.", "empty-state"));
}

async function refreshSummaries() {
  const [summary, audit] = await Promise.all([api("/api/summary"), api("/api/audit")]);
  state.summary = summary; state.audit = audit;
  renderSummary(); renderAudit();
}

async function loadRecords() {
  const params = new URLSearchParams({limit: String(state.limit), offset: String(state.offset)});
  for (const [key, value] of Object.entries(state.filters)) if (value) params.set(key, value);
  const data = await api(`/api/records?${params.toString()}`);
  state.records = Array.isArray(data.items) ? data.items : [];
  state.total = typeof data.total === "number" ? data.total : state.records.length;
  renderRecords();
}

function renderRecords() {
  const body = $("records-body"); body.replaceChildren();
  for (const record of state.records) {
    const row = element("tr");
    const subject = element("td");
    subject.append(element("strong", record.subject), element("small", record.id));
    if (record.superseded_by) subject.append(element("small", "Earlier record · completed by a linked record"));
    const application = element("td", appTitle(record.app_id));
    const time = element("td", utcDate(record.occurred_at));
    const status = element("td"); status.append(badge(record.result?.status));
    const review = element("td");
    review.append(record.review ? badge(record.review.decision) : element("span", "No follow-up", "subtle-label"));
    const action = element("td");
    const button = element("button", "Inspect →", "table-action"); button.type = "button";
    button.setAttribute("aria-label", `Inspect record ${record.id}`);
    button.addEventListener("click", () => openRecord(record.id).catch(reportError));
    action.append(button); row.append(subject, application, time, status, review, action); body.append(row);
  }
  if (!state.records.length) {
    const row = element("tr"); const cell = element("td", state.token ? "No records match this view. Submit evidence through an application to begin." : "Connect to load retained records.", "empty-state");
    cell.colSpan = 6; row.append(cell); body.append(row);
  }
  $("record-count-label").textContent = state.token ? `${number(state.total)} matching records` : "Connect to load records";
  $("pagination-label").textContent = state.total ? `${state.offset + 1}–${Math.min(state.offset + state.records.length, state.total)} of ${number(state.total)}` : "No records loaded";
  $("previous-page").disabled = !state.token || state.offset === 0;
  $("next-page").disabled = !state.token || state.offset + state.limit >= state.total;
}

function appendMetrics(container, metrics) {
  const entries = Object.entries(metrics || {});
  if (!entries.length) return;
  const table = element("table", undefined, "metrics-list");
  const caption = element("caption", "Recorded measurements", "sr-only");
  const body = element("tbody");
  for (const [key, value] of entries) {
    const row = element("tr"); const label = element("th", humanize(key)); label.scope = "row";
    row.append(label, element("td", formatValue(value))); body.append(row);
  }
  table.append(caption, body); container.append(table);
}

function appendReasons(container, result) {
  const reasons = Array.isArray(result?.reason_codes) ? result.reason_codes : [];
  if (!reasons.length) return;
  const box = element("div", undefined, "detail-reasons"); const list = element("ul");
  for (const reason of reasons) list.append(element("li", humanize(reason)));
  box.append(list); container.append(box);
}

function renderSubmission(data) {
  const record = data.record || data;
  const result = $("submission-result"); result.replaceChildren(); result.hidden = false;
  result.append(badge(record.result?.status), element("h3", data.replayed ? "Existing receipt recovered" : "Record retained"), element("p", `Receipt ${record.id}`));
  appendReasons(result, record.result); appendMetrics(result, record.result?.metrics);
  const inspect = element("button", "Inspect retained record →", "button button-secondary"); inspect.type = "button";
  inspect.addEventListener("click", () => openRecord(record.id).catch(reportError)); result.append(inspect);
  result.scrollIntoView({behavior: "smooth", block: "nearest"});
}

async function openRecord(id) {
  const record = await api(`/api/records/${encodeURIComponent(id)}`);
  state.detail = record.record || record;
  renderRecordDetail();
  if (!$("record-dialog").open) $("record-dialog").showModal();
}

function renderRecordDetail() {
  const record = state.detail;
  if (!record) return;
  const app = state.catalog.find((item) => item.id === record.app_id);
  $("record-dialog-domain").textContent = app?.domain || "Retained record";
  $("record-dialog-title").textContent = app?.title || record.app_id;
  const detail = $("record-detail"); detail.replaceChildren(); detail.append(badge(record.result?.status));
  const data = element("dl", undefined, "detail-definition");
  const entries = [["Record ID", record.id], ["Asset / subject reference", record.subject], ["Operating profile", record.profile_id], ["Observation time", utcDate(record.occurred_at)], ["Received by server", utcDate(record.received_at)], ["Source references", (record.sources || []).join(", ")]];
  if (record.supersedes) entries.push(["Completes earlier record", record.supersedes]);
  if (record.superseded_by) entries.push(["Completed by record", record.superseded_by]);
  for (const [key, value] of entries) { const pair = element("div"); pair.append(element("dt", key), element("dd", value)); data.append(pair); }
  detail.append(data); appendReasons(detail, record.result); appendMetrics(detail, record.result?.metrics);
  const raw = element("details", undefined, "format-help");
  raw.append(element("summary", "Inspect the supplied inputs"), element("p", "Large integer values display as exact text. A history export preserves the original JSON numeric types."), element("pre", JSON.stringify(record.inputs || {}, null, 2))); detail.append(raw);
  if (record.review) {
    const review = element("div", undefined, "detail-history");
    review.append(badge(record.review.decision));
    if (record.review.note) review.append(element("p", record.review.note));
    review.append(element("span", `${humanize(record.review.actor || "operator")} · ${utcDate(record.review.created_at || record.review.received_at || record.review.reviewed_at)}`, "subtle-label"));
    detail.append(review);
  }
  const completion = record.result?.status === "insufficient_evidence" && !record.superseded_by && Array.isArray(app?.completion_fields) && app.completion_fields.length > 0;
  $("record-completion").hidden = !completion;
  $("review-form").reset(); updatePermissions();
}

function collectRecord() {
  const app = currentApp();
  if (!app) throw new Error("Select an application first.");
  const selectedSources = Array.from($("record-sources").selectedOptions).map((option) => option.value).filter(Boolean);
  const sources = state.completion ? [...new Set([...(state.completion.sources || []), ...selectedSources])] : selectedSources;
  const editableFields = state.completion
    ? state.recordFields.filter((spec) => (app.completion_fields || []).includes(spec.name || spec.id))
    : state.recordFields;
  const updates = readFields(editableFields, "input");
  const inputs = state.completion
    ? dataTools.completionInputs(state.completion.inputs, updates, app.completion_fields || [])
    : updates;
  const payload = {
    app_id: app.id, profile_id: $("record-profile").value,
    subject: $("record-subject").value.trim(), occurred_at: fromControlDate($("record-time").value, "Observation time"),
    sources, inputs,
  };
  if ($("record-supersedes").value) payload.supersedes = $("record-supersedes").value;
  return payload;
}

function uniqueId() {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = new Uint8Array(16); crypto.getRandomValues(bytes);
  return Array.from(bytes).map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function csvRowCount(text) {
  let quoted = false; let rows = 0; let content = false;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (char === '"') {
      if (quoted && text[index + 1] === '"') index += 1;
      else quoted = !quoted;
      content = true;
    } else if ((char === "\n" || char === "\r") && !quoted) {
      if (content) rows += 1;
      content = false;
      if (char === "\r" && text[index + 1] === "\n") index += 1;
    } else if (char.trim()) content = true;
  }
  if (quoted) throw new Error("CSV contains an unterminated quoted field.");
  if (content) rows += 1;
  return Math.max(0, rows - 1);
}

async function prepareImport() {
  state.pendingImport = null;
  $("import-result").replaceChildren(); $("import-result").hidden = true;
  const preview = $("import-preview"); preview.replaceChildren(); preview.hidden = true;
  const file = $("import-file").files[0];
  updatePermissions(); if (!file) return;
  const epoch = state.epoch;
  try {
    if (file.size > 1048576) throw new Error("Choose a file no larger than 1 MiB.");
    const text = await file.text();
    if (epoch !== state.epoch) return;
    if ($("import-file").files[0] !== file) return;
    const csv = file.name.toLowerCase().endsWith(".csv");
      let body; let count;
    if (csv) { body = text; count = csvRowCount(text); }
    else {
      try { body = JSON.parse(text); } catch (_error) { throw new Error("The file is not valid JSON. Use the documented items envelope."); }
      if (!body || !Array.isArray(body.items)) throw new Error("JSON must be an object with an items array.");
      count = body.items.length;
      const ids = new Set();
      for (const item of body.items) {
        if (!item || typeof item.request_id !== "string" || !item.request_id || !item.payload || typeof item.payload !== "object") throw new Error("Every JSON item needs a request_id and record payload.");
        if (ids.has(item.request_id)) throw new Error("Use a distinct request_id for each row in this batch.");
        ids.add(item.request_id);
      }
    }
    if (count < 1 || count > 100) throw new Error("Import between 1 and 100 records per batch.");
    // Keep the original bytes for server parsing. Re-serializing a browser's
    // parsed object would round large numbers and erase duplicate JSON keys.
    state.pendingImport = {body: text, csv, count, name: file.name};
    preview.className = "import-preview";
    preview.append(element("strong", `${count} record${count === 1 ? "" : "s"} ready for server validation`), element("p", `${file.name} · ${number(file.size)} bytes · ${csv ? "CSV" : "JSON"}`), element("p", "No records have been sent yet. The server validates source, profile and application contracts on submission."));
    preview.hidden = false;
  } catch (error) {
    preview.className = "import-preview error"; preview.textContent = error.message; preview.hidden = false;
  }
  updatePermissions();
}

$("connection-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  const token = $("access-token").value.trim();
  if (!token) return;
  state.epoch += 1; state.token = token; state.role = null; $("access-token").value = "";
  const button = event.currentTarget.querySelector("button[type='submit']");
  try {
    await withBusy(button, "Connecting…", loadWorkspace);
    if (state.audit?.ok !== false) showMessage(`Workspace connected with ${state.role} access. Choose an application or inspect retained records.`);
  } catch (error) {
    if (error instanceof StaleSessionError) return;
    if (state.role && error.code === "unsafe_integer_browser") {
      updatePermissions();
      const action = state.role === "admin" ? " You can still download the unchanged history under Import & export." : " Ask an administrator to export the unchanged history, or open this workspace in a current browser.";
      showMessage(error.message + action + " Data-changing controls are disabled.", "warning");
      return;
    }
    disconnect(); reportError(error); $("access-token").focus();
  }
});

$("disconnect-button").addEventListener("click", () => { disconnect(); showMessage("Workspace locked. The access token and loaded record data have been cleared from this page.", "info"); });
$("refresh-button").addEventListener("click", () => withBusy($("refresh-button"), "Refreshing…", loadWorkspace).catch(reportError));
$("verify-audit-button").addEventListener("click", () => withBusy($("verify-audit-button"), "Verifying…", async () => {
  state.audit = await api("/api/audit"); renderAudit();
  showMessage(state.audit.ok ? `Stored history verified: ${state.audit.count} retained events. Keep the commitment externally for comparison.` : "Stored history failed verification. Inspect the server with the offline verifier.", state.audit.ok ? "success" : "error");
}).catch(reportError));

window.addEventListener("hashchange", () => switchView(location.hash.slice(1), true));
$("application-search").addEventListener("input", renderCatalog);
$("record-profile").addEventListener("change", () => { renderSelectedPolicy(); updatePermissions(); });
$("profile-application").addEventListener("change", renderPolicyFields);

$("record-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  try {
    const payload = collectRecord();
    const serialized = JSON.stringify(payload);
    if (!state.pendingRecord || state.pendingRecord.serialized !== serialized) state.pendingRecord = {serialized, requestId: uniqueId()};
    const pending = state.pendingRecord;
    await withBusy($("submit-record-button"), "Evaluating…", async () => {
      const result = await api("/api/records", {method: "POST", body: payload, requestId: pending.requestId});
      state.pendingRecord = null;
      if (state.selectedAppId === payload.app_id) renderSubmission(result);
      showMessage(result.replayed ? "The existing receipt was recovered. No duplicate record was created." : "Record evaluated and retained. Review the result and the recorded evidence.");
      await Promise.all([refreshSummaries(), loadRecords()]);
    });
  } catch (error) { reportError(error); }
});

$("source-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  const button = event.currentTarget.querySelector("button[type='submit']");
  const body = {
    id: $("source-id").value.trim(), kind: $("source-kind").value,
    reference: $("source-reference").value.trim(), subject: $("source-subject").value.trim() || null,
    digest: $("source-digest").value.trim().toLowerCase() || null,
  };
  try {
    await withBusy(button, "Registering…", async () => {
      await api("/api/sources", {method: "POST", body});
      const sources = await api("/api/sources"); state.sources = sources.items || [];
      $("source-form").reset(); renderRegistry(); updateSourceOptions(); await refreshSummaries();
      showMessage(`Source ${body.id} registered. Its reference is now available for evidence submissions.`);
    });
  } catch (error) { reportError(error); }
});

$("profile-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  const button = event.currentTarget.querySelector("button[type='submit']");
  try {
    const body = {id: $("profile-id").value.trim(), app_id: $("profile-application").value, name: $("profile-name").value.trim(), policy: readFields(state.policyFields, "policy")};
    await withBusy(button, "Creating…", async () => {
      await api("/api/profiles", {method: "POST", body});
      const profiles = await api("/api/profiles"); state.profiles = profiles.items || [];
      $("profile-form").reset(); renderPolicyFields(); renderRegistry(); updateProfileOptions(); await refreshSummaries();
      showMessage(`Profile ${body.id} created. Its settings are preserved for records that use it.`);
    });
  } catch (error) { reportError(error); }
});

$("record-filter-form").addEventListener("submit", (event) => {
  event.preventDefault(); state.offset = 0;
  state.filters = {app_id: $("filter-application").value, status: $("filter-status").value};
  loadRecords().catch(reportError);
});
$("previous-page").addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); loadRecords().catch(reportError); });
$("next-page").addEventListener("click", () => { state.offset += state.limit; loadRecords().catch(reportError); });
$("close-dialog").addEventListener("click", () => $("record-dialog").close());
$("record-dialog").addEventListener("close", () => { state.detail = null; $("record-detail").replaceChildren(); $("review-form").reset(); updatePermissions(); });
$("complete-record-button").addEventListener("click", () => {
  const record = state.detail;
  if (!record) return;
  selectApplication(record.app_id, record); $("record-dialog").close(); location.hash = "applications";
  $("record-time").value = toControlDate(new Date().toISOString());
});

$("review-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage(); if (!state.detail) return;
  const id = state.detail.id;
  const body = {decision: $("review-decision").value, note: $("review-note").value.trim()};
  const button = event.currentTarget.querySelector("button[type='submit']");
  try {
    await withBusy(button, "Retaining…", async () => {
      await api(`/api/records/${encodeURIComponent(id)}/review`, {method: "POST", body});
      await Promise.all([openRecord(id), refreshSummaries(), loadRecords()]);
      showMessage("Operator follow-up retained alongside the original check result.");
    });
  } catch (error) { reportError(error); }
});

$("import-file").addEventListener("change", () => prepareImport().catch(reportError));
$("import-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage(); if (!state.pendingImport) return;
  const batch = state.pendingImport;
  try {
    await withBusy($("import-submit"), "Validating…", async () => {
      const response = await api(batch.csv ? "/api/import/csv" : "/api/batch", {method: "POST", body: batch.body, contentType: batch.csv ? "text/csv" : "application/json", rawBody: true});
      const items = Array.isArray(response.items) ? response.items : [];
      const replayed = items.filter((item) => item.replayed).length;
      const result = $("import-result"); result.replaceChildren(); result.hidden = false;
      result.append(element("strong", `${items.length} receipts returned`), element("p", `${items.length - replayed} new records retained · ${replayed} existing receipts recovered.`));
      state.pendingImport = null; $("import-file").value = ""; $("import-preview").hidden = true;
      await Promise.all([refreshSummaries(), loadRecords()]);
      showMessage("Batch processing completed. Each submitted request has a retained receipt.");
    });
  } catch (error) { reportError(error); }
});

$("export-button").addEventListener("click", () => withBusy($("export-button"), "Preparing export…", async () => {
  const blob = await api("/api/export", {responseKind: "blob"});
  const url = URL.createObjectURL(blob);
  const link = element("a"); link.href = url; link.download = `recognition-operations-history-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showMessage("Event history downloaded. Store the export in an authorized location outside this server.");
}).catch(reportError));

switchView(location.hash.slice(1));
updatePermissions();
