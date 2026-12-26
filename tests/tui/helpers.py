import io
from collections.abc import Sequence
from typing import Any

from rich.console import Console
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import SelectionList, Static

from harald.lexicon.model import Entry, GermanEntry, GermanSense, Headword, Sense


def static_lines(screen: Screen[Any], selector: str) -> list[str]:
    static = screen.query_one(selector, Static)
    console = Console(width=static.size.width, file=io.StringIO(), record=True)
    console.print(static.content)
    return console.export_text().splitlines()


def assert_inside(screen: Screen[Any], size: tuple[int, int], scrolls: bool = False) -> None:
    for widget in screen.walk_children(Widget):
        if not widget.display or not widget.region.area:
            continue
        region = widget.region
        assert region.x >= 0 and region.right <= size[0], f"{widget} overflows the width"
    if scrolls:
        return
    for body in screen.query("#body"):
        assert body.max_scroll_y == 0, f"{body} needs scrolling at height {size[1]}"


def assert_focus_visible(screen: Screen[Any]) -> None:
    focused = screen.focused
    assert focused is not None, "nothing is focused"
    visible = screen.query_one("#body").scrollable_content_region
    # a widget scrolled wholly out of sight has an empty region, which any region contains
    assert focused.region.area and visible.contains_region(focused.region), (
        f"{focused} at {focused.region} is outside {visible}"
    )


def labelled_verb(
    lemma: str,
    en: Sequence[tuple[tuple[str, ...], str]],
    de: Sequence[tuple[tuple[str, ...], str]],
    german_only: bool = False,
) -> Headword:
    """German definitions are numbered from [1]."""
    senses = tuple(Sense(gloss, labels, ()) for labels, gloss in en)
    return Headword(
        lemma,
        "verb",
        () if german_only else (Entry("", None, senses),),
        (
            GermanEntry(
                lemma,
                tuple(
                    GermanSense(str(i + 1), gloss, labels, ())
                    for i, (labels, gloss) in enumerate(de)
                ),
            ),
        ),
    )


def assert_highlight_visible(screen: Screen[Any]) -> None:
    """The list doesn't scroll itself, and its highlighted row is inside #body's visible rows."""
    rows = screen.query_one("#rows", SelectionList)
    body = screen.query_one("#body")
    assert rows.max_scroll_y == 0, "the list scrolls inside the page"
    assert rows.highlighted is not None, "nothing is highlighted"
    y = body.region.y + rows.virtual_region.y + rows.highlighted - round(body.scroll_y)
    assert body.region.y <= y < body.region.bottom, (
        f"row {rows.highlighted} at y={y} is outside {body.region}"
    )
