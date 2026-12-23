from wagtail import blocks, hooks
from wagtail_auto_block_preview import fake
from wagtail_auto_block_preview.fakers import Fakers, Heading, SampleFaker, Text
from wagtail_auto_block_preview.registry import registry


class ShoutBlock(blocks.CharBlock):
    pass


def test_a_faker_counts_for_subclasses():
    assert registry.lookup(ShoutBlock()) is registry.lookup(blocks.CharBlock())


def test_the_nearest_class_wins():
    registry.register(ShoutBlock, str)
    assert registry.lookup(ShoutBlock()) is str
    assert registry.lookup(blocks.CharBlock()) is not str


def test_a_block_nobody_knows():
    assert registry.lookup(blocks.Block()) is None


def test_a_project_comes_before_this_package():
    with hooks.register_temporarily("register_block_fakers", lambda: [(blocks.CharBlock, str)]):
        assert registry.lookup(blocks.CharBlock()) is str


class ShopText(Text):
    samples = ("Free delivery",)


class Company(SampleFaker):
    samples = ("Example Ltd",)


class ShopFakers(Fakers):
    text = ShopText
    company = Company


def test_a_project_replaces_and_adds_fakers(settings):
    settings.WAGTAIL_AUTO_BLOCK_PREVIEW = {"FAKERS": "tests.test_registry.ShopFakers"}

    assert fake.text()() == "Free delivery"
    assert fake.company()() == "Example Ltd"
    assert fake.heading is Heading
    assert registry.lookup(blocks.CharBlock())(None) == "Free delivery"
