"use strict";

// Credentials remain in memory. No cookie, URL, localStorage or sessionStorage use.
const state = {
  token: "", role: null, epoch: 0, catalog: [], profiles: [], sources: [],
  records: [], summary: null, audit: null, selectedAppId: null,
  recordFields: [], policyFields: [], offset: 0, total: 0, limit: 50,
  filters: {app_id: "", status: ""}, detail: null,
  pendingRecord: null, pendingImport: null, completion: null, compatibilityLimited: false,
  pilots: [], selectedPilotId: null, pilotReport: null, pilotPresentation: null,
  pilotLoadGeneration: 0, pendingPilotImport: null, pilotCellOffset: 0,
  pilotCellFilters: {status: "", subject: ""},
  applicationMode: "single", applicationSchema: null, applicationLoadGeneration: 0,
  applicationFile: null, applicationPreview: null, applicationPreviewGeneration: 0,
  applicationImporting: false, applicationReport: null, applicationReportGeneration: 0,
  applicationReportLoading: false, applicationReportFilters: {profile_id: "", start: "", end: ""},
  learningReport: null, learningReportGeneration: 0, learningReportLoading: false,
  learningPreviewGeneration: 0, learningSettings: {profile_id: "", learning_rate: "0.2", min_history: 5},
  prospectiveReport: null, prospectiveReportGeneration: 0, prospectiveReportLoading: false,
  prospectiveFormGeneration: 0, prospectivePreview: null, prospectiveRegistration: null,
  prospectiveOutcome: null, prospectiveOutcomeRequest: null, prospectiveMutation: false,
};

