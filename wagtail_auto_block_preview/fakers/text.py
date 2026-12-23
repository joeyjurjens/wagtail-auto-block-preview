from collections.abc import Collection, Sequence
from typing import Any

from wagtail.blocks import Block, RichTextBlock

from .base import Faker, current_item
from .samples import HEADING_PHRASES, HEADINGS, NAMES, SENTENCES, TEXT_PHRASES, TEXTS


def max_length_of(block: Block | None) -> int | None:
    if isinstance(block, RichTextBlock):
        return block.max_length
    return getattr(getattr(block, "field", None), "max_length", None)


def truncate(text: str, max_length: int | None) -> str:
    """Cuts between words, or inside the first word if that alone is too long."""
    if max_length is None or len(text) <= max_length:
        return text
    head = text[: max_length + 1]
    cut = head.rsplit(" ", 1)[0] if " " in head else text[:max_length]
    return cut[:max_length].rstrip(" ,.;:-")


def split_evenly(words: int, lengths: Collection[int]) -> list[int]:
    """The lengths that add up to `words`: as few as possible, and then as even
    as possible, so 10 is 5 and 5 and not 8 and 2. What can not be made with
    `lengths` ends with a shorter part, which has to be cut from a text."""
    # The best way to make each total, from the totals before it.
    best: list[list[int] | None] = [[]]
    for total in range(1, words + 1):
        ways = [
            [*(best[total - length] or []), length]
            for length in lengths
            if length <= total and best[total - length] is not None
        ]
        best.append(min(ways, key=lambda way: (len(way), max(way))) if ways else None)
    if (found := best[words]) is not None:
        return sorted(found, reverse=True)
    made = max(total for total in range(words) if best[total] is not None)
    return [*(best[made] or []), words - made]


class SampleFaker(Faker):
    """Picks from `samples`; each item of a list uses the next one."""

    samples: Sequence = ()
    # Texts for an exact number of words. A subclass with samples of its own does
    # not get the ones of its parent.
    phrases: Sequence = ()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if "samples" in cls.__dict__ and "phrases" not in cls.__dict__:
            cls.phrases = ()

    def sample(self, offset: int = 0) -> str:
        return str(self.samples[(current_item() + offset) % len(self.samples)])

    def __call__(self, block: Block | None = None) -> str:
        return truncate(self.sample(), max_length_of(block))


class Text(SampleFaker):
    """A line of text, or one of exactly `words` words.

    A sample with that many words is used whole. Without one, whole samples are
    put together or, as a last resort, cut.
    """

    samples = TEXTS
    phrases = TEXT_PHRASES

    def __init__(self, words: int | None = None) -> None:
        self.words = words

    def __call__(self, block: Block | None = None) -> str:
        if self.words is None:
            return super().__call__(block)
        return truncate(self.of_length(self.words), max_length_of(block))

    def of_length(self, words: int) -> str:
        texts = [str(text) for text in (*self.samples, *self.phrases)]
        by_length: dict[int, list[str]] = {}
        for text in dict.fromkeys(texts):
            by_length.setdefault(len(text.split()), []).append(text)
        parts = []
        for number, length in enumerate(split_evenly(words, by_length)):
            choices = by_length.get(length) or [self.sample()]
            text = choices[(current_item() + number) % len(choices)]
            parts.append(" ".join(text.split()[:length]))
        return ". ".join(parts)


class Heading(Text):
    samples = HEADINGS
    phrases = HEADING_PHRASES


class Paragraph(SampleFaker):
    samples = SENTENCES

    def __init__(self, sentences: int = 2) -> None:
        self.sentences = sentences

    def sentences_from(self, offset: int = 0) -> str:
        return " ".join(self.sample(offset + number) for number in range(self.sentences))

    def __call__(self, block: Block | None = None) -> str:
        return truncate(self.sentences_from(), max_length_of(block))


class RichText(Paragraph):
    def __init__(self, paragraphs: int = 1, sentences: int = 2) -> None:
        super().__init__(sentences)
        self.paragraphs = paragraphs

    def __call__(self, block: Block | None = None) -> str:
        # Only the max_length of a RichTextBlock does not count the markup.
        room = max_length_of(block)
        markup = 0 if isinstance(block, RichTextBlock) else len("<p></p>")
        html = []
        for number in range(self.paragraphs):
            left = None if room is None else max(room - markup, 0)
            text = truncate(self.sentences_from(number * self.sentences), left)
            if not text:
                break
            html.append(f"<p>{text}</p>")
            if room is not None:
                room -= len(text) + markup
        return "".join(html)


class Name(SampleFaker):
    samples = NAMES


class Email(SampleFaker):
    samples = NAMES

    def __call__(self, block: Block | None = None) -> str:
        name = self.sample().lower().replace(" ", ".")
        return f"{name}@example.com"[: max_length_of(block)]


class Url(Faker):
    def __call__(self, block: Block | None = None) -> str:
        item = current_item()
        url = f"https://example.com/{item + 1}" if item else "https://example.com"
        return url[: max_length_of(block)]
