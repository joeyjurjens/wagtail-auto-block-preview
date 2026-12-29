from wagtail.blocks import CharBlock
from wagtail.blocks import ListBlock as WagtailListBlock
from wagtail.blocks import StreamBlock as WagtailStreamBlock
from wagtail.blocks import StructBlock as WagtailStructBlock
from wagtail.blocks.list_block import ListBlockAdapter
from wagtail.blocks.stream_block import StreamBlockAdapter
from wagtail.images.blocks import ImageBlock, ImageChooserBlock
from wagtail_auto_block_preview import fake
from wagtail_auto_block_preview.blocks import ListBlock, StreamBlock, StructBlock
from wagtail_auto_block_preview.values import get_start, previews

import pytest


class Card(StructBlock):
    title = CharBlock(default="Title")
    label = CharBlock(preview_value="Label")
    text = CharBlock()
    image = ImageChooserBlock(preview_value=fake.image())


class Cards(StructBlock):
    cards = ListBlock(Card(), preview_value=[{}, {"title": "Second"}])


class Body(StreamBlock):
    cards = Cards()


@pytest.fixture
def start_from_preview(settings):
    settings.WAGTAIL_AUTO_BLOCK_PREVIEW = {"START_FROM_PREVIEW": True}


def test_a_new_block_starts_empty_by_default():
    assert get_start(Card())["label"] is None
    assert len(get_start(Cards())["cards"]) == 1


def test_a_new_block_starts_with_the_preview_values(start_from_preview):
    first, second = get_start(Cards())["cards"]

    assert (first["title"], first["label"]) == ("Title", "Label")
    assert second["title"] == "Second"


def test_what_is_generated_or_can_not_be_saved_is_left_out(start_from_preview):
    card = get_start(Card())

    assert card["text"] is None
    assert card["image"] is None


def example_image():
    return fake.image()()


class Photo(StructBlock):
    label = CharBlock()
    chooser = ImageChooserBlock()
    image = ImageBlock()


PHOTO = {
    "label": "Label",
    "chooser": example_image(),
    "image": {"image": example_image(), "decorative": True, "alt_text": ""},
}


@pytest.mark.parametrize(
    "block",
    [
        ImageChooserBlock(preview_value=example_image()),
        ImageChooserBlock(preview_value=example_image),
        ImageBlock(preview_value=example_image()),
        ImageBlock(preview_value=PHOTO["image"]),
        Photo(preview_value=PHOTO),
        Photo(preview_value=lambda: Photo().normalize(PHOTO)),
        ListBlock(Photo(), preview_value=[PHOTO]),
        ListBlock(Photo(), preview_value=lambda: ListBlock(Photo()).normalize([PHOTO])),
        StreamBlock([("photo", Photo())], preview_value=[("photo", PHOTO)]),
        StreamBlock(
            [("photo", Photo())],
            preview_value=lambda: previews.complete(
                StreamBlock([("photo", Photo())]), [("photo", PHOTO)]
            ),
        ),
    ],
)
def test_a_placeholder_never_reaches_the_editor(block, start_from_preview):
    state = StreamBlockAdapter().js_args(WagtailStreamBlock([("child", block)]))[2]["child"]

    assert "data:image" not in repr(state)
    assert "Label" in repr(state) or isinstance(block, (ImageChooserBlock, ImageBlock))


def test_a_block_chooses_for_itself(start_from_preview):
    out = CharBlock(preview_value="Label", start_from_preview=False)

    assert get_start(out) is None


def test_a_struct_chooses_for_what_is_in_it(start_from_preview):
    class Price(StructBlock):
        amount = CharBlock(preview_value="19.95")
        note = CharBlock(preview_value="Note", start_from_preview=True)

        class Meta:
            start_from_preview = False

    price = get_start(ListBlock(Price(), preview_items=2))[1]

    assert price["amount"] is None
    assert price["note"] == "Note"


def test_a_struct_can_opt_in_for_what_is_in_it():
    assert get_start(Card(start_from_preview=True))["label"] == "Label"


def test_a_block_can_opt_in():
    assert get_start(CharBlock(preview_value="Label", start_from_preview=True)) == "Label"


def test_a_field_an_old_page_does_not_have_stays_empty(start_from_preview):
    assert len(Cards().to_python({})["cards"]) == 1
    assert Card().to_python({"title": "Old"})["label"] is None


def test_the_editor_gets_the_starting_values(start_from_preview):
    state = StreamBlockAdapter().js_args(Body())[2]["cards"]
    assert [card["value"]["label"] for card in state["cards"]] == ["Label", "Label"]
    assert ListBlockAdapter().js_args(ListBlock(Card()))[2]["label"] == "Label"