const $ = (id) => document.getElementById(id);
const dataTools = globalThis.RecognitionData;
const pilotTools = globalThis.RecognitionPilotData;
const applicationTools = globalThis.RecognitionApplicationData;
const learningTools = globalThis.RecognitionLearningData;
const prospectiveTools = globalThis.RecognitionProspectiveData;
const labels = {
  accepted: "Within configured rule",
  needs_review: "Needs review",
  insufficient_evidence: "Pending evidence",
  acknowledged: "Acknowledged",
  investigating: "Investigating",
  resolved: "Resolved",
};
const viewNames = {
  overview: "Overview", pilots: "Power grid pilots", applications: "Applications", records: "Records & review",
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
    if (Number.isSafeInteger(data.error.row) && data.error.row >= 1) message = `CSV row ${data.error.row}: ${message}`;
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
  const headers = {Authorization: `Bearer ${state.token}`, Accept: responseKind === "csv" ? "text/csv" : "application/json"};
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
  if (response.ok && responseKind === "csv") {
    const mediaType = (response.headers.get("Content-Type") || "").split(";", 1)[0].trim().toLowerCase();
    if (mediaType !== "text/csv") throw new RequestError("The server did not return a CSV template.", response.status);
    const blob = await response.blob();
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
  $("pilot-plan-fields").disabled = !adminWrites;
  $("pilot-select").disabled = !connected || !state.pilots.length;
  $("pilot-refresh").disabled = !connected || !state.selectedPilotId || $("pilot-refresh").getAttribute("aria-busy") === "true";
  $("pilot-export").disabled = !connected || !state.selectedPilotId || state.audit?.ok === false || $("pilot-export").getAttribute("aria-busy") === "true";
  $("pilot-import-fields").disabled = !writer || !state.selectedPilotId;
  $("pilot-import-submit").disabled = !writer || !state.pendingPilotImport || state.pendingPilotImport.pilotId !== state.selectedPilotId || $("pilot-import-submit").getAttribute("aria-busy") === "true";
  const applicationReady = connected && Boolean(currentApp());
  const applicationFileReady = applicationTools.matchesSelection(state.applicationFile, state.selectedAppId, $("application-batch-file").files[0]);
  $("application-template").disabled = !applicationReady || $("application-template").getAttribute("aria-busy") === "true";
  $("application-batch-fields").disabled = !applicationReady || !writer || state.applicationImporting;
  $("application-preview-button").disabled = !applicationReady || !writer || !applicationFileReady || state.applicationImporting || $("application-preview-button").getAttribute("aria-busy") === "true";
  $("application-import-button").disabled = !applicationReady || !writer || !applicationFileReady || !state.applicationPreview || state.applicationImporting || $("application-import-button").getAttribute("aria-busy") === "true";
  $("application-batch-role-note").textContent = writer ? "Preview checks each row without retaining records. Import is a separate step." : "Operator or administrator access is required to preview and import.";
  $("application-report-fields").disabled = !applicationReady;
  $("application-report-refresh").disabled = !applicationReady || state.applicationReportLoading || $("application-report-refresh").getAttribute("aria-busy") === "true";
  $("application-report-export").disabled = !applicationReady || state.audit?.ok === false || $("application-report-export").getAttribute("aria-busy") === "true";
  $("learning-fields").disabled = !applicationReady;
  $("learning-refresh").disabled = !applicationReady || state.learningReportLoading || $("learning-refresh").getAttribute("aria-busy") === "true";
  $("learning-export").disabled = !applicationReady || !state.learningReport || state.learningReportLoading || state.audit?.ok === false || $("learning-export").getAttribute("aria-busy") === "true";
  const canPreviewLearning = applicationReady && state.learningReport?.eligibility.supported && state.learningReport.groups.length > 0 && !state.learningReportLoading && state.audit?.ok !== false;
  $("learning-preview-fields").disabled = !canPreviewLearning;
  $("learning-preview-button").disabled = !canPreviewLearning || $("learning-preview-button").getAttribute("aria-busy") === "true";
  const prospectiveReady = applicationReady && prospectiveTools.kindFor(state.selectedAppId) !== "deterministic" && state.audit?.ok !== false;
  $("prospective-fields").disabled = !prospectiveReady || state.prospectiveMutation || Boolean(state.prospectiveRegistration);
  $("prospective-preview-button").disabled = !prospectiveReady || state.prospectiveMutation || Boolean(state.prospectiveRegistration) || $("prospective-preview-button").getAttribute("aria-busy") === "true";
  $("prospective-register-button").disabled = !prospectiveReady || !writer || !state.prospectivePreview || state.prospectiveMutation || $("prospective-register-button").getAttribute("aria-busy") === "true";
  if ($("prospective-register-button").getAttribute("aria-busy") !== "true") $("prospective-register-button").textContent = state.prospectiveRegistration ? "Retry the same registration" : "Register reviewed forecast";
  $("prospective-request-clear").hidden = !state.prospectiveRegistration;
  $("prospective-request-clear").disabled = state.prospectiveMutation;
  $("prospective-report-fields").disabled = !prospectiveReady;
  $("prospective-refresh").disabled = !prospectiveReady || state.prospectiveReportLoading || $("prospective-refresh").getAttribute("aria-busy") === "true";
  $("prospective-export").disabled = !prospectiveReady || state.prospectiveReportLoading || $("prospective-export").getAttribute("aria-busy") === "true";
  $("prospective-outcome-fields").disabled = !prospectiveReady || !writer || !state.prospectiveOutcome || state.prospectiveMutation || Boolean(state.prospectiveOutcomeRequest);
  // A retry button remains enabled while its exact form is locked after an uncertain response.
  $("prospective-outcome-button").disabled = !prospectiveReady || !writer || !state.prospectiveOutcome || state.prospectiveMutation || $("prospective-outcome-button").getAttribute("aria-busy") === "true";
  if ($("prospective-outcome-button").getAttribute("aria-busy") !== "true") $("prospective-outcome-button").textContent = state.prospectiveOutcomeRequest ? "Retry the same outcome" : "Record outcome";
  $("prospective-outcome-cancel").disabled = state.prospectiveMutation;
  for (const button of document.querySelectorAll("[data-prospective-outcome]")) button.disabled = !prospectiveReady || !writer || Boolean(state.prospectiveMutation);
  $("prospective-role-note").textContent = writer ? "Review first, then register the locked estimates. No operational action is issued." : "You may review estimates. Operator or administrator access is required to register forecasts and outcomes.";
}

async function loadWorkspace() {
  const session = await api("/api/session");
  state.role = session.role;
  updatePermissions();
  const [catalog, profiles, sources, summary, audit, pilots] = await Promise.all([
    api("/api/catalog"), api("/api/profiles"), api("/api/sources"), api("/api/summary"), api("/api/audit"), api("/api/pilots"),
  ]);
  state.compatibilityLimited = false;
  state.catalog = Array.isArray(catalog.applications) ? catalog.applications : [];
  state.profiles = Array.isArray(profiles.items) ? profiles.items : [];
  state.sources = Array.isArray(sources.items) ? sources.items : [];
  state.summary = summary;
  state.audit = audit;
  state.pilots = Array.isArray(pilots.items) ? pilots.items : [];
  renderCatalog(); renderRegistry(); renderSummary(); renderAudit();
  renderPilotOptions();
  updateProfileOptions(); updateSourceOptions(); updatePermissions();
  updateApplicationReportProfiles();
  await Promise.all([loadRecords(), loadPilotReport(), state.selectedAppId ? loadApplicationSchema() : Promise.resolve(), state.applicationMode === "report" || state.applicationReport ? loadApplicationReport() : Promise.resolve(), state.applicationMode === "learning" || state.learningReport ? loadLearningReport() : Promise.resolve(), state.applicationMode === "learning" || state.prospectiveReport ? loadProspectiveReport() : Promise.resolve()]);
}

function disconnect() {
  state.epoch += 1;
  state.token = ""; state.role = null; state.catalog = []; state.profiles = []; state.sources = [];
  state.records = []; state.summary = null; state.audit = null; state.selectedAppId = null;
  state.recordFields = []; state.policyFields = []; state.detail = null; state.pendingRecord = null;
  state.pendingImport = null; state.completion = null; state.offset = 0; state.total = 0;
  state.compatibilityLimited = false;
  state.pilots = []; state.selectedPilotId = null; state.pilotReport = null; state.pilotPresentation = null;
  state.pilotLoadGeneration += 1; state.pendingPilotImport = null; state.pilotCellOffset = 0;
  state.pilotCellFilters = {status: "", subject: ""};
  state.applicationImporting = false;
  $("access-token").value = "";
  for (const id of ["record-form", "source-form", "profile-form", "import-form", "review-form", "pilot-plan-form", "pilot-import-form", "pilot-filter-form"]) $(id).reset();
  $("record-inputs").replaceChildren(); $("profile-policy-fields").replaceChildren();
  $("application-content").hidden = true; $("application-empty").hidden = false;
  $("submission-result").replaceChildren(); $("submission-result").hidden = true;
  $("import-preview").replaceChildren(); $("import-preview").hidden = true;
  $("import-result").replaceChildren(); $("import-result").hidden = true;
  $("record-detail").replaceChildren(); $("record-dialog").close();
  $("application-search").value = "";
  state.filters = {app_id: "", status: ""}; $("filter-status").value = "";
  renderCatalog(); renderRegistry(); renderSummary(); renderAudit(); renderRecords();
  resetPilotImport(); renderPilotOptions(); renderPilotReport();
  resetApplicationWorkspace(); setApplicationMode("single");
  $("pilot-report-message").textContent = ""; $("pilot-report-message").hidden = true;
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
  resetApplicationWorkspace();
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
  renderCatalog(); updateApplicationReportProfiles(); updatePermissions();
  loadApplicationSchema().catch(reportError);
  setApplicationMode(completion ? "single" : state.applicationMode);
}

function setApplicationMode(mode) {
  state.applicationMode = ["single", "batch", "report", "learning"].includes(mode) ? mode : "single";
  for (const name of ["single", "batch", "report", "learning"]) $(`application-${name}-panel`).hidden = name !== state.applicationMode;
  for (const button of document.querySelectorAll("[data-application-mode]")) {
    const selected = button.dataset.applicationMode === state.applicationMode;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  }
  if (state.applicationMode === "report" && currentApp() && !state.applicationReport && !state.applicationReportLoading) loadApplicationReport().catch(reportError);
  if (state.applicationMode === "learning" && currentApp() && !state.learningReportLoading) loadLearningReport().catch(reportError);
  if (state.applicationMode === "learning" && currentApp() && !state.prospectiveReportLoading) loadProspectiveReport().catch(reportError);
}

function resetApplicationPreview() {
  state.applicationPreviewGeneration += 1;
  state.applicationPreview = null;
  $("application-batch-preview").replaceChildren(); $("application-batch-preview").hidden = true;
  $("application-commit-actions").hidden = true;
}

function resetApplicationWorkspace() {
  state.applicationLoadGeneration += 1;
  state.applicationReportGeneration += 1;
  state.applicationSchema = null; state.applicationFile = null; state.applicationReport = null;
  state.applicationReportLoading = false;
  state.applicationReportFilters = {profile_id: "", start: "", end: ""};
  resetApplicationPreview();
  $("application-batch-form").reset(); $("application-report-form").reset();
  $("application-file-status").textContent = ""; $("application-file-status").hidden = true;
  $("application-batch-result").replaceChildren(); $("application-batch-result").hidden = true;
  $("application-csv-schema").replaceChildren(element("p", "Select an application to load its columns."));
  $("application-report-message").textContent = ""; $("application-report-message").hidden = true;
  $("application-report-content").replaceChildren(element("p", "Select this report to load retained outcomes.", "empty-state"));
  state.learningSettings = {profile_id: "", learning_rate: "0.2", min_history: 5};
  $("learning-form").reset(); $("learning-preview-form").reset();
  invalidateLearningReport();
  resetProspectiveWorkspace();
  updateApplicationReportProfiles();
}

function updateApplicationReportProfiles() {
  for (const id of ["application-report-profile", "learning-profile"]) {
    const select = $(id);
    const prior = select.value;
    select.replaceChildren(new Option("All profiles for this application", ""));
    for (const profile of state.profiles.filter((item) => item.app_id === state.selectedAppId)) select.add(new Option(`${profile.name} · ${profile.id}`, profile.id));
    select.value = Array.from(select.options).some((option) => option.value === prior) ? prior : "";
  }
  updateProspectiveOptions();
}

async function loadApplicationSchema() {
  const id = state.selectedAppId;
  if (!id || !state.token) return;
  const generation = ++state.applicationLoadGeneration;
  const container = $("application-csv-schema");
  container.replaceChildren(element("p", "Loading application columns…"));
  try {
    const schema = await api(`/api/applications/${encodeURIComponent(id)}/csv-schema`);
    if (generation !== state.applicationLoadGeneration || id !== state.selectedAppId) return;
    if (schema.app_id !== id || !Array.isArray(schema.columns)) throw new Error("The server returned an unexpected column guide.");
    state.applicationSchema = schema;
    container.replaceChildren();
    for (const key of ["header_rule", "row_rule", "missing_input_rule", "policy_rule"]) if (typeof schema[key] === "string") container.append(element("p", schema[key]));
    const table = applicationTable(["Column", "Value and format", "Empty cell"], "CSV column requirements");
    const blankLabels = {reject: "Required value", omit: "Omitted from the supplied record", null: "Unresolved / null"};
    for (const column of schema.columns) {
      const row = element("tr"); const name = element("th"); name.scope = "row";
      name.append(element("code", column.name), element("small", column.required_header ? "Required header" : "Optional header", "field-help"));
      const value = element("td"); value.append(element("strong", column.label || humanize(column.name)), element("small", `${humanize(column.type)}${column.unit ? ` · ${column.unit}` : ""}`, "field-help"));
      if (column.description) value.append(element("p", column.description));
      row.append(name, value, element("td", blankLabels[column.blank_behavior] || humanize(column.blank_behavior)));
      table.body.append(row);
    }
    container.append(table.wrapper);
  } catch (error) {
    if (generation !== state.applicationLoadGeneration || id !== state.selectedAppId || error instanceof StaleSessionError) return;
    container.replaceChildren(element("p", error.message));
    throw error;
  }
}

function applicationTable(headings, caption) {
  const wrapper = element("div", undefined, "application-table-scroll");
  const table = element("table", undefined, "application-data-table");
  table.append(element("caption", caption, "sr-only"));
  const head = element("thead"); const row = element("tr");
  for (const title of headings) { const cell = element("th", title); cell.scope = "col"; row.append(cell); }
  head.append(row); const body = element("tbody"); table.append(head, body); wrapper.append(table);
  return {wrapper, body};
}

function appendApplicationCounts(container, counts, keys = ["accepted", "needs_review", "insufficient_evidence"]) {
  const list = element("dl", undefined, "application-counts");
  for (const key of keys) {
    const item = element("div"); item.append(element("dt", applicationTools.COUNT_LABELS[key] || humanize(key)), element("dd", number(counts[key]))); list.append(item);
  }
  container.append(list);
}

function appendApplicationRows(container, rows, retained) {
  const table = applicationTable(["CSV row", retained ? "Receipt" : "Request ID", "Result", "Retention", "Details"], retained ? "Final batch receipts" : "Application batch preview");
  for (const item of rows) {
    const row = element("tr"); const result = element("td");
    result.append(element("span", item.label, `status-badge ${item.status}`));
    const request = element("td");
    if (retained) {
      const inspect = element("button", item.id, "table-action"); inspect.type = "button";
      inspect.addEventListener("click", () => openRecord(item.id).catch(reportError)); request.append(inspect);
    } else request.textContent = item.requestId;
    const detail = element("td"); const disclosure = element("details");
    disclosure.append(element("summary", "Reasons & values"));
    appendReasons(disclosure, {reason_codes: item.reasons}); appendMetrics(disclosure, item.metrics);
    detail.append(disclosure);
    row.append(element("td", item.row), request, result, element("td", item.replayed ? "Existing receipt" : retained ? "New record retained" : "New if imported"), detail);
    table.body.append(row);
  }
  container.append(table.wrapper);
}

function appendApplicationCheckpoint(container, checkpoint, timestamp, timeLabel) {
  const details = element("details", undefined, "application-checkpoint"); details.append(element("summary", "Evidence checkpoint"));
  const list = element("dl", undefined, "detail-definition");
  appendDefinition(list, timeLabel, utcDate(timestamp));
  appendDefinition(list, "Retained events", number(checkpoint?.count));
  appendDefinition(list, "Commitment", checkpoint?.head || "Not supplied");
  details.append(list); container.append(details);
}

function prepareApplicationFile() {
  resetApplicationPreview(); state.applicationFile = null;
  $("application-batch-result").replaceChildren(); $("application-batch-result").hidden = true;
  const status = $("application-file-status"); status.textContent = ""; status.hidden = true;
  const file = $("application-batch-file").files[0];
  if (file) {
    status.hidden = false;
    try {
      state.applicationFile = applicationTools.selection(state.selectedAppId, file);
      status.textContent = `${file.name} · ${number(file.size)} bytes. Ready for server preview; nothing has been submitted yet.`;
      status.className = "inline-note";
    } catch (error) { status.textContent = error.message; status.className = "inline-note application-error"; }
  }
  updatePermissions();
}

async function previewApplicationBatch() {
  if (!mayWrite()) return;
  const selection = state.applicationFile;
  if (!applicationTools.matchesSelection(selection, state.selectedAppId, $("application-batch-file").files[0])) return;
  resetApplicationPreview();
  const generation = state.applicationPreviewGeneration;
  const result = $("application-batch-preview"); result.hidden = false;
  result.append(element("p", "Evaluating this batch without retaining records…", "field-help"));
  try {
    const response = await api(`/api/applications/${encodeURIComponent(selection.appId)}/preview/csv`, {method: "POST", body: selection.file, contentType: "text/csv", rawBody: true});
    if (generation !== state.applicationPreviewGeneration || !applicationTools.matchesSelection(selection, state.selectedAppId, $("application-batch-file").files[0])) return;
    const preview = applicationTools.presentPreview(response, selection.appId);
    state.applicationPreview = {selection, preview};
    result.replaceChildren(element("h4", `${preview.rows.length} rows previewed`), element("p", "This preview has not retained any records. Review the results, then choose Import previewed file.", "field-help"));
    appendApplicationCounts(result, preview.summary); appendApplicationRows(result, preview.rows, false);
    appendApplicationCheckpoint(result, preview.checkpoint, preview.evaluatedAt, "Preview evaluated");
    $("application-commit-actions").hidden = false;
  } catch (error) {
    if (generation !== state.applicationPreviewGeneration || error instanceof StaleSessionError) return;
    result.replaceChildren(element("p", error.message, "application-error"));
    throw error;
  } finally { updatePermissions(); }
}

function applicationReportPath(id = state.selectedAppId, filters = state.applicationReportFilters) {
  const params = new URLSearchParams();
  for (const key of ["profile_id", "start", "end"]) if (filters[key]) params.set(key, filters[key]);
  return `/api/applications/${encodeURIComponent(id)}/report${params.size ? `?${params}` : ""}`;
}

async function loadApplicationReport() {
  const id = state.selectedAppId;
  if (!id || !state.token) return;
  const generation = ++state.applicationReportGeneration;
  state.applicationReportLoading = true; state.applicationReport = null;
  const notice = $("application-report-message"); notice.hidden = false; notice.textContent = "Loading current retained outcomes…";
  $("application-report-content").replaceChildren(); updatePermissions();
  try {
    const response = await api(applicationReportPath(id));
    if (generation !== state.applicationReportGeneration || id !== state.selectedAppId) return;
    state.applicationReport = applicationTools.presentReport(response, id);
    renderApplicationReport(); notice.hidden = true; notice.textContent = "";
  } catch (error) {
    if (generation !== state.applicationReportGeneration || id !== state.selectedAppId || error instanceof StaleSessionError) return;
    notice.textContent = error.message;
    throw error;
  } finally {
    if (generation === state.applicationReportGeneration) { state.applicationReportLoading = false; updatePermissions(); }
  }
}

function appendApplicationValues(container, entries, caption) {
  if (!entries.length) return;
  const table = applicationTable([caption, "Value"], caption);
  for (const [label, value] of entries) {
    const row = element("tr"); const heading = element("th", label); heading.scope = "row";
    row.append(heading, element("td", formatValue(value))); table.body.append(row);
  }
  container.append(table.wrapper);
}

function appendApplicationMetrics(container, metrics) {
  if (metrics.absolute_error) {
    const metric = metrics.absolute_error;
    const unit = metric.unit ? ` (${metric.unit})` : "";
    appendApplicationValues(container, [
      ["Evaluated error measurements", metric.count], [`Total absolute error${unit}`, metric.sum],
      [`Maximum absolute error${unit}`, metric.max ?? "Not defined"],
      [`Mean absolute error${unit}, exact fraction`, metric.mean ? `${metric.mean.numerator} / ${metric.mean.denominator}` : "Not defined"],
    ], "Forecast error in this group");
  }
  if (metrics.outcomes) {
    const outcomeLabels = {hit: "Warning with observed event", missed_warning: "Observed event without warning", false_warning: "Warning without observed event", correct_quiet: "No warning and no observed event"};
    const entries = Object.entries(outcomeLabels).map(([key, label]) => [label, metrics.outcomes[key]]);
    entries.push(["Evaluated records", metrics.evaluated_denominator]);
    if (metrics.evaluation_modes) {
      entries.push(["Prospectively registered evaluated records", metrics.evaluation_modes.prospectively_registered]);
      entries.push(["Retrospectively evaluated records", metrics.evaluation_modes.retrospective]);
    }
    for (const key of ["precision", "recall"]) {
      const ratio = metrics[key];
      if (ratio) entries.push([`${humanize(key)}, exact fraction`, ratio.defined === false ? `Undefined (${ratio.numerator} / ${ratio.denominator})` : `${ratio.numerator} / ${ratio.denominator}`]);
    }
    appendApplicationValues(container, entries, "Outcomes in uploaded, evaluated records");
  }
}

function renderApplicationReport() {
  const report = state.applicationReport;
  const container = $("application-report-content"); container.replaceChildren();
  if (!report) return;
  const filters = state.applicationReportFilters;
  container.append(element("h4", "Current record outcomes"), element("p", `${filters.profile_id ? `Profile ${filters.profile_id}` : "All application profiles"} · ${filters.start ? `from ${utcDate(filters.start)}` : "no start limit"} · ${filters.end ? `before ${utcDate(filters.end)}` : "no end limit"}`, "field-help"), element("p", `Generated ${utcDate(report.generated_at)}`, "field-help"));
  appendApplicationCounts(container, report.counts, ["current", "accepted", "needs_review", "insufficient_evidence"]);
  container.append(element("p", `${number(report.counts.pending)} awaiting outcome evidence · ${number(report.counts.other_insufficient)} with other insufficient evidence. Both are included in the insufficient-evidence total.`, "field-help"));
  appendApplicationValues(container, ["retained", "superseded", "reviewed", "unreviewed", "unreviewed_needs_review"].map((key) => [applicationTools.COUNT_LABELS[key], report.counts[key]]), "Record history and follow-up");
  container.append(element("p", "Retained totals include the selected current records and their earlier versions, even if an earlier version is outside the date range. Follow-up counts use the latest review on each current record; reviews preserve its original check result.", "field-help"));
  if (!report.groups.length) container.append(element("p", "No retained records match this application and the applied filters.", "empty-state"));
  else container.append(element("h4", "Results by profile, unit and contract"), element("p", "Groups keep their original profile settings. Measurements and ratios are shown exactly; they are not combined across different units or profiles.", "field-help"));
  for (const group of report.groups) {
    const section = element("details", undefined, "application-report-group"); section.open = true;
    const heading = element("summary");
    heading.append(element("strong", group.profile_name || group.profile_id), element("span", `${group.profile_id} · Unit: ${group.unit ?? "not declared"} · Contract: ${group.contract_version}`, "field-help"));
    section.append(heading); appendApplicationCounts(section, group.counts);
    section.append(element("p", `${number(group.counts.current)} current records · ${number(group.counts.pending)} awaiting outcome evidence · ${number(group.counts.other_insufficient)} with other insufficient evidence.`, "field-help"));
    appendApplicationValues(section, Object.entries(group.reason_counts || {}).map(([key, value]) => [humanize(key), value]), "Recorded reasons");
    appendApplicationValues(section, Object.entries(group.review_counts || {}).map(([key, value]) => [key === "unreviewed" ? "Without operator follow-up" : labels[key] || humanize(key), value]), "Operator follow-up");
    appendApplicationMetrics(section, group.metrics || {});
    const policy = element("details", undefined, "application-profile-settings"); policy.append(element("summary", "Retained profile settings"));
    const settings = Object.entries(group.policy || {}).map(([key, value]) => [humanize(key), value]);
    if (settings.length) appendApplicationValues(policy, settings, "Setting");
    else policy.append(element("p", "This profile has no configurable thresholds.", "field-help"));
    section.append(policy); container.append(section);
  }
  appendApplicationCheckpoint(container, report.checkpoint, report.generated_at, "Report generated");
}

function clearLearningPreview() {
  state.learningPreviewGeneration += 1;
  $("learning-preview-result").replaceChildren(); $("learning-preview-result").hidden = true;
}

function invalidateLearningReport(message = "Select Learning to compare retained forecasts and outcomes.") {
  state.learningReportGeneration += 1;
  state.learningReport = null; state.learningReportLoading = false;
  clearLearningPreview();
  $("learning-group").replaceChildren();
  $("learning-preview-section").hidden = true;
  $("learning-message").textContent = ""; $("learning-message").hidden = true;
  $("learning-content").replaceChildren(element("p", message, "empty-state"));
  updatePermissions();
}

function learningReportPath(id = state.selectedAppId, settings = state.learningSettings) {
  const params = new URLSearchParams({learning_rate: settings.learning_rate, min_history: String(settings.min_history)});
  if (settings.profile_id) params.set("profile_id", settings.profile_id);
  return `/api/applications/${encodeURIComponent(id)}/learning-report?${params}`;
}

function currentLearningRequest(generation = state.learningReportGeneration) {
  return {appId: state.selectedAppId, generation, epoch: state.epoch};
}

function learningSettingsFromForm() {
  const history = $("learning-history").value;
  if (!/^(0|[1-9]\d{0,3})$/.test(history) || Number(history) > 1000) throw new Error("Choose a warm-up count from 0 to 1000.");
  const rate = $("learning-rate").value;
  if (!["0.05", "0.1", "0.2", "0.5", "1"].includes(rate)) throw new Error("Choose one of the displayed outcome weights.");
  return {profile_id: $("learning-profile").value, learning_rate: rate, min_history: Number(history)};
}

async function loadLearningReport() {
  const id = state.selectedAppId;
  if (!id || !state.token) return;
  state.learningSettings = learningSettingsFromForm();
  const scope = {appId: id, generation: ++state.learningReportGeneration, epoch: state.epoch};
  const settings = {...state.learningSettings};
  state.learningReportLoading = true; state.learningReport = null;
  clearLearningPreview(); $("learning-preview-section").hidden = true;
  $("learning-content").replaceChildren();
  const notice = $("learning-message"); notice.hidden = false; notice.textContent = "Comparing forecasts using earlier available outcomes…";
  updatePermissions();
  try {
    const response = await api(learningReportPath(id, settings));
    if (!learningTools.matchesRequest(scope, currentLearningRequest())) return;
    const report = learningTools.presentReport(response, id);
    if (report.config.learning_rate !== settings.learning_rate || report.config.min_history !== settings.min_history || (settings.profile_id && report.groups.some((group) => group.profile_id !== settings.profile_id))) {
      throw new Error("The comparison does not match the selected settings. Compare again.");
    }
    state.learningReport = report;
    renderLearningReport(); notice.hidden = true; notice.textContent = "";
  } catch (error) {
    if (!learningTools.matchesRequest(scope, currentLearningRequest()) || error instanceof StaleSessionError) return;
    notice.textContent = error.message;
    throw error;
  } finally {
    if (learningTools.matchesRequest(scope, currentLearningRequest())) { state.learningReportLoading = false; updatePermissions(); }
  }
}

function appendLearningCounts(container, counts, keys) {
  const list = element("dl", undefined, "application-counts");
  for (const key of keys) {
    const item = element("div");
    item.append(element("dt", learningTools.COUNT_LABELS[key]), element("dd", number(counts[key])));
    list.append(item);
  }
  container.append(list);
}

function appendLearningScores(container, baseline, adaptive, baselineLabel, adaptiveLabel) {
  const list = element("dl", undefined, "learning-score-grid");
  for (const [label, value] of [[baselineLabel, baseline], [adaptiveLabel, adaptive]]) {
    const shown = value === null ? null : learningTools.displayDecimal(value);
    const result = element("dd", shown ? shown.text : "Not yet scored");
    if (shown) {
      result.title = `Returned value: ${shown.exact}`;
      result.setAttribute("aria-label", shown.approximate ? `Approximately ${shown.text.slice(2)}. Returned value ${shown.exact}.` : shown.text);
    }
    const item = element("div"); item.append(element("dt", label), result); list.append(item);
  }
  container.append(list);
}

function renderLearningReport() {
  const report = state.learningReport, container = $("learning-content");
  container.replaceChildren();
  if (!report) return;
  container.append(element("h4", report.eligibility.supported ? "Historical comparison" : "Keep this check deterministic"), element("p", report.eligibility.reason, "field-help"));
  container.append(element("p", `Generated ${utcDate(report.generated_at)} · Latest-outcome weight ${report.config.learning_rate} · Warm-up requires ${number(report.config.min_history)} earlier outcomes.`, "field-help"));
  if (!report.eligibility.supported) {
    container.append(element("p", "The application's original evidence checks remain available under Single record, CSV batch and Application report.", "field-help"));
    appendApplicationCheckpoint(container, report.checkpoint, report.generated_at, "Comparison generated");
    return;
  }
  appendLearningCounts(container, report.counts, ["evaluated", "scored", "pending", "excluded"]);
  container.append(element("p", `${number(report.counts.warmup)} known outcomes are shown as warm-up and omitted from the error comparison. ${number(report.counts.groups)} groups keep each profile, subject, source model and unit separate.`, "field-help"));
  container.append(element("p", "Both estimates are scored on the same eligible rows. Lower error here describes this replay; future performance and independent field validation remain open.", "field-help"));
  container.append(element("p", "≈ marks a display rounded to six decimal places. Hover or use the JSON download for the full returned value.", "field-help"));
  if (!report.groups.length) container.append(element("p", "No eligible forecast group is available. Import comparable forecasts with their issue times and observed outcomes to begin.", "empty-state"));
  if (report.groups.length > 20) container.append(element("p", "Showing the first 20 comparable groups. The JSON download includes every group; all groups remain available for an estimate preview below.", "field-help"));
  for (const group of report.groups.slice(0, 20)) {
    const section = element("details", undefined, "learning-group"); section.open = true;
    const summary = element("summary"), identity = element("span");
    identity.append(element("strong", group.subject), element("span", `${group.profile_name} · ${group.model_id || "warning outcomes"} · ${group.unit || "probability"}`, "field-help"));
    summary.append(identity, element("span", learningTools.COMPARISONS[group.metrics.comparison], `learning-comparison ${group.metrics.comparison}`)); section.append(summary);
    const metric = group.kind === "numeric_forecast" ? `Mean absolute error${group.unit ? ` (${group.unit})` : ""}` : "Mean squared probability error (Brier score)";
    appendLearningScores(section, group.metrics.baseline, group.metrics.adaptive, `${metric} · original`, `${metric} · adaptive`);
    section.append(element("p", group.metrics.difference === null ? "No comparison is defined until eligible outcomes pass the chosen warm-up." : `Original error minus adaptive error: ${group.metrics.difference}. Positive means lower adaptive error; negative means higher adaptive error.`, "field-help"));
    appendLearningCounts(section, group.counts, ["scored", "warmup", "pending", "updates"]);
    if (group.counts.excluded !== 0 && group.counts.excluded !== "0") section.append(element("p", `${number(group.counts.excluded)} records in this group were excluded.`, "field-help"));
    const history = element("details", undefined, "learning-history"); history.append(element("summary", "Inspect the prediction history"));
    const rows = group.trajectory.slice(-20);
    history.append(element("p", `Showing the latest ${number(rows.length)} of ${number(group.trajectory.length)} predictions by issue time. The JSON download includes the complete trajectory.`, "field-help"));
    const table = applicationTable(["Forecast issued (UTC)", "Earlier outcomes learned", "Original", "Adaptive", "Observed", "Scoring", "Original loss", "Adaptive loss"], "Prediction history");
    for (const item of rows) {
      const row = element("tr"), time = element("td", utcDate(item.issued_at));
      time.append(element("small", item.record_id, "field-help"));
      const scoring = item.status === "pending" ? "Pending outcome" : item.scored ? "Scored" : "Warm-up";
      row.append(time, element("td", number(item.trained_on_count)), element("td", item.baseline), element("td", item.adaptive), element("td", item.observation ?? "Pending"), element("td", scoring), element("td", item.baseline_loss ?? "—"), element("td", item.adaptive_loss ?? "—"));
      table.body.append(row);
    }
    history.append(table.wrapper); section.append(history); container.append(section);
  }
  appendApplicationCheckpoint(container, report.checkpoint, report.generated_at, "Comparison generated");
  const select = $("learning-group"); select.replaceChildren();
  for (const group of report.groups) select.add(new Option(`${group.subject} · ${group.profile_name} · ${group.model_id || "warning outcomes"}`, group.id));
  $("learning-preview-section").hidden = !report.groups.length;
  updateLearningPreviewGroup();
}

function updateLearningPreviewGroup() {
  clearLearningPreview();
  const group = state.learningReport?.groups.find((item) => item.id === $("learning-group").value);
  const binary = group?.kind === "binary_outcome";
  $("learning-number-field").hidden = !group || binary;
  $("learning-binary-field").hidden = !group || !binary;
  $("learning-baseline").disabled = !group || binary; $("learning-baseline").required = Boolean(group && !binary);
  $("learning-warning").disabled = !group || !binary; $("learning-warning").required = Boolean(group && binary);
  $("learning-baseline").value = ""; $("learning-warning").value = "";
  $("learning-unit").textContent = group && !binary ? `Use the group's original unit: ${group.unit || "not declared"}.` : "";
  updatePermissions();
}

async function previewLearningEstimate() {
  const report = state.learningReport;
  const group = report?.groups.find((item) => item.id === $("learning-group").value);
  if (!report || !group) throw new Error("Load a learning comparison and choose a group first.");
  const baseline = learningTools.baselineInput(group.kind, $(group.kind === "binary_outcome" ? "learning-warning" : "learning-baseline").value);
  const scope = {appId: report.app_id, generation: ++state.learningPreviewGeneration, epoch: state.epoch};
  const result = $("learning-preview-result"); result.replaceChildren(); result.hidden = true;
  try {
    const response = await api(`/api/applications/${encodeURIComponent(report.app_id)}/learning-preview`, {method: "POST", rawBody: true, body: learningTools.previewBody(report, group, baseline)});
    if (!learningTools.matchesRequest(scope, currentLearningRequest(state.learningPreviewGeneration))) return;
    const preview = learningTools.presentPreview(response, report, group, baseline);
    result.append(element("strong", group.kind === "binary_outcome" ? "Event-probability preview" : "Adjusted-forecast preview"));
    appendLearningScores(result, preview.prediction.baseline, preview.prediction.adaptive, group.kind === "binary_outcome" ? "Original warning (0 or 1)" : "Original forecast", group.kind === "binary_outcome" ? "Adaptive event probability" : "Adaptive forecast");
    result.append(element("p", `${number(preview.prediction.trained_on_count)} outcomes informed this estimate. Generated ${utcDate(preview.generated_at)}.`, "field-help"), element("p", "Preview only. No forecast or rule has been retained or changed.", "field-help"));
    result.append(element("p", "≈ marks a display rounded to six decimal places; each value retains the full returned number in its tooltip.", "field-help"));
    result.hidden = false;
  } catch (error) {
    if (!learningTools.matchesRequest(scope, currentLearningRequest(state.learningPreviewGeneration)) || error instanceof StaleSessionError) return;
    result.append(element("p", error.message, "application-error")); result.hidden = false;
    throw error;
  }
}

function prospectiveScope(generation = state.prospectiveFormGeneration) {
  return {appId: state.selectedAppId, generation, epoch: state.epoch};
}

function clearProspectivePreview() {
  state.prospectiveFormGeneration += 1;
  state.prospectivePreview = null; state.prospectiveRegistration = null;
  $("prospective-preview-result").replaceChildren(); $("prospective-preview-result").hidden = true;
  $("prospective-register-actions").hidden = true;
  $("prospective-request-note").textContent = ""; $("prospective-request-note").hidden = true;
}

function closeProspectiveOutcome() {
  const uncertain = Boolean(state.prospectiveOutcomeRequest);
  state.prospectiveOutcome = null; state.prospectiveOutcomeRequest = null;
  $("prospective-outcome-form").reset(); $("prospective-outcome-section").hidden = true;
  $("prospective-outcome-context").textContent = "";
  $("prospective-outcome-note").textContent = ""; $("prospective-outcome-note").hidden = true;
  if (uncertain && state.token) showMessage("The local outcome form was closed. An earlier submission may already be retained; refresh the registered forecast report before submitting a different outcome.", "warning");
  updatePermissions();
}

function resetProspectiveWorkspace() {
  state.prospectiveReportGeneration += 1;
  state.prospectiveReport = null; state.prospectiveReportLoading = false; state.prospectiveMutation = false;
  clearProspectivePreview();
  state.prospectiveOutcome = null; state.prospectiveOutcomeRequest = null;
  for (const id of ["prospective-form", "prospective-report-form", "prospective-outcome-form"]) $(id).reset();
  $("prospective-outcome-section").hidden = true;
  $("prospective-outcome-context").textContent = "";
  $("prospective-outcome-note").textContent = ""; $("prospective-outcome-note").hidden = true;
  $("prospective-report-message").textContent = ""; $("prospective-report-message").hidden = true;
  $("prospective-content").replaceChildren(element("p", "Register a forecast before its outcome to begin a new sequence.", "empty-state"));
  updateProspectiveOptions();
}

function updateProspectiveOptions() {
  const profiles = state.profiles.filter((profile) => profile.app_id === state.selectedAppId);
  for (const id of ["prospective-profile", "prospective-report-profile"]) {
    const select = $(id), prior = select.value;
    select.replaceChildren(new Option(id === "prospective-profile" ? "Choose an operating profile" : "All profiles", ""));
    for (const profile of profiles) select.add(new Option(`${profile.name} · ${profile.id}`, profile.id));
    select.value = profiles.some((profile) => profile.id === prior) ? prior : "";
  }
  for (const id of ["prospective-forecast-source", "prospective-observation-source"]) {
    const select = $(id), prior = select.value;
    select.replaceChildren(new Option("Choose a registered source", ""));
    for (const source of state.sources) select.add(new Option(`${source.id} · ${humanize(source.kind)}${source.subject ? ` · ${source.subject}` : ""}`, source.id));
    select.value = state.sources.some((source) => source.id === prior) ? prior : "";
  }
  updateProspectiveKind();
}

function updateProspectiveKind() {
  const kind = prospectiveTools.kindFor(state.selectedAppId), binary = kind === "binary_outcome";
  $("prospective-section").hidden = kind === "deterministic";
  for (const suffix of ["model", "number", "target"]) $("prospective-" + suffix + "-field").hidden = binary;
  for (const suffix of ["binary", "start", "end"]) $("prospective-" + suffix + "-field").hidden = !binary;
  for (const suffix of ["model", "baseline", "target"]) { $("prospective-" + suffix).disabled = binary; $("prospective-" + suffix).required = !binary; }
  for (const suffix of ["warning", "start", "end"]) { $("prospective-" + suffix).disabled = !binary; $("prospective-" + suffix).required = binary; }
  const profile = state.profiles.find((item) => item.id === $("prospective-profile").value);
  $("prospective-unit").textContent = profile ? binary ? `Minimum warning lead: ${profile.policy?.minimum_lead_seconds ?? "see saved policy"} seconds.` : `Forecast and observation unit: ${profile.policy?.unit || "see saved policy"}.` : "An administrator creates profiles under Sources & profiles.";
}

function prospectiveProposalFromForm() {
  const kind = prospectiveTools.kindFor(state.selectedAppId), history = $("prospective-history").value;
  if (!/^(0|[1-9]\d{0,3})$/.test(history) || Number(history) > 1000) throw new Error("Use a whole number from zero through 1000 for the required earlier outcomes.");
  const request = {
    profile_id: $("prospective-profile").value, subject: $("prospective-subject").value.trim(),
    data_mode: $("prospective-mode").value, learning_rate: $("prospective-rate").value, min_history: Number(history),
    baseline: learningTools.baselineInput(kind, $(kind === "binary_outcome" ? "prospective-warning" : "prospective-baseline").value),
    forecast_source_id: $("prospective-forecast-source").value, observation_source_id: $("prospective-observation-source").value,
  };
  if (kind === "numeric_forecast") {
    request.model_id = $("prospective-model").value.trim();
    request.target_at = fromControlDate($("prospective-target").value, "Forecast target");
    if (!request.target_at) throw new Error("Enter the future forecast target in UTC.");
  } else {
    request.window_start = fromControlDate($("prospective-start").value, "Window start");
    request.window_end = fromControlDate($("prospective-end").value, "Window end");
    if (!request.window_start || !request.window_end || request.window_start >= request.window_end) throw new Error("Enter a future window with an end after its start, in UTC.");
  }
  return request;
}

async function previewProspectiveForecast() {
  const request = prospectiveProposalFromForm();
  clearProspectivePreview();
  const scope = prospectiveScope(), result = $("prospective-preview-result");
  const response = await api(`/api/applications/${encodeURIComponent(scope.appId)}/prospective-preview`, {method: "POST", body: request});
  if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope())) return;
  const preview = prospectiveTools.presentPreview(response, scope.appId, request);
  state.prospectivePreview = {preview, request, fingerprint: JSON.stringify(request)};
  result.append(element("strong", "Review before registration"));
  const binary = preview.prediction.kind === "binary_outcome";
  appendLearningScores(result, preview.prediction.baseline, preview.prediction.adaptive, binary ? "Original warning (0 or 1)" : "Original forecast", binary ? "Adaptive event probability" : "Adaptive forecast");
  result.append(element("p", `${number(preview.prediction.trained_on_count)} earlier outcomes from this registered sequence informed the estimate. ${preview.prediction.scoring_eligible ? "Eligible for scoring when its outcome is completed." : "Retained as warm-up until the configured earlier-outcome requirement is met."}`, "field-help"));
  result.append(element("p", `${humanize(preview.proposal.data_mode)} records · ${preview.group.subject} · ${preview.group.unit || "event probability"} · weight ${preview.config.learning_rate}.`, "field-help"));
  result.append(element("p", "The server will record the issue time when you register. A changed model or evidence checkpoint requires a fresh review.", "field-help"));
  result.hidden = false; $("prospective-register-actions").hidden = false;
  updatePermissions();
}

