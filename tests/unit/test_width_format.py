import io

import pytest
from rich.console import Console

from harald.lexicon.model import (
    Entry,
    Example,
    GermanEntry,
    GermanExample,
    GermanSense,
    Headword,
    LookupResult,
    Sense,
)
from harald.render import render_lookup

LONG = "a very long gloss with Aufenthaltsgenehmigungsverlängerungsantragsformular inside"
RESULT = LookupResult(
    "Hund",
    (
        Headword(
            "Hund",
            "noun",
            (
                Entry(
                    "m",
                    "Hunde",
                    (
                        Sense(
                            "dog",
                            ("colloquial",),
                            (Example("Der Hund bellt.", "The dog barks.", False, None),),
                        ),
                        Sense(
                            LONG,
                            (),
                            (Example("Der  Hundt lief  daron.", None, True, "Anon., 1850"),),
                        ),
                    ),
                    ipa="/hʊnt/",
                ),
            ),
        ),
        Headword("Berlin", "name", (Entry("n", None, (Sense("Berlin", (), ()),)),)),
    ),
    (("Hunde", "noun"), ("Hundi", "noun")),
)


@pytest.mark.parametrize("width", [40, 60, 80, 100])
def test_lookup_fits_width_and_loses_nothing(width: int) -> None:
    console = Console(width=width, record=True, file=io.StringIO())

    console.print(render_lookup(RESULT))
    text = console.export_text()

    assert all(len(line) <= width for line in text.splitlines())
    flat = "".join(text.split())
    for part in (
        "derHund",
        "Plural:Hunde",
        LONG.replace(" ", ""),
        "/hʊnt/",
        "[colloquial]dog",
        "DerHundbellt.—Thedogbarks.",
        "DerHundtliefdaron.",
        "propernoun",
        "Also:Hunde,Hundi",
    ):
        assert part in flat


@pytest.mark.parametrize("width", [40, 100])
def test_title_type_plural_and_ipa_each_get_a_line(width: int) -> None:
    console = Console(width=width, record=True, file=io.StringIO())
    console.print(render_lookup(RESULT))

    assert console.export_text().splitlines()[:4] == ["der Hund", "noun", "Plural: Hunde", "/hʊnt/"]


def test_references_are_not_shown_and_examples_stop_at_two() -> None:
    sense = Sense(
        "dog",
        (),
        (
            Example("Eins.", None, False, "Ref A"),
            Example("Zwei.", None, False, None),
            Example("Drei.", None, False, None),
        ),
    )
    hw = Headword("Hund", "noun", (Entry("m", None, (sense,)),))
    console = Console(width=80, record=True, file=io.StringIO())
    console.print(render_lookup(LookupResult("Hund", (hw,), ())))
    text = console.export_text()

    assert "Ref A" not in text
    assert "Zwei." in text
    assert "Drei." not in text


GERMAN = Headword(
    "Band",
    "noun",
    (),
    (
        GermanEntry(
            "das Band",
            (
                GermanSense(
                    "1a",
                    LONG,
                    ("colloquial",),
                    (GermanExample("Sie trug ein Band im Haar.", "Quelle 1"),),
                ),
                GermanSense(None, "Plural »Bänder«:", (), ()),
            ),
        ),
        GermanEntry("die Band", (GermanSense("1", "Gruppe", (), ()),)),
    ),
)


@pytest.mark.parametrize("width", [40, 60, 80, 100])
def test_german_blocks_fit_width_and_lose_nothing(width: int) -> None:
    console = Console(width=width, record=True, file=io.StringIO())

    console.print(render_lookup(LookupResult("Band", (GERMAN,), ())))
    text = console.export_text()

    assert all(len(line) <= width for line in text.splitlines())
    flat = "".join(text.split())
    for part in (
        "Band",
        "Germandefinitions(de.wiktionary)",
        "dasBand",
        "[1a][colloquial]" + LONG.replace(" ", ""),
        "Plural»Bänder«:",
        "dieBand",
        "[1]Gruppe",
        "Germanexamples(untranslated)",
        "[1a]SietrugeinBandimHaar.",
    ):
        assert part in flat
    # the examples block lists only entries that have examples
    assert text.count("die Band") == 1
