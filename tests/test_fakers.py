import base64
import datetime
from decimal import Decimal

from django.db.migrations.writer import MigrationWriter
from django.template import engines

from wagtail import blocks, hooks
from wagtail.documents.blocks import DocumentChooserBlock
from wagtail.embeds.blocks import EmbedBlock
from wagtail.images.blocks import ImageBlock, ImageChooserBlock
from wagtail_auto_block_preview.blocks import StructBlock
from wagtail_auto_block_preview.fakers import (
    ExistingPage,
    ExistingRow,
    FirstChoice,
    Heading,
    Image,
    PlaceholderImage,
    fake,
    list_item,
)
from wagtail_auto_block_preview.fakers.embeds import Embed
from wagtail_auto_block_preview.fakers.tables import Table

import pytest

from tests.testapp.models import AlphaPage, BetaPage, GammaPage, Widget

NAMED = [
    fake.text(),
    fake.heading(),
    fake.paragraph(),
    fake.rich_text(),
    fake.name(),
    fake.email(),
    fake.url(),
    fake.number(),
    fake.date(),
    fake.image(),
    fake.one_of("a", "b"),
]


def as_item(index, faker, block=None):
    with list_item(index):
        return faker(block)


class WidgetChooserBlock(blocks.ChooserBlock):
    target_model = Widget
    widget = None

    class Meta:
        icon = "snippet"


@pytest.mark.parametrize("faker", NAMED, ids=lambda faker: type(faker).__name__)
def test_the_same_value_every_time(faker):
    assert faker() == faker()


@pytest.mark.parametrize("faker", NAMED, ids=lambda faker: type(faker).__name__)
def test_it_can_be_written_to_a_migration(faker):
    source, _imports = MigrationWriter.serialize(faker)
    assert type(faker).__name__ in source


@pytest.mark.parametrize("faker", [fake.text(), fake.name(), fake.email(), fake.url()])
def test_items_of_a_list_differ_the_same_way(faker):
    items = [as_item(index, faker) for index in range(3)]
    assert len(set(items)) == 3
    assert items == [as_item(index, faker) for index in range(3)]


class TestText:
    @pytest.mark.parametrize("faker", [fake.text, fake.heading])
    @pytest.mark.parametrize("words", range(1, 31))
    def test_words_is_the_length(self, faker, words):
        for index in range(3):
            with list_item(index):
                assert len(faker(words=words)().split()) == words

    def test_a_text_of_that_length_is_used_whole(self):
        assert fake.heading(words=3)() == "A short heading"

    def test_texts_of_your_own_are_used_whole(self):
        class ShopHeading(Heading):
            samples = ("Free delivery this week", "New in our shop today")

        assert ShopHeading()() == "Free delivery this week"
        assert ShopHeading(words=5)() == "New in our shop today"
        assert ShopHeading(words=2)() == "Free delivery"

    def test_it_is_cut_between_words(self):
        block = blocks.CharBlock(max_length=12)
        assert fake.text()(block) == "Some example"

    def test_a_word_that_does_not_fit_is_cut(self):
        assert fake.text()(blocks.CharBlock(max_length=3)) == "Som"

    def test_rich_text_counts_the_text_and_not_the_markup(self):
        block = blocks.RichTextBlock(max_length=20)
        assert fake.rich_text()(block) == "<p>This is where the</p>"

    def test_rich_text_paragraphs(self):
        assert fake.rich_text(paragraphs=3)().count("<p>") == 3


class TestNumber:
    def test_it_starts_at_the_lowest_the_block_allows(self):
        assert fake.number()(blocks.IntegerBlock(min_value=5)) == 5
        assert fake.number()(blocks.IntegerBlock(max_value=-3)) == -3
        assert fake.number()(blocks.IntegerBlock()) == 1

    def test_a_range_gives_each_item_the_next(self):
        faker = fake.number(min=4, max=5)
        assert [as_item(index, faker) for index in range(3)] == [4, 5, 4]

    def test_the_block_has_the_last_word(self):
        block = blocks.IntegerBlock(min_value=10, max_value=11)
        assert as_item(4, fake.number(min=1), block) == 11

    def test_it_has_the_type_of_the_block(self):
        assert isinstance(fake.number()(blocks.FloatBlock()), float)
        price = fake.number(min=2)(blocks.DecimalBlock(decimal_places=2))
        assert price == Decimal("2.00")
        assert price.as_tuple().exponent == -2


def test_a_moment_follows_the_block():
    assert isinstance(fake.date()(blocks.TimeBlock()), datetime.time)
    assert isinstance(fake.date()(blocks.DateTimeBlock()), datetime.datetime)
    assert type(fake.date()(blocks.DateBlock())) is datetime.date


class TestFirstChoice:
    def test_a_blank_choice_is_passed_over(self):
        block = blocks.ChoiceBlock(choices=[("", "None"), ("a", "A")], required=False)
        assert FirstChoice()(block) == "a"

    def test_groups(self):
        block = blocks.ChoiceBlock(choices=[("Group", [("b", "B")]), ("a", "A")])
        assert FirstChoice()(block) == "b"

    def test_multiple(self):
        block = blocks.MultipleChoiceBlock(choices=[("a", "A"), ("b", "B")])
        assert FirstChoice()(block) == ["a"]


