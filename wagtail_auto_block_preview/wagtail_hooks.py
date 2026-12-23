from django.apps import apps

from wagtail import blocks, hooks

from .fakers import ExistingPage, ExistingRow, Faker, FirstChoice, Moment, No, fake

# Runs after the hooks of a project, whose fakers take precedence.
ORDER = 100


@hooks.register("register_block_fakers", order=ORDER)
def register_field_fakers():
    return [
        (blocks.CharBlock, fake.text()),
        (blocks.TextBlock, fake.paragraph()),
        (blocks.RichTextBlock, fake.rich_text()),
        (blocks.RawHTMLBlock, fake.rich_text()),
        (blocks.URLBlock, fake.url()),
        (blocks.EmailBlock, fake.email()),
        (blocks.BooleanBlock, No()),
        (blocks.IntegerBlock, fake.number()),
        (blocks.FloatBlock, fake.number()),
        (blocks.DecimalBlock, fake.number()),
        (blocks.DateBlock, Moment()),
        (blocks.TimeBlock, Moment()),
        (blocks.DateTimeBlock, Moment()),
        (blocks.ChoiceBlock, FirstChoice()),
        (blocks.MultipleChoiceBlock, FirstChoice()),
        (blocks.ChooserBlock, ExistingRow()),
        (blocks.PageChooserBlock, ExistingPage()),
    ]


@hooks.register("register_block_fakers", order=ORDER)
def register_contrib_fakers():
    """Blocks from optional Wagtail apps."""
    fakers: list[tuple[type, Faker]] = []
    if apps.is_installed("wagtail.images"):
        from wagtail.images.blocks import ImageBlock, ImageChooserBlock

        fakers += [(ImageChooserBlock, fake.image()), (ImageBlock, fake.image())]
    if apps.is_installed("wagtail.documents"):
        from wagtail.documents.blocks import DocumentChooserBlock

        fakers.append((DocumentChooserBlock, ExistingRow("construct_document_chooser_queryset")))
    if apps.is_installed("wagtail.embeds"):
        from wagtail.embeds.blocks import EmbedBlock

        from .fakers.embeds import Embed

        fakers.append((EmbedBlock, Embed()))
    if apps.is_installed("wagtail.contrib.table_block"):
        from wagtail.contrib.table_block.blocks import TableBlock

        from .fakers.tables import Table

        fakers.append((TableBlock, Table()))
    return fakers
