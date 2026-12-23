from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps
from typing import Any, TypeVar

from django.db import DEFAULT_DB_ALIAS, connection, transaction
from django.db.backends.signals import connection_created
from django.db.models import signals
from django.dispatch import Signal

T = TypeVar("T")

# Every signal is muted in the sandbox, except these. Django needs them to set up
# models and connections, and a connection opened in the sandbox stays in use.
NEVER_MUTED = (
    signals.class_prepared,
    signals.pre_init,
    signals.post_init,
    connection_created,
)

# A ContextVar, so other threads and tasks still send their signals.
_in_sandbox: ContextVar[bool] = ContextVar("auto_block_preview_sandbox", default=False)


class SandboxError(RuntimeError):
    """The sandbox cannot roll something back."""


def render_in_sandbox(render: Callable[[], T]) -> T:
    """Returns `render()` without side effects: changes to the database are
    rolled back, no signal reaches a receiver and `on_commit()` callbacks are
    dropped.

    Do everything that needs the created rows inside `render`.
    """
    if not connection.features.uses_savepoints:
        raise SandboxError("A sandbox needs a database with savepoints to undo what is saved")
    with transaction.atomic():
        token = _in_sandbox.set(True)
        try:
            return render()
        finally:
            _in_sandbox.reset(token)
            # A manual savepoint would not drop the `on_commit()` callbacks.
            transaction.set_rollback(True)


def is_muted(signal: Signal, named: dict[str, Any]) -> bool:
    if not _in_sandbox.get() or signal in NEVER_MUTED:
        return False
    # Django sends the database along when it saves or deletes something.
    database = named.get("using") or DEFAULT_DB_ALIAS
    if database != DEFAULT_DB_ALIAS:
        raise SandboxError(f"The sandbox cannot undo a change to the database {database!r}")
    return True


def install() -> None:
    """Wraps the send methods of every signal. Disconnecting receivers instead
    would affect all threads."""
    for name in ("send", "send_robust"):
        setattr(Signal, name, unless_muted(getattr(Signal, name)))
    for name in ("asend", "asend_robust"):
        setattr(Signal, name, unless_muted_async(getattr(Signal, name)))


def unless_muted(send: Callable) -> Callable:
    @wraps(send)
    def wrapper(signal, sender, **named):
        return [] if is_muted(signal, named) else send(signal, sender, **named)

    return wrapper


def unless_muted_async(send: Callable) -> Callable:
    @wraps(send)
    async def wrapper(signal, sender, **named):
        return [] if is_muted(signal, named) else await send(signal, sender, **named)

    return wrapper
