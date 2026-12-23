from functools import wraps

from django.apps import apps

from . import sandbox
from .conf import options
from .fakers import Faker, PlaceholderImage
from .values import choice_of, get_start


def patch_blocks() -> None:
    """Adds the behaviour of `PreviewMixin` to Wagtail's own blocks. Can be called before the
    apps are ready, for a project that needs its blocks earlier."""
    from wagtail.blocks import ListBlock, StreamBlock, StructBlock

    from .mixins import BasePreview, PatchedPreview

    for block_class in (StructBlock, ListBlock, StreamBlock):
        if not issubclass(block_class, BasePreview):
            block_class.__bases__ = (PatchedPreview, *block_class.__bases__)


def pass_block_to_fakers() -> None:
    """Wagtail calls a callable `preview_value` without arguments. A faker needs
    the block, for its `max_length` for example."""
    from wagtail.blocks import Block

    original = Block.get_preview_value

    @wraps(original)
    def get_preview_value(self):
        value = getattr(self.meta, "preview_value", None)
        if isinstance(value, Faker):
            return self.normalize(value(self))
        return original(self)

    Block.get_preview_value = get_preview_value  # ty: ignore[invalid-assignment]


def accept_placeholder_images() -> None:
    """`ImageBlock` only accepts an image instance or a dict."""
    from wagtail.images.blocks import ImageBlock

    original = ImageBlock.normalize

    @wraps(original)
    def normalize(self, value):
        return value if isinstance(value, PlaceholderImage) else original(self, value)

    ImageBlock.normalize = normalize  # ty: ignore[invalid-assignment]


def start_new_blocks() -> None:
    """The form of a stream or a list carries the value each new block starts
    with, made with `get_default()`."""
    from wagtail.blocks.list_block import ListBlockAdapter
    from wagtail.blocks.stream_block import StreamBlockAdapter

    # The position of the starting values in what `js_args()` returns.
    starting_values = 2

    def start(block):
        return block.get_form_state(get_start(block))

    def patch(adapter, start_of):
        original = adapter.js_args

        @wraps(original)
        def js_args(self, block):
            args = original(self, block)
            with choice_of(block):
                args[starting_values] = start_of(block)
            return args

        adapter.js_args = js_args

    patch(ListBlockAdapter, lambda block: start(block.child_block))
    patch(
        StreamBlockAdapter,
        lambda block: {name: start(child) for name, child in block.child_blocks.items()},
    )


def install() -> None:
    sandbox.install()
    pass_block_to_fakers()
    start_new_blocks()
    if apps.is_installed("wagtail.images"):
        accept_placeholder_images()
    if options().PATCH_WAGTAIL:
        patch_blocks()
