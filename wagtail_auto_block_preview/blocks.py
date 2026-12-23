from wagtail import blocks

from .mixins import PreviewMixin


class StructBlock(PreviewMixin, blocks.StructBlock):
    pass


class ListBlock(PreviewMixin, blocks.ListBlock):
    pass


class StreamBlock(PreviewMixin, blocks.StreamBlock):
    pass