def test_a_list_starts_with_as_many_items_as_it_shows(start_from_preview):
    items = get_start(ListBlock(Card(), preview_items=4))

    assert [item["label"] for item in items] == ["Label"] * 4


def test_a_list_class_that_starts_empty_keeps_doing_so(start_from_preview):
    class Chosen(ListBlock):
        class Meta:
            default = []

    assert len(get_start(Chosen(Card(), preview_value=[{}, {}]))) == 0


class TestTheEditor:
    """What the form of a stream or a list hands to a new block."""

    def new_block(self, child, **kwargs):
        block = WagtailStreamBlock([("child", child)], **kwargs)
        return StreamBlockAdapter().js_args(block)[2]["child"]

    def new_item(self, child, list_class=ListBlock, **kwargs):
        return ListBlockAdapter().js_args(list_class(child, **kwargs))[2]

    def test_a_stream_and_a_list_choose_for_their_children(self):
        label = CharBlock(preview_value="Label")

        assert self.new_block(label, start_from_preview=True) == "Label"
        assert self.new_item(label, start_from_preview=True) == "Label"

    def test_and_against_the_option(self, start_from_preview):
        label = CharBlock(preview_value="Label")

        assert self.new_block(label, start_from_preview=False) is None
        assert self.new_item(label, start_from_preview=False) is None

    def test_it_is_what_wagtail_gives_when_nothing_opted_in(self):
        class Made(CharBlock):
            def get_default(self):
                return "made"

        class MadeList(WagtailListBlock):
            def get_default(self):
                return self.normalize(["a", "b"])

        children = [
            CharBlock(),
            CharBlock(default="a", preview_value="b"),
            CharBlock(default=lambda: "called"),
            Made(default="a"),
            MadeList(CharBlock()),
            WagtailListBlock(CharBlock(), preview_value=["a"]),
            WagtailListBlock(CharBlock(), default=["a"]),
            WagtailStreamBlock([("text", CharBlock())], default=[("text", "a")]),
            # The name of a field that was removed.
            WagtailStructBlock([("text", CharBlock())], default={"text": "a", "old": 1}),
            WagtailStructBlock([("list", WagtailListBlock(CharBlock(preview_value="a")))]),
        ]
        for child in children:
            expected = child.get_form_state(child.get_default())
            assert without_ids(self.new_block(child)) == without_ids(expected)
            assert without_ids(self.new_item(child, WagtailListBlock)) == without_ids(expected)

    def test_a_default_that_is_made_is_kept(self, start_from_preview):
        class Made(CharBlock):
            def get_default(self):
                return "made"

        assert self.new_block(Made(default="a", preview_value="b")) == "made"


def without_ids(state):
    if isinstance(state, dict):
        return {key: without_ids(value) for key, value in state.items() if key != "id"}
    return [without_ids(item) for item in state] if isinstance(state, list) else state


def test_a_struct_in_a_partial_value_chooses_for_itself(start_from_preview):
    inner = StructBlock([("label", CharBlock(preview_value="Label"))], start_from_preview=False)
    outer = StructBlock([("inner", inner)], preview_value={"inner": {}})

    assert get_start(outer)["inner"]["label"] is None


def test_the_items_a_list_starts_with_start_from_the_preview(start_from_preview):
    items = get_start(ListBlock(Card(), default=[{}, {"title": "Second"}]))

    assert [(item["title"], item["label"]) for item in items] == [
        ("Title", "Label"),
        ("Second", "Label"),
    ]


def test_a_block_opts_in_wherever_it_is():
    card = Card(start_from_preview=True)
    in_a_list = StructBlock([("cards", ListBlock(card))])
    in_a_stream = StreamBlock([("card", card)], default=["card"])

    assert get_start(in_a_list)["cards"][0]["label"] == "Label"
    assert get_start(in_a_stream)[0].value["label"] == "Label"


@pytest.mark.parametrize("list_class", [ListBlock, WagtailListBlock])
@pytest.mark.parametrize("enabled", [True, False])
def test_a_block_that_holds_itself_ends(list_class, enabled, settings):
    settings.WAGTAIL_AUTO_BLOCK_PREVIEW = {"START_FROM_PREVIEW": enabled}
    node = WagtailStructBlock([("label", CharBlock(preview_value="Label"))])
    node.child_blocks["nodes"] = list_class(node)

    start = get_start(node)

    assert start["label"] == ("Label" if enabled else None)
    assert len(start["nodes"]) == 1
