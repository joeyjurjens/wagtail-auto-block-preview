from typing import Any

from django.utils.module_loading import import_string

from ..conf import options
from .base import Faker, current_item, list_item
from .images import Image, PlaceholderImage
from .rows import ExistingPage, ExistingRow, NewRow
from .text import Email, Heading, Name, Paragraph, RichText, SampleFaker, Text, Url
from .values import FirstChoice, Moment, No, Number, OneOf


class Fakers:
    """The fakers available on `fake`. To replace one or add your own, subclass
    this and name the subclass in the `FAKERS` option."""

    text = Text
    heading = Heading
    paragraph = Paragraph
    rich_text = RichText
    name = Name
    email = Email
    url = Url
    number = Number
    date = Moment
    image = Image
    one_of = OneOf
    existing_row = ExistingRow
    new_row = NewRow


class ConfiguredFakers:
    """Looks up each faker on the class in the `FAKERS` option."""

    def __getattr__(self, name: str) -> Any:
        return getattr(import_string(options().FAKERS), name)


fake: Any = ConfiguredFakers()


__all__ = [
    "Email",
    "ExistingPage",
    "ExistingRow",
    "Faker",
    "Fakers",
    "FirstChoice",
    "Heading",
    "Image",
    "Moment",
    "Name",
    "NewRow",
    "No",
    "Number",
    "OneOf",
    "Paragraph",
    "PlaceholderImage",
    "RichText",
    "SampleFaker",
    "Text",
    "Url",
    "current_item",
    "fake",
    "list_item",
]