async function registerProspectiveForecast() {
  const loaded = state.prospectivePreview;
  if (!mayWrite() || !loaded) return;
  if (!state.prospectiveRegistration && loaded.fingerprint !== JSON.stringify(prospectiveProposalFromForm())) throw new Error("The forecast fields changed. Review the forecast again before registering.");
  const scope = prospectiveScope();
  const body = prospectiveTools.registrationBody(loaded.preview);
  state.prospectiveRegistration = prospectiveTools.pendingRequest(state.prospectiveRegistration, scope.appId, body, uniqueId());
  const pending = state.prospectiveRegistration;
  state.prospectiveMutation = pending; updatePermissions();
  try {
    const response = await api(`/api/applications/${encodeURIComponent(scope.appId)}/predictions`, {method: "POST", body: pending.body, rawBody: true, requestId: pending.requestId});
    if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope()) || state.prospectiveRegistration !== pending) return;
    const receipt = prospectiveTools.presentReceipt(response, scope.appId, {preview: loaded.preview});
    clearProspectivePreview();
    showMessage(`${receipt.replayed ? "Recovered" : "Registered"} forecast ${receipt.prediction.id}. The original and adaptive estimates are retained with issue time ${utcDate(receipt.prediction.created_at)}.`);
    await Promise.all([refreshSummaries(), loadProspectiveReport()]);
  } catch (error) {
    if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope()) || error instanceof StaleSessionError) return;
    if ([401, 403, 409, 422].includes(error.status)) {
      clearProspectivePreview();
      $("prospective-request-note").textContent = `${error.message} Review the forecast again before registering.`;
    } else {
      $("prospective-request-note").textContent = `${error.message} The response is unconfirmed. Retry with the same request ID ${pending.requestId}; the fields are locked to preserve the exact request. You can also inspect the registered forecast report.`;
    }
    $("prospective-request-note").hidden = false;
    throw error;
  } finally {
    if (state.prospectiveMutation === pending) { state.prospectiveMutation = false; updatePermissions(); }
  }
}

