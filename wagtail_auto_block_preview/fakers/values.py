import datetime
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.utils import timezone

from wagtail.blocks import (
    Block,
    ChoiceBlock,
    DateTimeBlock,
    DecimalBlock,
    FloatBlock,
    IntegerBlock,
    MultipleChoiceBlock,
    TimeBlock,
)

from .base import Faker, current_item


class OneOf(Faker):
    """Picks from the given values; each item of a list uses the next one."""

    def __init__(self, *values: Any) -> None:
        self.values = values

    def __call__(self, block: Block | None = None) -> Any:
        return self.values[current_item() % len(self.values)]


class Number(Faker):
    """The lowest number the block allows. With `min` or `max`, the items of a
    list count up within that range."""

    def __init__(self, min: float | None = None, max: float | None = None) -> None:
        self.min = min
        self.max = max

    def __call__(self, block: Block | None = None) -> Any:
        field = getattr(block, "field", None)
        lowest = self.lowest_for(getattr(field, "min_value", None))
        highest = getattr(field, "max_value", None)
        value = lowest + type(lowest)(self.step(lowest))
        if highest is not None and value > highest:
            value = highest
        return self.as_type_of(block, value)

    def lowest_for(self, allowed: Any) -> Any:
        given = [number for number in (self.min, allowed) if number is not None]
        if given:
            return max(given)
        return 1 if self.max is None or self.max >= 1 else self.max

    def step(self, lowest: Any) -> int:
        if self.min is None and self.max is None:
            return 0
        if self.max is None:
            return current_item()
        return current_item() % (int(float(self.max) - float(lowest)) + 1)

    def as_type_of(self, block: Block | None, value: Any) -> Any:
        if isinstance(block, IntegerBlock):
            return int(value)
        if isinstance(block, FloatBlock):
            return float(value)
        if isinstance(block, DecimalBlock):
            number = Decimal(str(value))
            places = block.field.decimal_places
            return number if places is None else number.quantize(Decimal(1).scaleb(-places))
        return value


class Moment(Faker):
    """A fixed date, time or datetime, depending on the type of the block."""

    date = datetime.date(2026, 1, 15)
    time = datetime.time(12, 0)

    def __call__(
        self, block: Block | None = None
    ) -> datetime.date | datetime.datetime | datetime.time:
        if isinstance(block, TimeBlock):
            return self.time
        date = self.date + datetime.timedelta(days=current_item())
        if not isinstance(block, DateTimeBlock):
            return date
        moment = datetime.datetime.combine(date, self.time)
        return timezone.make_aware(moment) if settings.USE_TZ else moment


class FirstChoice(Faker):
    """The first choice that is not blank."""

    def __call__(self, block: ChoiceBlock | MultipleChoiceBlock) -> Any:  # ty: ignore[invalid-method-override]
        first = next(self.choices_of(block), None)
        if isinstance(block, MultipleChoiceBlock):
            return [] if first is None else [first]
        return "" if first is None else first

    def choices_of(self, block: ChoiceBlock | MultipleChoiceBlock) -> Any:
        for value, label in block.field.choices:
            group = label if isinstance(label, (list, tuple)) else [(value, label)]
            yield from (option for option, _ in group if option not in ("", None))


class No(Faker):
    def __call__(self, block: Block | None = None) -> bool:
        return False
