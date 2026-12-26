from dataclasses import replace

import pytest

from harald.build.wiktextract_en import LABELS
from harald.lexicon.model import USAGES, Entry, GermanSense, Headword, Sense
from harald.tui.addword import listed_under, offered_usages, unpaired_usages
from tests.tui.helpers import labelled_verb

# Rules from design spec-revision-reflexive-transitive-picks §9.

FREUEN = labelled_verb(
    "freuen",
    [
        (("impersonal", "transitive"), "to gladden, to please"),
        (("reflexive",), "to be glad, pleased"),
        (("reflexive",), "to look forward to"),
        (("reflexive",), "to be happy for someone"),
        (("reflexive",), "to take delight in"),
    ],
    [
        (("reflexive",), "Freude erleben oder empfinden"),
        (("reflexive",), "bei dem Gedanken an etwas Freude empfinden"),
        (("impersonal", "transitive"), "jemandem Freude bereiten"),
    ],
)
WASCHEN = labelled_verb(
    "waschen",
    [(("intransitive", "reflexive", "transitive"), "to wash")],
    [(("intransitive", "reflexive", "transitive"), "mit Wasser reinigen")],
)
SCHLAFEN = labelled_verb(
    "schlafen",
    [((), "to sleep"), (("colloquial",), "to be asleep at the wheel")],
    [
        (("intransitive",), "im Zustand des Schlafes sein"),
        ((), "übernachten"),
        (("intransitive",), "mit jemandem Geschlechtsverkehr haben"),
    ],
)
ANZIEHEN = labelled_verb(
    "anziehen",
    [
        (("transitive",), "to put on (clothes)"),
        (("reflexive",), "to get dressed"),
        (("transitive",), "to attract"),
    ],
    [((), "Kleidung anlegen"), ((), "an sich ziehen"), ((), "fester machen")],
)
GERMAN_ONLY = labelled_verb(
    "sputen",
    [],
    [(("reflexive",), "sich beeilen"), (("transitive",), "antreiben")],
    german_only=True,
)

# the pairing exception: each usage is listed in one edition only
SCHAEMEN = labelled_verb(
    "schämen",
    [(("transitive",), "to shame")],
    [(("reflexive",), "Scham empfinden")],
)


def test_usages_are_labels_the_importer_keeps() -> None:
    assert set(USAGES) <= LABELS


def test_offered_usages() -> None:
    assert offered_usages(FREUEN, 0) == ("transitive", "reflexive", "impersonal")
    assert offered_usages(SCHLAFEN, 0) == ()
    noun = Headword("Hund", "noun", (Entry("m", "Hunde", FREUEN.entries[0].senses),))
    assert offered_usages(noun, 0) == ()
    assert offered_usages(GERMAN_ONLY, None) == ("transitive", "reflexive")
    heading = GermanSense(None, "übertragen", ("transitive",), ())
    with_heading = replace(
        SCHLAFEN,
        german=(replace(SCHLAFEN.german[0], senses=(heading, *SCHLAFEN.german[0].senses)),),
    )
    assert offered_usages(with_heading, 0) == ()


def test_listed_under() -> None:
    assert listed_under(FREUEN, 0, ("reflexive",)) == ((1, 2, 3, 4), ((0, 0), (0, 1)))
    for usage in ("intransitive", "reflexive", "transitive"):
        assert listed_under(WASCHEN, 0, (usage,)) == ((0,), ((0, 0),))
    for usage in USAGES:
        assert listed_under(ANZIEHEN, 0, (usage,))[1] == ((0, 0), (0, 1), (0, 2))
    colloquial = replace(
        FREUEN,
        entries=(Entry("", None, (Sense("to be chuffed", ("colloquial",), ()),)),),
    )
    for usage in USAGES:
        assert listed_under(colloquial, 0, (usage,))[0] == (0,)


def test_unpaired_usages() -> None:
    both = ("transitive", "reflexive")
    assert unpaired_usages(FREUEN, 0, both, [0], [(0, 0)]) == (
        ("transitive", "English"),
        ("reflexive", "German"),
    )
    assert unpaired_usages(FREUEN, 0, both, [0, 1], [(0, 0), (0, 2)]) == ()
    assert unpaired_usages(SCHAEMEN, 0, both, [0], [(0, 0)]) == ()
    assert unpaired_usages(GERMAN_ONLY, None, both, [], [(0, 0)]) == ()
    assert unpaired_usages(FREUEN, 0, (), [0], [(0, 0)]) == ()


@pytest.mark.skip(reason="placeholder")
def test_nothing_is_listed_with_no_usage_ticked() -> None:
    # TODO 045: listed_under(FREUEN, 0, ()) == ((), ()); existing tests unchanged
    ...
