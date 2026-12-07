"""Correlation of the commands the core derives from one external operation.

A context is bound to one thermostat and to the task that applies the
operation. A context variable alone would leak into every task or callback
created during the operation, so a lookup only matches in the owning task.
A deferred command restores a captured context explicitly in its own task.
"""

from __future__ import annotations

import asyncio
import dataclasses
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OperationContext:
    """Origin and demand of the commands of one external operation."""

    origin: str
    demand_id: str | None
    is_deferred: bool = False


@dataclass(frozen=True, slots=True)
class _Scope:
    context: OperationContext
    vtherm: Any
    task: asyncio.Task


_CURRENT_SCOPE: ContextVar[_Scope | None] = ContextVar("vtherm_operation_scope", default=None)


def current_operation_context(vtherm: Any) -> OperationContext | None:
    """Return the context of the operation applied to vtherm by the running task, None otherwise."""
    scope = _CURRENT_SCOPE.get()
    if scope is None or scope.vtherm is not vtherm or scope.task is not asyncio.current_task():
        return None
    return scope.context


@contextmanager
def operation_scope(vtherm: Any, context: OperationContext) -> Iterator[OperationContext]:
    """Bind context to vtherm for the running task until the block exits."""
    task = asyncio.current_task()
    if task is None:
        raise RuntimeError("An operation context needs a running task")
    token = _CURRENT_SCOPE.set(_Scope(context, vtherm, task))
    try:
        yield context
    finally:
        _CURRENT_SCOPE.reset(token)


@contextmanager
def restore_operation_context(vtherm: Any, context: OperationContext | None) -> Iterator[OperationContext | None]:
    """Restore a captured context for a command sent later than its decision."""
    if context is None:
        yield None
        return
    with operation_scope(vtherm, dataclasses.replace(context, is_deferred=True)) as deferred:
        yield deferred
