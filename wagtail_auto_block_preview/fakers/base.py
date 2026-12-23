from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from django.utils.deconstruct import deconstructible

from wagtail.blocks import Block

_item: ContextVar[int] = ContextVar("auto_block_preview_item", default=0)


def current_item() -> int:
    """The index of the list item being faked, or 0 outside a list. Indexes of
    nested lists are added up."""
    return _item.get()


@contextmanager
def list_item(index: int) -> Iterator[None]:
    """Sets `current_item()` for the item at `index`."""
    token = _item.set(_item.get() + index)
    try:
        yield
    finally:
        _item.reset(token)


@deconstructible
class Faker(ABC):
    """Returns an example value for a block.

    Use an instance as a `preview_value` or register it for a block class with
    the `register_block_fakers` hook. The value has to be the same on every
    call; use `current_item()` to vary it between the items of a list.
    """

    # Whether an editor could have entered the value, so a new block may start
    # with it. A placeholder or a row that is rolled back can not be saved.
    storable = True

    @abstractmethod
    def __call__(self, block: Block | None = None) -> Any:
        """`block` is None when the faker is called on its own."""