function prospectiveReportPath() {
  const params = new URLSearchParams();
  if ($("prospective-report-profile").value) params.set("profile_id", $("prospective-report-profile").value);
  if ($("prospective-report-mode").value) params.set("data_mode", $("prospective-report-mode").value);
  return `/api/applications/${encodeURIComponent(state.selectedAppId)}/prospective-report${params.size ? "?" + params : ""}`;
}

async function loadProspectiveReport() {
  const appId = state.selectedAppId;
  if (!appId || !state.token || prospectiveTools.kindFor(appId) === "deterministic") return;
  const scope = prospectiveScope(++state.prospectiveReportGeneration);
  state.prospectiveReportLoading = true; state.prospectiveReport = null;
  $("prospective-content").replaceChildren();
  const notice = $("prospective-report-message"); notice.textContent = "Loading locked forecasts and completed outcomes…"; notice.hidden = false;
  updatePermissions();
  try {
    const response = await api(prospectiveReportPath());
    if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope(state.prospectiveReportGeneration))) return;
    const report = prospectiveTools.presentReport(response, appId);
    if (($("prospective-report-profile").value && report.predictions.some((row) => row.profile_id !== $("prospective-report-profile").value)) || ($("prospective-report-mode").value && report.predictions.some((row) => row.data_mode !== $("prospective-report-mode").value))) throw new Error("The report did not match the selected filters. Refresh it.");
    state.prospectiveReport = report; renderProspectiveReport();
    notice.hidden = true; notice.textContent = "";
  } catch (error) {
    if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope(state.prospectiveReportGeneration)) || error instanceof StaleSessionError) return;
    notice.textContent = error.message; notice.hidden = false;
    throw error;
  } finally {
    if (prospectiveTools.requestScopeMatches(scope, prospectiveScope(state.prospectiveReportGeneration))) { state.prospectiveReportLoading = false; updatePermissions(); }
  }
}

