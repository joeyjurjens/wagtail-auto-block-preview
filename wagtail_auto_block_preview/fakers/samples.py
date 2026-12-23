from django.utils.translation import gettext_lazy

HEADINGS = (
    gettext_lazy("Heading here"),
    gettext_lazy("Another heading"),
    gettext_lazy("Third heading"),
)

# For an exact number of words: one to eight. A translation may have another number
# of words, and is then used for that number.
HEADING_PHRASES = (
    gettext_lazy("Heading"),
    gettext_lazy("Title"),
    gettext_lazy("Topic"),
    gettext_lazy("A short heading"),
    gettext_lazy("One more heading"),
    gettext_lazy("The third heading"),
    gettext_lazy("A heading goes here"),
    gettext_lazy("Another heading goes here"),
    gettext_lazy("The third heading here"),
    gettext_lazy("A heading of five words"),
    gettext_lazy("The next heading goes here"),
    gettext_lazy("One more heading goes here"),
    gettext_lazy("A heading for this whole section"),
    gettext_lazy("Another heading for the next section"),
    gettext_lazy("The third heading for this page"),
    gettext_lazy("A heading that says what comes next"),
    gettext_lazy("Another heading to introduce the next part"),
    gettext_lazy("The third heading on this example page"),
    gettext_lazy("A longer heading that says what comes next"),
    gettext_lazy("Another long heading to introduce the next part"),
    gettext_lazy("The third long heading on this example page"),
)

TEXTS = (
    gettext_lazy("Some example text goes here"),
    gettext_lazy("Another short line of example text"),
    gettext_lazy("A little more text to read"),
)

TEXT_PHRASES = (
    gettext_lazy("Text"),
    gettext_lazy("Example"),
    gettext_lazy("Words"),
    gettext_lazy("Example text"),
    gettext_lazy("Another text"),
    gettext_lazy("More text"),
    gettext_lazy("Some example text"),
    gettext_lazy("Another short text"),
    gettext_lazy("One more text"),
    gettext_lazy("Some example text here"),
    gettext_lazy("Another short example text"),
    gettext_lazy("One more short text"),
    gettext_lazy("Another example text goes here"),
    gettext_lazy("One more text goes here"),
    gettext_lazy("A short line of example text"),
    gettext_lazy("One more line of example text"),
    gettext_lazy("This is a line of example text"),
    gettext_lazy("This is another line of example text"),
    gettext_lazy("Here is one more line of text"),
    gettext_lazy("This is a longer line of example text"),
    gettext_lazy("This is another long line of example text"),
    gettext_lazy("Here is one more long line of text"),
)

SENTENCES = (
    gettext_lazy("This is where the text of this block goes."),
    gettext_lazy("It gives an idea of how much room a few sentences take."),
    gettext_lazy("Your own words will appear here once you write them."),
    gettext_lazy("A second point can follow on from the first."),
    gettext_lazy("Short sentences keep the page easy to read."),
)

# Known as placeholders, so nobody takes them for a real person.
NAMES = ("John Doe", "Jane Doe", "John Smith", "Jane Smith", "Joe Bloggs")
