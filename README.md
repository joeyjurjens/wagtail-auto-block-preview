# Wagtail Auto Block Preview

Wagtail shows an editor what a block looks like, if a developer gives every block a [preview value](https://docs.wagtail.org/en/stable/topics/streamfield.html#previewing-blocks). This package fills those in. A preview is the same every time: nothing in it is random.

## Installation

```bash
pip install wagtail-auto-block-preview
```

Add `"wagtail_auto_block_preview"` to `INSTALLED_APPS`.

## Usage

Use the `StructBlock`, `ListBlock` and `StreamBlock` of this package instead of Wagtail's:

```python
from wagtail.blocks import CharBlock, RichTextBlock
from wagtail.images.blocks import ImageChooserBlock
from wagtail_auto_block_preview import fake
from wagtail_auto_block_preview.blocks import ListBlock, StructBlock


class PersonBlock(StructBlock):
    name = CharBlock(preview_value=fake.name())
    photo = ImageChooserBlock()


class TeamBlock(StructBlock):
    heading = CharBlock()
    text = RichTextBlock()
    people = ListBlock(PersonBlock())
```

That is a heading, a text and three people, each with a name and a picture. `PreviewMixin` gives another block class the same behaviour, and `PATCH_WAGTAIL` (see [Options](#options)) gives it to Wagtail's own.

A block previews as the first of these that applies:

1. its `preview_value`
2. its `default`
3. the example of its [faker](#fakers)
4. what the blocks in it show

## Fakers

A faker makes an example. Give one to a block whose own example does not fit:

| Faker | Example |
| --- | --- |
| `fake.text()` | Some example text goes here |
| `fake.heading()` | Heading here |
| `fake.heading(words=5)`, `fake.text(words=5)` | A heading of five words |
| `fake.paragraph(sentences=2)` | a few sentences |
| `fake.rich_text(paragraphs=1, sentences=2)` | the same, as HTML |
| `fake.name()`, `fake.email()`, `fake.url()` | John Doe, john.doe@example.com, https://example.com |
| `fake.number(min=None, max=None)` | 1, or the lowest the block allows |
| `fake.date()` | a date, time or datetime, whichever the block holds |
| `fake.image(ratio=None, width=None, height=None, label="", colors=...)` | a drawn landscape |
| `fake.one_of("Designer", "Developer")` | one of these |
| `fake.existing_row()` | the first row of a chooser |
| `fake.new_row(ProductFactory)` | a new row, rolled back again |

Give `new_row` a class or a function of a module, not a `lambda`: the preview value of a block ends up in a migration, and Django can not write a `lambda` there.

The items of a list each get the next example. A `max_length` is respected. `words` is an exact number: up to eight there are texts of that length, and a longer one is put together from them.

### Your own

Subclass `Faker`:

```python
from wagtail_auto_block_preview import Faker


class Stars(Faker):
    def __call__(self, block=None):
        return 4
```

### Replacing the defaults

`fake` gets its fakers from a class. Subclass it to change one everywhere, or to add your own:

```python
from wagtail_auto_block_preview.fakers import Fakers, Heading


class ShopHeading(Heading):
    samples = ("Free delivery this week", "New in our shop")


class ShopFakers(Fakers):
    heading = ShopHeading
    stars = Stars
```

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {"FAKERS": "shop.fakers.ShopFakers"}
```

`fake.heading()` now uses your texts, `fake.stars()` exists, and a new `text` also changes every `CharBlock` without a preview value.

### Per block class

Register a faker for a block class and its subclasses:

```python
from wagtail import hooks


@hooks.register("register_block_fakers")
def register_fakers():
    return [
        (RatingBlock, Stars()),
        (HeadingBlock, fake.heading(words=3)),
    ]
```

## Leaving things out

A `preview_value` and a `default` may name only what matters, at any depth. The rest is filled in. A stream takes the names of its blocks, or `(name, value)` pairs:

```python
class PageBlock(StructBlock):
    ...

    class Meta:
        preview_value = {
            "team": {"people": [{"name": "Kim"}, {}]},
            "body": ["heading", ("quote", {"author": fake.name()})],
        }
```

An empty list stays empty. A name that does not exist is a `ValueError`.

## Lists

A list shows three items, each with the next example. Change that for one list with `preview_items`, or for all of them with the `LIST_ITEMS` option. `min_num` and `max_num` still apply.

```python
people = ListBlock(PersonBlock(), preview_items=6)
```

Use a `preview_value` when the items should differ. Each entry names only what is special about it:

```python
plans = ListBlock(PlanBlock(), preview_value=[{}, {"highlighted": True}, {}])
```

A stream shows nothing until you say which blocks, since any mix is possible: `StreamBlock(..., preview_value=["heading", "text", "text"])`.

## Images

`fake.image()` draws a landscape, so it reads as a picture. It works with the `{% image %}`, `{% srcset_image %}` and `{% picture %}` tags; every rendition is the same drawing.

- `ratio`, `width` and `height` set its size: `fake.image(ratio="16x9")`.
- `label` shows a text instead of the landscape: `fake.image(label="Logo")`.
- `colors` are the backgrounds, as pairs a gradient runs between. Each item of a list uses the next pair: `fake.image(colors=(("#1e3a8a", "#0f172a"),))`.

To change them everywhere, or draw something else, subclass `Image`, override `default_colors` or `get_content()`, and [replace the default](#replacing-the-defaults).

## What a new block starts with

`default` is what a block starts with, and what it previews with unless it has a `preview_value`. `preview_value` is only for the preview.

Turn on `START_FROM_PREVIEW` to let a block without a `default` start with its `preview_value`, so what an editor adds looks like what the chooser showed. A block can choose for itself and the blocks in it, on `Meta` or as an argument:

```python
class PriceBlock(StructBlock):
    amount = CharBlock(preview_value="19.95")

    class Meta:
        start_from_preview = False
```

- Only a `preview_value` or `preview_items` you gave is used, with or without a faker. The example of a block that has neither is not.
- A list or a stream decides for the items an editor adds to it later, not the block around it.
- A placeholder image and a row are left out, since they can not be saved.
- It is only for a block an editor adds. A field that a saved page does not have yet stays empty, so no example text ends up on a site.
- A list class that starts empty, such as a multiple chooser, still does.

## Rows that are not there

`render_in_sandbox(render)` returns what `render` returns and leaves nothing behind. The rows it created are rolled back, and no signal reaches a receiver, and `on_commit()` callbacks are dropped, so nothing is indexed or mailed:

```python
from wagtail_auto_block_preview import render_in_sandbox

html = render_in_sandbox(lambda: render_order(OrderFactory()))
```

This holds for every signal, also your own, and only for the thread or task that renders. Only the default database is rolled back; saving to another one is a `SandboxError`. A file you save stays, so give an example no upload.

## Options

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {
    "PATCH_WAGTAIL": True,
}
```

| Option | Default | |
| --- | --- | --- |
| `PATCH_WAGTAIL` | `False` | Give Wagtail's own blocks the behaviour, so nothing needs another import. |
| `FILL_OPTIONAL` | `True` | Give a field with `required=False` an example too. |
| `LIST_ITEMS` | `3` | How many items a list shows. |
| `START_FROM_PREVIEW` | `False` | Let a new block start with its preview value. See [What a new block starts with](#what-a-new-block-starts-with). |
| `APPLIES_TO` | `None` | Path to a function that takes a block and returns whether to handle it. |
| `FAKERS` | `Fakers` | Path to the class behind `fake`. See [Replacing the defaults](#replacing-the-defaults). |

## Development

```bash
uv sync
uv run pytest tests/
uv run ruff check . && uv run ruff format --check .
uv run ty check wagtail_auto_block_preview/
```