function renderProspectiveReport() {
  const report = state.prospectiveReport, container = $("prospective-content");
  container.replaceChildren(); if (!report) return;
  const counts = element("dl", undefined, "application-counts");
  for (const key of ["registered", "pending", "overdue", "completed"]) {
    const item = element("div"); item.append(element("dt", prospectiveTools.COUNT_LABELS[key]), element("dd", number(report.counts[key]))); counts.append(item);
  }
  container.append(counts, element("p", `${number(report.counts.scored)} completed outcomes are scored; ${number(report.counts.warmup)} are warm-up. Awaiting outcomes are never treated as zero or no-event observations.`, "field-help"));
  container.append(element("p", "Scores compare the estimates stored at registration on the same completed outcomes. These records do not establish independent field validation or coverage of every real-world event.", "field-help"));
  if (!report.predictions.length) container.append(element("p", "No registered forecasts match these filters. You can review a first forecast with zero earlier outcomes using the form above.", "empty-state"));
  if (report.groups.length > 20) container.append(element("p", "Showing the first 20 comparison groups. The JSON report contains every group.", "field-help"));
  for (const group of report.groups.slice(0, 20)) {
    const section = element("section", undefined, "prospective-cohort");
    section.append(element("h5", `${group.subject} · ${group.profile_id} · ${humanize(group.data_mode)}`));
    section.append(element("p", `${group.model_id || "Warning outcomes"} · ${group.unit || "probability"} · weight ${group.config.learning_rate} · ${group.config.min_history} prior outcomes required · ${number(group.counts.scored)} scored.`, "field-help"));
    section.append(element("span", prospectiveTools.COMPARISONS[group.metrics.comparison], `learning-comparison ${group.metrics.comparison}`));
    const metric = group.kind === "numeric_forecast" ? `Mean absolute error${group.unit ? " (" + group.unit + ")" : ""}` : "Brier probability score";
    appendLearningScores(section, group.metrics.baseline, group.metrics.adaptive, `${metric} · original`, `${metric} · adaptive`);
    container.append(section);
  }
  if (report.predictions.length) {
    const rows = report.predictions.slice(-20);
    container.append(element("p", `Showing the latest ${number(rows.length)} of ${number(report.predictions.length)} registered forecasts. The JSON report contains the complete retained set.`, "field-help"));
    const table = applicationTable(["Forecast", "Target / window (UTC)", "Original", "Adaptive", "Outcome", "State", "Action"], "Registered forecast history");
    table.wrapper.querySelector("table").classList.add("prospective-predictions");
    for (const prediction of rows) {
      const row = element("tr"), identity = element("td", prediction.subject);
      identity.append(element("small", prediction.id), element("small", `Registered ${utcDate(prediction.created_at)} · ${humanize(prediction.data_mode)}`));
      const target = prediction.kind === "numeric_forecast" ? utcDate(prediction.target_at) : `${utcDate(prediction.window_start)} → ${utcDate(prediction.window_end)}`;
      const outcome = prediction.outcome ? prediction.kind === "binary_outcome" ? prediction.outcome.observation === "1" ? "Event occurred" : "No event occurred" : prediction.outcome.observation : "Awaiting observation";
      const status = prediction.status === "completed" ? prediction.scored ? "Completed · scored" : "Completed · warm-up" : prediction.status === "overdue" ? "Past target · awaiting outcome" : "Awaiting outcome";
      const action = element("td");
      if (prediction.status !== "completed") {
        const button = element("button", "Record outcome", "button button-quiet"); button.type = "button"; button.dataset.prospectiveOutcome = prediction.id; button.disabled = !mayWrite() || Boolean(state.prospectiveMutation);
        button.addEventListener("click", () => openProspectiveOutcome(prediction)); action.append(button);
      } else action.textContent = "Retained";
      row.append(identity, element("td", target), element("td", prediction.baseline), element("td", prediction.adaptive), element("td", outcome), element("td", status), action); table.body.append(row);
    }
    container.append(table.wrapper);
  }
  appendApplicationCheckpoint(container, report.checkpoint, report.generated_at, "Registered forecast report");
}

function openProspectiveOutcome(prediction) {
  if (!mayWrite() || state.prospectiveMutation || prediction.status === "completed") return;
  if (state.prospectiveOutcomeRequest) {
    showMessage("An outcome response is still unconfirmed. Retry the locked outcome request, or close its form and inspect the refreshed report before opening another.", "warning");
    $("prospective-outcome-button").focus({preventScroll: false});
    return;
  }
  state.prospectiveOutcome = prediction; state.prospectiveOutcomeRequest = null;
  $("prospective-outcome-form").reset();
  $("prospective-outcome-note").textContent = ""; $("prospective-outcome-note").hidden = true;
  const binary = prediction.kind === "binary_outcome";
  $("prospective-outcome-number-field").hidden = binary; $("prospective-outcome-binary-field").hidden = !binary;
  $("prospective-observation").disabled = binary; $("prospective-observation").required = !binary;
  $("prospective-event").disabled = !binary; $("prospective-event").required = binary;
  $("prospective-outcome-source").value = prediction.observation_source_id;
  $("prospective-outcome-context").textContent = `${prediction.id} · ${prediction.subject} · ${humanize(prediction.data_mode)} · ${binary ? "complete window ending" : "target"} ${utcDate(binary ? prediction.window_end : prediction.target_at)}${prediction.unit ? " · " + prediction.unit : ""}.`;
  $("prospective-outcome-section").hidden = false;
  updatePermissions();
  $(binary ? "prospective-event" : "prospective-observation").focus({preventScroll: false});
}

