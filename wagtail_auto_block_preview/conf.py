from dataclasses import dataclass, fields
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from wagtail.blocks import Block

SETTING = "WAGTAIL_AUTO_BLOCK_PREVIEW"


@dataclass(frozen=True)
class Options:
    """The options of the `WAGTAIL_AUTO_BLOCK_PREVIEW` setting."""

    # Patch Wagtail's own StructBlock, ListBlock and StreamBlock, so a project
    # does not have to import ours.
    PATCH_WAGTAIL: bool = False
    # Fill fields with `required=False` as well.
    FILL_OPTIONAL: bool = True
    # Number of items in the preview of a ListBlock without a default or
    # preview value.
    LIST_ITEMS: int = 3
    # Let a block without a `default` start with its `preview_value` when an
    # editor adds it. `start_from_preview` in the `Meta` of a block wins.
    START_FROM_PREVIEW: bool = False
    # Dotted path to a function that takes a block and returns whether to handle
    # it. Other blocks keep Wagtail's own default and preview.
    APPLIES_TO: str | None = None
    # Dotted path to the subclass of `Fakers` behind `fake`.
    FAKERS: str = "wagtail_auto_block_preview.fakers.Fakers"

    def applies_to(self, block: Block) -> bool:
        return self.APPLIES_TO is None or import_string(self.APPLIES_TO)(block)


def options() -> Options:
    given: dict[str, Any] = getattr(settings, SETTING, {})
    unknown = given.keys() - {field.name for field in fields(Options)}
    if unknown:
        raise ImproperlyConfigured(f"{SETTING} has no option {', '.join(sorted(unknown))}")
    return Options(**given)
