"""The bounded decision trace of one thermostat.

The policy reports every verdict it takes to a sink; this module is that sink, and
it owns the shape of what a user can read. Three rules make it what it is:

1. **Bounded** — the trace is a ``deque`` with a maximum length, so it discards its
   oldest entry rather than growing. It is copied into a state attribute on every
   publication, so an unbounded trace would grow the state of the thermostat
   forever.
2. **Closed vocabulary** — a verdict must be one of :data:`const.VERDICTS`. The
   trace, the logs and the card's diagram name a decision the same way; accepting a
   verdict nobody else knows would make the three disagree silently.
3. **Serialized on read** — the entries are kept as dataclasses and turned into
   plain dictionaries only when the attribute is built. The write path runs inside
   the core's observation hook, which has a 10 s budget; appending must stay cheap.

The trace is *plugin data under a plugin key*. It does not reuse, emulate or extend
any attribute of the thermostat integration: the core block it replaces disappears
with the core, and a dashboard that still looks for it simply finds nothing.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .const import TRACE_MAX_ENTRIES, VERDICTS

#: Keys of a serialized entry, in the order they are written. The card reads them
#: by name, so the spelling is a contract: ``at`` carries an ISO-8601 string
#: because a state attribute crosses the WebSocket as JSON.
KEY_AT = "at"
KEY_EQUIPMENT = "equipment"
KEY_VALUE = "value"
KEY_VERDICT = "verdict"
KEY_REASON = "reason"


def is_verdict(value: Any) -> bool:
    """Return whether ``value`` belongs to the closed verdict vocabulary."""
    return isinstance(value, str) and value in VERDICTS


@dataclass(frozen=True, slots=True)
class TraceEntry:
    """One decision the policy took, as a user reads it.

    Attributes:
        verdict: One of :data:`const.VERDICTS`.
        equipment: The climate entity that reported the change, when the decision
            concerns one equipment.
        value: The observed value the decision was taken on. It is kept as
            delivered — a mode is a string, a setpoint a number — because
            rewriting it would hide what the device actually said.
        reason: Short machine-readable reason, the same one the logs carry.
        at: When the decision was taken.
    """

    verdict: str
    equipment: str | None
    value: Any
    reason: str
    at: datetime

    def as_dict(self) -> dict[str, Any]:
        """Return the entry as the plain mapping published in the attribute."""
        return {
            KEY_AT: self.at.isoformat(),
            KEY_EQUIPMENT: self.equipment,
            KEY_VALUE: self.value,
            KEY_VERDICT: self.verdict,
            KEY_REASON: self.reason,
        }


class DecisionTrace:
    """The most recent decisions of one thermostat, oldest entry first.

    The trace is meant to be installed as the decision sink of a policy
    (:meth:`manager.FollowManager.set_decision_sink`) and read back through
    :meth:`as_list` when the thermostat publishes its state.
    """

    def __init__(
        self,
        maximum: int = TRACE_MAX_ENTRIES,
        *,
        clock: Callable[[], datetime | None] | None = None,
    ) -> None:
        if maximum < 1:
            raise ValueError("a decision trace needs room for at least one entry")
        self._entries: deque[TraceEntry] = deque(maxlen=maximum)
        self._clock = clock

    # -- identity -----------------------------------------------------------

    @property
    def maximum(self) -> int:
        """Return how many entries the trace keeps."""
        return self._entries.maxlen or 0

    def __len__(self) -> int:
        """Return how many entries the trace currently holds."""
        return len(self._entries)

    def __iter__(self) -> Iterator[TraceEntry]:
        """Iterate the entries, oldest first."""
        return iter(self._entries)

    # -- writing ------------------------------------------------------------

    def append(
        self,
        verdict: str,
        *,
        equipment: Any = None,
        value: Any = None,
        reason: str = "",
    ) -> TraceEntry:
        """Record one decision, discarding the oldest entry when full.

        The signature is the one the policy calls its decision sink with, so the
        trace installs directly without an adapter.

        Raises:
            ValueError: ``verdict`` is outside the closed vocabulary. The policy
                only ever emits declared verdicts, so a refusal here is a
                programming error rather than a runtime condition — and recording
                it would put a value in the attribute that no consumer knows.
        """
        if not is_verdict(verdict):
            raise ValueError(f"unknown verdict {verdict!r}")

        entry = TraceEntry(
            verdict=verdict,
            equipment=None if equipment is None else str(equipment),
            value=value,
            reason=str(reason or ""),
            at=self._now(),
        )
        self._entries.append(entry)
        return entry

    def clear(self) -> None:
        """Forget every entry, keeping the bound."""
        self._entries.clear()

    def extend(self, entries: Iterable[TraceEntry]) -> None:
        """Record several entries, oldest first, honouring the bound."""
        for entry in entries:
            if not is_verdict(entry.verdict):
                raise ValueError(f"unknown verdict {entry.verdict!r}")
            self._entries.append(entry)

    # -- reading ------------------------------------------------------------

    @property
    def entries(self) -> tuple[TraceEntry, ...]:
        """Return the entries as an immutable snapshot, oldest first."""
        return tuple(self._entries)

    def as_list(self) -> list[dict[str, Any]]:
        """Return the serialized entries, oldest first, ready for an attribute."""
        return [entry.as_dict() for entry in self._entries]

    # -- clock --------------------------------------------------------------

    def _now(self) -> datetime:
        """Return the timestamp of the entry being recorded.

        The policy injects the thermostat clock so that every entry is stamped
        with the time the core uses for its own cycle. A trace built without a
        clock falls back to the wall clock, which keeps a bare test usable without
        arranging a core instance.
        """
        if self._clock is not None:
            stamp = self._clock()
            if isinstance(stamp, datetime):
                return stamp
        return datetime.now().astimezone()


__all__: list[str] = [
    "KEY_AT",
    "KEY_EQUIPMENT",
    "KEY_REASON",
    "KEY_VALUE",
    "KEY_VERDICT",
    "DecisionTrace",
    "TraceEntry",
    "is_verdict",
]