async function completeProspectiveOutcome() {
  const prediction = state.prospectiveOutcome;
  if (!prediction || !mayWrite()) return;
  const scope = prospectiveScope();
  let pending = state.prospectiveOutcomeRequest;
  if (!pending) {
    const body = {observation: prospectiveTools.outcomeInput(prediction.kind, $(prediction.kind === "binary_outcome" ? "prospective-event" : "prospective-observation").value), observed_at: fromControlDate($("prospective-observed-at").value, "Outcome availability"), source_id: prediction.observation_source_id};
    if (!body.observed_at) throw new Error("Enter when the completed outcome became available, in UTC.");
    pending = {...prospectiveTools.pendingRequest(null, scope.appId, JSON.stringify(body), uniqueId()), predictionId: prediction.id, values: body};
    state.prospectiveOutcomeRequest = pending;
  }
  state.prospectiveMutation = pending; updatePermissions();
  try {
    const response = await api(`/api/predictions/${encodeURIComponent(prediction.id)}/outcome`, {method: "POST", body: pending.body, rawBody: true, requestId: pending.requestId});
    if (scope.appId !== state.selectedAppId || scope.epoch !== state.epoch || state.prospectiveOutcomeRequest !== pending) return;
    const receipt = prospectiveTools.presentReceipt(response, scope.appId, {predictionId: prediction.id, body: pending.values});
    state.prospectiveOutcomeRequest = null; closeProspectiveOutcome();
    clearProspectivePreview();
    showMessage(`${receipt.replayed ? "Recovered" : "Recorded"} the completed outcome for ${prediction.id}. The original forecast pair remains unchanged.`);
    await Promise.all([refreshSummaries(), loadProspectiveReport()]);
  } catch (error) {
    if (scope.appId !== state.selectedAppId || scope.epoch !== state.epoch || error instanceof StaleSessionError) return;
    if ([401, 403, 409, 422].includes(error.status)) state.prospectiveOutcomeRequest = null;
    $("prospective-outcome-note").textContent = `${error.message}${state.prospectiveOutcomeRequest ? ` The response is unconfirmed. Retry the same outcome with request ID ${pending.requestId}; its fields remain locked.` : " Refresh the registered forecast report before trying again."}`;
    $("prospective-outcome-note").hidden = false;
    throw error;
  } finally {
    if (state.prospectiveMutation === pending) { state.prospectiveMutation = false; updatePermissions(); }
  }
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
  updateProspectiveOptions();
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
  updatePilotSetupChoices();
}

function currentPilot() { return state.pilots.find((plan) => plan.id === state.selectedPilotId); }

function updatePilotSetupChoices() {
  const profileSelect = $("pilot-profile"); const priorProfile = profileSelect.value;
  const profiles = state.profiles.filter((profile) => profile.app_id === "grid.warning_outcome");
  profileSelect.replaceChildren(new Option(profiles.length ? "Select an explicit grid profile" : "Create a grid warning profile first", ""));
  for (const profile of profiles) profileSelect.add(new Option(`${profile.name} · ${profile.id}`, profile.id));
  if (profiles.some((profile) => profile.id === priorProfile)) profileSelect.value = priorProfile;
  for (const [id, kinds, placeholder] of [
    ["pilot-forecast-source", new Set(["forecast"]), "Select a registered forecast source"],
    ["pilot-observation-source", new Set(["observation", "sensor", "report"]), "Select a distinct observation reference"],
  ]) {
    const select = $(id); const prior = select.value;
    const sources = state.sources.filter((source) => kinds.has(source.kind));
    select.replaceChildren(new Option(sources.length ? placeholder : "Register an appropriate source first", ""));
    for (const source of sources) select.add(new Option(`${source.id} · ${humanize(source.kind)}${source.subject ? ` · ${source.subject}` : ""}`, source.id));
    if (sources.some((source) => source.id === prior)) select.value = prior;
  }
  renderPilotProfilePreview();
}

function renderPilotProfilePreview() {
  const profile = state.profiles.find((item) => item.id === $("pilot-profile").value);
  const preview = $("pilot-profile-preview"); preview.replaceChildren(); preview.hidden = !profile;
  if (!profile) return;
  preview.append(element("strong", `Retained operating profile · ${profile.id}`));
  const list = element("ul");
  for (const [name, value] of Object.entries(profile.policy || {})) list.append(element("li", `${humanize(name)}: ${formatValue(value)}`));
  preview.append(list);
}

function resetPilotImport() {
  state.pendingPilotImport = null;
  $("pilot-import-form").reset();
  $("pilot-import-preview").replaceChildren(); $("pilot-import-preview").hidden = true;
  $("pilot-import-result").replaceChildren(); $("pilot-import-result").hidden = true;
}

function renderPilotOptions(preferredId = state.selectedPilotId) {
  const select = $("pilot-select");
  select.replaceChildren(new Option(state.pilots.length ? "Select a registered pilot" : (state.token ? "No pilot plans registered" : "Connect to load pilot plans"), ""));
  for (const plan of state.pilots) select.add(new Option(`${plan.name} · ${plan.id}`, plan.id));
  const next = state.pilots.some((plan) => plan.id === preferredId) ? preferredId : state.pilots[0]?.id || null;
  if (next !== state.selectedPilotId) {
    state.pilotLoadGeneration += 1; state.pilotReport = null; state.pilotPresentation = null;
    state.pilotCellOffset = 0; state.pilotCellFilters = {status: "", subject: ""};
    $("pilot-filter-form").reset(); resetPilotImport();
  }
  state.selectedPilotId = next; select.value = next || "";
  if (!state.pilots.length && state.role === "admin") $("pilot-create-panel").open = true;
  renderPilotReport(); updatePermissions();
}

async function loadPilots(preferredId = state.selectedPilotId) {
  const response = await api("/api/pilots");
  state.pilots = Array.isArray(response.items) ? response.items : [];
  renderPilotOptions(preferredId);
  await loadPilotReport();
}

async function loadPilotReport() {
  const id = state.selectedPilotId;
  const generation = ++state.pilotLoadGeneration;
  state.pilotReport = null; state.pilotPresentation = null; renderPilotReport();
  const message = $("pilot-report-message");
  message.hidden = !id; message.className = "message info";
  message.textContent = id ? "Loading the full registered cohort…" : "";
  if (!id || !state.token) return;
  try {
    const report = await api(`/api/pilots/${encodeURIComponent(id)}/report`);
    if (generation !== state.pilotLoadGeneration || id !== state.selectedPilotId) return;
    if (report.pilot?.id !== id) throw new Error("The report does not match the selected pilot.");
    const presentation = pilotTools.presentReport(report);
    state.pilotReport = report; state.pilotPresentation = presentation;
    message.hidden = true; message.textContent = "";
    renderPilotReport();
  } catch (error) {
    if (error instanceof StaleSessionError || generation !== state.pilotLoadGeneration || id !== state.selectedPilotId) return;
    state.pilotReport = null; state.pilotPresentation = null; renderPilotReport();
    message.className = "message error";
    message.textContent = `Cohort report unavailable. ${error.message || "Refresh to retry."}`;
    message.hidden = false;
    if (error.code === "unsafe_integer_browser") throw error;
  }
}

function pilotChip(text, kind = "") { return element("span", text, `pilot-chip ${kind}`); }

function appendDefinition(container, title, value, asCode = false) {
  const pair = element("div"); const description = element("dd");
  description.append(element(asCode ? "code" : "span", value ?? "—"));
  pair.append(element("dt", title), description); container.append(pair);
}

function renderPilotReport() {
  const report = state.pilotReport; const presentation = state.pilotPresentation;
  $("pilot-report-content").hidden = !report || !presentation;
  $("pilot-empty").hidden = Boolean(report && presentation);
  for (const id of ["pilot-plan-badges", "pilot-plan-details", "pilot-commitments", "pilot-exclusions", "pilot-gates"]) $(id).replaceChildren();
  $("pilot-report-title").textContent = ""; $("pilot-event-summary").textContent = ""; $("pilot-population").textContent = ""; $("pilot-generated-at").textContent = "";
  for (const name of ["planned", "due", "evaluated", "missing", "pending", "scheduled"]) $(`pilot-count-${name}`).textContent = "—";
  for (const name of Object.keys(pilotTools.OUTCOMES)) $(`pilot-outcome-${name}`).textContent = "—";
  for (const name of ["coverage", "precision", "recall"]) { $(`pilot-ratio-${name}`).textContent = "—"; $(`pilot-fraction-${name}`).textContent = "—"; }
  if (!report || !presentation) { renderPilotCells(); updatePermissions(); return; }
  const plan = report.pilot;
  $("pilot-report-title").textContent = plan.name || plan.id;
  $("pilot-event-summary").textContent = plan.event_definition || "";
  const badges = $("pilot-plan-badges");
  badges.append(pilotChip(plan.data_mode === "field" ? "Field data declared" : "Synthetic controls", plan.data_mode === "field" ? "field" : "synthetic"));
  const prospective = plan.registration_mode === "prospectively_registered" || plan.registration_mode === "prospective";
  badges.append(pilotChip(prospective ? "Registered by monitoring start" : "Retrospective registration", prospective ? "prospective" : "retrospective"));
  const details = $("pilot-plan-details");
  for (const [title, value] of [
    ["Pilot ID", plan.id], ["Operating profile", plan.profile_id],
    ["Registered assets", number(Array.isArray(plan.subjects) ? plan.subjects.length : 0)], ["Window length", `${formatValue(plan.window_seconds)} seconds`],
    ["Monitoring begins", utcDate(plan.window_start)], ["Monitoring ends", utcDate(plan.window_end)],
    ["Forecast source", plan.forecast_source_id], ["Observation source", plan.observation_source_id],
    ["Plan registered", utcDate(plan.created_at)], ["Registered under role", plan.actor],
  ]) appendDefinition(details, title, value);
  $("pilot-population").textContent = (plan.subjects || []).join(", ");
  appendDefinition($("pilot-commitments"), "Immutable plan commitment", report.plan_digest || plan.plan_digest, true);
  appendDefinition($("pilot-commitments"), "Evidence checkpoint count", number(report.checkpoint?.count));
  appendDefinition($("pilot-commitments"), "Evidence checkpoint head", report.checkpoint?.head, true);
  appendDefinition($("pilot-commitments"), "Report version", report.report_version);
  for (const name of ["planned", "due", "evaluated", "missing", "pending", "scheduled"]) $(`pilot-count-${name}`).textContent = number(presentation.counts[name]);
  for (const name of Object.keys(pilotTools.OUTCOMES)) $(`pilot-outcome-${name}`).textContent = number(presentation.outcomes[name]);
  for (const name of ["coverage", "precision", "recall"]) {
    $(`pilot-ratio-${name}`).textContent = presentation.ratios[name].percentage;
    $(`pilot-fraction-${name}`).textContent = presentation.ratios[name].fraction;
  }
  $("pilot-generated-at").textContent = `Generated ${utcDate(report.generated_at)}`;
  for (const [name, title] of [["policy_mismatch", "Policy mismatch"], ["source_mismatch", "Source mismatch"], ["conflict", "Conflicting records"]]) appendDefinition($("pilot-exclusions"), title, number(presentation.counts[name]));
  appendDefinition($("pilot-exclusions"), "Evaluated prospectively registered warnings", number(presentation.modes.prospectively_registered));
  appendDefinition($("pilot-exclusions"), "Evaluated retrospective warnings", number(presentation.modes.retrospective));
  const gates = [
    ["has_due_cells", "Monitoring windows have become due"],
    ["complete_due_coverage", "All due cells have evaluated evidence"],
    ["no_cell_mismatches", "No policy, source or conflicting-cell findings"],
    ["cohort_registered_before_start", "Cohort registered by monitoring start"],
    ["all_evaluated_prospective", "All evaluated warnings registered prospectively"],
    ["declared_field_data", "Plan declares field data"],
  ];
  for (const [name, title] of gates) {
    const met = report.gates?.[name] === true; const item = element("li");
    item.append(element("span", title), pilotChip(met ? "Met" : "Not met", met ? "prospective" : "open")); $("pilot-gates").append(item);
  }
  for (const title of ["Independent source truth", "Field performance validation"]) {
    const item = element("li"); item.append(element("span", title), pilotChip("Open", "open")); $("pilot-gates").append(item);
  }
  renderPilotCells(); updatePermissions();
}

