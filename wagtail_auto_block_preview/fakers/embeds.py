from typing import Any

from django.utils.html import format_html

from .base import Faker
from .images import Image


class Embed(Faker):
    """A placeholder image instead of the embed, so nothing is fetched."""

    def __call__(self, block: Any = None) -> Any:
        # Imports the Embed model, which needs the apps to be ready.
        from wagtail.embeds.blocks import EmbedValue

        width = getattr(block.meta, "max_width", None)
        height = getattr(block.meta, "max_height", None)
        value = EmbedValue("https://example.com/embed", width, height)
        # `html` is a cached property that fetches the address on first use.
        value.html = format_html(
            '<img src="{}" alt="" style="max-width: 100%; height: auto;">',
            Image(width=width, height=height, ratio="16x9").draw(),
        )
        return value
