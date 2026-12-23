from collections.abc import Callable
from typing import Any

from django.db.models import QuerySet

from wagtail import hooks
from wagtail.blocks import Block, ChooserBlock, PageChooserBlock

from ..sandbox import render_in_sandbox
from .base import Faker


class ExistingRow(Faker):
    """The first row of the queryset of a chooser, or None.

    `hook` is the Wagtail hook that filters that chooser, for example
    `construct_page_chooser_queryset`. It is called with None as the request.
    """

    storable = False

    def __init__(self, hook: str | None = None) -> None:
        self.hook = hook

    def __call__(self, block: ChooserBlock) -> Any:  # ty: ignore[invalid-method-override]
        rows = self.get_queryset(block)
        for narrow in hooks.get_hooks(self.hook) if self.hook else ():
            rows = narrow(rows, None)
        return rows.order_by("pk").first()

    def get_queryset(self, block: ChooserBlock) -> QuerySet:
        return block.field.queryset


class ExistingPage(ExistingRow):
    def __init__(self, hook: str | None = "construct_page_chooser_queryset") -> None:
        super().__init__(hook)

    def get_queryset(self, block: PageChooserBlock) -> QuerySet:  # ty: ignore[invalid-method-override]
        pages = block.field.queryset.exclude(depth=1)
        # With several page types, the queryset of the field is not filtered.
        return pages.type(*block.target_models) if len(block.target_models) > 1 else pages


class NewRow(Faker):
    """The object `create()` returns, which is rolled back immediately. If the
    template queries its relations, render the template in
    `render_in_sandbox()` instead."""

    storable = False

    def __init__(self, create: Callable[[], Any]) -> None:
        self.create = create

    def __call__(self, block: Block | None = None) -> Any:
        return render_in_sandbox(self.create)
