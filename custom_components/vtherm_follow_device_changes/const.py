"""Constants for the VTherm follow-device-changes plugin.

Three things are declared here, and each one exists once:

1. the integration identity (:data:`DOMAIN`), which is also the config-entry
   domain, the entity platform name and the ``hass.data`` namespace;
2. the **declared field table** (:data:`CONFIG_FIELDS`), the single ordered
   description of every setting — its kind, bounds, step and unit — consumed by
   the config flow, the options flow and, later, the dashboard write path, so
   that the form cannot drift from the validator;
3. the **built-in defaults** (:data:`DEFAULT_OPTIONS`), keyed by config key, so
   that a default is declared next to the bound that constrains it.

The entry shapes are declared here too, because the store, the flow and the
tests all have to agree on how a global entry is told apart from a dedicated
one: the global entry is identified by its **fixed unique id** (the domain
itself), never by its title, which the user can change.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Integration identity
# ---------------------------------------------------------------------------

#: Domain of the integration. It is the Home Assistant domain, the config-entry
#: domain, the entity platform name and the ``hass.data`` namespace: one value,
#: declared once, re-exported by ``__init__.py``.
DOMAIN = "vtherm_follow_device_changes"

#: Domain of the thermostat integration the plugin serves.
VT_DOMAIN = "versatile_thermostat"

#: Config-entry key holding the thermostat type of a thermostat integration
#: entry. The plugin reads it, never writes it: eligibility is a fact of the
#: thermostat, not a setting of this integration.
CONF_THERMOSTAT_TYPE = "thermostat_type"

#: The only thermostat type that drives underlying ``climate`` entities, and
#: therefore the only one the plugin serves. Valve regulation is *not* excluded:
#: it is a regulation mode of an ``over_climate`` thermostat, not another type.
THERMOSTAT_TYPE_CLIMATE = "thermostat_over_climate"

#: Shown in place of the type when a thermostat declares none. The refusal must
#: name a reason even then: an untyped thermostat is not an ``over_climate``.
THERMOSTAT_TYPE_UNKNOWN = "unknown"

# ---------------------------------------------------------------------------
# Config entry shapes
# ---------------------------------------------------------------------------

#: Unique id of the installation-wide **global** entry. It is the domain itself:
#: a fixed, installation-wide identifier, so the entry stays recognisable after
#: a rename and a second global instance is impossible.
GLOBAL_ENTRY_UNIQUE_ID = DOMAIN

#: Title of the global entry, shown in the integrations list. It names the
#: installation-wide defaults, never a thermostat.
GLOBAL_ENTRY_TITLE = "VTherm Follow Device Changes"

#: Key holding the targeted thermostat's unique id on a **dedicated** entry.
#: It is not a setting; the field table never declares it.
CONF_TARGET_VTHERM = "target_vtherm_unique_id"

#: Key used by the config flow's thermostat selector.
CONF_TARGET_ENTITY = "target_entity"

#: Prefix of a dedicated entry's unique id: ``<domain>-<thermostat unique id>``.
DEDICATED_UNIQUE_ID_PREFIX = f"{DOMAIN}-"

# ---------------------------------------------------------------------------
# The follow switch
# ---------------------------------------------------------------------------

#: Platform of the per-thermostat switch.
PLATFORM_SWITCH = "switch"

#: Suffix of the switch unique id: ``<thermostat unique id>_follow_device_changes``.
#: The thermostat unique id is the stable reference, so renaming the thermostat
#: or its entity never changes the identity of the switch.
ENTITY_SWITCH_SUFFIX = "follow_device_changes"

#: Suffix of the **historical** unique id of the core switch this plugin takes
#: over. Provenance: ``versatile_thermostat/switch.py`` builds
#: ``f"{device_name}_follow_underlying_temp_change"``. The suffix is matched
#: against registry entries of the thermostat device to find the identifier to
#: adopt; the prefix is a *device name*, which the user can rename, so only the
#: suffix is a reliable discriminator.
HISTORICAL_SWITCH_UNIQUE_ID_SUFFIX = "_follow_underlying_temp_change"

#: Key of the adoption flag stored in the entity registry options of the switch.
#: Once set, the whole adoption path is skipped on later runs: the identifier is
#: already the right one, whatever the historical entries look like by then.
CONF_ENTITY_IDS_ADOPTED = "entity_ids_adopted"

#: Translation key of the switch, used as its ``translation_key``.
SWITCH_TRANSLATION_KEY = ENTITY_SWITCH_SUFFIX

#: Delay before retrying an adoption that had to be deferred, in seconds. The
#: previous implementation may still own the historical identifier until its own
#: setup finishes; a retry shortly after is enough and does not need a reload.
ADOPTION_RETRY_DELAY_SEC = 30

#: How many times a deferred adoption is retried before giving up until the next
#: registry change. The identifier is normally freed within the first retry; the
#: bound exists so a thermostat whose identifier stays taken forever does not
#: schedule a timer for the lifetime of the installation.
ADOPTION_RETRY_MAX_ATTEMPTS = 5

# ---------------------------------------------------------------------------
# hass.data layout
# ---------------------------------------------------------------------------

#: Callbacks adding entities, by plugin entry id then platform.
DATA_ADD_ENTITIES = "add_entities"

#: Thermostats whose switch was created, with the id of the hosting entry.
DATA_CREATED = "created"

#: Live switches, by thermostat unique id.
DATA_ENTITIES = "entities"

#: Thermostats known to be ineligible, so a repeated load does not retry.
DATA_INELIGIBLE = "ineligible"

#: Live managers, by thermostat unique id.
DATA_MANAGERS = "managers"

#: Whether the feature-manager factory was already registered with
#: ``vtherm_api``. It makes the registration idempotent across a reload: the
#: shared registry survives the unload of this integration, so a second
#: registration would be redundant, and an unconditional one would overwrite a
#: factory another instance already put there.
DATA_FACTORY_REGISTERED = "factory_registered"

#: Loaded plugin entries, by entry id, for the shared integration lifecycle.
DATA_ENTRIES = "entries"

#: Entry ids currently unloading: a create triggered by a leftover event must
#: not resurrect an entity of an entry that is going away.
DATA_UNLOADING = "unloading"

#: Pending adoption retries, by thermostat unique id: the canceller of the
#: scheduled attempt and how many attempts were already made. A deferred adoption
#: is retried on this timer, never by reloading the integration.
DATA_ADOPTION_RETRIES = "adoption_retries"

#: Unsubscribe callbacks of the lifecycle listeners, released on unload.
DATA_UNSUBSCRIBERS = "unsubscribers"

# ---------------------------------------------------------------------------
# Config keys
# ---------------------------------------------------------------------------

#: Debounce applied to an observed change before it becomes a demand.
CONF_CANDIDATE_DELAY_SEC = "candidate_delay_sec"

#: Window after an OFF was sent during which an observed setpoint is ignored.
CONF_OFF_SETTLE_DELAY_SEC = "off_settle_delay_sec"

#: Maximum number of commands the plugin may induce for one thermostat.
CONF_MAX_INDUCED_COMMANDS = "max_induced_commands"

#: Period without an induced command after which the budget is restored.
#: ``0`` disables the automatic reset, leaving only a user gesture.
CONF_BUDGET_RESET_DELAY_SEC = "budget_reset_delay_sec"

#: Tolerance, in equipment steps, below which a setpoint is ambiguous.
CONF_AMBIGUITY_STEP_RATIO = "ambiguity_step_ratio"

#: Whether an identical repeated report restarts the debounce deadline.
CONF_RESTART_CANDIDATE_ON_DUPLICATE = "restart_candidate_on_duplicate"

# ---------------------------------------------------------------------------
# Field kinds
# ---------------------------------------------------------------------------

#: Field holding a whole number. ``bool`` is a subclass of ``int`` in Python, so
#: this kind explicitly refuses ``True``/``False``: see
#: :func:`config_store.validate_values`.
KIND_INTEGER = "integer"

#: Field holding a boolean. ``0``/``1`` are refused: the value must be a bool.
KIND_BOOLEAN = "boolean"

# ---------------------------------------------------------------------------
# Resolution scopes
# ---------------------------------------------------------------------------

#: The values come from the thermostat's dedicated entry.
SCOPE_DEDICATED = "dedicated"

#: The values come from the installation-wide global entry.
SCOPE_GLOBAL = "global"

#: No entry exists: the values are the built-in defaults, owned by nobody.
SCOPE_DEFAULTS = "defaults"

# ---------------------------------------------------------------------------
# Validation error codes
# ---------------------------------------------------------------------------

#: The key is not declared in :data:`CONFIG_FIELDS`.
ERR_UNKNOWN_FIELD = "unknown_field"

#: The value does not have the type its declared kind requires.
ERR_INVALID_TYPE = "invalid_type"

#: The value is outside the declared bounds.
ERR_OUT_OF_RANGE = "out_of_range"

#: A batch was refused because at least one value did not conform. The per-key
#: map travels with the refusal, so the caller can mark every faulty field.
ERR_INVALID_VALUES = "invalid_values"

#: Error key raised when the identifier to adopt belongs to an unrelated entity.
#: It is translated in both catalogues and names the conflicting entity.
ERR_ENTITY_ID_CONFLICT = "entity_id_conflict"

# ---------------------------------------------------------------------------
# The policy manager
# ---------------------------------------------------------------------------

#: Stable name of the feature manager, and of its factory. It is the name the
#: thermostat resolves the manager under, so it must not depend on the
#: thermostat: one thermostat can host only one policy.
MANAGER_NAME = "follow_device_changes"

#: ``origin`` carried by every demand this plugin submits. The core echoes it as
#: the ``command_cause`` of the induced commands, which is how the plugin
#: recognises its own commands among the reports it receives.
DEMAND_ORIGIN = "follow_device_changes"

#: ``origin`` the core itself uses when it copies a device change. It is not this
#: plugin's origin, so a command the core induced is not mistaken for one of ours.
CORE_TRACKING_ORIGIN = "underlying_tracking"

#: Key of the demand identifier stored alongside a pending candidate, so a
#: command report can be matched with the decision that produced it.
ATTR_DEMAND_ID = "demand_id"

# ---------------------------------------------------------------------------
# Decision verdicts
# ---------------------------------------------------------------------------
#
# The vocabulary is **closed** and declared once: the trace, the logs and the
# card's diagram all name a verdict with one of these strings, so a value cannot
# mean two things depending on where it is read. ``trace.py`` imports this tuple
# and refuses anything outside it, and the UI catalogue mirrors the keys.

#: The observed change became the intention of the thermostat.
VERDICT_APPLIED = "applied"

#: The equipment reports the setpoint the thermostat last sent or recorded.
VERDICT_ECHO = "echo"

#: The setpoint is within the configured fraction of a step of the last sent one.
VERDICT_AMBIGUOUS = "ambiguous"

#: The setpoint arrives within the post-off window of that equipment.
VERDICT_SETTLING = "settling"

#: The setpoint is not a finite number, or lies outside the thermostat bounds.
VERDICT_OUT_OF_BOUNDS = "out_of_bounds"

#: The per-thermostat budget of induced commands is exhausted.
VERDICT_BUDGET_EXHAUSTED = "budget_exhausted"

#: The HVAC mode is not offered by the thermostat, or the other equipments are
#: not aligned with the mode in force.
VERDICT_NOT_ALIGNED = "not_aligned"

#: The thermostat refuses external demands: a valve recalibration, a lock, or a
#: startup still running. The policy is blind there and does not compensate.
VERDICT_NOT_ACCEPTING = "not_accepting"

#: The switch of the thermostat is off: the policy does not act.
VERDICT_DISABLED = "disabled"

#: The change is not a delivered transition between two usable states: an
#: initialization, a restored state, an unavailability or a disappearance.
VERDICT_IGNORED = "ignored"

#: The candidate was replaced by a newer value, or discarded because the
#: intention of the thermostat moved under it.
VERDICT_DROPPED = "dropped"

#: The core refused the demand, or raising an error while applying it.
VERDICT_REFUSED = "refused"

#: The verdicts, oldest semantic first. A verdict outside this tuple cannot be
#: recorded: the trace would no longer be comparable with the card's diagram.
VERDICTS: tuple[str, ...] = (
    VERDICT_APPLIED,
    VERDICT_ECHO,
    VERDICT_AMBIGUOUS,
    VERDICT_SETTLING,
    VERDICT_OUT_OF_BOUNDS,
    VERDICT_BUDGET_EXHAUSTED,
    VERDICT_NOT_ALIGNED,
    VERDICT_NOT_ACCEPTING,
    VERDICT_DISABLED,
    VERDICT_IGNORED,
    VERDICT_DROPPED,
    VERDICT_REFUSED,
)

#: How many decisions are kept per thermostat. The trace is read as a state
#: attribute, hence copied into every state write: it is bounded so that the
#: attribute stays small, and the most recent entries are the ones kept.
TRACE_MAX_ENTRIES = 10

# ---------------------------------------------------------------------------
# Provenance of the debounce upper bound
# ---------------------------------------------------------------------------

#: Largest debounce the thermostat accepts to hold a timed-preset expiration.
#:
#: Provenance: ``versatile_thermostat`` clamps every hold request with
#: ``MAX_PRESET_EXPIRATION_HOLD_SEC = 30.0`` in
#: ``custom_components/versatile_thermostat/feature_timed_preset_manager.py``
#: (``async_hold_preset_expiration`` applies ``min(request, limit)``). The
#: published contract in ``vtherm_api.timed_preset`` states the same rule without
#: the number: "``max_hold_sec`` is a request; the core applies its own limit".
#:
#: The value is therefore *the core's*, not the plugin's, and it is declared here
#: as a number rather than imported: ``vtherm_api`` does not export it (the
#: constant lives in the core integration, which the plugin only names, never
#: imports), and importing the core module at plugin-import time would couple
#: module loading to a package the plugin must tolerate being absent.
#: ``tests/test_config_store.py::test_debounce_bound_matches_the_core_hold_limit``
#: reads the core source and fails if the two values ever diverge.
PRESET_EXPIRATION_HOLD_LIMIT_SEC = 30

# ---------------------------------------------------------------------------
# Field table
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ConfigField:
    """One declared setting, described once for every consumer.

    The config flow, the options form and the programmatic write path all read
    this description, so a value accepted by one is accepted by the others. The
    declaration order is the display order.

    Attributes:
        key: Key of the value in the config entry data.
        kind: :data:`KIND_INTEGER` or :data:`KIND_BOOLEAN`.
        min: Smallest accepted value, for a numeric field.
        max: Largest accepted value, for a numeric field.
        step: Input step, for a numeric field.
        unit: Unit shown next to a numeric value, for the form only.
    """

    key: str
    kind: str
    min: int | None = None
    max: int | None = None
    step: int | None = None
    unit: str | None = None

    @property
    def numeric(self) -> bool:
        """Whether the field holds a bounded number."""
        return self.kind == KIND_INTEGER


#: The declared settings, in display order. Every setting exists once here: a
#: second write path cannot validate against a different table.
CONFIG_FIELDS: tuple[ConfigField, ...] = (
    # 1–30 s: the 30 s ceiling is the core's preset-expiration hold limit, so a
    # configured debounce can never outlive the guarantee the thermostat gives.
    ConfigField(
        CONF_CANDIDATE_DELAY_SEC,
        KIND_INTEGER,
        min=1,
        max=PRESET_EXPIRATION_HOLD_LIMIT_SEC,
        step=1,
        unit="s",
    ),
    ConfigField(
        CONF_OFF_SETTLE_DELAY_SEC,
        KIND_INTEGER,
        min=0,
        max=120,
        step=1,
        unit="s",
    ),
    ConfigField(
        CONF_MAX_INDUCED_COMMANDS,
        KIND_INTEGER,
        min=0,
        max=20,
        step=1,
        unit="commands",
    ),
    # 0 disables the automatic reset: the budget is then restored by a user
    # gesture only, which is exactly the behaviour of the core.
    ConfigField(
        CONF_BUDGET_RESET_DELAY_SEC,
        KIND_INTEGER,
        min=0,
        max=3600,
        step=1,
        unit="s",
    ),
    ConfigField(
        CONF_AMBIGUITY_STEP_RATIO,
        KIND_INTEGER,
        min=0,
        max=5,
        step=1,
        unit="steps",
    ),
    ConfigField(CONF_RESTART_CANDIDATE_ON_DUPLICATE, KIND_BOOLEAN),
)

#: The declared fields by config key. Built from :data:`CONFIG_FIELDS`, so it
#: cannot list a key the table does not declare.
CONFIG_FIELD_BY_KEY: dict[str, ConfigField] = {
    field.key: field for field in CONFIG_FIELDS
}

# ---------------------------------------------------------------------------
# Built-in defaults
# ---------------------------------------------------------------------------

#: The values the core hard-coded before the policy left it: the 5 s debounce,
#: the 15 s post-OFF window, the budget of 3 induced commands, a one-step
#: ambiguity tolerance and a duplicate report that does not restart the delay.
#:
#: Two plugin defaults deliberately depart from them: the budget is ten instead
#: of three, and the budget is restored after five minutes without an induced
#: command — a period the core does not have at all, since it only ever restores
#: the budget on a user gesture.
DEFAULT_CANDIDATE_DELAY_SEC = 5
DEFAULT_OFF_SETTLE_DELAY_SEC = 15
DEFAULT_MAX_INDUCED_COMMANDS = 10
DEFAULT_BUDGET_RESET_DELAY_SEC = 300
DEFAULT_AMBIGUITY_STEP_RATIO = 1
DEFAULT_RESTART_CANDIDATE_ON_DUPLICATE = False

#: The built-in values, keyed by config key, in table order. This is the last
#: step of the resolution: an effective value always exists.
DEFAULT_OPTIONS: dict[str, object] = {
    CONF_CANDIDATE_DELAY_SEC: DEFAULT_CANDIDATE_DELAY_SEC,
    CONF_OFF_SETTLE_DELAY_SEC: DEFAULT_OFF_SETTLE_DELAY_SEC,
    CONF_MAX_INDUCED_COMMANDS: DEFAULT_MAX_INDUCED_COMMANDS,
    CONF_BUDGET_RESET_DELAY_SEC: DEFAULT_BUDGET_RESET_DELAY_SEC,
    CONF_AMBIGUITY_STEP_RATIO: DEFAULT_AMBIGUITY_STEP_RATIO,
    CONF_RESTART_CANDIDATE_ON_DUPLICATE: DEFAULT_RESTART_CANDIDATE_ON_DUPLICATE,
}

# ---------------------------------------------------------------------------
# Trace publication
# ---------------------------------------------------------------------------

#: Attribute key the trace is published under. It is **this integration's own
#: key**, and the only key the plugin ever writes into the thermostat attributes.
#:
#: The prefix keeps it recognisable among the keys the thermostat integration
#: publishes, and the suffix says what it holds. The key is deliberately *not*
#: derived from the core: the core block this plugin replaces belongs to the
#: core and disappears with it.
ATTR_DECISION_TRACE = f"{DOMAIN}_trace"

#: Attribute key the induced-command budget is published under. It is **this
#: integration's own key**, and the second — and last — key the plugin ever
#: writes into the thermostat attributes.
#:
#: It is distinct from :data:`ATTR_DECISION_TRACE` because the two have
#: independent lifetimes: the trace survives a budget reset, and the budget
#: changes on paths that record no decision. A single combined key would force
#: every reader of one to ignore the other.
#:
#: The value published under it carries the raw facts only — consumed, maximum,
#: exhausted, reason — and **never a remainder**: an accepted demand can push
#: ``consumed`` past ``maximum``, so a remainder could be negative and no display
#: should ever be able to show that.
ATTR_BUDGET = f"{DOMAIN}_budget"

#: Attribute key of the removed core diagnostics block. The plugin **must never
#: write it**: the core owns that name for as long as it exists, and a dashboard
#: still looking for it must find nothing once the core no longer publishes it —
#: which is the correct post-removal behaviour. The constant exists so the rule is
#: declared once, and so a test can assert the plugin does not write the name.
CORE_TRACKING_ATTRIBUTE_KEY = "underlying_temperature_tracking"

# ---------------------------------------------------------------------------
# WebSocket configuration API
# ---------------------------------------------------------------------------

#: WebSocket command returning the effective configuration of a thermostat, its
#: scope and the declared field table the card draws.
WS_GET_CONFIG = f"{DOMAIN}/config/get"

#: WebSocket command writing a validated batch of values.
WS_SAVE_CONFIG = f"{DOMAIN}/config/save"
WS_SET_SCOPE = f"{DOMAIN}/config/scope"
ATTR_WS_TARGET_SCOPE = "target_scope"
ATTR_WS_APPLIED = "applied"
ERR_INVALID_TARGET = "invalid_target"
ERR_STALE_CONFIG = "stale_config"
ERR_SCOPE_CHANGE = "scope_change_failed"

#: Field of :data:`WS_GET_CONFIG` and :data:`WS_SAVE_CONFIG` naming the
#: thermostat the values belong to. Absent means the installation-wide scope.
ATTR_WS_THERMOSTAT = "thermostat"

#: Field of :data:`WS_SAVE_CONFIG` holding the values to write, by config key.
ATTR_WS_VALUES = "values"

#: Key of the per-field error map carried by a refused :data:`WS_SAVE_CONFIG`
#: answer. The card places each code next to the field it names.
ATTR_WS_ERRORS = "errors"

#: Key of the ``saved`` boolean carried by every :data:`WS_SAVE_CONFIG` answer,
#: so the card can tell a write from a refusal without inspecting the error map.
ATTR_WS_SAVED = "saved"

#: Key of the declared field descriptions carried by every configuration answer.
ATTR_WS_FIELDS = "fields"

#: Key of the scope label carried by every configuration answer.
ATTR_WS_SCOPE = "scope"

#: Key of the owning entry id carried by every configuration answer.
ATTR_WS_ENTRY_ID = "entry_id"

#: Error code carried by a :data:`WS_SAVE_CONFIG` refusal when no config entry
#: owns the values to edit, so the card can tell "nothing to write" from a
#: validation problem.
ERR_NO_CONFIG_ENTRY = "no_config_entry"

#: Whether the WebSocket commands were already registered with the shared
#: registry. It makes the registration idempotent across a reload: the command
#: registry survives the unload of this integration, so a second registration
#: would be redundant.
DATA_WS_REGISTERED = "ws_registered"
DATA_CONFIG_LOCK = "config_lock"
DATA_CONFIG_SUBSCRIBED = "config_subscribed"
DATA_RECONCILE_LOCK = "reconcile_lock"

# ---------------------------------------------------------------------------
# VTherm Dashboard contribution
# ---------------------------------------------------------------------------

#: Domain of the optional Versatile Thermostat dashboard. It is an
#: ``after_dependencies`` entry of the manifest and is never imported: the plugin
#: only tests whether the component is loaded, and works without it.
DASHBOARD_DOMAIN = "vtherm_dashboard"

#: Versions of the dashboard this plugin supports. The lower bound carries the
#: ``-0`` pre-release marker so that a beta of the same version is accepted: the
#: dashboard is published as pre-releases before its first stable. The upper
#: bound keeps the plugin on the 0.x contract, whose SDK is the one bundled in
#: the module (``@vtherm/dashboard-sdk`` ``^0.2.0``).
DASHBOARD_VERSION = ">=0.2.0-0,<1.0"

#: URL under which the built bundle is served. The dashboard imports the module
#: from here, so the path is owned by the plugin and never by the dashboard.
STATIC_URL = f"/{DOMAIN}_static"

#: Folder the ``ui/`` build writes the bundle into. It is committed, so an
#: installation from HACS needs no build step.
WWW_DIR = Path(__file__).parent / "www"

#: File name of the committed bundle, relative to :data:`WWW_DIR`.
UI_BUNDLE_NAME = "vtherm-follow-device-changes.js"

#: ``hass.data`` key recording that the static path was registered. The route
#: cannot be unregistered, so the flag only prevents a redundant registration on
#: a reload; it is cleared with the rest of the domain data on unload.
DATA_STATIC_PATH_REGISTERED = "static_path_registered"

#: ``hass.data`` key recording that the UI contribution was declared to the
#: dashboard. It is the flag an unload reads to know whether it has something to
#: withdraw, so a reload withdraws then declares again instead of duplicating.
DATA_UI_PLUGIN_REGISTERED = "ui_plugin_registered"
