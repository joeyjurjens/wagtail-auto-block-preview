from typing import TYPE_CHECKING, Any

from .conf import options
from .values import get_default, make_preview

if TYPE_CHECKING:
    from wagtail.blocks import Block as Base
else:
    Base = object


class BasePreview(Base):
    """What `PreviewMixin` and `PATCH_WAGTAIL` have in common. They are two
    classes, because Python refuses a class whose bases both start with the same
    mixin, such as `class Mine(PreviewMixin, StructBlock)` on a patched Wagtail."""

    def get_default(self) -> Any:
        if not options().applies_to(self):
            return super().get_default()
        return get_default(self, super().get_default)

    def get_preview_value(self) -> Any:
        if not options().applies_to(self):
            return super().get_preview_value()
        return make_preview(self)


class PreviewMixin(BasePreview):
    """Mixin for a StructBlock, ListBlock or StreamBlock. Completes a partial
    `default` or `preview_value`, and generates a preview without one."""


class PatchedPreview(BasePreview):
    """What `PATCH_WAGTAIL` adds to the blocks of Wagtail."""
