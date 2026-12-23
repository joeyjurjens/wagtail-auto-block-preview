import logging
from uuid import uuid4

from django.core.exceptions import ImproperlyConfigured
from django.utils import translation
from django.utils.functional import lazy

from wagtail import blocks
from wagtail.blocks import StreamValue
from wagtail.contrib.typed_table_block.blocks import TypedTableBlock
from wagtail.embeds.blocks import EmbedBlock
from wagtail.images.blocks import ImageBlock, ImageChooserBlock
from wagtail_auto_block_preview import fake
from wagtail_auto_block_preview.blocks import ListBlock, StreamBlock, StructBlock
from wagtail_auto_block_preview.fakers import PlaceholderImage
from wagtail_auto_block_preview.registry import registry

import pytest


class Person(StructBlock):
    name = blocks.CharBlock(preview_value=fake.name())
    role = blocks.CharBlock(default="Member")
    note = blocks.CharBlock(required=False)


class Body(StreamBlock):
    heading = blocks.CharBlock()
    person = Person()


class Section(StructBlock):
    title = blocks.CharBlock()
    people = ListBlock(Person())
    body = Body(default=["heading", ("person", {"role": "Chair"})])


@pytest.fixture
def configure(settings):
    def configure(**options):
        settings.WAGTAIL_AUTO_BLOCK_PREVIEW = options

    return configure


def preview(block):
    return block.get_preview_value()


class TestOrder:
    def test_preview_value_comes_first(self):
        block = StructBlock([("x", blocks.CharBlock(default="start", preview_value="shown"))])
        assert preview(block)["x"] == "shown"

    def test_then_the_default_wherever_it_was_given(self):
        class InMeta(blocks.CharBlock):
            class Meta:
                default = "meta"

        class InInit(blocks.CharBlock):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.meta.default = "init"

        block = StructBlock(
            [("a", blocks.CharBlock(default="given")), ("b", InMeta()), ("c", InInit())]
        )
        assert list(preview(block).values()) == ["given", "meta", "init"]

    def test_then_the_faker_of_the_class(self):
        registry.register(blocks.CharBlock, fake.one_of("faked"))
        assert preview(StructBlock([("x", blocks.CharBlock())]))["x"] == "faked"

    def test_then_what_the_blocks_in_it_show(self):
        value = preview(Section())
        assert value["title"]
        assert [person["name"] for person in value["people"]] == [
            "John Doe",
            "Jane Doe",
            "John Smith",
        ]
        assert value["body"][1].value["role"] == "Chair"

    def test_a_block_with_a_preview_method_of_its_own_is_asked(self):
        class Own(blocks.StructBlock):
            def get_preview_value(self):
                return self.normalize({"x": "own"})

            x = blocks.CharBlock()

        assert preview(StructBlock([("own", Own())]))["own"]["x"] == "own"

    def test_a_faker_that_fails_takes_nothing_else_with_it(self, caplog):
        def broken(block):
            raise ValueError

        registry.register(blocks.URLBlock, broken)
        block = StructBlock([("url", blocks.URLBlock()), ("text", blocks.CharBlock())])
        with caplog.at_level(logging.WARNING):
            value = preview(block)
        assert value["url"] is None
        assert value["text"]
        assert "URLBlock" in caplog.text

    def test_wagtails_blocks_inside_ours_take_part(self):
        inner = blocks.StructBlock([("x", blocks.CharBlock())])
        block = StructBlock([("list", blocks.ListBlock(inner))])
        assert all(item["x"] for item in preview(block)["list"])

    def test_a_block_that_stands_in_for_another(self):
        class StandIn:
            def __init__(self, block):
                self.block = block

            @property
            def __class__(self):
                return self.block.__class__

            def __getattr__(self, name):
                return getattr(self.block, name)

        stream = StreamBlock([("text", blocks.CharBlock())])
        stream.child_blocks["text"] = StandIn(stream.child_blocks["text"])
        stream.meta.preview_value = ["text"]
        assert preview(stream)[0].value