class TestImage:
    @pytest.mark.parametrize(
        ("size", "expected"),
        [
            ({}, (800, 600)),
            ({"ratio": "16x9"}, (800, 450)),
            ({"ratio": "16x9", "width": 1600}, (1600, 900)),
            ({"ratio": "16x9", "height": 90}, (160, 90)),
            ({"width": 300, "height": 200}, (300, 200)),
        ],
    )
    def test_size(self, size, expected):
        image = fake.image(**size)()
        assert (image.width, image.height) == expected

    def svg(self, image):
        return base64.b64decode(image.split(",")[1]).decode()

    def test_the_label_is_escaped(self):
        assert "a &lt; b" in self.svg(fake.image(label="a < b")())

    def test_a_subclass_has_colors_of_its_own(self):
        class Red(Image):
            default_colors = (("#ff0000", "#aa0000"),)

        assert "#ff0000" in self.svg(Red()())

    def test_a_subclass_draws_on_it(self):
        class Dotted(Image):
            def get_content(self, width, height):
                return f'<circle r="{width}"/>'

        assert '<circle r="800"/>' in self.svg(Dotted()())

    def test_wagtails_image_block_gets_its_fields(self):
        value = fake.image()(ImageBlock())
        assert isinstance(value["image"], PlaceholderImage)


@pytest.mark.django_db
class TestRows:
    def test_the_first_by_primary_key(self):
        first = Widget.objects.create(name="b")
        Widget.objects.create(name="a")
        assert ExistingRow()(WidgetChooserBlock()) == first

    def test_nothing_when_there_is_none(self):
        assert ExistingRow()(WidgetChooserBlock()) is None

    def test_a_block_that_narrows_its_field_is_respected(self):
        class OnlyB(WidgetChooserBlock):
            @property
            def field(self):
                field = super().field
                field.queryset = Widget.objects.filter(name="b")
                return field

        Widget.objects.create(name="a")
        chosen = Widget.objects.create(name="b")
        assert ExistingRow()(OnlyB()) == chosen

    def test_a_new_row_is_there_and_leaves_nothing_behind(self):
        row = fake.new_row(lambda: Widget.objects.create(name="new"))()
        assert row.pk
        assert not Widget.objects.exists()


@pytest.mark.django_db
class TestPages:
    @pytest.fixture(autouse=True)
    def pages(self):
        from wagtail.models import Page

        root = Page.objects.get(depth=1)
        self.gamma = root.add_child(instance=GammaPage(title="Gamma"))
        self.beta = root.add_child(instance=BetaPage(title="Beta"))
        self.alpha = root.add_child(instance=AlphaPage(title="Alpha"))

    def test_never_the_root(self):
        assert ExistingPage()(blocks.PageChooserBlock()).depth > 1

    def test_only_the_types_the_block_takes(self):
        one = blocks.PageChooserBlock(page_type="testapp.AlphaPage")
        two = blocks.PageChooserBlock(page_type=["testapp.AlphaPage", "testapp.BetaPage"])
        assert ExistingPage()(one).pk == self.alpha.pk
        assert ExistingPage()(two).pk == self.beta.pk

    def test_the_hook_of_the_chooser_narrows_it(self):
        def only_gamma(pages, request):
            return pages.filter(title="Gamma")

        with hooks.register_temporarily("construct_page_chooser_queryset", only_gamma):
            assert ExistingPage()(blocks.PageChooserBlock()).pk == self.gamma.pk

    def test_documents_have_a_hook_too(self):
        def none(documents, request):
            return documents.none()

        with hooks.register_temporarily("construct_document_chooser_queryset", none):
            faker = ExistingRow("construct_document_chooser_queryset")
            assert faker(DocumentChooserBlock()) is None


def test_an_embed_is_a_picture_and_fetches_nothing():
    html = Embed()(EmbedBlock(max_width=400, max_height=300)).html
    assert html.startswith('<img src="data:image/svg+xml')


def test_a_table_has_the_size_it_starts_with():
    from wagtail.contrib.table_block.blocks import TableBlock

    data = Table()(TableBlock(table_options={"startRows": 2, "startCols": 4}))["data"]
    assert [len(row) for row in data] == [4, 4]


class TestImageTags:
    """A placeholder in the image tags of Wagtail."""

    def render(self, tag, block):
        template = engines["django"].from_string("{% load wagtailimages_tags %}" + tag)
        return template.render(
            {"image": StructBlock([("image", block)]).get_preview_value()["image"]}
        )

    @pytest.mark.parametrize("block", [ImageChooserBlock(), ImageBlock()], ids=["chooser", "block"])
    @pytest.mark.parametrize(
        ("tag", "size"),
        [
            ("{% image image fill-400x300 class='wide' %}", ("400", "300")),
            ("{% image image width-400 %}", ("400", "300")),
            ("{% image image max-400x400 %}", ("400", "300")),
            ("{% image image min-400x400 %}", ("533", "400")),
            (
                "{% image image original as photo %}<img {{ photo.attrs }}>",
                ("800", "600"),
            ),
            ("{% srcset_image image width-{200,400} sizes='50vw' %}", ("200", "150")),
            ("{% picture image format-{webp,jpeg} width-{200,400} sizes='50vw' %}", ("200", "150")),
        ],
        ids=["image", "one side", "max", "min", "as", "srcset", "picture"],
    )
    def test_it_is_an_image_of_the_size_asked_for(self, block, tag, size):
        html = self.render(tag, block).replace("'", '"')

        assert 'src="data:image/svg+xml;base64,' in html
        assert f'width="{size[0]}"' in html
        assert f'height="{size[1]}"' in html

    def test_a_block_without_a_template_shows_it(self):
        block = ImageChooserBlock(preview_value=fake.image())

        assert "<img" in block.render(block.get_preview_value())


def test_html_counts_where_the_block_counts_it():
    html = blocks.RawHTMLBlock(max_length=20, preview_value=fake.rich_text()).get_preview_value()

    assert 0 < len(html) <= 20


def test_a_number_between_a_decimal_and_a_float():
    block = blocks.DecimalBlock(min_value=Decimal("1.5"), preview_value=fake.number(min=1, max=5.5))

    assert block.get_preview_value() == Decimal("1.5")
