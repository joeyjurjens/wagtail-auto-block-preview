"""
Computes the default and the preview value of a block.

Wagtail fills in missing fields only at the top level of a struct's `default`.
The functions here do so at every depth, for previews as well as defaults.
"""

import logging
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from django.utils.functional import Promise

from wagtail.blocks import (
    Block,
    CharBlock,
    FieldBlock,
    ListBlock,
    StreamBlock,
    StreamValue,
    StructBlock,
    StructValue,
    TextBlock,
)
from wagtail.blocks.list_block import ListValue

from .conf import options
from .fakers import Faker, list_item
from .fakers.images import PlaceholderImage, is_image_block
from .registry import registry

logger = logging.getLogger(__name__)

# Marks a missing value, since None and "" are valid ones.
NOTHING = object()

# The `start_from_preview` of the nearest block around the current one that has
# it, which also holds for the blocks in it.
_chosen_around: ContextVar[bool | None] = ContextVar("auto_block_preview_start", default=None)

# What is being worked out, as pairs of a purpose and the id of a block.
_in_progress: ContextVar[frozenset[tuple[str, int]]] = ContextVar(
    "auto_block_preview_in_progress", default=frozenset()
)


@contextmanager
def once(purpose: str, block: Block) -> Iterator[bool]:
    """False while `purpose` is already being worked out for `block`, which
    happens for a block that can hold itself."""
    around = _in_progress.get()
    key = (purpose, id(block))
    token = _in_progress.set(around | {key})
    try:
        yield key not in around
    finally:
        _in_progress.reset(token)


def evaluate(value: Any, block: Block) -> Any:
    if isinstance(value, Faker):
        return value(block)
    if callable(value):
        return value()
    # Translated now, in the active language.
    return str(value) if isinstance(value, Promise) else value