function pilotFilteredCells() {
  return pilotTools.filterCells(state.pilotReport?.cells || [], state.pilotCellFilters);
}

function renderPilotCells() {
  const cells = pilotFilteredCells(); const body = $("pilot-cells-body"); body.replaceChildren();
  const limit = 50;
  if (state.pilotCellOffset >= cells.length) state.pilotCellOffset = Math.max(0, Math.floor((cells.length - 1) / limit) * limit);
  for (const cell of cells.slice(state.pilotCellOffset, state.pilotCellOffset + limit)) {
    const row = element("tr"); const subject = element("td", cell.subject);
    const window = element("td"); window.append(element("span", utcDate(cell.window_start)), element("small", `to ${utcDate(cell.window_end)}`));
    const due = element("td", cell.due ? "Due" : "Future");
    const status = element("td"); status.append(pilotChip(pilotTools.CELL_STATUSES[cell.status], cell.status));
    if (Array.isArray(cell.reason_codes) && cell.reason_codes.length) status.append(element("small", cell.reason_codes.map(humanize).join(" · ")));
    const outcome = element("td", cell.outcome ? pilotTools.OUTCOMES[cell.outcome] : "No counted outcome");
    const evidence = element("td");
    if (cell.record_id) {
      const button = element("button", "Inspect record →", "table-action"); button.type = "button";
      button.addEventListener("click", () => openRecord(cell.record_id).catch(reportError)); evidence.append(button);
    } else evidence.append(element("span", cell.status === "missing" || cell.status === "scheduled" ? "No retained record" : "See cell findings", "subtle-label"));
    if (cell.evaluation_mode) evidence.append(element("small", humanize(cell.evaluation_mode)));
    row.append(subject, window, due, status, outcome, evidence); body.append(row);
  }
  if (!cells.length) {
    const row = element("tr"); const cell = element("td", state.pilotReport ? "No cells match this table filter. The full-cohort totals above are unchanged." : "Choose a pilot to load its registered cells.", "empty-state");
    cell.colSpan = 6; row.append(cell); body.append(row);
  }
  $("pilot-cell-count").textContent = state.pilotReport ? `${number(cells.length)} shown by this filter · ${number(state.pilotReport.counts.planned)} planned` : "No cells loaded";
  $("pilot-pagination-label").textContent = cells.length ? `${state.pilotCellOffset + 1}–${Math.min(state.pilotCellOffset + limit, cells.length)} of ${number(cells.length)} matching cells` : "No cells loaded";
  $("pilot-previous-page").disabled = state.pilotCellOffset === 0 || !state.pilotReport;
  $("pilot-next-page").disabled = state.pilotCellOffset + limit >= cells.length || !state.pilotReport;
}

function collectPilotPlan() {
  const forecastSource = $("pilot-forecast-source").value; const observationSource = $("pilot-observation-source").value;
  if (!forecastSource || !observationSource || forecastSource === observationSource) throw new Error("Select distinct registered forecast and observation references.");
  const dataMode = $("pilot-data-mode").value;
  if (!["synthetic", "field"].includes(dataMode)) throw new Error("Declare synthetic controls or field data explicitly.");
  return {
    id: $("pilot-id").value.trim(), name: $("pilot-name").value.trim(), profile_id: $("pilot-profile").value,
    subjects: pilotTools.subjectsFromText($("pilot-subjects").value),
    window_start: fromControlDate($("pilot-window-start").value, "Monitoring begins"),
    window_end: fromControlDate($("pilot-window-end").value, "Monitoring ends"),
    window_seconds: pilotTools.positiveInteger($("pilot-window-seconds").value, "Window length"),
    data_mode: dataMode, event_definition: $("pilot-event-definition").value.trim(),
    forecast_source_id: forecastSource, observation_source_id: observationSource,
  };
}

async function preparePilotImport() {
  state.pendingPilotImport = null;
  $("pilot-import-result").replaceChildren(); $("pilot-import-result").hidden = true;
  const preview = $("pilot-import-preview"); preview.replaceChildren(); preview.hidden = true;
  const file = $("pilot-import-file").files[0]; const plan = currentPilot();
  updatePermissions(); if (!file || !plan) return;
  const epoch = state.epoch; const pilotId = plan.id;
  try {
    const prepared = await pilotTools.previewFile(file, plan.subjects);
    if (epoch !== state.epoch || pilotId !== state.selectedPilotId || $("pilot-import-file").files[0] !== file) return;
    const details = prepared.preview;
    state.pendingPilotImport = {pilotId, file: prepared.body, count: details.count};
    preview.className = "import-preview";
    preview.append(element("strong", `${details.count} records prepared for ${plan.name}`), element("p", `${file.name} · ${number(file.size)} bytes · ${details.subjects.length} referenced assets`), element("p", `Subjects: ${details.subjects.join(", ")}`), element("p", `${details.missing_observations} rows have no observed event value; ${details.pending_rows} rows have unresolved evidence. ${details.completions} rows link a completion.`));
    const scroll = element("div", undefined, "pilot-preview-scroll"); const table = element("table");
    const head = element("thead"); const headings = element("tr");
    for (const label of ["Request", "Subject", "Prediction", "Observation", "Complete"]) { const cell = element("th", label); cell.scope = "col"; headings.append(cell); }
    head.append(headings); const body = element("tbody");
    for (const item of details.items.slice(0, 10)) {
      const row = element("tr");
      for (const value of [item.request_id, item.subject, String(item.prediction), item.observation === null ? "Not supplied" : String(item.observation), String(item.observation_complete)]) row.append(element("td", value));
      body.append(row);
    }
    table.append(head, body); scroll.append(table); preview.append(scroll);
    preview.append(element("p", `${details.count > 10 ? "Preview shows the first 10 rows. " : ""}No records have been sent. Server validation checks the full batch, time windows, source bindings and profile.`));
    preview.hidden = false;
  } catch (error) {
    preview.className = "import-preview error"; preview.textContent = error.message; preview.hidden = false;
  }
  updatePermissions();
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob); const link = element("a");
  link.href = url; link.download = filename; document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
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
for (const button of document.querySelectorAll("[data-application-mode]")) button.addEventListener("click", () => setApplicationMode(button.dataset.applicationMode));
$("application-batch-file").addEventListener("change", prepareApplicationFile);
$("application-batch-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("application-preview-button"), "Previewing…", previewApplicationBatch).catch(reportError);
});
$("application-import-button").addEventListener("click", async () => {
  clearMessage();
  const batch = state.applicationPreview;
  if (!mayWrite() || !batch || !applicationTools.matchesSelection(batch.selection, state.selectedAppId, $("application-batch-file").files[0])) return;
  const {selection, preview} = batch;
  const epoch = state.epoch;
  state.applicationImporting = true; updatePermissions();
  try {
    await withBusy($("application-import-button"), "Importing…", async () => {
      const response = await api(`/api/applications/${encodeURIComponent(selection.appId)}/import/csv`, {method: "POST", body: selection.file, contentType: "text/csv", rawBody: true});
      const receipts = applicationTools.presentReceipts(response, selection.appId, preview.rows.length);
      if (state.applicationPreview === batch && applicationTools.matchesSelection(state.applicationFile, selection.appId, selection.file)) {
        const result = $("application-batch-result"); result.replaceChildren(); result.hidden = false;
        result.append(element("h4", `${receipts.rows.length} final receipts returned`), element("p", `${selection.file.name} · ${receipts.created} new records retained · ${receipts.replayed} existing receipts recovered.`, "field-help"));
        appendApplicationCounts(result, receipts.summary); appendApplicationRows(result, receipts.rows, true);
      }
      if (state.applicationPreview === batch) {
        resetApplicationPreview(); state.applicationFile = null; $("application-batch-file").value = "";
        $("application-file-status").textContent = ""; $("application-file-status").hidden = true;
      }
      await Promise.all([refreshSummaries(), loadRecords(), state.selectedAppId === selection.appId ? loadApplicationReport() : Promise.resolve(), selection.appId === "grid.warning_outcome" && state.selectedPilotId ? loadPilotReport() : Promise.resolve()]);
      showMessage(`Batch retained for ${appTitle(selection.appId)}. The final receipt results are available for inspection.`);
    });
  } catch (error) { reportError(error); }
  finally { if (epoch === state.epoch) { state.applicationImporting = false; updatePermissions(); } }
});
$("application-template").addEventListener("click", () => withBusy($("application-template"), "Preparing…", async () => {
  const id = state.selectedAppId;
  if (!id) return;
  const blob = await api(`/api/applications/${encodeURIComponent(id)}/template.csv`, {responseKind: "csv"});
  downloadBlob(blob, `recognition-${id.replace(/[^A-Za-z0-9_-]/g, "_")}-template.csv`);
  showMessage(`Empty template downloaded for ${appTitle(id)}. Fill its columns with your records and registered references.`, "info");
}).catch(reportError));
$("application-report-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  try {
    const start = fromControlDate($("application-report-start").value, "Report start") || "";
    const end = fromControlDate($("application-report-end").value, "Report end") || "";
    if (start && end && start >= end) throw new Error("The report end must be later than its start.");
    state.applicationReportFilters = {profile_id: $("application-report-profile").value, start, end};
    withBusy($("application-report-refresh"), "Refreshing…", loadApplicationReport).catch(reportError);
  } catch (error) { reportError(error); }
});
$("application-report-reset").addEventListener("click", () => {
  $("application-report-form").reset(); state.applicationReportFilters = {profile_id: "", start: "", end: ""};
  loadApplicationReport().catch(reportError);
});
$("application-report-export").addEventListener("click", () => withBusy($("application-report-export"), "Preparing…", async () => {
  const id = state.selectedAppId;
  if (!id) return;
  const blob = await api(applicationReportPath(id), {responseKind: "blob"});
  downloadBlob(blob, `recognition-${id.replace(/[^A-Za-z0-9_-]/g, "_")}-report-${new Date().toISOString().slice(0, 10)}.json`);
  showMessage(`A fresh report for ${appTitle(id)} with the applied filters was downloaded. Its original JSON retains exact values and the evidence checkpoint.`);
}).catch(reportError));