class TestLeavingOut:
    def test_a_preview_names_only_some_fields(self):
        block = Section(preview_value={"title": "Us", "people": [{"role": "Boss"}, {}]})
        value = preview(block)
        assert value["title"] == "Us"
        assert [person["role"] for person in value["people"]] == ["Boss", "Member"]
        assert value["people"][1]["name"] == "Jane Doe"

    def test_a_default_too(self):
        class Team(StructBlock):
            people = ListBlock(Person(), default=[{"name": "Kim"}, {}])

        people = Team().get_default()["people"]
        assert [(person["name"], person["role"]) for person in people] == [
            ("Kim", "Member"),
            (None, "Member"),
        ]

    def test_a_stream_by_the_names_of_its_blocks(self):
        value = Body(default=["person", ("heading", "Hello"), "person"]).get_default()
        assert isinstance(value, StreamValue)
        assert [child.block_type for child in value] == ["person", "heading", "person"]
        assert value[1].value == "Hello"

    def test_the_second_block_of_a_kind_is_the_second_item(self):
        value = preview(Body(preview_value=["person", "person"]))
        assert [child.value["name"] for child in value] == ["John Doe", "Jane Doe"]

    def test_a_faker_anywhere_in_it(self):
        block = Section(preview_value={"people": [{"role": fake.one_of("a", "b")}] * 2})
        assert [person["role"] for person in preview(block)["people"]] == ["a", "b"]

    def test_a_name_that_does_not_exist(self):
        with pytest.raises(ValueError, match="Section has no field 'titel'"):
            preview(Section(preview_value={"titel": "x"}))
        with pytest.raises(ValueError, match="Body has no block 'headng'"):
            preview(Body(preview_value=["headng"]))

    def test_empty_stays_empty(self):
        value = preview(Section(preview_value={"people": [], "body": []}))
        assert not len(value["people"])
        assert not len(value["body"])

    def test_wagtails_own_stream_format(self):
        block = Body(preview_value=[{"type": "heading", "value": "Stored"}])
        assert preview(block)[0].value == "Stored"

    def test_a_function_and_a_lazy_string(self):
        class Spoken(StructBlock):
            text = blocks.CharBlock()

            class Meta:
                preview_value = staticmethod(
                    lambda: {"text": lazy(translation.get_language, str)()}
                )

        with translation.override("nl"):
            assert preview(Spoken())["text"] == "nl"


