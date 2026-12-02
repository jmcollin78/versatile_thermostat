var We = (i) => {
  throw TypeError(i);
};
var Ge = (i, e, t) => e.has(i) || We("Cannot " + t);
var pe = (i, e, t) => (Ge(i, e, "read from private field"), t ? t.call(i) : e.get(i)), Ke = (i, e, t) => e.has(i) ? We("Cannot add the same private member more than once") : e instanceof WeakSet ? e.add(i) : e.set(i, t), ee = (i, e, t, s) => (Ge(i, e, "write to private field"), s ? s.call(i, t) : e.set(i, t), t);
const Ye = ["top_tab", "tab_page", "global_page", "global_widget", "general_config", "thermostat_config", "thermostat_widget"], Vt = [1, 2, 3, "full"], Bt = [1, 2, 3];
class Wt extends Error {
  /** The problems of the definition. */
  issues;
  /**
   * @param issues - The problems of the definition.
   */
  constructor(e) {
    super(`The plugin definition is not valid:
${e.map((t) => `  ${t.path}: ${t.message}`).join(`
`)}`), this.name = "UiPluginValidationError", this.issues = e;
  }
}
const Gt = ["top_tab", "tab_page", "global_page", "general_config", "thermostat_config"], Kt = ["tab_page", "global_page", "global_widget", "general_config", "thermostat_config", "thermostat_widget"], me = ["first", "last", "before", "after", "replace", "remove"], Yt = ["order", "priority", "position", "weight"];
function T(i) {
  return typeof i == "object" && i !== null && !Array.isArray(i);
}
function C(i) {
  return typeof i == "string" && i.trim() !== "";
}
function $(i) {
  return typeof i == "string" ? JSON.stringify(i) : String(i);
}
function Xt(i, e, t) {
  if (!T(i))
    return t.push({ path: e, message: "The placement must be an object with one form: first, last, before, after, replace or remove" }), !1;
  const s = Object.keys(i), n = s.filter((c) => !me.includes(c));
  for (const c of n)
    t.push({ path: `${e}.${c}`, message: `Unknown placement form '${c}', expected one of ${me.join(", ")}. A numeric order is not supported` });
  const r = s.filter((c) => me.includes(c));
  if (r.length !== 1)
    return t.push({ path: e, message: `A placement has exactly one form, found ${r.length === 0 ? "none" : r.join(" and ")}` }), !1;
  const o = r[0], d = i[o];
  return (o === "first" || o === "last") && d !== !0 ? (t.push({ path: `${e}.${o}`, message: `The value of '${o}' must be true, got ${$(d)}` }), !1) : o !== "first" && o !== "last" && !C(d) ? (t.push({ path: `${e}.${o}`, message: `The value of '${o}' must be the identifier of a contribution, got ${$(d)}` }), !1) : n.length === 0;
}
function Xe(i, e, t, s) {
  e in i && !C(i[e]) && s.push({ path: `${t}.${e}`, message: `'${e}' must be a non-empty string, got ${$(i[e])}` });
}
function ge(i, e, t, s, n) {
  C(i[e]) || s.push({ path: `${t}.${e}`, message: `'${e}' is required: ${n}` });
}
const re = ["general_config", "thermostat_config"];
function Zt(i, e, t, s) {
  re.includes(i) ? e !== "component" && e !== "dashboard" && s.push({ path: t, message: `'save_actions' must be "component" or "dashboard", got ${$(e)}` }) : s.push({ path: t, message: `'save_actions' is only accepted by the contributions of ${re.join(" and ")}` });
}
function Ze(i, e, t, s, n) {
  re.includes(i) ? n !== void 0 && s.push({ path: `${t}.${e}`, message: n }) : s.push({ path: `${t}.${e}`, message: `'${e}' is only accepted by the contributions of ${re.join(" and ")}` });
}
const Je = ["global_widget", "thermostat_widget"], Qe = ["columns", "rows"];
function Jt(i, e, t, s) {
  if (!Je.includes(i)) {
    s.push({ path: t, message: `'size' is only accepted by the contributions of ${Je.join(" and ")}` });
    return;
  }
  if (!T(e)) {
    s.push({ path: t, message: `'size' must be an object with 'columns' and 'rows', got ${$(e)}` });
    return;
  }
  for (const n of Object.keys(e).filter((r) => !Qe.includes(r)))
    s.push({ path: `${t}.${n}`, message: `Unknown key '${n}' of 'size', expected ${Qe.join(" or ")}` });
  "columns" in e && !Vt.includes(e.columns) && s.push({ path: `${t}.columns`, message: `'columns' must be 1, 2, 3 or "full", got ${$(e.columns)}` }), "rows" in e && !Bt.includes(e.rows) && s.push({ path: `${t}.rows`, message: `'rows' must be 1, 2 or 3, got ${$(e.rows)}` });
}
function Qt(i, e, t, s, n) {
  if (!T(t)) {
    n.push({ path: s, message: "A contribution must be an object" });
    return;
  }
  const r = `${i}.`, o = t.id;
  C(o) ? (!o.startsWith(r) || o.length === r.length) && n.push({ path: `${s}.id`, message: `The identifier ${$(o)} must start with the identifier of the plugin and a dot, followed by a name (${r}<name>)` }) : n.push({ path: `${s}.id`, message: "'id' is required and must be a non-empty string" });
  for (const c of Yt)
    c in t && n.push({ path: `${s}.${c}`, message: "A numeric order is not supported, declare the position with 'placement'" });
  let d = !1;
  return "placement" in t && (Xt(t.placement, `${s}.placement`, n), d = T(t.placement) && "remove" in t.placement), "on_missing" in t && t.on_missing !== "last" && t.on_missing !== "skip" && n.push({ path: `${s}.on_missing`, message: `'on_missing' must be "last" or "skip", got ${$(t.on_missing)}` }), "visible" in t && typeof t.visible != "function" && n.push({ path: `${s}.visible`, message: "'visible' must be a function" }), d || (Gt.includes(e) && ge(t, "title", s, n, "the key of the title in the translation catalog of the plugin"), Kt.includes(e) && ge(t, "component", s, n, "the tag name of the custom element"), e === "tab_page" && ge(t, "tab", s, n, "the identifier of the top tab where the entry is shown"), e === "top_tab" && "zone" in t && t.zone !== "start" && t.zone !== "end" && n.push({ path: `${s}.zone`, message: `'zone' must be "start" or "end", got ${$(t.zone)}` }), "save_actions" in t && Zt(e, t.save_actions, `${s}.save_actions`, n), "status" in t && Ze(e, "status", s, n, typeof t.status == "function" ? void 0 : "'status' must be a function"), "feature" in t && Ze(e, "feature", s, n, C(t.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in t && Jt(e, t.size, `${s}.size`, n), Xe(t, "icon", s, n), Xe(t, "group", s, n)), C(o) ? o : void 0;
}
function ei(i) {
  const e = [];
  if (!T(i))
    return [{ path: "definition", message: "The definition must be an object with an 'id' and 'contributions'" }];
  const t = i.id;
  C(t) || e.push({ path: "id", message: "'id' is required and must be a non-empty string" });
  const s = i.translations;
  (!T(s) || !T(s.english)) && e.push({ path: "translations", message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog" });
  const n = i.contributions;
  if (!T(n))
    return e.push({ path: "contributions", message: "'contributions' is required and must be an object with the contributions by hook" }), e;
  for (const [r, o] of Object.entries(n)) {
    if (!Ye.includes(r)) {
      e.push({ path: `contributions.${r}`, message: `Unknown hook '${r}', expected one of ${Ye.join(", ")}` });
      continue;
    }
    if (!Array.isArray(o)) {
      e.push({ path: `contributions.${r}`, message: "The contributions of a hook must be a list" });
      continue;
    }
    const d = /* @__PURE__ */ new Map();
    o.forEach((c, l) => {
      const a = `contributions.${r}[${l}]`, u = Qt(C(t) ? t : "", r, c, a, e);
      if (u !== void 0) {
        const p = d.get(u);
        p !== void 0 ? e.push({ path: `${a}.id`, message: `The identifier ${$(u)} is already used by contributions.${r}[${p}]` }) : d.set(u, l);
      }
    });
  }
  return e;
}
function ti(i) {
  const e = ei(i);
  if (e.length > 0)
    throw new Wt(e);
}
class ii extends Error {
  constructor() {
    super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
  }
}
const si = "VThermUiPluginRegistry";
function ni() {
  const i = globalThis[si];
  if (i === void 0)
    throw new ii();
  return i;
}
function ri(i) {
  ti(i), ni().register(i);
}
function xe(i) {
  return i.trim().toLowerCase().replace(/_/g, "-");
}
function et(i) {
  const e = xe(i), t = e.split("-")[0] ?? e;
  return [...new Set([e, t, "en"].filter((s) => s !== ""))];
}
function oi(i) {
  return typeof i == "function";
}
function ai(i) {
  const e = Object.keys(i), t = i.default, s = Object.prototype.toString.call(i) === "[object Module]" && "default" in i, n = e.length === 1 && e[0] === "default" && typeof t == "object" && t !== null && typeof t.other != "string";
  return s || n ? t : i;
}
function ci(i, e, t) {
  const s = new Intl.PluralRules(e).select(t);
  return i[s] ?? i.other;
}
function di(i, e = {}) {
  const t = /* @__PURE__ */ new Map([["en", i]]), s = /* @__PURE__ */ new Map();
  for (const [l, a] of Object.entries(e))
    oi(a) ? s.set(xe(l), a) : t.set(xe(l), a);
  const n = [], r = /* @__PURE__ */ new Set();
  let o = "en";
  const d = (l) => {
    const a = `${l.code}|${l.language}|${l.key}|${l.detail ?? ""}`;
    r.has(a) || (r.add(a), n.push(l));
  }, c = (l, a, u = {}) => {
    const p = et(l);
    for (const m of p) {
      const _ = t.get(m)?.[a];
      if (_ === void 0)
        continue;
      m === "en" && p.some((x) => x !== "en" && t.has(x)) && d({ code: "fallback", language: l, key: a });
      let fe;
      if (typeof _ == "string")
        fe = _;
      else {
        const x = u.count;
        typeof x != "number" && d({ code: "missing_param", language: l, key: a, detail: "count" }), fe = ci(_, m, typeof x == "number" ? x : Number.NaN);
      }
      return fe.replace(/\{(\w+)\}/g, (x, Ve) => {
        const Be = u[Ve];
        return Be === void 0 ? (d({ code: "missing_param", language: l, key: a, detail: Ve }), x) : String(Be);
      });
    }
    return d({ code: "missing_key", language: l, key: a }), a;
  };
  return {
    english: i,
    catalogs: e,
    t: (l, a) => c(o, l, a),
    get language() {
      return o;
    },
    async setLanguage(l) {
      o = l, await Promise.all(et(l).filter((a) => s.has(a) && !t.has(a)).map(async (a) => {
        try {
          const u = await s.get(a)();
          t.set(a, ai(u));
        } catch (u) {
          s.delete(a), d({ code: "load_failed", language: a, key: "", detail: u instanceof Error ? u.message : String(u) });
        }
      }));
    },
    resolve: c,
    get warnings() {
      return n;
    }
  };
}
const tt = {
  features: "core:features"
}, li = "versatile_thermostat", it = Object.freeze({ deviceId: void 0, entities: Object.freeze([]), climate: void 0, byKey: Object.freeze({}) });
function Ae(i, e) {
  const t = i.devices, s = i.entities;
  if (t === void 0 || s === void 0 || typeof e != "string" || e === "")
    return it;
  const n = Object.values(t).find((c) => (c.identifiers ?? []).some((l) => l[0] === li && l[1] === e));
  if (n === void 0)
    return it;
  const r = [], o = {};
  let d;
  for (const c of Object.values(s)) {
    if (c.device_id !== n.id)
      continue;
    const l = c.entity_id.slice(0, Math.max(0, c.entity_id.indexOf("."))), a = typeof c.translation_key == "string" && c.translation_key !== "" ? c.translation_key : void 0;
    r.push({ entityId: c.entity_id, domain: l, translationKey: a, platform: c.platform }), a !== void 0 && !(a in o) && (o[a] = c.entity_id), l === "climate" && d === void 0 && (d = c.entity_id);
  }
  return { deviceId: n.id, entities: r, climate: d, byKey: o };
}
const ui = ["sensor", "binary_sensor"];
function st(i) {
  const e = i.domains ?? [], t = i.device_classes ?? [];
  if (t.length === 0)
    return e.length === 0 ? void 0 : [{ domain: [...e] }];
  const s = i.device_class_domains ?? ui, n = e.length === 0 ? [...s] : e.filter((o) => s.includes(o)), r = e.filter((o) => !s.includes(o));
  return [
    ...n.length === 0 ? [] : [{ domain: n, device_class: [...t] }],
    ...r.length === 0 ? [] : [{ domain: r }]
  ];
}
function j(i, e) {
  return e === void 0 ? {} : { [i]: e };
}
function hi(i) {
  switch (i.type) {
    case "boolean":
      return { boolean: {} };
    case "number":
    case "integer":
      return {
        number: {
          ...j("min", i.min),
          ...j("max", i.max),
          step: i.step ?? (i.type === "integer" ? 1 : "any"),
          mode: "box",
          ...j("unit_of_measurement", i.unit)
        }
      };
    case "text":
      return { text: i.multiline === !0 ? { multiline: !0 } : {} };
    case "text_list":
      return { text: { multiple: !0 } };
    case "entity":
      return { entity: { ...j("filter", st(i)) } };
    case "entity_list":
      return { entity: { multiple: !0, reorder: i.reorder ?? !0, ...j("filter", st(i)) } };
    case "select":
      return { select: { options: i.options.map((e) => ({ value: e.value, label: e.label })), mode: i.mode ?? "dropdown" } };
    case "duration":
      return { duration: {} };
    case "time":
      return { time: {} };
    case "template":
      return { template: {} };
  }
}
const St = [
  "ha-selector",
  "ha-switch",
  "ha-button",
  "ha-icon",
  "ha-alert",
  "ha-card",
  "ha-dialog",
  "ha-expansion-panel",
  "ha-service-picker",
  "ha-data-table",
  "ha-md-list-item",
  "ha-progress-button"
], fi = /* @__PURE__ */ new Set(["ha-progress-button"]), Et = () => St.filter((i) => !fi.has(i)), nt = ["ha-spinner", "ha-circular-progress"], pi = ["home-assistant", "home-assistant-main", "partial-panel-resolver"];
let rt;
function _e(i = customElements) {
  const e = [...St, ...nt], t = Object.fromEntries(e.map((s) => [s, i.get(s) !== void 0]));
  return { loaded: t["ha-selector"], defined: t, spinner: nt.find((s) => t[s]) };
}
const mi = (i) => Et().every((e) => i.defined[e]) && i.spinner !== void 0, ot = (i) => new Promise((e) => setTimeout(e, i));
async function gi(i) {
  try {
    const e = document.createElement("partial-panel-resolver");
    if (typeof e.getRoutes != "function")
      return;
    await e.getRoutes([{ component_name: "config", url_path: "a" }]).routes?.a?.load?.(), await i.whenDefined("ha-panel-config"), await document.createElement("ha-panel-config").routerOptions?.routes?.automation?.load?.();
  } catch {
  }
}
async function _i(i, e) {
  const t = _e(i);
  if (mi(t) || !pi.some((r) => i.get(r) !== void 0))
    return t;
  const s = Et().filter((r) => !t.defined[r]), n = Promise.all(s.map((r) => i.whenDefined(r)));
  return await Promise.race([n, ot(e)]), _e(i).loaded || (await gi(i), await Promise.race([i.whenDefined("ha-selector"), ot(e / 2)])), _e(i);
}
function vi(i = {}) {
  return rt ??= _i(i.registry ?? customElements, i.timeout ?? 1e4), rt;
}
const b = "vtherm_follow_device_changes", Tt = `${b}_trace`, yi = `${b}_budget`, $i = "over_climate", bi = `${b}/config/get`, wi = `${b}/config/save`, xi = `${b}/config/scope`, Ai = "target_scope", Ct = "applied", Te = "thermostat", Ce = "scope", Oe = "entry_id", Ot = "values", Si = "fields", Ei = "errors", Ti = "saved", Ci = "integer", kt = "boolean", Nt = "candidate_delay_sec", ke = "off_settle_delay_sec", Rt = "max_induced_commands", le = "ambiguity_step_ratio", It = "restart_candidate_on_duplicate", A = "dedicated", P = "global", Se = "defaults", Oi = [A, P, Se];
function Dt(i) {
  return typeof i == "string" && Oi.includes(i);
}
const ki = [
  "applied",
  "echo",
  "ambiguous",
  "settling",
  "out_of_bounds",
  "budget_exhausted",
  "not_aligned",
  "not_accepting",
  "disabled",
  "ignored",
  "dropped",
  "refused"
];
function Ni(i) {
  return typeof i == "string" && ki.includes(i);
}
const U = 30, Ri = 15e3, v = 19, Ii = 0.5, Di = 0.4, Ee = 2, Pi = {
  // -- Contribution titles ------------------------------------------------
  "contribution.widget.title": "Follow device changes",
  "contribution.card.title": "Follow device changes",
  "contribution.card.group": "Versatile Thermostat",
  // -- Overview widget ----------------------------------------------------
  "widget.title": "Recent follow decisions",
  "widget.empty": "The follow policy is on, but it has not taken any decision yet.",
  "widget.column.time": "Time",
  "widget.column.verdict": "Verdict",
  "widget.column.value": "Value",
  "widget.column.equipment": "Equipment",
  "widget.none": "—",
  "widget.more": "{count} earlier decisions",
  "widget.budget": "Budget",
  "widget.budget.exhausted": "exhausted",
  "widget.budget.restore": "next restore in {time}",
  "widget.budget.less_than_a_minute": "less than a minute",
  // -- Configuration card -------------------------------------------------
  "config.title": "Follow device changes",
  "config.intro": "The policy follows a setpoint reported by the equipment of the thermostat, with a bounded debounce, an echo filter, a post-off window and a budget against command loops.",
  "config.scope": "Scope of the values",
  "config.scope.dedicated": "These values come from an entry dedicated to this thermostat.",
  "config.scope.global": "These values come from the global entry of the integration.",
  "config.scope.defaults": "No configuration entry exists yet: these are the built-in values.",
  "config.scope.edit_global": "Open the global settings of the integration",
  "config.readonly": "These values are read-only here.",
  "config.loading": "Reading the configuration…",
  "config.incomplete": "This setting has no value.",
  "config.discarded": "Your changes were discarded.",
  "config.save": "Save",
  "config.discard": "Discard",
  "config.saving": "Saving…",
  "config.dirty": "Unsaved changes.",
  "config.saved": "Values saved.",
  "config.reset_draft": "Restore the effective values",
  "config.retry": "Try again",
  // -- Field labels -------------------------------------------------------
  "field.candidate_delay_sec": "Debounce before adoption",
  "field.off_settle_delay_sec": "Window after an OFF command",
  "field.max_induced_commands": "Maximum induced commands",
  "field.budget_reset_delay_sec": "Budget reset period",
  "field.ambiguity_step_ratio": "Ambiguity threshold (in steps)",
  "field.restart_candidate_on_duplicate": "Restart the delay on a repeat",
  // -- Field helpers ------------------------------------------------------
  "field.candidate_delay_sec.helper": "How long the policy waits before adopting a setpoint the equipment reported.",
  "field.off_settle_delay_sec.helper": "A setpoint reported within this window after an OFF was sent is ignored.",
  "field.max_induced_commands.helper": "How many followed changes the policy may apply between two user commands. One followed change costs one unit, however many equipments it drives.",
  "field.budget_reset_delay_sec.helper": "How long the budget stays as it is after the last command the policy induced. Once this period elapses without any induced command, the budget is restored. 0 disables the reset.",
  "field.ambiguity_step_ratio.helper": "The reported setpoint is compared with the last setpoint sent. If the gap stays within this many equipment steps, the report is a rounding artefact and is ignored. 0 disables the check; 1 ignores a one-step report.",
  "field.restart_candidate_on_duplicate.helper": "When on, a repeated identical report restarts the debounce instead of leaving it alone.",
  // -- Verdict labels -----------------------------------------------------
  "verdict.applied": "Applied",
  "verdict.echo": "Echo of the last command",
  "verdict.ambiguous": "Within one step",
  "verdict.settling": "Inside the post-off window",
  "verdict.out_of_bounds": "Out of bounds",
  "verdict.budget_exhausted": "Budget exhausted",
  "verdict.not_aligned": "Mode not aligned",
  "verdict.not_accepting": "Thermostat refuses demands",
  "verdict.disabled": "Policy disabled",
  "verdict.ignored": "Ignored",
  "verdict.dropped": "Dropped",
  "verdict.refused": "Refused by the thermostat",
  // -- Scenario of the card ----------------------------------------------
  "scenario.title": "What the policy would do with these values",
  "scenario.axis_time": "Time (s)",
  "scenario.report": "Report",
  "scenario.command": "Command",
  "scenario.budget": "Budget: {count}",
  "scenario.window": "Ignored window, {delay}",
  "scenario.hold_limit": "Exceeds the {limit} s hold limit of the thermostat",
  "scenario.disabled_by": "Disabled by {field}",
  "scenario.example_of_bounds": "Example: {field} bounded to {value}",
  "scenario.example_missing": "Example: {field} has no value",
  "scenario.examples": "Drawn with an example value for: {fields}",
  // -- Errors -------------------------------------------------------------
  "error.unknown": "The action was refused.",
  "error.invalid_target": "This thermostat is missing or is not supported.",
  "error.stale_config": "The configuration owner has changed. Reopen this page before trying again.",
  "error.scope_change_failed": "The configuration scope could not be changed.",
  "error.unauthorized": "Only Home Assistant administrators can access these settings.",
  "config.personalize": "Use dedicated settings",
  "config.use_central": "Return to central settings",
  "config.confirm_central": "Delete this thermostat's dedicated settings and use the current central settings?",
  "config.confirm_central_dirty": "Discard your unsaved changes, delete the dedicated settings and use the current central settings?",
  "config.not_applied": "The change was stored but could not be applied to every affected thermostat. Check the Home Assistant logs.",
  "widget.unavailable": "The thermostat's decision trace is unavailable.",
  "error.unknown_field": "This setting is not known by the integration.",
  "error.invalid_type": "This value is not of the expected kind.",
  "error.out_of_range": "This value is outside the allowed range.",
  "error.invalid_values": "Some values were refused.",
  "error.no_config_entry": "No configuration entry owns the settings of this thermostat.",
  "error.timeout": "The integration did not answer in time."
}, Mi = {
  "contribution.widget.title": "Suivi des changements d'équipement",
  "contribution.card.title": "Suivi des changements d'équipement",
  "contribution.card.group": "Versatile Thermostat",
  "widget.title": "Décisions récentes du suivi",
  "widget.empty": "La politique de suivi est active, mais elle n'a encore pris aucune décision.",
  "widget.column.time": "Heure",
  "widget.column.verdict": "Verdict",
  "widget.column.value": "Valeur",
  "widget.column.equipment": "Équipement",
  "widget.none": "—",
  "widget.more": "{count} décisions plus anciennes",
  "widget.budget": "Budget",
  "widget.budget.exhausted": "épuisé",
  "widget.budget.restore": "prochain rétablissement dans {time}",
  "widget.budget.less_than_a_minute": "moins d'une minute",
  "config.title": "Suivi des changements d'équipement",
  "config.intro": "La politique suit une consigne rapportée par l'équipement du thermostat, avec un délai borné, un filtre d'écho, une fenêtre après extinction et un budget contre les boucles de commande.",
  "config.scope": "Portée des valeurs",
  "config.scope.dedicated": "Ces valeurs viennent d'une entrée dédiée à ce thermostat.",
  "config.scope.global": "Ces valeurs viennent de l'entrée globale de l'intégration.",
  "config.scope.defaults": "Aucune entrée de configuration n'existe encore : ce sont les valeurs par défaut.",
  "config.scope.edit_global": "Ouvrir les réglages globaux de l'intégration",
  "config.readonly": "Ces valeurs sont en lecture seule ici.",
  "config.loading": "Lecture de la configuration…",
  "config.incomplete": "Ce réglage n'a pas de valeur.",
  "config.discarded": "Vos modifications ont été annulées.",
  "config.save": "Enregistrer",
  "config.discard": "Annuler",
  "config.saving": "Enregistrement…",
  "config.dirty": "Modifications non enregistrées.",
  "config.saved": "Valeurs enregistrées.",
  "config.reset_draft": "Rétablir les valeurs effectives",
  "config.retry": "Réessayer",
  "field.candidate_delay_sec": "Délai avant adoption",
  "field.off_settle_delay_sec": "Fenêtre après une commande d'arrêt",
  "field.max_induced_commands": "Nombre maximum de commandes induites",
  "field.budget_reset_delay_sec": "Délai de remise à zéro du budget",
  "field.ambiguity_step_ratio": "Seuil d'ambiguïté (en pas)",
  "field.restart_candidate_on_duplicate": "Relancer le délai sur un doublon",
  "field.candidate_delay_sec.helper": "Combien de temps la politique attend avant d'adopter une consigne rapportée par l'équipement.",
  "field.off_settle_delay_sec.helper": "Une consigne rapportée dans cette fenêtre après l'envoi d'un arrêt est ignorée.",
  "field.max_induced_commands.helper": "Nombre de changements suivis que la politique peut appliquer entre deux commandes utilisateur. Un changement suivi coûte une unité, quel que soit le nombre d'équipements qu'il pilote.",
  "field.budget_reset_delay_sec.helper": "Combien de temps le budget reste en l'état après la dernière commande induite par la politique. Une fois cette période écoulée sans aucune commande induite, le budget est restauré. 0 désactive la remise à zéro.",
  "field.ambiguity_step_ratio.helper": "La consigne rapportée est comparée à la dernière consigne envoyée. Si l'écart reste dans cette limite de pas de l'équipement, le rapport est un artefact d'arrondi et il est ignoré. 0 désactive le contrôle ; 1 ignore un rapport à un pas près.",
  "field.restart_candidate_on_duplicate.helper": "Activé, un rapport identique répété relance le délai au lieu de le laisser tel quel.",
  "verdict.applied": "Appliqué",
  "verdict.echo": "Écho de la dernière commande",
  "verdict.ambiguous": "À moins d'un pas",
  "verdict.settling": "Dans la fenêtre après extinction",
  "verdict.out_of_bounds": "Hors bornes",
  "verdict.budget_exhausted": "Budget épuisé",
  "verdict.not_aligned": "Mode non aligné",
  "verdict.not_accepting": "Thermostat refuse les demandes",
  "verdict.disabled": "Politique désactivée",
  "verdict.ignored": "Ignoré",
  "verdict.dropped": "Abandonné",
  "verdict.refused": "Refusé par le thermostat",
  "scenario.title": "Ce que ferait la politique avec ces valeurs",
  "scenario.axis_time": "Temps (s)",
  "scenario.report": "Rapport",
  "scenario.command": "Commande",
  "scenario.budget": "Budget : {count}",
  "scenario.window": "Fenêtre ignorée, {delay}",
  "scenario.hold_limit": "Dépasse la limite de maintien de {limit} s du thermostat",
  "scenario.disabled_by": "Désactivé par {field}",
  "scenario.example_of_bounds": "Exemple : {field} ramené à {value}",
  "scenario.example_missing": "Exemple : {field} n'a pas de valeur",
  "scenario.examples": "Dessiné avec une valeur d'exemple pour : {fields}",
  "error.unknown": "L'action a été refusée.",
  "error.invalid_target": "Ce thermostat est introuvable ou non pris en charge.",
  "error.stale_config": "L'entrée propriétaire des réglages a changé. Rouvrez la page avant de réessayer.",
  "error.scope_change_failed": "Impossible de changer la portée de la configuration.",
  "error.unauthorized": "Seuls les administrateurs Home Assistant peuvent accéder à ces réglages.",
  "config.personalize": "Utiliser une configuration dédiée",
  "config.use_central": "Revenir à la configuration centrale",
  "config.confirm_central": "Supprimer la configuration dédiée de ce thermostat et utiliser les réglages centraux actuels ?",
  "config.confirm_central_dirty": "Abandonner les modifications non enregistrées, supprimer la configuration dédiée et reprendre les réglages centraux ?",
  "config.not_applied": "La modification est enregistrée, mais n'a pas pu être appliquée à tous les thermostats concernés. Consultez les journaux Home Assistant.",
  "widget.unavailable": "La trace des décisions de ce thermostat est indisponible.",
  "error.unknown_field": "Ce réglage n'est pas connu de l'intégration.",
  "error.invalid_type": "Cette valeur n'est pas du type attendu.",
  "error.out_of_range": "Cette valeur est hors de la plage autorisée.",
  "error.invalid_values": "Certaines valeurs ont été refusées.",
  "error.no_config_entry": "Aucune entrée de configuration ne porte les réglages de ce thermostat.",
  "error.timeout": "L'intégration n'a pas répondu à temps."
}, oe = di(Pi, { fr: Mi });
oe.t;
const ne = globalThis, Ne = ne.ShadowRoot && (ne.ShadyCSS === void 0 || ne.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Re = /* @__PURE__ */ Symbol(), at = /* @__PURE__ */ new WeakMap();
let Pt = class {
  constructor(e, t, s) {
    if (this._$cssResult$ = !0, s !== Re) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o;
    const t = this.t;
    if (Ne && e === void 0) {
      const s = t !== void 0 && t.length === 1;
      s && (e = at.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), s && at.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Ui = (i) => new Pt(typeof i == "string" ? i : i + "", void 0, Re), Ie = (i, ...e) => {
  const t = i.length === 1 ? i[0] : e.reduce((s, n, r) => s + ((o) => {
    if (o._$cssResult$ === !0) return o.cssText;
    if (typeof o == "number") return o;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + o + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(n) + i[r + 1], i[0]);
  return new Pt(t, i, Re);
}, Hi = (i, e) => {
  if (Ne) i.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (const t of e) {
    const s = document.createElement("style"), n = ne.litNonce;
    n !== void 0 && s.setAttribute("nonce", n), s.textContent = t.cssText, i.appendChild(s);
  }
}, ct = Ne ? (i) => i : (i) => i instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (const s of e.cssRules) t += s.cssText;
  return Ui(t);
})(i) : i;
const { is: Li, defineProperty: qi, getOwnPropertyDescriptor: Fi, getOwnPropertyNames: ji, getOwnPropertySymbols: zi, getPrototypeOf: Vi } = Object, ue = globalThis, dt = ue.trustedTypes, Bi = dt ? dt.emptyScript : "", Wi = ue.reactiveElementPolyfillSupport, G = (i, e) => i, ae = { toAttribute(i, e) {
  switch (e) {
    case Boolean:
      i = i ? Bi : null;
      break;
    case Object:
    case Array:
      i = i == null ? i : JSON.stringify(i);
  }
  return i;
}, fromAttribute(i, e) {
  let t = i;
  switch (e) {
    case Boolean:
      t = i !== null;
      break;
    case Number:
      t = i === null ? null : Number(i);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(i);
      } catch {
        t = null;
      }
  }
  return t;
} }, De = (i, e) => !Li(i, e), lt = { attribute: !0, type: String, converter: ae, reflect: !1, useDefault: !1, hasChanged: De };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), ue.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let M = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = lt) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      const s = /* @__PURE__ */ Symbol(), n = this.getPropertyDescriptor(e, s, t);
      n !== void 0 && qi(this.prototype, e, n);
    }
  }
  static getPropertyDescriptor(e, t, s) {
    const { get: n, set: r } = Fi(this.prototype, e) ?? { get() {
      return this[t];
    }, set(o) {
      this[t] = o;
    } };
    return { get: n, set(o) {
      const d = n?.call(this);
      r?.call(this, o), this.requestUpdate(e, d, s);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? lt;
  }
  static _$Ei() {
    if (this.hasOwnProperty(G("elementProperties"))) return;
    const e = Vi(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(G("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(G("properties"))) {
      const t = this.properties, s = [...ji(t), ...zi(t)];
      for (const n of s) this.createProperty(n, t[n]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const t = litPropertyMetadata.get(e);
      if (t !== void 0) for (const [s, n] of t) this.elementProperties.set(s, n);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [t, s] of this.elementProperties) {
      const n = this._$Eu(t, s);
      n !== void 0 && this._$Eh.set(n, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const t = [];
    if (Array.isArray(e)) {
      const s = new Set(e.flat(1 / 0).reverse());
      for (const n of s) t.unshift(ct(n));
    } else e !== void 0 && t.push(ct(e));
    return t;
  }
  static _$Eu(e, t) {
    const s = t.attribute;
    return s === !1 ? void 0 : typeof s == "string" ? s : typeof e == "string" ? e.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
  }
  addController(e) {
    (this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
  }
  removeController(e) {
    this._$EO?.delete(e);
  }
  _$E_() {
    const e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
    for (const s of t.keys()) this.hasOwnProperty(s) && (e.set(s, this[s]), delete this[s]);
    e.size > 0 && (this._$Ep = e);
  }
  createRenderRoot() {
    const e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return Hi(e, this.constructor.elementStyles), e;
  }
  connectedCallback() {
    this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
  }
  enableUpdating(e) {
  }
  disconnectedCallback() {
    this._$EO?.forEach((e) => e.hostDisconnected?.());
  }
  attributeChangedCallback(e, t, s) {
    this._$AK(e, s);
  }
  _$ET(e, t) {
    const s = this.constructor.elementProperties.get(e), n = this.constructor._$Eu(e, s);
    if (n !== void 0 && s.reflect === !0) {
      const r = (s.converter?.toAttribute !== void 0 ? s.converter : ae).toAttribute(t, s.type);
      this._$Em = e, r == null ? this.removeAttribute(n) : this.setAttribute(n, r), this._$Em = null;
    }
  }
  _$AK(e, t) {
    const s = this.constructor, n = s._$Eh.get(e);
    if (n !== void 0 && this._$Em !== n) {
      const r = s.getPropertyOptions(n), o = typeof r.converter == "function" ? { fromAttribute: r.converter } : r.converter?.fromAttribute !== void 0 ? r.converter : ae;
      this._$Em = n;
      const d = o.fromAttribute(t, r.type);
      this[n] = d ?? this._$Ej?.get(n) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, t, s, n = !1, r) {
    if (e !== void 0) {
      const o = this.constructor;
      if (n === !1 && (r = this[e]), s ??= o.getPropertyOptions(e), !((s.hasChanged ?? De)(r, t) || s.useDefault && s.reflect && r === this._$Ej?.get(e) && !this.hasAttribute(o._$Eu(e, s)))) return;
      this.C(e, t, s);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: s, reflect: n, wrapped: r }, o) {
    s && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, o ?? t ?? this[e]), r !== !0 || o !== void 0) || (this._$AL.has(e) || (this.hasUpdated || s || (t = void 0), this._$AL.set(e, t)), n === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (t) {
      Promise.reject(t);
    }
    const e = this.scheduleUpdate();
    return e != null && await e, !this.isUpdatePending;
  }
  scheduleUpdate() {
    return this.performUpdate();
  }
  performUpdate() {
    if (!this.isUpdatePending) return;
    if (!this.hasUpdated) {
      if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
        for (const [n, r] of this._$Ep) this[n] = r;
        this._$Ep = void 0;
      }
      const s = this.constructor.elementProperties;
      if (s.size > 0) for (const [n, r] of s) {
        const { wrapped: o } = r, d = this[n];
        o !== !0 || this._$AL.has(n) || d === void 0 || this.C(n, void 0, r, d);
      }
    }
    let e = !1;
    const t = this._$AL;
    try {
      e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((s) => s.hostUpdate?.()), this.update(t)) : this._$EM();
    } catch (s) {
      throw e = !1, this._$EM(), s;
    }
    e && this._$AE(t);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    this._$EO?.forEach((t) => t.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
  }
  _$EM() {
    this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
  }
  get updateComplete() {
    return this.getUpdateComplete();
  }
  getUpdateComplete() {
    return this._$ES;
  }
  shouldUpdate(e) {
    return !0;
  }
  update(e) {
    this._$Eq &&= this._$Eq.forEach((t) => this._$ET(t, this[t])), this._$EM();
  }
  updated(e) {
  }
  firstUpdated(e) {
  }
};
M.elementStyles = [], M.shadowRootOptions = { mode: "open" }, M[G("elementProperties")] = /* @__PURE__ */ new Map(), M[G("finalized")] = /* @__PURE__ */ new Map(), Wi?.({ ReactiveElement: M }), (ue.reactiveElementVersions ??= []).push("2.1.2");
const Pe = globalThis, ut = (i) => i, ce = Pe.trustedTypes, ht = ce ? ce.createPolicy("lit-html", { createHTML: (i) => i }) : void 0, Mt = "$lit$", S = `lit$${Math.random().toFixed(9).slice(2)}$`, Ut = "?" + S, Gi = `<${Ut}>`, R = document, Y = () => R.createComment(""), X = (i) => i === null || typeof i != "object" && typeof i != "function", Me = Array.isArray, Ki = (i) => Me(i) || typeof i?.[Symbol.iterator] == "function", ve = `[ 	
\f\r]`, z = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ft = /-->/g, pt = />/g, k = RegExp(`>|${ve}(?:([^\\s"'>=/]+)(${ve}*=${ve}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), mt = /'/g, gt = /"/g, Ht = /^(?:script|style|textarea|title)$/i, Lt = (i) => (e, ...t) => ({ _$litType$: i, strings: e, values: t }), f = Lt(1), te = Lt(2), H = /* @__PURE__ */ Symbol.for("lit-noChange"), h = /* @__PURE__ */ Symbol.for("lit-nothing"), _t = /* @__PURE__ */ new WeakMap(), N = R.createTreeWalker(R, 129);
function qt(i, e) {
  if (!Me(i) || !i.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ht !== void 0 ? ht.createHTML(e) : e;
}
const Yi = (i, e) => {
  const t = i.length - 1, s = [];
  let n, r = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", o = z;
  for (let d = 0; d < t; d++) {
    const c = i[d];
    let l, a, u = -1, p = 0;
    for (; p < c.length && (o.lastIndex = p, a = o.exec(c), a !== null); ) p = o.lastIndex, o === z ? a[1] === "!--" ? o = ft : a[1] !== void 0 ? o = pt : a[2] !== void 0 ? (Ht.test(a[2]) && (n = RegExp("</" + a[2], "g")), o = k) : a[3] !== void 0 && (o = k) : o === k ? a[0] === ">" ? (o = n ?? z, u = -1) : a[1] === void 0 ? u = -2 : (u = o.lastIndex - a[2].length, l = a[1], o = a[3] === void 0 ? k : a[3] === '"' ? gt : mt) : o === gt || o === mt ? o = k : o === ft || o === pt ? o = z : (o = k, n = void 0);
    const m = o === k && i[d + 1].startsWith("/>") ? " " : "";
    r += o === z ? c + Gi : u >= 0 ? (s.push(l), c.slice(0, u) + Mt + c.slice(u) + S + m) : c + S + (u === -2 ? d : m);
  }
  return [qt(i, r + (i[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), s];
};
class Z {
  constructor({ strings: e, _$litType$: t }, s) {
    let n;
    this.parts = [];
    let r = 0, o = 0;
    const d = e.length - 1, c = this.parts, [l, a] = Yi(e, t);
    if (this.el = Z.createElement(l, s), N.currentNode = this.el.content, t === 2 || t === 3) {
      const u = this.el.content.firstChild;
      u.replaceWith(...u.childNodes);
    }
    for (; (n = N.nextNode()) !== null && c.length < d; ) {
      if (n.nodeType === 1) {
        if (n.hasAttributes()) for (const u of n.getAttributeNames()) if (u.endsWith(Mt)) {
          const p = a[o++], m = n.getAttribute(u).split(S), _ = /([.?@])?(.*)/.exec(p);
          c.push({ type: 1, index: r, name: _[2], strings: m, ctor: _[1] === "." ? Zi : _[1] === "?" ? Ji : _[1] === "@" ? Qi : he }), n.removeAttribute(u);
        } else u.startsWith(S) && (c.push({ type: 6, index: r }), n.removeAttribute(u));
        if (Ht.test(n.tagName)) {
          const u = n.textContent.split(S), p = u.length - 1;
          if (p > 0) {
            n.textContent = ce ? ce.emptyScript : "";
            for (let m = 0; m < p; m++) n.append(u[m], Y()), N.nextNode(), c.push({ type: 2, index: ++r });
            n.append(u[p], Y());
          }
        }
      } else if (n.nodeType === 8) if (n.data === Ut) c.push({ type: 2, index: r });
      else {
        let u = -1;
        for (; (u = n.data.indexOf(S, u + 1)) !== -1; ) c.push({ type: 7, index: r }), u += S.length - 1;
      }
      r++;
    }
  }
  static createElement(e, t) {
    const s = R.createElement("template");
    return s.innerHTML = e, s;
  }
}
function L(i, e, t = i, s) {
  if (e === H) return e;
  let n = s !== void 0 ? t._$Co?.[s] : t._$Cl;
  const r = X(e) ? void 0 : e._$litDirective$;
  return n?.constructor !== r && (n?._$AO?.(!1), r === void 0 ? n = void 0 : (n = new r(i), n._$AT(i, t, s)), s !== void 0 ? (t._$Co ??= [])[s] = n : t._$Cl = n), n !== void 0 && (e = L(i, n._$AS(i, e.values), n, s)), e;
}
class Xi {
  constructor(e, t) {
    this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(e) {
    const { el: { content: t }, parts: s } = this._$AD, n = (e?.creationScope ?? R).importNode(t, !0);
    N.currentNode = n;
    let r = N.nextNode(), o = 0, d = 0, c = s[0];
    for (; c !== void 0; ) {
      if (o === c.index) {
        let l;
        c.type === 2 ? l = new J(r, r.nextSibling, this, e) : c.type === 1 ? l = new c.ctor(r, c.name, c.strings, this, e) : c.type === 6 && (l = new es(r, this, e)), this._$AV.push(l), c = s[++d];
      }
      o !== c?.index && (r = N.nextNode(), o++);
    }
    return N.currentNode = R, n;
  }
  p(e) {
    let t = 0;
    for (const s of this._$AV) s !== void 0 && (s.strings !== void 0 ? (s._$AI(e, s, t), t += s.strings.length - 2) : s._$AI(e[t])), t++;
  }
}
class J {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, s, n) {
    this.type = 2, this._$AH = h, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = s, this.options = n, this._$Cv = n?.isConnected ?? !0;
  }
  get parentNode() {
    let e = this._$AA.parentNode;
    const t = this._$AM;
    return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(e, t = this) {
    e = L(this, e, t), X(e) ? e === h || e == null || e === "" ? (this._$AH !== h && this._$AR(), this._$AH = h) : e !== this._$AH && e !== H && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : Ki(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== h && X(this._$AH) ? this._$AA.nextSibling.data = e : this.T(R.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: t, _$litType$: s } = e, n = typeof s == "number" ? this._$AC(e) : (s.el === void 0 && (s.el = Z.createElement(qt(s.h, s.h[0]), this.options)), s);
    if (this._$AH?._$AD === n) this._$AH.p(t);
    else {
      const r = new Xi(n, this), o = r.u(this.options);
      r.p(t), this.T(o), this._$AH = r;
    }
  }
  _$AC(e) {
    let t = _t.get(e.strings);
    return t === void 0 && _t.set(e.strings, t = new Z(e)), t;
  }
  k(e) {
    Me(this._$AH) || (this._$AH = [], this._$AR());
    const t = this._$AH;
    let s, n = 0;
    for (const r of e) n === t.length ? t.push(s = new J(this.O(Y()), this.O(Y()), this, this.options)) : s = t[n], s._$AI(r), n++;
    n < t.length && (this._$AR(s && s._$AB.nextSibling, n), t.length = n);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      const s = ut(e).nextSibling;
      ut(e).remove(), e = s;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class he {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, s, n, r) {
    this.type = 1, this._$AH = h, this._$AN = void 0, this.element = e, this.name = t, this._$AM = n, this.options = r, s.length > 2 || s[0] !== "" || s[1] !== "" ? (this._$AH = Array(s.length - 1).fill(new String()), this.strings = s) : this._$AH = h;
  }
  _$AI(e, t = this, s, n) {
    const r = this.strings;
    let o = !1;
    if (r === void 0) e = L(this, e, t, 0), o = !X(e) || e !== this._$AH && e !== H, o && (this._$AH = e);
    else {
      const d = e;
      let c, l;
      for (e = r[0], c = 0; c < r.length - 1; c++) l = L(this, d[s + c], t, c), l === H && (l = this._$AH[c]), o ||= !X(l) || l !== this._$AH[c], l === h ? e = h : e !== h && (e += (l ?? "") + r[c + 1]), this._$AH[c] = l;
    }
    o && !n && this.j(e);
  }
  j(e) {
    e === h ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class Zi extends he {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === h ? void 0 : e;
  }
}
class Ji extends he {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== h);
  }
}
class Qi extends he {
  constructor(e, t, s, n, r) {
    super(e, t, s, n, r), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = L(this, e, t, 0) ?? h) === H) return;
    const s = this._$AH, n = e === h && s !== h || e.capture !== s.capture || e.once !== s.once || e.passive !== s.passive, r = e !== h && (s === h || n);
    n && this.element.removeEventListener(this.name, this, s), r && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class es {
  constructor(e, t, s) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = s;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    L(this, e);
  }
}
const ts = Pe.litHtmlPolyfillSupport;
ts?.(Z, J), (Pe.litHtmlVersions ??= []).push("3.3.3");
const is = (i, e, t) => {
  const s = t?.renderBefore ?? e;
  let n = s._$litPart$;
  if (n === void 0) {
    const r = t?.renderBefore ?? null;
    s._$litPart$ = n = new J(e.insertBefore(Y(), r), r, void 0, t ?? {});
  }
  return n._$AI(i), n;
};
const Ue = globalThis;
class K extends M {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = is(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return H;
  }
}
K._$litElement$ = !0, K.finalized = !0, Ue.litElementHydrateSupport?.({ LitElement: K });
const ss = Ue.litElementPolyfillSupport;
ss?.({ LitElement: K });
(Ue.litElementVersions ??= []).push("4.2.2");
const ns = { attribute: !0, type: String, converter: ae, reflect: !1, hasChanged: De }, rs = (i = ns, e, t) => {
  const { kind: s, metadata: n } = t;
  let r = globalThis.litPropertyMetadata.get(n);
  if (r === void 0 && globalThis.litPropertyMetadata.set(n, r = /* @__PURE__ */ new Map()), s === "setter" && ((i = Object.create(i)).wrapped = !0), r.set(t.name, i), s === "accessor") {
    const { name: o } = t;
    return { set(d) {
      const c = e.get.call(this);
      e.set.call(this, d), this.requestUpdate(o, c, i, !0, d);
    }, init(d) {
      return d !== void 0 && this.C(o, void 0, i, d), d;
    } };
  }
  if (s === "setter") {
    const { name: o } = t;
    return function(d) {
      const c = this[o];
      e.call(this, d), this.requestUpdate(o, c, i, !0, d);
    };
  }
  throw Error("Unsupported decorator location: " + s);
};
function F(i) {
  return (e, t) => typeof t == "object" ? rs(i, e, t) : ((s, n, r) => {
    const o = n.hasOwnProperty(r);
    return n.constructor.createProperty(r, s), o ? Object.getOwnPropertyDescriptor(n, r) : void 0;
  })(i, e, t);
}
function O(i) {
  return F({ ...i, state: !0, attribute: !1 });
}
var os = Object.defineProperty, He = (i, e, t, s) => {
  for (var n = void 0, r = i.length - 1, o; r >= 0; r--)
    (o = i[r]) && (n = o(e, t, n) || n);
  return n && os(e, t, n), n;
};
class Q extends K {
  constructor() {
    super(...arguments), this.narrow = !1;
  }
  /**
   * The last language the catalogue was set to.
   *
   * Kept so the sync is a comparison rather than an assignment on every update:
   * setting the language notifies the catalogue's subscribers, and doing that
   * on every state change would redraw the whole tree for nothing.
   */
  #e;
  /**
   * Keep the catalogue in the language of the interface.
   *
   * Called from `willUpdate`, which runs before the render of every update, so a
   * language change and the render that follows it are one pass.
   */
  syncLanguage() {
    const e = this.hass?.language;
    e === void 0 || e === this.#e || (this.#e = e, oe.setLanguage(e));
  }
  /** Translate a key in the language of the interface. */
  t(e, t) {
    return oe.t(e, t);
  }
  /** The language of the interface, for the `Intl` formatters. */
  get locale() {
    return this.hass?.language;
  }
  /** Whether the user asked for a 12-hour clock. */
  get twelveHour() {
    return this.hass?.locale?.time_format === "12";
  }
}
He([
  F({ attribute: !1 })
], Q.prototype, "hass");
He([
  F({ type: Boolean })
], Q.prototype, "narrow");
He([
  F({ attribute: !1 })
], Q.prototype, "language");
function Le(i, e) {
  customElements.get(i) === void 0 && customElements.define(i, e);
}
function y(i, e, t = 2) {
  return new Intl.NumberFormat(e, {
    minimumFractionDigits: 0,
    maximumFractionDigits: t
  }).format(i);
}
function ye(i, e) {
  return new Intl.NumberFormat(e, {
    style: "unit",
    unit: "second",
    unitDisplay: "short",
    maximumFractionDigits: 0
  }).format(i);
}
function vt(i, e = Date.now()) {
  const t = new Date(i);
  if (Number.isNaN(t.getTime()))
    return;
  const s = Math.floor((t.getTime() - e) / 1e3);
  if (!(s <= 0))
    return Math.floor(s / 60);
}
function as(i, e) {
  return new Intl.NumberFormat(e, {
    style: "unit",
    unit: "minute",
    unitDisplay: "short",
    maximumFractionDigits: 0
  }).format(i);
}
function cs(i, e, t) {
  const s = y(i, e, 1);
  return t === void 0 || t === "" ? s : `${s} ${t}`;
}
function ds(i, e, t) {
  const s = new Date(i);
  return Number.isNaN(s.getTime()) ? W() : new Intl.DateTimeFormat(e, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: t
  }).format(s);
}
function W() {
  return "—";
}
var ls = Object.defineProperty, us = (i, e, t, s) => {
  for (var n = void 0, r = i.length - 1, o; r >= 0; r--)
    (o = i[r]) && (n = o(e, t, n) || n);
  return n && ls(e, t, n), n;
};
const hs = 5, fs = 6e4;
var E;
const je = class je extends Q {
  constructor() {
    super(...arguments);
    /** The pending countdown redraw, if any. */
    Ke(this, E);
    this.thermostatId = "";
  }
  willUpdate() {
    this.syncLanguage();
  }
  disconnectedCallback() {
    this.cancelTick(), super.disconnectedCallback();
  }
  updated() {
    this.scheduleTick();
  }
  /**
   * Redraw when the displayed countdown actually changes.
   *
   * The countdown is the one value of the widget that moves without any state
   * change: a rendered "4 min" would sit there frozen until the next decision.
   * No published attribute carries a clock, so the widget owns a timer — but one
   * aligned to the minute boundary the label is stated at, not a poll every
   * second for a number that moves once a minute. The timer is cleared and
   * recomputed on every update, so a changed deadline schedules once, and a
   * widget removed from the dashboard leaves nothing running.
   */
  scheduleTick() {
    this.cancelTick();
    const s = this.budget()?.restoreAt;
    if (s === void 0)
      return;
    const n = this.nowMillis(), r = new Date(s).getTime();
    if (Number.isNaN(r) || r <= n)
      return;
    const o = vt(s, n);
    if (o === void 0)
      return;
    const d = r - n, c = o === 0 ? d : d - o * fs + 1;
    ee(this, E, window.setTimeout(
      () => {
        ee(this, E, void 0), this.requestUpdate();
      },
      Math.max(1, c)
    ));
  }
  /** Stop the countdown timer, if one is running. */
  cancelTick() {
    pe(this, E) !== void 0 && (window.clearTimeout(pe(this, E)), ee(this, E, void 0));
  }
  render() {
    const t = this.entries();
    if (t === void 0)
      return f`<p class="empty">${this.t("widget.unavailable")}</p>`;
    const s = t.slice(0, hs);
    return f`
            <h3 class="title">${this.t("widget.title")}</h3>
            ${this.budgetLine()}
            ${s.length === 0 ? f`<p class="empty">${this.t("widget.empty")}</p>` : this.table(s)}
            ${t.length > s.length ? f`<p class="more">
                          ${this.t("widget.more", { count: t.length - s.length })}
                      </p>` : h}
        `;
  }
  /**
   * The consumed budget against its maximum, or an explicit missing value.
   *
   * The line is rendered from the published facts only: the two counts are
   * shown as they are, the exhausted marker is driven by the flag the manager
   * computed, and the countdown is derived from the instant the manager stated.
   * No remainder is ever computed here — the policy accepts a bounded overshoot,
   * so a subtraction could go negative and any display of it would be wrong.
   *
   * A thermostat whose state carries no budget attribute renders the placeholder
   * rather than a zero: "no budget published" and "nothing consumed" are two
   * different facts. No countdown is rendered when no restore instant is stated,
   * because a zero there would read as "already expired".
   */
  budgetLine() {
    const t = this.budget();
    if (t === void 0)
      return f`<p class="budget" data-exhausted="unknown">
                ${this.t("widget.budget")} ${W()}
            </p>`;
    const s = y(t.consumed, this.locale, 0), n = y(t.maximum, this.locale, 0);
    return f`<p class="budget" data-exhausted=${t.exhausted ? "yes" : "no"}>
            ${this.t("widget.budget")} ${s} / ${n}
            ${t.exhausted ? f`<span class="exhausted">${this.t("widget.budget.exhausted")}</span>` : h}
            ${this.countdown(t)}
        </p>`;
  }
  /**
   * The time left before the next restore, or nothing when none is stated.
   *
   * The instant comes from the integration; the number of minutes is the one
   * subtraction the instant exists for, and it is clamped at zero by the
   * formatter, so a state read a moment after the deadline counts down no
   * further.
   */
  countdown(t) {
    const s = t.restoreAt;
    if (s === void 0)
      return h;
    const n = vt(s, this.nowMillis());
    if (n === void 0)
      return h;
    const r = n === 0 ? this.t("widget.budget.less_than_a_minute") : as(n, this.locale);
    return f`<span class="restore">
            ${this.t("widget.budget.restore", { time: r })}
        </span>`;
  }
  /** The instant the countdown is computed against, injected so a test can place it. */
  nowMillis() {
    return Date.now();
  }
  /** The budget published for this thermostat, or `undefined` when absent. */
  budget() {
    const t = this.hass;
    if (t === void 0) return;
    const s = Ae(t, this.thermostatId).climate, n = s === void 0 ? void 0 : t.states[s];
    if (n)
      return ms(n.attributes[yi]);
  }
  /** The recorded decisions of this thermostat, most recent first. */
  entries() {
    const t = this.hass;
    if (t === void 0) return;
    const s = Ae(t, this.thermostatId).climate, n = s === void 0 ? void 0 : t.states[s];
    if (!n || n.state === "unavailable" || n.state === "unknown")
      return;
    const r = n.attributes[Tt];
    if (!Array.isArray(r))
      return;
    const o = [];
    for (const d of r) {
      const c = ps(d);
      c !== void 0 && o.push(c);
    }
    return o.reverse();
  }
  /** The table of the decisions shown. */
  table(t) {
    return f`
            <table class="entries">
                <thead>
                    <tr>
                        <th scope="col">${this.t("widget.column.time")}</th>
                        <th scope="col">${this.t("widget.column.equipment")}</th>
                        <th scope="col">${this.t("widget.column.value")}</th>
                        <th scope="col">${this.t("widget.column.verdict")}</th>
                    </tr>
                </thead>
                <tbody>
                    ${t.map(
      (s) => f`
                            <tr>
                                <td>${ds(s.at, this.locale, this.twelveHour)}</td>
                                <td>${s.equipment === "" ? W() : s.equipment}</td>
                                <td>${this.valueText(s.value)}</td>
                                <td>
                                    <span
                                        class="verdict"
                                        data-verdict=${s.verdict}
                                        title=${s.reason}
                                    >
                                        ${this.verdictText(s.verdict)}
                                    </span>
                                </td>
                            </tr>
                        `
    )}
                </tbody>
            </table>
        `;
  }
  /** A reported value, or the placeholder when the integration recorded none. */
  valueText(t) {
    return t == null ? W() : typeof t == "number" && Number.isFinite(t) ? new Intl.NumberFormat(this.locale, {
      maximumFractionDigits: 2
    }).format(t) : typeof t == "string" ? t : W();
  }
  /**
   * The label of a verdict.
   *
   * A verdict outside the vocabulary this bundle knows is shown as its raw
   * code: hiding the row would claim the policy decided nothing, which is worse
   * than showing a code the catalogue has not caught up with.
   */
  verdictText(t) {
    return Ni(t) ? this.t(`verdict.${t}`) : t;
  }
};
E = new WeakMap(), je.styles = Ie`
        :host {
            display: block;
            min-width: 0;
            overflow-x: auto;
        }
        .title {
            margin: 0 0 8px;
        }
        .budget {
            margin: 0 0 8px;
            font-variant-numeric: tabular-nums;
        }
        .budget[data-exhausted="yes"] {
            font-weight: bold;
        }
        .exhausted {
            margin-inline-start: 6px;
        }
        .restore {
            margin-inline-start: 6px;
            opacity: 0.8;
        }
        .entries {
            width: 100%;
            text-align: start;
            border-spacing: 8px 4px;
        }
        .entries th {
            text-align: start;
        }
        .entries td {
            overflow-wrap: anywhere;
        }
    `;
let de = je;
us([
  F({ type: String, attribute: "thermostat-id" })
], de.prototype, "thermostatId");
Le("vtherm-follow-device-changes-widget", de);
function ps(i) {
  if (typeof i != "object" || i === null)
    return;
  const e = i, t = e.at, s = e.verdict;
  if (!(typeof t != "string" || typeof s != "string"))
    return {
      at: t,
      equipment: typeof e.equipment == "string" ? e.equipment : "",
      value: e.value,
      verdict: s,
      reason: typeof e.reason == "string" ? e.reason : ""
    };
}
function ms(i) {
  if (typeof i != "object" || i === null)
    return;
  const e = i, t = e.consumed, s = e.maximum, n = e.exhausted;
  if (typeof t != "number" || !Number.isFinite(t) || typeof s != "number" || !Number.isFinite(s) || typeof n != "boolean")
    return;
  const r = e.restore_at;
  return {
    consumed: t,
    maximum: s,
    exhausted: n,
    reason: typeof e.reason == "string" ? e.reason : "",
    ...typeof r == "string" ? { restoreAt: r } : {}
  };
}
const gs = "timeout";
function _s() {
  return { code: gs };
}
async function qe(i) {
  let e;
  const t = new Promise((s, n) => {
    e = setTimeout(() => n(_s()), Ri);
  });
  try {
    return await Promise.race([i, t]);
  } finally {
    e !== void 0 && clearTimeout(e);
  }
}
function Ft(i) {
  return i === void 0 ? {} : { [Te]: i };
}
async function vs(i, e) {
  const t = await qe(
    i.callWS({
      type: bi,
      ...Ft(e)
    })
  );
  return Fe(t);
}
async function ys(i, e, t, s, n) {
  const r = await qe(
    i.callWS({
      type: wi,
      ...Ft(e),
      [Ce]: t,
      [Oe]: s,
      [Ot]: n
    })
  ), o = Fe(r), d = r[Ti], c = As(r[Ei]);
  return d === !0 ? { ...o, saved: !0, applied: r[Ct] === !0, errors: {} } : { ...o, saved: !1, errors: c };
}
async function $s(i, e, t, s, n) {
  const r = await qe(i.callWS({
    type: xi,
    [Te]: e,
    [Ce]: t,
    [Oe]: s,
    [Ai]: n
  }));
  return { ...Fe(r), applied: r[Ct] === !0 };
}
function yt(i) {
  if (typeof i != "object" || i === null)
    return;
  const e = i.code;
  if (typeof e == "string" && e !== "")
    return e;
  const t = i.data;
  if (typeof t == "object" && t !== null) {
    const s = t.code;
    if (typeof s == "string" && s !== "")
      return s;
  }
}
function Fe(i) {
  return {
    thermostat: $t(i[Te]),
    scope: xs(i[Ce]),
    entryId: $t(i[Oe]),
    values: jt(i[Ot]),
    fields: bs(i[Si])
  };
}
function bs(i) {
  if (!Array.isArray(i))
    return [];
  const e = [];
  for (const t of i) {
    if (typeof t != "object" || t === null)
      continue;
    const s = t, n = s.key, r = s.kind;
    typeof n != "string" || typeof r != "string" || e.push({
      key: n,
      kind: r,
      ...ws(s)
    });
  }
  return e;
}
function ws(i) {
  const e = {}, t = $e(i.min);
  t !== void 0 && (e.min = t);
  const s = $e(i.max);
  s !== void 0 && (e.max = s);
  const n = $e(i.step);
  n !== void 0 && (e.step = n);
  const r = Ss(i.unit);
  return r !== void 0 && (e.unit = r), e;
}
function xs(i) {
  return Dt(i) ? i : A;
}
function jt(i) {
  return typeof i != "object" || i === null || Array.isArray(i) ? {} : i;
}
function As(i) {
  const e = jt(i), t = {};
  for (const [s, n] of Object.entries(e))
    typeof n == "string" && (t[s] = n);
  return t;
}
function $t(i) {
  return typeof i == "string" ? i : null;
}
function Ss(i) {
  return typeof i == "string" ? i : void 0;
}
function $e(i) {
  return typeof i == "number" && Number.isFinite(i) ? i : void 0;
}
function Es(i) {
  if (i.kind === kt)
    return { type: "boolean", key: i.key, required: !0 };
  if (i.kind === Ci) {
    const e = { type: "integer", key: i.key, required: !0 };
    return i.min !== void 0 && (e.min = i.min), i.max !== void 0 && (e.max = i.max), i.step !== void 0 && (e.step = i.step), i.unit !== void 0 && (e.unit = i.unit), e;
  }
  return { type: "text", key: i.key, required: !0 };
}
function Ts(i) {
  return hi(Es(i));
}
const V = 2 * Ee, q = 80, Cs = 105, Os = 60, ks = [
  { atSec: 0, value: v },
  { atSec: 3, value: v + Di },
  { atSec: 8, value: v + Ee },
  { atSec: 11, value: v + Ee },
  { atSec: 20, value: v + V },
  { atSec: 35, value: v + V + 1 },
  { atSec: 49, value: v + V + 2 },
  { atSec: q + 2, value: v + V + 3 },
  { atSec: q + 11, value: v + V + 4 }
], Ns = 3, Rs = 1, Is = 7, Ds = {
  [Nt]: { min: 1, max: Os },
  [ke]: { min: 0, max: 120 },
  [Rt]: { min: 0, max: 20 },
  [le]: { min: 0, max: 5 }
};
function Ps(i) {
  const e = [], t = (n, r) => {
    const o = qs(i[n]), d = Ds[n];
    return o === void 0 ? (e.push({
      key: n,
      reason: bt(i[n]) ? "missing" : "out_of_bounds",
      shown: r,
      raw: i[n]
    }), r) : d === void 0 ? o : o < d.min ? (e.push({
      key: n,
      reason: "out_of_bounds",
      shown: d.min,
      raw: o
    }), d.min) : o > d.max ? (e.push({
      key: n,
      reason: "out_of_bounds",
      shown: d.max,
      raw: o
    }), d.max) : o;
  }, s = (n, r) => {
    const o = i[n];
    return typeof o == "boolean" ? o : (e.push({
      key: n,
      reason: bt(o) ? "missing" : "out_of_bounds",
      shown: r,
      raw: o
    }), r);
  };
  return {
    values: {
      candidateDelaySec: t(Nt, 5),
      offSettleDelaySec: t(ke, 15),
      maxInducedCommands: t(Rt, 10),
      ambiguityStepRatio: t(le, 1),
      restartOnDuplicate: s(It, !1)
    },
    examples: e
  };
}
function Ms(i) {
  const { values: e, examples: t } = Ps(i);
  return { values: e, scenario: Us(e), examples: t };
}
function Us(i) {
  const e = [], t = [];
  let s = 0, n;
  const r = (l) => {
    n === void 0 || n.report.atSec + i.candidateDelaySec > l || (t.push(Hs(n.report, i.candidateDelaySec, n.index)), s += 1, n = void 0);
  }, o = () => {
    if (!n) return;
    const l = e[n.index];
    l && (e[n.index] = { ...l, verdict: "dropped" }), n = void 0;
  };
  for (const [l, a] of ks.entries()) {
    r(a.atSec);
    let u, p = null;
    a.value === v ? (o(), u = "echo") : i.ambiguityStepRatio > 0 && Math.abs(a.value - v) <= i.ambiguityStepRatio * Ii ? (o(), u = "ambiguous") : Ls(a.atSec, i.offSettleDelaySec) ? (o(), u = "settling") : s >= i.maxInducedCommands ? u = "budget_exhausted" : n?.report.value === a.value && !i.restartOnDuplicate ? (u = "ignored", p = It) : l === Ns && !n && t.at(-1)?.key === l - 1 ? u = "echo" : (o(), n = { index: l, report: a }, u = "applied"), l === Rs && i.ambiguityStepRatio === 0 && (p = le), l === Is && i.offSettleDelaySec === 0 && (p = ke), e.push({
      atSec: a.atSec,
      value: a.value,
      verdict: u,
      neutralizedBy: p
    });
  }
  r(1 / 0);
  const d = t.at(-1), c = Math.max(
    Cs,
    (d?.atSec ?? 0) + 4,
    q + i.offSettleDelaySec + 4
  );
  return {
    delaySec: i.candidateDelaySec,
    reports: e,
    commands: t,
    off: { atSec: q, windowSec: i.offSettleDelaySec },
    spanSec: c
  };
}
function Hs(i, e, t) {
  return {
    key: t,
    atSec: i.atSec + e,
    fromSec: i.atSec,
    // One unit per sent command: a command that is not sent consumes nothing,
    // which is what makes a zero budget draw no marker at all.
    budget: 1,
    // The interval the debounce opens, compared with the hold limit of the
    // thermostat: a longer delay would let a timed-preset expiration resume
    // before the decision lands.
    exceedsHoldLimit: e > U
  };
}
function Ls(i, e) {
  return e <= 0 ? !1 : i >= q && i <= q + e;
}
function bt(i) {
  return i == null || i === "";
}
function qs(i) {
  if (typeof i == "number")
    return Number.isFinite(i) ? i : void 0;
  if (typeof i == "string" && i.trim() !== "") {
    const e = Number(i);
    return Number.isFinite(e) ? e : void 0;
  }
}
const be = 360, wt = 140, ie = 18, xt = 18, se = 44, I = 92, B = 7, we = 8, Fs = 124, D = 112, js = 6;
function zs(i) {
  const { scenario: e, language: t, unit: s, examples: n, t: r } = i, o = be - ie - xt, d = Math.max(e.spanSec, 1), c = (a) => ie + Math.min(Math.max(a, 0), d) / d * o, l = Bs(d);
  return f`
        <svg
            class="diagram"
            viewBox="0 0 ${be} ${wt}"
            role="img"
            aria-label=${r("scenario.title")}
            preserveAspectRatio="xMidYMid meet"
        >
            ${e.off.windowSec > 0 ? te`
                          <rect
                              class="d-area-warn"
                              x=${c(e.off.atSec)}
                              y=${we}
                              width=${Math.max(c(e.off.atSec + e.off.windowSec) - c(e.off.atSec), 0)}
                              height=${Fs - we}
                          />
                      ` : h}

            <line
                class="d-axis"
                x1=${ie}
                y1=${D}
                x2=${be - xt}
                y2=${D}
            />
            ${l.map(
    (a) => te`
                    <line
                        class="d-grid"
                        x1=${c(a)}
                        y1=${D - 3}
                        x2=${c(a)}
                        y2=${D + 3}
                    />
                    <text class="d-text d-text-small" x=${c(a)} y=${D + 14}>
                        ${ye(a, t)}
                    </text>
                `
  )}

            <line
                class="d-limit"
                x1=${c(e.off.atSec)}
                y1=${we}
                x2=${c(e.off.atSec)}
                y2=${D}
            />

            ${e.reports.map((a, u) => {
    const p = c(a.atSec), m = a.neutralizedBy !== null, _ = r(`verdict.${a.verdict}`);
    return te`
                    <g
                        class=${m ? "d-mark d-recessive" : "d-mark"}
                        data-verdict=${a.verdict}
                    >
                        <title>${_}</title>
                        <line
                            class="d-mark"
                            x1=${p}
                            y1=${se}
                            x2=${p}
                            y2=${se - B}
                        />
                        <path class="d-mark" d="M ${p} ${se - B} l -3 5 l 6 0 z" />
                        <text class="d-text d-text-small" x=${p} y=${se + 11 + u % 2 * 11}>
                            ${y(u + 1, t, 0)}
                        </text>
                    </g>
                `;
  })}
            ${e.commands.map((a) => {
    const u = c(a.atSec);
    return te`
                    <g class="d-mark" data-command=${a.key}>
                        <line
                            class="d-mark"
                            x1=${u}
                            y1=${I}
                            x2=${u}
                            y2=${I + B}
                        />
                        <path class="d-mark" d="M ${u} ${I + B} l -3 -5 l 6 0 z" />
                        <line
                            class="d-area-ctx"
                            x1=${c(a.fromSec)}
                            y1=${I - 8}
                            x2=${u}
                            y2=${I - 8}
                        />
                        <title>${r("scenario.budget", { count: y(a.budget, t, 0) })}
                            ${a.exceedsHoldLimit ? r("scenario.hold_limit", { limit: y(U, t, 0) }) : ""}
                        </title>
                        <text class="d-text d-text-small" x=${u} y=${I + B + 10}>
                            ${y(a.budget, t, 0)}
                        </text>
                    </g>
                `;
  })}

            <text class="d-text d-text-small" x=${ie} y=${wt - 2}>
                ${r("scenario.axis_time")}
            </text>
        </svg>
        <p class="diagram-key">${r("scenario.budget", { count: y(1, t, 0) })}</p>
        ${e.off.windowSec > 0 ? f`<p class="diagram-key">${r("scenario.window", {
    delay: ye(e.off.windowSec, t)
  })}</p>` : h}
        ${e.delaySec > U ? f`<p class="warning">${r("scenario.hold_limit", { limit: y(U, t, 0) })}</p>` : h}
        <ol class="diagram-reports">
            ${e.reports.map((a) => f`<li class=${a.neutralizedBy ? "d-recessive" : ""}>
                ${ye(a.atSec, t)} · ${cs(a.value, t, s)} ·
                ${r(`verdict.${a.verdict}`)}
                ${a.neutralizedBy ? f`<small>${r("scenario.disabled_by", {
    field: r(`field.${a.neutralizedBy}`)
  })}</small>` : h}
            </li>`)}
        </ol>

        ${n.length > 0 ? f`
                      <ul class="examples d-example">
                          ${n.map(
    (a) => f`
                                  <li class="example">
                                      ${a.reason === "missing" ? r("scenario.example_missing", {
      field: r(
        `field.${a.key}`
      )
    }) : r("scenario.example_of_bounds", {
      field: r(
        `field.${a.key}`
      ),
      value: y(
        typeof a.shown == "number" ? a.shown : a.shown ? 1 : 0,
        t,
        Ws(a.key)
      )
    })}

                                  </li>
                              `
  )}
                      </ul>
                  ` : h}
    `;
}
const Vs = Ie`
    .diagram {
        display: block;
        width: 100%;
        max-height: 260px;
        color: var(--primary-text-color, CanvasText);
    }
    .diagram .d-axis, .diagram .d-grid { stroke: currentColor; }
    .diagram .d-limit { stroke: var(--warning-color, currentColor); stroke-dasharray: 3 2; }
    .diagram .d-area-warn { fill: var(--warning-color, currentColor); fill-opacity: 0.18; }
    .diagram .d-area-ctx { stroke: var(--primary-color, currentColor); stroke-dasharray: 3 2; }
    .diagram .d-mark line, .diagram .d-mark path { stroke: var(--primary-color, currentColor); }
    .diagram .d-mark path { fill: var(--primary-color, currentColor); }
    .diagram .d-text { fill: currentColor; font-size: 8px; }
    .diagram .d-text-small { text-anchor: middle; }
    .diagram > .d-text:last-child { text-anchor: start; }
    .diagram .d-recessive { opacity: 0.6; }
    .diagram-key, .diagram-reports { font-size: 0.85rem; }
    .diagram-reports { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr)); gap: 4px 24px; }
    .diagram-reports small { display: block; }
    .diagram-reports .d-recessive { color: var(--secondary-text-color); }
`;
function Bs(i) {
  const e = i / js, s = [1, 2, 5, 10, 15, 30, 60, 120].find((r) => r >= e) ?? 120, n = [];
  for (let r = 0; r <= i; r += s)
    n.push(r);
  return n;
}
function Ws(i) {
  return i === le ? 1 : 0;
}
var Gs = Object.defineProperty, w = (i, e, t, s) => {
  for (var n = void 0, r = i.length - 1, o; r >= 0; r--)
    (o = i[r]) && (n = o(e, t, n) || n);
  return n && Gs(e, t, n), n;
};
const ze = class ze extends Q {
  constructor() {
    super(...arguments), this.thermostatId = "", this.effective = void 0, this.edits = {}, this.fieldErrors = {}, this.saving = !1, this.feedback = void 0, this.loadError = void 0, this.loaded = !1, this.requestVersion = 0, this.hadHass = !1, this.selectorsReady = !1;
  }
  connectedCallback() {
    super.connectedCallback(), this.requestUpdate(), vi().then(() => {
      this.isConnected && (this.selectorsReady = customElements.get("ha-selector") !== void 0);
    });
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this.requestVersion++, this.loadedFor = void 0;
  }
  get isCentral() {
    return !1;
  }
  willUpdate(e) {
    super.willUpdate(e), this.syncLanguage(), (this.thermostatId !== this.loadedFor || !this.hadHass && this.hass !== void 0) && (this.loadedFor = this.thermostatId, this.hadHass = this.hass !== void 0, this.resetState(), this.load());
  }
  render() {
    if (!this.loaded)
      return f`<ha-card>
                <div class="card-content">
                    <h3 class="title">${this.t("contribution.card.title")}</h3>
                    <p class="loading">${this.t("config.loading")}</p>
                </div>
            </ha-card>`;
    if (this.effective === void 0)
      return f`<ha-card>
                <div class="card-content">
                    <h3 class="title">${this.t("contribution.card.title")}</h3>
                    <p class="error">${this.loadError ?? this.t("error.unknown")}</p>
                    <div class="card-actions">
                        <button class="primary" @click=${this.retry}>
                            ${this.t("config.retry")}
                        </button>
                    </div>
                </div>
            </ha-card>`;
    const e = Ms(this.currentValues());
    return f`
            <ha-card>
                <div class="card-content">
                    <h3 class="title">${this.t("contribution.card.title")}</h3>
                    <p class="scope">${this.scopeText()}</p>
                    ${this.renderScopeAction()}

                    <div class="fields">
                        ${this.effective.fields.map((t) => this.field(t))}
                    </div>

                    <section class="scenario">
                        <h4 class="scenario-title">${this.t("scenario.title")}</h4>
                        ${zs({
      scenario: e.scenario,
      language: this.locale,
      unit: this.temperatureUnit(),
      examples: e.examples,
      t: (t, s) => this.t(t, s)
    })}
                    </section>

                    ${this.feedbackText()}

                    <div class="card-actions">
                        <button ?disabled=${!this.dirty || this.saving} @click=${this.discard}>
                            ${this.t("config.discard")}
                        </button>
                        <button
                            class="primary"
                            ?disabled=${!this.dirty || this.saving || this.readOnly}
                            @click=${this.save}
                        >
                            ${this.saving ? this.t("config.saving") : this.t("config.save")}
                        </button>
                    </div>
                </div>
            </ha-card>
        `;
  }
  updated() {
    this.setAttribute("data-dirty", this.dirty ? "true" : "false");
  }
  /** The effective values, as the server reported them. */
  currentValues() {
    return { ...this.effective?.values ?? {}, ...this.edits };
  }
  /** The fields the user actually edited, compared with the effective values. */
  get changes() {
    const e = this.effective?.values ?? {}, t = {};
    for (const [s, n] of Object.entries(this.edits))
      n !== e[s] && (t[s] = n);
    return t;
  }
  /** Whether the draft holds something the effective configuration does not. */
  get dirty() {
    return Object.keys(this.changes).length > 0;
  }
  /** The thermostat to name in a command, or `undefined` for the global entry. */
  get targetThermostat() {
    return this.isCentral ? void 0 : this.thermostatId;
  }
  /** Whether the card is read-only, because nothing owns the values yet. */
  get readOnly() {
    return this.effective?.entryId == null || this.effective.scope !== (this.isCentral ? P : A);
  }
  renderScopeAction() {
    if (this.isCentral || this.effective?.entryId == null) return h;
    const e = this.effective.scope === A;
    return f`<button class="scope-action" ?disabled=${this.saving} @click=${this.toggleScope}>
            ${this.t(e ? "config.use_central" : "config.personalize")}
        </button>`;
  }
  async toggleScope() {
    const e = this.effective, t = this.hass, s = this.targetThermostat;
    if (this.saving || !t || !s || e?.entryId == null || e.scope === Se) return;
    const n = e.scope === A ? P : A;
    if (n === P && !window.confirm(this.t(this.dirty ? "config.confirm_central_dirty" : "config.confirm_central"))) return;
    const r = ++this.requestVersion;
    this.saving = !0, this.feedback = void 0;
    try {
      const o = await $s(t, s, e.scope, e.entryId, n);
      if (!this.isCurrent(r, s)) return;
      this.effective = o, this.edits = {}, this.fieldErrors = {}, this.showMutationResult(o.applied);
    } catch (o) {
      this.isCurrent(r, s) && this.showFailure(o);
    } finally {
      this.isCurrent(r, s) && (this.saving = !1);
    }
  }
  /** The text describing where the effective values come from. */
  scopeText() {
    const e = this.isCentral ? P : A, t = Dt(this.effective?.scope) ? this.effective.scope : e;
    return t === A ? this.t("config.scope.dedicated") : t === P ? this.t("config.scope.global") : this.t("config.scope.defaults");
  }
  /** One field of the grid, drawn from the server's own description. */
  field(e) {
    const t = e.key, s = this.fieldLabel(t), n = this.currentValues()[t], r = this.fieldErrors[t], o = n === void 0 || n === "", d = t === "candidate_delay_sec" && typeof n == "number" && n > U;
    return f`
            <div
                class="field"
                data-field=${t}
                data-incomplete=${o ? "true" : "false"}
                data-error=${r === void 0 ? "false" : "true"}
            >
                ${this.selectorsReady || customElements.get("ha-selector") !== void 0 ? f`<ha-selector
                    .hass=${this.hass}
                    .selector=${Ts(e)}
                    .value=${n}
                    .label=${s}
                    .disabled=${this.readOnly || this.saving}
                    @value-changed=${(c) => {
      c.stopPropagation(), this.onFieldChanged(t, c.detail.value);
    }}
                ></ha-selector>` : this.fallbackField(e, s, n)}
                <p class="helper">${this.fieldHelper(t)}</p>
                ${r === void 0 ? h : f`<p class="error">${this.errorText(r)}</p>`}
                ${d ? f`<p class="warning">
                              ${this.t("scenario.hold_limit", { limit: y(U, this.locale, 0) })}
                          </p>` : h}

                ${o ? f`<p class="warning">${this.t("config.incomplete")}</p>` : h}
            </div>
        `;
  }
  fallbackField(e, t, s) {
    return e.kind === kt ? f`<label class="fallback">${t}<input type="checkbox" .checked=${s === !0}
                    ?disabled=${this.readOnly || this.saving} @change=${(n) => {
      n.stopPropagation(), n.currentTarget instanceof HTMLInputElement && this.onFieldChanged(e.key, n.currentTarget.checked);
    }} /></label>` : f`<label class="fallback">${t}<input type="number" .value=${s == null ? "" : String(s)}
                    min=${e.min ?? h} max=${e.max ?? h} step=${e.step ?? 1}
                    ?disabled=${this.readOnly || this.saving} @input=${(n) => {
      n.stopPropagation(), n.currentTarget instanceof HTMLInputElement && this.onFieldChanged(e.key, n.currentTarget.value === "" ? "" : n.currentTarget.valueAsNumber);
    }} /></label>`;
  }
  /** The label of a field, from the catalogue. */
  fieldLabel(e) {
    return this.t(`field.${e}`);
  }
  /** The helper text of a field, from the catalogue. */
  fieldHelper(e) {
    return this.t(`field.${e}.helper`);
  }
  /** The translated text of a server error code. */
  errorText(e) {
    return [
      "unknown_field",
      "invalid_type",
      "out_of_range",
      "invalid_values",
      "no_config_entry",
      "invalid_target",
      "stale_config",
      "scope_change_failed",
      "unauthorized",
      "timeout"
    ].includes(e) ? this.t(`error.${e}`) : this.t("error.unknown");
  }
  /** The feedback, rendered as a message above the actions. */
  feedbackText() {
    const e = this.feedback;
    return e === void 0 ? h : f`<p class=${e.kind} role="status">${e.text}</p>`;
  }
  /** The unit of the instance's temperatures, when it is published. */
  temperatureUnit() {
    return this.hass?.config?.unit_system?.temperature;
  }
  /**
   * Record an edit.
   *
   * The field is written into the draft even when it equals the effective
   * value: the diff is taken later, so a value typed back to its original is
   * simply no longer part of the payload.
   */
  onFieldChanged(e, t) {
    if (!(this.readOnly || this.saving)) {
      if (this.edits = { ...this.edits, [e]: t }, this.fieldErrors[e] !== void 0) {
        const s = { ...this.fieldErrors };
        delete s[e], this.fieldErrors = s;
      }
      this.feedback = void 0, this.requestUpdate();
    }
  }
  /** Discard every edit, restoring the effective values. */
  discard() {
    this.saving || (this.edits = {}, this.fieldErrors = {}, this.feedback = {
      kind: "info",
      text: this.t("config.discarded")
    }, this.requestUpdate());
  }
  /** Write the changed fields only. */
  async save() {
    const e = this.changes, t = this.hass, s = this.effective, n = this.targetThermostat;
    if (Object.keys(e).length === 0 || this.saving || this.readOnly || !t || s?.entryId == null || s.scope === Se)
      return;
    const r = ++this.requestVersion;
    this.saving = !0, this.feedback = void 0;
    try {
      const o = await ys(t, n, s.scope, s.entryId, e);
      if (!this.isCurrent(r, n)) return;
      o.saved ? (this.effective = o, this.edits = {}, this.fieldErrors = {}, this.showMutationResult(o.applied)) : (this.effective = o, this.fieldErrors = o.errors, this.feedback = { kind: "error", text: this.t("error.invalid_values") });
    } catch (o) {
      this.isCurrent(r, n) && this.showFailure(o);
    } finally {
      this.isCurrent(r, n) && (this.saving = !1);
    }
  }
  isCurrent(e, t) {
    return this.isConnected && e === this.requestVersion && t === this.targetThermostat;
  }
  showMutationResult(e) {
    this.feedback = e ? { kind: "success", text: this.t("config.saved") } : { kind: "warning", text: this.t("config.not_applied") };
  }
  showFailure(e) {
    this.feedback = { kind: "error", text: this.errorText(yt(e) ?? "") };
  }
  /**
   * Read the effective configuration.
   *
   * The read is bounded here rather than left to the dashboard: a card
   * receives a copy of a plain `hass` object, so the `withTimeout` the shell
   * applies to its own client does not cover this call. An answer that never
   * comes would otherwise leave the card reading forever, whereas a refused or
   * expired one lands in the error state with a way out.
   *
   * Everything that can go wrong happens inside the `try`, including the guard
   * on a missing `hass`, so `loaded` is set once, in `finally`, and no path
   * can leave the card stuck on the loading message.
   *
   * An empty `thermostatId` is not a mistake here: it is how the page of the
   * central configuration asks for the global entry.
   */
  async load() {
    const e = ++this.requestVersion, t = this.targetThermostat;
    this.loaded = !1, this.loadError = void 0;
    try {
      if (this.hass === void 0) {
        this.loadError = this.t("error.unknown");
        return;
      }
      if (!this.isCentral && !t) {
        this.loadError = this.errorText("invalid_target");
        return;
      }
      const s = await vs(this.hass, t);
      this.isCurrent(e, t) && (this.effective = s);
    } catch (s) {
      if (!this.isCurrent(e, t)) return;
      const n = yt(s);
      this.loadError = n === void 0 ? this.t("error.unknown") : this.errorText(n);
    } finally {
      this.isCurrent(e, t) && (this.loaded = !0);
    }
  }
  /** Read the configuration again, after a failure. */
  retry() {
    this.hass !== void 0 && this.load();
  }
  /** Drop everything that belongs to the previous thermostat. */
  resetState() {
    this.effective = void 0, this.edits = {}, this.fieldErrors = {}, this.feedback = void 0, this.loadError = void 0, this.saving = !1, this.loaded = !1;
  }
};
ze.styles = [Ks(), Vs];
let g = ze;
w([
  F({ type: String, attribute: "thermostat-id" })
], g.prototype, "thermostatId");
w([
  O()
], g.prototype, "effective");
w([
  O()
], g.prototype, "edits");
w([
  O()
], g.prototype, "fieldErrors");
w([
  O()
], g.prototype, "saving");
w([
  O()
], g.prototype, "feedback");
w([
  O()
], g.prototype, "loadError");
w([
  O()
], g.prototype, "loaded");
w([
  O()
], g.prototype, "selectorsReady");
function Ks() {
  return Ie`
        :host {
            display: block;
        }
        .card-content {
            padding: 16px;
            container-type: inline-size;
            container-name: card;
        }
        .title {
            margin: 0 0 4px;
            font-size: 1.1rem;
            font-weight: 500;
        }
        .scope {
            margin: 0 0 16px;
            color: var(--secondary-text-color);
            font-size: 0.85rem;
        }
        .scope-action { margin-bottom: 16px; }
        .fallback { display: grid; gap: 4px; }
        .fallback input { max-width: 100%; }
        .fields {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px 16px;
            /* A cell may not push the grid wider than the card: minmax(0, 1fr)
               lets a long selector shrink instead of clipping its own content. */
        }
        .field {
            min-width: 0;
        }
        .field[data-error="true"] ha-selector {
            --input-error-color: var(--error-color);
        }
        .helper,
        .error,
        .warning,
        .info,
        .success,
        .loading,
        .more {
            margin: 4px 0 0;
            font-size: 0.8rem;
            line-height: 1.3;
        }
        .helper {
            color: var(--secondary-text-color);
        }
        .error {
            color: var(--error-color);
        }
        .warning {
            color: var(--warning-color);
        }
        .info {
            color: var(--secondary-text-color);
        }
        .success {
            color: var(--success-color);
        }
        .scenario {
            margin-top: 16px;
        }
        .scenario-title {
            margin: 0 0 4px;
            font-size: 0.9rem;
            font-weight: 500;
        }
        .card-actions {
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 8px;
            margin-top: 16px;
        }
        button {
            font: inherit;
            padding: 6px 14px;
            border: 1px solid var(--divider-color);
            border-radius: 4px;
            background: none;
            color: var(--primary-text-color);
            cursor: pointer;
        }
        button.primary {
            border-color: var(--primary-color);
            color: var(--primary-color);
        }
        button:disabled {
            opacity: 0.5;
            cursor: default;
        }
        @container card (max-width: 620px) {
            .fields {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
        @container card (max-width: 380px) {
            .fields {
                grid-template-columns: minmax(0, 1fr);
            }
        }
    `;
}
class Ys extends g {
  get isCentral() {
    return !0;
  }
}
Le("vtherm-follow-device-changes-card", g);
Le("vtherm-follow-device-changes-central-card", Ys);
const Xs = "vtherm-follow-device-changes-widget", Zs = "vtherm-follow-device-changes-card", Js = "vtherm-follow-device-changes-central-card";
function zt(i) {
  return i.thermostatType === $i;
}
function Qs(i) {
  if (!zt(i))
    return !1;
  const e = Ae(i.hass, i.thermostatId).climate, t = e === void 0 ? void 0 : i.hass.states[e];
  return t === void 0 || t.state === "unavailable" || t.state === "unknown" ? !1 : Array.isArray(t.attributes[Tt]);
}
function rn(i) {
  return i.thermostatId;
}
let At = !1;
function en() {
  At || (At = !0, ri({
    id: b,
    translations: oe,
    contributions: {
      thermostat_widget: [
        {
          id: `${b}.widget`,
          component: Xs,
          visible: Qs,
          placement: { last: !0 },
          size: { columns: 2 }
        }
      ],
      thermostat_config: [
        {
          id: `${b}.config`,
          component: Zs,
          visible: zt,
          // The card owns its save bar: the values it writes are the
          // plugin's own entries, and a write carries a scope the
          // dashboard's draft does not know about.
          save_actions: "component",
          group: tt.features,
          title: "contribution.card.title",
          icon: "mdi:thermostat-auto",
          placement: { last: !0 }
        }
      ],
      general_config: [
        {
          id: `${b}.general`,
          component: Js,
          // No `visible`: this page belongs to the installation, not
          // to a thermostat, so there is nothing to check.
          save_actions: "component",
          group: tt.features,
          title: "contribution.card.title",
          icon: "mdi:thermostat-auto",
          placement: { last: !0 }
        }
      ]
    }
  }));
}
en();
export {
  Zs as CARD_TAG,
  Js as CENTRAL_CARD_TAG,
  Xs as WIDGET_TAG,
  en as install,
  Qs as showsWidget,
  zt as supportsThermostat,
  rn as thermostatOf
};