$("learning-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("learning-refresh"), "Comparing…", loadLearningReport).catch(reportError);
});
for (const id of ["learning-profile", "learning-rate", "learning-history"]) {
  $(id).addEventListener(id === "learning-history" ? "input" : "change", () => invalidateLearningReport("Settings changed. Compare again to evaluate the selected settings."));
}
$("learning-group").addEventListener("change", updateLearningPreviewGroup);
$("learning-baseline").addEventListener("input", clearLearningPreview);
$("learning-warning").addEventListener("change", clearLearningPreview);
$("learning-preview-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("learning-preview-button"), "Calculating…", previewLearningEstimate).catch(reportError);
});
$("learning-export").addEventListener("click", () => withBusy($("learning-export"), "Preparing…", async () => {
  if (!state.learningReport) return;
  const id = state.selectedAppId, settings = {...state.learningSettings};
  const scope = currentLearningRequest();
  const blob = await api(learningReportPath(id, settings), {responseKind: "blob"});
  if (!learningTools.matchesRequest(scope, currentLearningRequest())) return;
  downloadBlob(blob, `recognition-${id.replace(/[^A-Za-z0-9_-]/g, "_")}-learning-${new Date().toISOString().slice(0, 10)}.json`);
  showMessage("A fresh learning comparison was downloaded with its original exact values, full prediction history and evidence checkpoint.");
}).catch(reportError));

$("prospective-form").addEventListener("input", () => { clearProspectivePreview(); updatePermissions(); });
$("prospective-form").addEventListener("change", () => { clearProspectivePreview(); updatePermissions(); });
$("prospective-profile").addEventListener("change", updateProspectiveKind);
$("prospective-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("prospective-preview-button"), "Reviewing…", previewProspectiveForecast).catch(reportError);
});
$("prospective-register-button").addEventListener("click", () => {
  clearMessage(); withBusy($("prospective-register-button"), "Registering…", registerProspectiveForecast).catch(reportError);
});
$("prospective-request-clear").addEventListener("click", () => {
  if (state.prospectiveMutation) return;
  clearProspectivePreview(); updatePermissions();
  showMessage("The local form is unlocked. This does not cancel an earlier submission; refresh the registered forecast report before registering different data.", "warning");
});
$("prospective-report-form").addEventListener("change", () => {
  state.prospectiveReportGeneration += 1; state.prospectiveReport = null; state.prospectiveReportLoading = false;
  $("prospective-content").replaceChildren(element("p", "Filters changed. Refresh the report to load the selected records.", "empty-state"));
  $("prospective-report-message").hidden = true; updatePermissions();
});
$("prospective-report-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("prospective-refresh"), "Refreshing…", loadProspectiveReport).catch(reportError);
});
$("prospective-export").addEventListener("click", () => withBusy($("prospective-export"), "Preparing…", async () => {
  const scope = prospectiveScope(state.prospectiveReportGeneration);
  const blob = await api(prospectiveReportPath(), {responseKind: "blob"});
  if (!prospectiveTools.requestScopeMatches(scope, prospectiveScope(state.prospectiveReportGeneration))) return;
  downloadBlob(blob, `recognition-${scope.appId.replace(/[^A-Za-z0-9_-]/g, "_")}-registered-forecasts-${new Date().toISOString().slice(0, 10)}.json`);
  showMessage("The registered forecast report was downloaded with the original exact values and retained outcomes.");
}).catch(reportError));
$("prospective-outcome-form").addEventListener("submit", (event) => {
  event.preventDefault(); clearMessage();
  withBusy($("prospective-outcome-button"), "Recording…", completeProspectiveOutcome).catch(reportError);
});
$("prospective-outcome-cancel").addEventListener("click", closeProspectiveOutcome);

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
      await Promise.all([refreshSummaries(), loadRecords(), payload.app_id === "grid.warning_outcome" && state.selectedPilotId ? loadPilotReport() : Promise.resolve(), state.selectedAppId === payload.app_id && state.applicationReport ? loadApplicationReport() : Promise.resolve()]);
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
      $("profile-form").reset(); renderPolicyFields(); renderRegistry(); updateProfileOptions(); updateApplicationReportProfiles(); await refreshSummaries();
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
      await Promise.all([openRecord(id), refreshSummaries(), loadRecords(), state.applicationReport ? loadApplicationReport() : Promise.resolve()]);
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
      await Promise.all([refreshSummaries(), loadRecords(), state.applicationReport ? loadApplicationReport() : Promise.resolve()]);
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

$("pilot-profile").addEventListener("change", renderPilotProfilePreview);
$("pilot-select").addEventListener("change", () => {
  const id = $("pilot-select").value;
  state.selectedPilotId = state.pilots.some((plan) => plan.id === id) ? id : null;
  state.pilotCellOffset = 0; state.pilotCellFilters = {status: "", subject: ""};
  $("pilot-filter-form").reset(); resetPilotImport(); updatePermissions();
  loadPilotReport().catch(reportError);
});
$("pilot-refresh").addEventListener("click", () => withBusy($("pilot-refresh"), "Refreshing…", loadPilotReport).catch(reportError));
$("pilot-plan-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  const button = event.currentTarget.querySelector("button[type='submit']");
  try {
    const payload = collectPilotPlan();
    await withBusy(button, "Registering…", async () => {
      await api("/api/pilots", {method: "POST", body: payload});
      $("pilot-plan-form").reset(); renderPilotProfilePreview(); $("pilot-create-panel").open = false;
      await Promise.all([loadPilots(payload.id), refreshSummaries()]);
      if (state.audit?.ok !== false) showMessage(`Pilot ${payload.id} registered with its complete asset population, windows and source references. The server retains its registration timing.`);
    });
  } catch (error) { reportError(error); }
});
$("pilot-filter-form").addEventListener("submit", (event) => {
  event.preventDefault(); state.pilotCellOffset = 0;
  state.pilotCellFilters = {status: $("pilot-cell-status").value, subject: $("pilot-cell-subject").value};
  renderPilotCells();
});
$("pilot-previous-page").addEventListener("click", () => { state.pilotCellOffset = Math.max(0, state.pilotCellOffset - 50); renderPilotCells(); });
$("pilot-next-page").addEventListener("click", () => { state.pilotCellOffset += 50; renderPilotCells(); });
$("pilot-import-file").addEventListener("change", () => preparePilotImport().catch(reportError));
$("pilot-import-form").addEventListener("submit", async (event) => {
  event.preventDefault(); clearMessage();
  const batch = state.pendingPilotImport;
  if (!batch || batch.pilotId !== state.selectedPilotId) return;
  try {
    await withBusy($("pilot-import-submit"), "Validating…", async () => {
      const response = await api(`/api/pilots/${encodeURIComponent(batch.pilotId)}/import/csv`, {
        method: "POST", body: batch.file, contentType: "text/csv", rawBody: true,
      });
      if (!Array.isArray(response.items) || response.items.length !== batch.count) throw new Error("The server returned an unexpected receipt count. Inspect retained records before retrying this unchanged file.");
      const replayed = response.items.filter((item) => item.replayed).length;
      if (state.selectedPilotId === batch.pilotId) {
        const result = $("pilot-import-result"); result.replaceChildren(); result.hidden = false;
        result.append(element("strong", `${response.items.length} receipts returned for ${batch.file.name}`), element("p", `${response.items.length - replayed} new records retained · ${replayed} existing receipts recovered. Missing cohort cells are unchanged until their evidence is submitted.`));
      }
      if (state.pendingPilotImport === batch) {
        state.pendingPilotImport = null; $("pilot-import-file").value = "";
        $("pilot-import-preview").replaceChildren(); $("pilot-import-preview").hidden = true;
      }
      await Promise.all([refreshSummaries(), loadRecords(), state.selectedPilotId === batch.pilotId ? loadPilotReport() : Promise.resolve(), state.selectedAppId === "grid.warning_outcome" && state.applicationReport ? loadApplicationReport() : Promise.resolve()]);
      if (state.audit?.ok !== false) showMessage(`CSV batch retained for pilot ${batch.pilotId}. Its cohort report keeps missing and pending windows separate from observed outcomes.`);
    });
  } catch (error) { reportError(error); }
});
$("pilot-template").addEventListener("click", () => {
  const blob = new Blob([pilotTools.CSV_COLUMNS.join(",") + "\r\n"], {type: "text/csv;charset=utf-8"});
  downloadBlob(blob, "recognition-grid-pilot-template.csv");
  showMessage("Empty CSV template downloaded. Fill the declared asset windows and explicit values; leave unresolved observations blank.", "info");
});
$("pilot-export").addEventListener("click", () => withBusy($("pilot-export"), "Preparing report…", async () => {
  const id = state.selectedPilotId;
  if (!id) return;
  const blob = await api(`/api/pilots/${encodeURIComponent(id)}/report`, {responseKind: "blob"});
  const safeName = id.replace(/[^A-Za-z0-9_-]/g, "_");
  downloadBlob(blob, `recognition-grid-pilot-${safeName}-${new Date().toISOString().slice(0, 10)}.json`);
  showMessage(`Current report for pilot ${id} downloaded without reserializing its JSON. The file retains its generation time, full cohort and evidence checkpoint.`);
}).catch(reportError));

switchView(location.hash.slice(1));
renderPilotReport();
updatePermissions();
