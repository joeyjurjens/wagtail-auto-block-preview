# Wagtail Auto Block Preview

Wagtail can show editors what a block looks like before they add it to a page. But you have to write the example content yourself, for every block, and update it every time a block changes.

This package fills in that content for you.

![The preview of a testimonials block: a title and three quotes, each with a picture and a name](https://raw.githubusercontent.com/joeyjurjens/wagtail-auto-block-preview/main/.github/preview.png)

This is the block in that picture:

```python
from wagtail.blocks import CharBlock, TextBlock
from wagtail.images.blocks import ImageChooserBlock
from wagtail_auto_block_preview import fake
from wagtail_auto_block_preview.blocks import ListBlock, StructBlock


class QuoteBlock(StructBlock):
    photo = ImageChooserBlock()
    text = TextBlock()
    author = CharBlock(preview_value=fake.name())


class TestimonialsBlock(StructBlock):
    title = CharBlock(preview_value="What our customers say")
    quotes = ListBlock(QuoteBlock())

    class Meta:
        template = "blocks/testimonials.html"
```

There are only two hints in there: a title, and that `author` is a name. The package came up with the rest: three quotes, three different texts and three pictures.

Without it, you would write this for the same preview, and still have no pictures:

```python
preview_value = {
    "title": "What our customers say",
    "quotes": [
        {"text": "This is where the text of this block goes.", "author": "John Doe"},
        {"text": "It gives an idea of how much room it takes.", "author": "Jane Doe"},
        {"text": "Your own words will appear here.", "author": "John Smith"},
    ],
}
```

## Setup

**1. Install it**

```bash
pip install wagtail-auto-block-preview
```

```python
INSTALLED_APPS = [
    # ...
    "wagtail_auto_block_preview",
]
```

**2. Give Wagtail a preview template**

Wagtail only shows previews once your project has a template for them. Skip this if you already have one. Create `templates/wagtailcore/shared/block_preview.html` and load the CSS of your site in it:

```html
{% extends "wagtailcore/shared/block_preview.html" %}
{% load static %}

{% block css %}
    {{ block.super }}
    <link rel="stylesheet" href="{% static 'css/site.css' %}">
{% endblock %}
```

**3. Use it for your blocks**

Either import `StructBlock`, `ListBlock` and `StreamBlock` from this package, for the blocks you want it for:

```python
from wagtail_auto_block_preview.blocks import ListBlock, StreamBlock, StructBlock
```

Or turn it on for all blocks in your project, without changing an import:

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {"PATCH_WAGTAIL": True}
```

## What you get for each field

| Field | Shows |
| --- | --- |
| `CharBlock` | Some example text goes here |
| `TextBlock`, `RichTextBlock` | Two sentences |
| `ImageChooserBlock`, `ImageBlock` | A drawing of a landscape |
| `ChoiceBlock` | The first choice |
| `BooleanBlock` | Off |
| `IntegerBlock`, `DecimalBlock`, `FloatBlock` | 1, or the `min_value` |
| `DateBlock`, `TimeBlock`, `DateTimeBlock` | January 15, 2026 at 12:00 |
| `URLBlock`, `EmailBlock` | `https://example.com`, `john.doe@example.com` |
| `PageChooserBlock`, `SnippetChooserBlock`, `DocumentChooserBlock` | The first one in your database |
| `TableBlock`, `EmbedBlock` | A small table, a picture instead of the video |
| `ListBlock` | Three items, each a bit different |
| `StreamBlock` | Nothing, until you [say which blocks](#streams) |

Does a field have a `default`? Then that is what the preview shows.

A preview is the same every time you look at it. Nothing is random.

## Changing what a field shows

Give the field a `preview_value`. That can be a value:

```python
price = CharBlock(preview_value="€ 19,95")
```

Or one of the examples in `fake`, which gives every item in a list a different one:

| Write | First item | Second item |
| --- | --- | --- |
| `fake.name()` | John Doe | Jane Doe |
| `fake.email()` | john.doe@example.com | jane.doe@example.com |
| `fake.heading()` | Heading here | Another heading |
| `fake.heading(words=4)` | A heading goes here | Another heading goes here |
| `fake.text()` | Some example text goes here | Another short line of example text |
| `fake.text(words=8)` | This is a longer line of example text | This is another long line of example text |
| `fake.paragraph(sentences=1)` | This is where the text of this block goes. | It gives an idea of how much room a few sentences take. |
| `fake.rich_text(paragraphs=2)` | Two paragraphs | Two other paragraphs |
| `fake.number(min=10, max=99)` | 10 | 11 |
| `fake.one_of("Designer", "Developer")` | Designer | Developer |
| `fake.url()` | `https://example.com` | `https://example.com/2` |
| `fake.date()` | January 15, 2026 | January 16, 2026 |
| `fake.image()` | A blue-grey landscape | One in another color |

### Pictures

```python
fake.image(ratio="16x9")
fake.image(width=400, height=400)
fake.image(label="Logo")  # the word Logo, instead of a landscape
fake.image(colors=[("#1e3a8a", "#0f172a")])  # from dark blue to almost black
```

They work in your templates like a real image does: with `{% image value.photo fill-400x300 %}`, `{% srcset_image %}` and `{% picture %}`.

## Lists

A list shows three items. Say so if your design needs another number, for example because it has four columns:

```python
quotes = ListBlock(QuoteBlock(), preview_items=4)
```

Sometimes one item is special, like the plan in the middle of a price table. Write down what is special about it, and leave the rest empty:

```python
class PlanBlock(StructBlock):
    name = CharBlock(preview_value=fake.one_of("Small", "Medium", "Large"))
    highlighted = BooleanBlock(required=False)


plans = ListBlock(PlanBlock(), preview_value=[{}, {"highlighted": True}, {}])
```

That gives Small, Medium and Large, with Medium highlighted.

## Streams

An editor can put anything in a stream, so there is no way to guess what to show. Name the blocks:

```python
class BodyBlock(StreamBlock):
    heading = CharBlock()
    text = RichTextBlock()
    quote = QuoteBlock()


class ArticleBlock(StructBlock):
    body = BodyBlock(preview_value=["heading", "text", "quote", "text"])
```

To change something in one of them, write the name together with what you want to change:

```python
class ArticleBlock(StructBlock):
    body = BodyBlock(
        preview_value=[
            ("heading", "Our story"),
            "text",
            ("quote", {"author": "Ada Lovelace"}),
        ]
    )
```

The quote still gets its own text and picture.

## Let a new block start like its preview

An editor picks your block because the preview looks good. Then the block opens, and every field is empty.

With this setting, the block starts with your preview values instead:

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {"START_FROM_PREVIEW": True}
```

A new `TestimonialsBlock` then starts with the title "What our customers say", and with "John Doe" as the author of the first quote. The editor changes the text instead of starting from nothing.

It only uses what you wrote down in a `preview_value` or `preview_items`. Texts the package made up are not filled in, and neither are pictures, since those do not exist in your image library.

You can also decide it per field or per block, whatever the setting says.

Setting on, but not for this field, because an example price could end up on the site by accident:

```python
price = CharBlock(preview_value="€ 19,95", start_from_preview=False)
```

Setting off, but on for this block and everything in it:

```python
class CallToActionBlock(StructBlock):
    title = CharBlock(preview_value="Questions? Call us")
    button = CharBlock(preview_value="Contact")

    class Meta:
        start_from_preview = True
```

**Why not just use `default`?** You can, and a new block starts with it too. But Wagtail also uses a `default` for pages that already exist. Add a field with `default="What our customers say"` to a block, and every page that has that block shows that title. That does not happen with a `preview_value`.

## Blocks that show something from your database

A chooser shows the first object it finds. If there is none yet, for example on a new project, that part of the preview is empty. You can make an object just for the preview, with a [factory](https://factoryboy.readthedocs.io/) or a function of your own:

```python
def example_product():
    return Product.objects.create(name="Blue bag", price=25)


class ProductBlock(StructBlock):
    product = SnippetChooserBlock(Product, preview_value=fake.new_row(example_product))
```

The product is removed again right away, so it never shows up in your shop. While it is being made, no signals are sent, so nothing gets emailed or added to your search index.

Pass a function that has a name, not a `lambda`. Django writes your blocks into migrations and can not do that with a `lambda`.

If your template also needs things that belong to the product, such as its reviews, then render the whole template that way:

```python
from wagtail_auto_block_preview import render_in_sandbox

html = render_in_sandbox(lambda: render_product_page(example_product()))
```

Everything that is saved inside is undone. Only files stay, so do not upload any.

## Your own example texts

"Some example text goes here" may not suit your project. Replace it once, for all previews:

```python
# shop/fakers.py
from wagtail_auto_block_preview.fakers import Fakers, Heading, Text


class ShopHeading(Heading):
    samples = ["New in our shop", "Free delivery this week", "Last chance"]


class ShopText(Text):
    samples = ["Made by hand in Utrecht", "In stock, delivered tomorrow"]


class ShopFakers(Fakers):
    heading = ShopHeading
    text = ShopText
```

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {"FAKERS": "shop.fakers.ShopFakers"}
```

`fake.heading()` now gives "New in our shop", and every `CharBlock` shows "Made by hand in Utrecht".

## Your own kinds of blocks

Say you have a block for a star rating, and it should show four stars everywhere. Register that in a `wagtail_hooks.py`, so you do not have to repeat it on every field:

```python
from wagtail import hooks
from wagtail.blocks import IntegerBlock
from wagtail_auto_block_preview import Faker


class RatingBlock(IntegerBlock):
    pass


class FourStars(Faker):
    def __call__(self, block=None):
        return 4


@hooks.register("register_block_fakers")
def register_block_fakers():
    return [(RatingBlock, FourStars())]
```

It also works for blocks from other packages.

## Settings

All of them are optional.

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {
    # Work for all blocks, also those that import from wagtail.blocks.
    "PATCH_WAGTAIL": False,
    # Let a new block start with its preview values.
    "START_FROM_PREVIEW": False,
    # Also show something in fields with required=False.
    "FILL_OPTIONAL": True,
    # How many items a list shows.
    "LIST_ITEMS": 3,
    # Your own example texts.
    "FAKERS": "wagtail_auto_block_preview.fakers.Fakers",
    # A function that gets a block and returns False to leave it alone.
    "APPLIES_TO": None,
}
```

`APPLIES_TO` is useful together with `PATCH_WAGTAIL`, to skip the blocks of another package:

```python
# shop/previews.py
def is_ours(block):
    return block.__class__.__module__.startswith("shop.")
```

```python
WAGTAIL_AUTO_BLOCK_PREVIEW = {
    "PATCH_WAGTAIL": True,
    "APPLIES_TO": "shop.previews.is_ours",
}
```

## Working on this package

```bash
uv sync
uv run pytest tests/
uv run ruff check . && uv run ruff format --check .
uv run ty check wagtail_auto_block_preview/
```

It is tested with Wagtail 7.0, 7.3, 7.4 and 8.0rc1.