class TestLists:
    @pytest.mark.parametrize(
        ("limits", "count"),
        [({}, 3), ({"min_num": 5}, 5), ({"max_num": 2}, 2), ({"max_num": 0}, 0)],
    )
    def test_three_items_within_its_limits(self, limits, count):
        assert len(preview(ListBlock(blocks.CharBlock(), **limits))) == count

    def test_a_list_says_how_many_items_it_shows(self):
        assert len(preview(ListBlock(blocks.CharBlock(), preview_items=6))) == 6
        assert len(preview(ListBlock(blocks.CharBlock(), preview_items=6, max_num=4))) == 4
        assert len(preview(ListBlock(blocks.CharBlock(), preview_items=6, default=[]))) == 6

    @pytest.mark.parametrize(
        "child",
        [
            ListBlock(blocks.CharBlock()),
            StreamBlock([("text", blocks.CharBlock())], preview_value=["text"]),
            StructBlock([("buttons", ListBlock(blocks.CharBlock()))]),
            StructBlock([("made", blocks.CharBlock(default=lambda: str(uuid4())))]),
            EmbedBlock(default="https://example.com/video"),
            TypedTableBlock([("text", blocks.CharBlock())]),
        ],
        ids=["list", "stream", "struct with a list", "callable default", "embed", "table"],
    )
    def test_three_items_of_anything(self, child):
        assert len(preview(ListBlock(child))) == 3
        assert len(preview(ListBlock(StructBlock([("child", child)])))) == 3

    @pytest.mark.parametrize("names", [["id"], ["id", "type", "value"]])
    def test_fields_named_like_what_wagtail_stores(self, names):
        struct = StructBlock([(name, blocks.CharBlock()) for name in names])

        assert len(preview(ListBlock(struct))) == 3
        assert len(preview(ListBlock(StructBlock([("list", ListBlock(struct))])))) == 3
        assert len(ListBlock(struct).get_default()) == 1

    def test_a_block_that_holds_itself_ends(self):
        node = StructBlock([("title", blocks.CharBlock())])
        node.child_blocks["nodes"] = ListBlock(node)

        value = preview(node)

        assert len(value["nodes"]) == 3
        assert len(value["nodes"][0]["nodes"]) == 0

    def test_a_block_that_holds_itself_ends_with_a_preview_value(self):
        node = StructBlock([("title", blocks.CharBlock())])
        node.child_blocks["nodes"] = ListBlock(node, preview_value=[{}, {}])
        section = StructBlock([("title", blocks.CharBlock())])
        body = StreamBlock([("section", section)], preview_value=["section"])
        section.child_blocks["body"] = body

        assert len(preview(node)["nodes"]) == 2
        assert len(preview(node)["nodes"][0]["nodes"]) == 0
        assert len(preview(body)[0].value["body"]) == 0

    def test_nested_items_that_are_written_out_are_kept(self):
        node = StructBlock([("title", blocks.CharBlock())])
        nodes = ListBlock(node)
        node.child_blocks["nodes"] = nodes
        nested = ListBlock(node, preview_value=[{"nodes": [{"nodes": [{"title": "Deep"}]}]}])

        assert preview(nested)[0]["nodes"][0]["nodes"][0]["title"] == "Deep"

    def test_a_default_a_subclass_made_with_its_child(self):
        class Made(ListBlock):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.meta.default = [self.child_block.normalize({"name": "Basic"})]

        value = preview(Made(StructBlock([("name", blocks.CharBlock())])))

        assert [item["name"] for item in value] == ["Basic"]

    def test_the_items_it_starts_with(self):
        assert list(preview(ListBlock(blocks.CharBlock(), default=["a"]))) == ["a"]

    def test_a_default_given_by_a_subclass(self):
        class Two(ListBlock):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.meta.default = ["a", "b"]

        assert list(preview(Two(blocks.CharBlock()))) == ["a", "b"]


class TestImages:
    def test_a_chooser_and_an_image_block(self):
        block = StructBlock([("chooser", ImageChooserBlock()), ("block", ImageBlock())])
        assert all(isinstance(value, PlaceholderImage) for value in preview(block).values())

    def test_items_have_colors_of_their_own(self):
        assert len(set(preview(ListBlock(ImageChooserBlock())))) == 3


class TestOptions:
    def test_an_optional_image_can_stay_empty(self, configure):
        configure(FILL_OPTIONAL=False)
        assert not preview(StructBlock([("image", ImageBlock(required=False))]))["image"]

    def test_optional_fields_can_stay_empty(self, configure):
        assert preview(Person())["note"]
        configure(FILL_OPTIONAL=False)
        assert preview(Person())["note"] == ""
        assert preview(Person())["name"]

    def test_the_number_of_items(self, configure):
        configure(LIST_ITEMS=1)
        assert len(preview(ListBlock(blocks.CharBlock()))) == 1

    def test_blocks_that_do_not_take_part(self, configure):
        configure(APPLIES_TO="tests.test_values.is_not_a_person")
        assert preview(Person())["name"] is None
        assert preview(Section())["title"]

    def test_an_option_that_does_not_exist(self, configure):
        configure(FILL_OPTIONALS=False)
        with pytest.raises(ImproperlyConfigured, match="FILL_OPTIONALS"):
            preview(Person())


def is_not_a_person(block):
    return not isinstance(block, Person)


def test_a_list_class_that_starts_empty_still_previews_its_items():
    class StartsEmpty(ListBlock):
        class Meta:
            default = []

    block = StartsEmpty(Person())

    assert len(block.get_default()) == 0
    assert len(block.get_preview_value()) == 3
    assert len(StartsEmpty(Person(), default=[]).get_preview_value()) == 0