def names_blocks(value: Any) -> bool:
    """Whether `value` is a list of block names and `(name, value)` pairs, and
    not one of the `{"type": ..., "value": ...}` dicts Wagtail stores."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(entry, (str, tuple)) for entry in value)
    )


class Completer:
    """Fills in the fields and blocks that a partial value leaves out, with
    `value_of(block)` for each missing one."""

    def __init__(self, value_of: Callable[[Block], Any]) -> None:
        self.value_of = value_of

    def complete(self, block: Block, value: Any) -> Any:
        """Returns `value` as a complete, normalized value of `block`."""
        completed = self.fill(block, value)
        return completed if isinstance(completed, StreamValue) else block.normalize(completed)

    def fill(self, block: Block, value: Any) -> Any:
        value = evaluate(value, block)
        if isinstance(value, (StructValue, StreamValue, ListValue)):
            return value
        if isinstance(block, StructBlock) and isinstance(value, dict):
            return self.fill_struct(block, value)
        if isinstance(block, ListBlock) and isinstance(value, list):
            return self.fill_list(block, value)
        if isinstance(block, StreamBlock) and names_blocks(value):
            return self.fill_stream(block, value)
        return value

    def fill_struct(self, block: StructBlock, value: dict) -> dict:
        default = evaluate(block.meta.default, block)
        given = {**(default if isinstance(default, dict) else {}), **value}
        if is_ours(block):
            for name in given:
                self.get_child(block, name)
        return {
            name: self.fill(child, given[name]) if name in given else self.value_of(child)
            for name, child in block.child_blocks.items()
        }

    def fill_list(self, block: ListBlock, items: list) -> list:
        filled = []
        for index, item in enumerate(items):
            with list_item(index):
                filled.append(self.fill(block.child_block, item))
        return filled

    def fill_stream(self, block: StreamBlock, entries: list) -> StreamValue:
        """`entries` are block names or `(name, value)` pairs. Repeated blocks of
        the same name differ the way items of a list do."""
        children = []
        seen: Counter[str] = Counter()
        for entry in entries:
            name, value = (entry, NOTHING) if isinstance(entry, str) else entry
            child = self.get_child(block, name)
            with list_item(seen[name]):
                whole = self.value_of(child) if value is NOTHING else self.complete(child, value)
            children.append((name, whole))
            seen[name] += 1
        return StreamValue(block, children)

    def get_child(self, block: StructBlock | StreamBlock, name: str) -> Block:
        try:
            return block.child_blocks[name]
        except KeyError:
            kind = "field" if isinstance(block, StructBlock) else "block"
            raise ValueError(
                f"{type(block).__name__} has no {kind} {name!r}; "
                f"it has {', '.join(block.child_blocks)}"
            ) from None


def is_ours(block: Block) -> bool:
    """Wagtail ignores a name in a `default` that does not exist. A block of this
    package calls it a mistake, one of another package is left alone."""
    from .mixins import BasePreview

    return isinstance(block, BasePreview)


class StartCompleter(Completer):
    """Leaves out what can not be saved, such as a placeholder image."""

    def fill(self, block: Block, value: Any) -> Any:
        if isinstance(value, Faker) and not value.storable:
            return block.get_default()
        value = evaluate(value, block)
        image = value.get("image") if is_image_block(block) and isinstance(value, dict) else value
        if isinstance(image, PlaceholderImage):
            return block.get_default()
        with choice_of(block):
            return super().fill(block, self.take_apart(value))

    def take_apart(self, value: Any) -> Any:
        """A complete value as a partial one, so that what is in it is looked at too."""
        if isinstance(value, StructValue):
            return dict(value)
        if isinstance(value, ListValue):
            return list(value)
        if isinstance(value, StreamValue) and len(value):
            return [(child.block_type, child.value) for child in value]
        return value


defaults = Completer(lambda block: block.get_default())
previews = Completer(lambda block: get_preview(block))
starts = StartCompleter(lambda block: get_start(block))


def get_own_default(block: Block) -> Any:
    """The `default` a developer set, in the constructor, `Meta` or a subclass.
    Returns NOTHING without one, also for the default Wagtail gives each list."""
    default = getattr(block.meta, "default", None)
    if isinstance(block, ListBlock):
        if "default" in block._constructor_args[1]:  # ty: ignore[unresolved-attribute]
            return evaluate(default, block)
        # An empty default on a class only says that its lists start empty, as
        # those of a multiple chooser do.
        if not default:
            return NOTHING
        if not block._has_default and (callable(default) or is_wagtail_default(block)):
            return NOTHING
        return evaluate(default, block)
    if isinstance(block, StreamBlock) and "default" in block._constructor_args[1]:  # ty: ignore[unresolved-attribute]
        return evaluate(default, block)
    if isinstance(block, (StructBlock, StreamBlock)):
        return evaluate(default, block) or NOTHING
    return NOTHING if default is None else evaluate(default, block)


def is_wagtail_default(block: ListBlock) -> bool:
    """Whether the default of a list is the one Wagtail generates: a single item
    with the default of its child block."""
    if len(block.meta.default) != 1:
        return False
    child = block.child_block
    item = block.meta.default[0]
    with once("default", block) as first:
        if not first or varies(child):
            return True
        given, made = stored(child, item), stored(child, child.get_default())
    if isinstance(item, StructValue):
        # Without fields the child got later, such as the list itself.
        return all(given.get(name) == made.get(name) for name in item)
    return given == made


def varies(block: Block) -> bool:
    """Whether the default is made by a function, such as the time it is now."""
    if isinstance(block, StructBlock):
        return any(varies(child) for child in block.child_blocks.values())
    return callable(getattr(block.meta, "default", None))


def stored(block: Block, value: Any) -> Any:
    """What is saved for `value`, without the ids, which are random."""

    def without_ids(data: Any) -> Any:
        if isinstance(data, dict):
            # Only that of an item of a list or a stream, not a field named id.
            is_item = data.keys() == {"type", "value", "id"}
            return {
                key: without_ids(item)
                for key, item in data.items()
                if not (is_item and key == "id")
            }
        return [without_ids(item) for item in data] if isinstance(data, list) else data

    return without_ids(block.get_prep_value(block.normalize(value)))


def get_default(block: Block, wagtail_default: Callable[[], Any]) -> Any:
    """The completed default of a struct, list or stream. Falls back to
    `wagtail_default()` when there is nothing to complete."""
    default = get_own_default(block)
    if isinstance(block, StructBlock) and isinstance(default, dict):
        return defaults.complete(block, default)
    if isinstance(block, ListBlock) and isinstance(default, list) and default:
        return defaults.complete(block, default)
    if isinstance(block, StreamBlock) and names_blocks(default):
        return defaults.complete(block, default)
    return wagtail_default()


@contextmanager
def choice_of(block: Block) -> Iterator[None]:
    """Lets the `start_from_preview` of `block`, if it has one, hold for the
    blocks in it."""
    chosen = getattr(block.meta, "start_from_preview", None)
    token = _chosen_around.set(_chosen_around.get() if chosen is None else chosen)
    try:
        yield
    finally:
        _chosen_around.reset(token)


def starts_from_preview(block: Block) -> bool:
    chosen = getattr(block.meta, "start_from_preview", None)
    if chosen is not None:
        return chosen
    # A list class with an empty default starts empty on purpose, such as a
    # multiple chooser, whose items are all chosen at once.
    if isinstance(block, ListBlock) and block._has_default and not block.meta.default:
        return False
    around = _chosen_around.get()
    return options().START_FROM_PREVIEW if around is None else around


def has_preview_start(block: Block) -> bool:
    """Whether `block` or something it starts with starts from its preview."""
    if starts_from_preview(block):
        return True
    children: Iterable[Block] = ()
    if isinstance(block, ListBlock) and block.meta.default:
        children = (block.child_block,)
    elif isinstance(block, StructBlock) or (isinstance(block, StreamBlock) and block.meta.default):
        children = block.child_blocks.values()
    with once("search", block) as first:
        return first and any(has_preview_start(child) for child in children)


def overrides_get_default(block: Block) -> bool:
    """Whether a class outside Wagtail and this package makes the default."""
    for block_class in block.__class__.__mro__:
        if "get_default" in block_class.__dict__:
            package = block_class.__module__.partition(".")[0]
            return package not in ("wagtail", __package__)
    return False


def get_start(block: Block) -> Any:
    """What a block holds when an editor adds it: its `default` or else, where
    that is turned on, its `preview_value`.

    Not part of `get_default()`, which Wagtail also asks for a field that a
    saved page does not have yet. Example text would then show up on the site.
    """
    with choice_of(block):
        if (
            not options().applies_to(block)
            or overrides_get_default(block)
            or not has_preview_start(block)
        ):
            return block.get_default()
        return make_start(block)


def make_start(block: Block) -> Any:
    if isinstance(block, (ListBlock, StreamBlock)):
        with once("start", block) as first:
            return make_start_once(block) if first else block.normalize([])
    return make_start_once(block)


def make_start_once(block: Block) -> Any:
    default = get_own_default(block)
    if default is not NOTHING:
        return starts.complete(block, default)
    if starts_from_preview(block):
        if hasattr(block.meta, "preview_value"):
            return starts.complete(block, block.meta.preview_value)
        if isinstance(block, ListBlock) and hasattr(block.meta, "preview_items"):
            return make_items(block, get_start)
    if isinstance(block, StructBlock):
        return starts.complete(block, {})
    if isinstance(block, ListBlock) and block.meta.default:
        return block.normalize([get_start(block.child_block)])
    return block.get_default()


def get_preview(block: Block) -> Any:
    """The preview value of any block, also one that is not ours."""
    value = block.get_preview_value() if has_own_preview(block) else make_preview(block)
    # A template would print "None" for an empty text field.
    if value is None and isinstance(block, (CharBlock, TextBlock)):
        return ""
    return value


def has_own_preview(block: Block) -> bool:
    from .mixins import BasePreview

    method = block.__class__.get_preview_value
    return method not in (Block.get_preview_value, BasePreview.get_preview_value)


def make_preview(block: Block) -> Any:
    """Uses, in this order: the preview value, the default, the faker of the
    block class, the previews of the child blocks. A list or a stream inside
    itself is empty."""
    if isinstance(block, (ListBlock, StreamBlock)):
        with once("preview", block) as first:
            return make_preview_once(block) if first else block.normalize([])
    return make_preview_once(block)


def make_preview_once(block: Block) -> Any:
    if hasattr(block.meta, "preview_value"):
        return previews.complete(block, block.meta.preview_value)
    if isinstance(block, ListBlock) and hasattr(block.meta, "preview_items"):
        return make_items(block, get_preview)
    default = get_own_default(block)
    if default is not NOTHING:
        return previews.complete(block, default)
    if is_optional(block) and not options().FILL_OPTIONAL:
        return block.get_default()
    example = get_example(block)
    return get_structure(block) if example is NOTHING else example


def is_optional(block: Block) -> bool:
    if is_image_block(block):
        return not block.child_blocks["image"].required  # ty: ignore[unresolved-attribute]
    return isinstance(block, FieldBlock) and not block.required


def get_example(block: Block) -> Any:
    faker = registry.lookup(block)
    if faker is None:
        return NOTHING
    try:
        return previews.complete(block, faker(block))
    except Exception:
        # A faker may query the database. If it fails, the other fields still
        # get their preview.
        logger.warning("The faker of %s failed", block.__class__.__name__, exc_info=True)
        return NOTHING


def get_structure(block: Block) -> Any:
    if isinstance(block, StructBlock):
        return previews.complete(block, {})
    if isinstance(block, ListBlock):
        return make_items(block, get_preview)
    return block.get_default()


def make_items(block: ListBlock, value_of: Callable[[Block], Any]) -> Any:
    """As many items as `preview_items` of the list says, or else the
    `LIST_ITEMS` option, within the limits of the list."""
    count = getattr(block.meta, "preview_items", options().LIST_ITEMS)
    count = max(count, block.meta.min_num or 0)
    if block.meta.max_num is not None:
        count = min(count, block.meta.max_num)
    items = []
    for index in range(count):
        with list_item(index):
            items.append(value_of(block.child_block))
    return block.normalize(items)
