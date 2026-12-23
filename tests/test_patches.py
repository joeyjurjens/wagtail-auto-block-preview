"""What needs a process of its own: the same preview in each, and patching."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RENDER = """
import json
import django
from django.conf import settings
import tests.settings as base

settings.configure(
    **{name: getattr(base, name) for name in dir(base) if name.isupper()},
    WAGTAIL_AUTO_BLOCK_PREVIEW={"PATCH_WAGTAIL": __PATCH__},
)
__EARLY__
django.setup()

from wagtail import blocks
from wagtail_auto_block_preview import PreviewMixin, fake
from wagtail_auto_block_preview.mixins import BasePreview
from wagtail_auto_block_preview.blocks import StructBlock


def stored(block, value):
    def strip(data):
        if isinstance(data, dict):
            return {key: strip(item) for key, item in data.items() if key != "id"}
        return [strip(item) for item in data] if isinstance(data, list) else data

    return strip(block.get_prep_value(value))


class Person(__BASE__):
    name = blocks.CharBlock(preview_value=fake.name())
    born = blocks.DateBlock()
    score = blocks.IntegerBlock()


class Section(__BASE__):
    title = blocks.CharBlock()
    body = blocks.RichTextBlock()
    people = blocks.ListBlock(Person())
    stream = blocks.StreamBlock(
        [("text", blocks.TextBlock())], default=["text", "text"]
    )


class Plain(blocks.StructBlock):
    title = blocks.CharBlock()


class Mixed(PreviewMixin, blocks.StructBlock):
    title = blocks.CharBlock()


block = Section()
print(json.dumps(default=str, obj={
    "value": stored(block, block.get_preview_value()),
    "patched": issubclass(blocks.StructBlock, BasePreview),
    "mixed": Mixed().get_preview_value()["title"],
    "plain": Plain().get_preview_value()["title"],
    "subclass": StructBlock([("t", blocks.CharBlock())]).get_preview_value()["t"],
}))
"""


def render(patch: bool, base: str, early: str = "", seed: str = "0") -> dict:
    script = (
        RENDER.replace("__PATCH__", str(patch))
        .replace("__BASE__", base)
        .replace("__EARLY__", early)
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env={**os.environ, "PYTHONHASHSEED": seed, "DJANGO_SETTINGS_MODULE": ""},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_the_same_preview_in_every_process():
    first = render(False, "StructBlock", seed="1")
    second = render(False, "StructBlock", seed="2")
    assert first == second
    assert first["value"]["people"][1]["value"]["name"] == "Jane Doe"
    assert not first["patched"]
    assert first["plain"] is None


def test_patching_gives_wagtails_own_classes_the_behaviour():
    result = render(True, "blocks.StructBlock")
    assert result["patched"]
    assert result["plain"] == "Some example text goes here"
    assert result["value"] == render(False, "StructBlock")["value"]
    assert result["subclass"] == result["mixed"] == result["plain"]


def test_patching_after_the_blocks_module_was_imported():
    early = "from wagtail_auto_block_preview import blocks as early_blocks"
    result = render(True, "blocks.StructBlock", early=early)
    assert result["patched"]
    assert result["subclass"] == "Some example text goes here"
