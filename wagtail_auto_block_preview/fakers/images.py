import base64
import re
from typing import Any
from xml.sax.saxutils import escape

from django.apps import apps
from django.forms.utils import flatatt
from django.utils.html import format_html

from wagtail.blocks import Block

from .base import Faker, current_item

FIXED_SIZE = re.compile(r"(fill|pad|max|min)-(\d+)x(\d+)")
ONE_SIDE = re.compile(r"(width|height)-(\d+)")


class PlaceholderImage(str):
    """The data URI of a placeholder. A class of its own because Wagtail's
    `ImageBlock` sets attributes on its image, which a plain `str` refuses."""

    width: int
    height: int
    # A `str` has a method of this name, which a template would call.
    title = ""

    def get_rendition(self, spec: Any) -> "PlaceholderRendition":
        """For the `{% image %}` tag."""
        return PlaceholderRendition(self, str(getattr(spec, "spec", spec)))

    def get_renditions(self, *specs: Any) -> dict[str, "PlaceholderRendition"]:
        """For the `{% srcset_image %}` and `{% picture %}` tags."""
        renditions = [self.get_rendition(spec) for spec in specs]
        return {rendition.filter_spec: rendition for rendition in renditions}


class PlaceholderRendition:
    """What a template can ask of a rendition of Wagtail. The placeholder is a
    vector, so every size is the same image."""

    def __init__(self, image: PlaceholderImage, filter_spec: str) -> None:
        self.image = image
        self.filter_spec = filter_spec
        self.url = self.full_url = str(image)
        self.alt = getattr(image, "contextual_alt_text", None) or ""
        self.width, self.height = self.get_size()

    def get_size(self) -> tuple[int, int]:
        """The size the filter asks for, or that of the placeholder."""
        width, height = self.image.width, self.image.height
        for operation in self.filter_spec.split("|"):
            if match := FIXED_SIZE.match(operation):
                across, down = int(match[2]), int(match[3])
                if match[1] in ("fill", "pad"):
                    width, height = across, down
                else:
                    # Inside or around that size, never larger than it was.
                    fit = min if match[1] == "max" else max
                    factor = min(fit(across / width, down / height), 1)
                    width, height = round(width * factor), round(height * factor)
            elif match := ONE_SIDE.match(operation):
                factor = int(match[2]) / (width if match[1] == "width" else height)
                width, height = round(width * factor), round(height * factor)
        return width, height

    @property
    def attrs_dict(self) -> dict[str, Any]:
        return {"src": self.url, "width": self.width, "height": self.height, "alt": self.alt}

    @property
    def attrs(self) -> str:
        return flatatt(self.attrs_dict)

    def img_tag(self, extra_attributes: dict | None = None) -> str:
        return format_html("<img{}>", flatatt({**self.attrs_dict, **(extra_attributes or {})}))

    def __html__(self) -> str:
        return self.img_tag()


class Image(Faker):
    """An SVG placeholder with a gradient, without a file or a database row.

    Give a `width` and `height`, or one of them with a `ratio` such as `"16x9"`.
    `colors` are `(from, to)` pairs; each item of a list uses the next one.
    Without a `label` it shows a landscape, so it reads as a picture.
    Override `get_content()` to draw something on it.
    """

    storable = False
    default_width = 800
    default_ratio = "4x3"
    # Dark enough for light text on top.
    default_colors = (
        ("#6b7280", "#1f2937"),
        ("#57606f", "#111827"),
        ("#78716c", "#292524"),
        ("#64748b", "#1e293b"),
        ("#71717a", "#27272a"),
    )

    def __init__(
        self,
        ratio: str | None = None,
        width: int | None = None,
        height: int | None = None,
        label: str = "",
        colors: tuple[tuple[str, str], ...] | None = None,
    ) -> None:
        self.ratio = ratio
        self.width = width
        self.height = height
        self.label = label
        self.colors = colors or self.default_colors

    def __call__(self, block: Block | None = None) -> PlaceholderImage | dict:
        image = self.draw()
        if is_image_block(block):
            return {"image": image, "decorative": True, "alt_text": ""}
        return image

    def get_size(self) -> tuple[int, int]:
        if self.width and self.height:
            return self.width, self.height
        across, down = (int(part) for part in (self.ratio or self.default_ratio).split("x"))
        if self.height:
            return round(self.height * across / down), self.height
        width = self.width or self.default_width
        return width, round(width * down / across)

    def get_content(self, width: int, height: int) -> str:
        """The SVG drawn on top of the background."""
        if not self.label:
            return self.get_landscape(width, height)
        return (
            '<text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" '
            f'fill="#fff" font-family="sans-serif" font-size="{max(12, min(width, height) // 10)}">'
            f"{escape(self.label)}</text>"
        )

    def get_landscape(self, width: int, height: int) -> str:
        """Two mountains and a sun, sized by the shortest side and centered at
        the bottom, so they survive any ratio and most crops."""
        size = min(width, height)
        center = width / 2

        def mountain(x: float, peak: float, opacity: float) -> str:
            top, reach = height - peak * size, peak * size * 1.15
            left = center + x * size
            return (
                f'<path d="M{left - reach:.0f} {height}L{left:.0f} {top:.0f}'
                f'L{left + reach:.0f} {height}Z" opacity="{opacity}"/>'
            )

        return (
            '<g fill="#fff">'
            f'<circle cx="{center + size * 0.27:.0f}" cy="{height - size * 0.72:.0f}" '
            f'r="{size * 0.09:.0f}" opacity="0.45"/>'
            f"{mountain(0.24, 0.42, 0.14)}{mountain(-0.14, 0.58, 0.22)}</g>"
        )

    def draw(self) -> PlaceholderImage:
        width, height = self.get_size()
        start, end = self.colors[current_item() % len(self.colors)]
        # Unique per gradient, because inlined SVGs share their ids with the page.
        gradient = f"gradient-{start.lstrip('#')}-{end.lstrip('#')}"
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" preserveAspectRatio="xMidYMid slice">'
            f'<defs><linearGradient id="{gradient}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0%" stop-color="{start}"/><stop offset="100%" stop-color="{end}"/>'
            "</linearGradient></defs>"
            f'<rect width="100%" height="100%" fill="url(#{gradient})"/>'
            f"{self.get_content(width, height)}</svg>"
        )
        encoded = base64.b64encode(svg.encode()).decode("ascii")
        image = PlaceholderImage(f"data:image/svg+xml;base64,{encoded}")
        image.width = width
        image.height = height
        return image


def is_image_block(block: Block | None) -> bool:
    if not apps.is_installed("wagtail.images"):
        return False
    from wagtail.images.blocks import ImageBlock

    return isinstance(block, ImageBlock)
