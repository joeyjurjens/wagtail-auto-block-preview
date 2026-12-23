from collections.abc import Callable
from typing import Any

from wagtail import hooks
from wagtail.blocks import Block

HOOK = "register_block_fakers"


class FakerRegistry:
    """The faker of each block class, collected from the `register_block_fakers`
    hook. Subclasses of a block class use its faker too. The first registration
    wins, and this package registers last."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._fakers: dict[type, Callable[[Any], Any]] | None = None

    @property
    def fakers(self) -> dict[type, Callable[[Any], Any]]:
        if self._fakers is None:
            fakers: dict[type, Callable[[Any], Any]] = {}
            for register in hooks.get_hooks(HOOK):
                for block_class, faker in register():
                    fakers.setdefault(block_class, faker)
            # Assigned once complete: another thread may be reading it.
            self._fakers = fakers
        return self._fakers

    def register(self, block_class: type[Block], faker: Callable[[Any], Any]) -> None:
        self.fakers[block_class] = faker

    def lookup(self, block: Block) -> Callable[[Any], Any] | None:
        # `__class__` instead of `type()`, so a proxy resolves to the class of
        # the block it wraps.
        for block_class in block.__class__.__mro__:
            if block_class in self.fakers:
                return self.fakers[block_class]
        return None


registry = FakerRegistry()
