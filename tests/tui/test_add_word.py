import json
import sqlite3
from dataclasses import replace

import pytest
from textual.pilot import Pilot
from textual.widget import Widget
from textual.widgets import Button, Footer, Input, SelectionList, Static
from textual.widgets._footer import FooterKey

from harald.tui.addword import AddWordScreen, AddWordWizard, NoteScreen, PickEntryScreen
from harald.tui.app import HaraldApp
from harald.tui.entry import EntryScreen
from harald.use_cases.lexicon import LoadHeadword
from tests.conftest import Workspace
from tests.tui.helpers import assert_highlight_visible, assert_inside, static_lines
from tests.tui.test_navigation import SIZES, _drive
from tests.tui.test_usages import ANZIEHEN, FREUEN, GERMAN_ONLY, SCHAEMEN, SCHLAFEN, WASCHEN


async def _open_entry(app: HaraldApp, pilot: Pilot[None], word: str) -> None:
    await pilot.press("l")
    await pilot.pause()
    app.screen.query_one(Input).value = word
    await pilot.press("enter")
    await pilot.pause()
    await pilot.press("enter")
    await pilot.pause()
    assert isinstance(app.screen, EntryScreen)


def _cards(ws: Workspace) -> list[tuple[str, str]]:
    with sqlite3.connect(ws.config.learning_db) as db:
        return db.execute(
            "SELECT card_type, content ->> '$.gloss' FROM card ORDER BY id"
        ).fetchall()


def _conjugation_cards(ws: Workspace) -> list[list[str]]:
    """The slots of each live conjugation card."""
    with sqlite3.connect(ws.config.learning_db) as db:
        rows = db.execute(
            "SELECT content FROM card WHERE card_type = 'conjugation' AND deleted_at IS NULL ORDER BY id"
        ).fetchall()
    return [list(json.loads(content)["slots"]) for (content,) in rows]


def _slots(stem: str) -> list[str]:
    return [f"{stem}.{p}" for p in ("1sg", "2sg", "3sg", "1pl", "2pl", "3pl")]


def _notes(ws: Workspace) -> list[tuple[str, str | None]]:
    with sqlite3.connect(ws.config.learning_db) as db:
        return db.execute("SELECT card_type, content ->> '$.note' FROM card ORDER BY id").fetchall()


def _prompts(app: HaraldApp) -> list[str]:
    picker = app.screen.query_one(SelectionList)
    return [str(picker.get_option_at_index(i).prompt) for i in range(picker.option_count)]


def _footer_keys(app: HaraldApp) -> list[tuple[str, str, int]]:
    return [
        (k.key_display or k.key, k.description, k.region.right)
        for k in app.screen.query(FooterKey)
        if k.display
    ]


def _note_box_fits(app: HaraldApp, size: tuple[int, int]) -> None:
    assert isinstance(app.screen, NoteScreen)
    assert_inside(app.screen, size)
    for widget in app.screen.walk_children(Widget):
        if widget.display and widget.region.area:
            assert widget.region.bottom <= size[1], f"{widget} runs past the height"
    assert app.screen.query_one("#note-hint").region.y <= 6


# Usage-first pick step, design spec-revision-reflexive-transitive-picks §9.


async def _push(app: HaraldApp, pilot: Pilot[None], screen: AddWordWizard) -> None:
    await app.push_screen(screen)
    await pilot.pause()


def _title(app: HaraldApp) -> str:
    # static_lines cuts the title short where the screen wraps it
    return str(app.screen.query_one("#step", Static).content)


@pytest.mark.parametrize("size", SIZES)
def test_freuen_starts_with_a_usage_step(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        assert "Step 1 of 5: Usage (pickers list only these)" in _title(app)
        assert _prompts(app) == ["transitive", "reflexive", "impersonal"]
        assert not app.screen.query_one(SelectionList).selected
        assert [(k, d) for k, d, _ in _footer_keys(app)] == [
            ("n", "Next"),
            ("b", "Back"),
            ("esc", "Cancel"),
        ]
        assert_inside(app.screen, size)

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_ticking_reflexive_groups_only_matching_senses(
    built: Workspace, size: tuple[int, int]
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        await pilot.press("down", "space", "n")
        await pilot.pause()
        assert "Step 2 of 5: English senses" in _title(app)
        prompts = _prompts(app)
        assert prompts[0] == "-- reflexive"
        assert [p.split(".")[0] for p in prompts[1:]] == ["2", "3", "4", "5"]
        assert all("[reflexive]" in p for p in prompts[1:])
        assert app.screen.query_one(SelectionList).highlighted == 1
        assert_inside(app.screen, size)

        await pilot.press("n")
        await pilot.pause()
        assert "Step 3 of 5: German definitions" in _title(app)
        prompts = _prompts(app)
        assert prompts[:2] == ["-- reflexive", "freuen"]
        assert [p.split("]")[0] for p in prompts[2:]] == ["[1", "[2"]
        assert app.screen.query_one(SelectionList).highlighted == 2
        assert_inside(app.screen, size)

        await pilot.press("n")
        await pilot.pause()
        assert_inside(app.screen, size)
        await pilot.press("n")
        await pilot.pause()
        assert_inside(app.screen, size)
        assert not built.config.learning_db.exists() or _cards(built) == []

    _drive(built, size, script)


def test_next_with_no_usage_ticked_stays_and_toasts(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        await pilot.press("n")
        await pilot.pause()
        assert "Step 1 of 5: Usage" in _title(app)
        assert any(n.message == "Tick at least one usage" for n in app._notifications)

    _drive(built, (40, 30), script)


def test_a_sense_under_two_usages_gives_its_cards_once(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, WASCHEN, 0))
        assert _prompts(app) == ["transitive", "intransitive", "reflexive"]
        await pilot.press("space", "down", "space", "n")
        await pilot.pause()
        picker = app.screen.query_one(SelectionList)
        prompts = _prompts(app)
        assert [p for p in prompts if p.startswith("--")] == ["-- transitive", "-- intransitive"]
        assert [picker.get_option_at_index(i).value for i in (1, 3)] == [0, 0]
        await pilot.press("space")
        await pilot.pause()
        assert list(picker.selected) == [0]
        await pilot.press("n", "n", "n")
        await pilot.pause()
        lines = static_lines(app.screen, "#summary")
        assert any("1 x German -> English" in line for line in lines)
        assert any("1 x English -> German" in line for line in lines)

    _drive(built, (40, 30), script)


@pytest.mark.parametrize("size", SIZES)
def test_an_empty_picker_says_so_and_next_skips_it(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, SCHAEMEN, 0))
        await pilot.press("down", "space", "n")
        await pilot.pause()
        assert "Step 2 of 5: English senses" in _title(app)
        assert _prompts(app) == ["-- reflexive: nothing listed"]
        picker = app.screen.query_one(SelectionList)
        assert picker.highlighted is None
        await pilot.press("space", "h")
        await pilot.pause()
        assert isinstance(app.screen, AddWordWizard)
        assert not picker.selected
        assert_inside(app.screen, size)
        await pilot.press("n")
        await pilot.pause()
        assert "Step 3 of 5: German definitions" in _title(app)

    _drive(built, size, script)


def test_step_counts_for_german_only_and_single_usage_verbs(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, GERMAN_ONLY, None))
        assert "Step 1 of 4: Usage" in _title(app)
        await pilot.press("escape")
        await pilot.pause()
        await _push(app, pilot, AddWordWizard(built.config, SCHLAFEN, 0))
        assert "Step 1 of 4: English senses" in _title(app)
        assert not any(p.startswith("--") for p in _prompts(app))

    _drive(built, (40, 30), script)


async def _freuen_criterion(app: HaraldApp, pilot: Pilot[None]) -> None:
    await pilot.press("space", "down", "space", "n")
    await pilot.pause()
    assert app.screen.query_one(SelectionList).highlighted == 1
    await pilot.press("space", "n")
    await pilot.pause()
    picker = app.screen.query_one(SelectionList)
    picker.highlighted = _prompts(app).index("-- reflexive") + 2
    await pilot.press("space", "n", "n")
    await pilot.pause()
    assert "Confirm" in _title(app)


@pytest.mark.parametrize("size", SIZES)
def test_unpaired_usages_block_create(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        await _freuen_criterion(app, pilot)
        lines = static_lines(app.screen, "#summary")
        at = lines.index("Lacks a partner (b goes back)")
        assert lines[at + 1 : at + 3] == [
            "  transitive - English only",
            "  reflexive - German only",
        ]
        assert app.screen.query_one("#next", Button).disabled
        assert "c" not in [k for k, _, _ in _footer_keys(app)]
        assert_inside(app.screen, size)
        await pilot.press("c")
        await pilot.pause()
        assert isinstance(app.screen, AddWordWizard)
        assert not built.config.learning_db.exists() or _cards(built) == []

    _drive(built, size, script)


def test_pairing_the_picks_enables_create(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        await _freuen_criterion(app, pilot)
        await pilot.press("b", "b")
        await pilot.pause()
        assert "German definitions" in _title(app)
        picker = app.screen.query_one(SelectionList)
        picker.highlighted = _prompts(app).index("-- transitive") + 2
        await pilot.press("space", "b")
        await pilot.pause()
        assert "English senses" in _title(app)
        picker = app.screen.query_one(SelectionList)
        picker.highlighted = _prompts(app).index("-- reflexive") + 1
        await pilot.press("space", "n", "n", "n")
        await pilot.pause()
        assert "Confirm" in _title(app)
        assert not any("Lacks a partner" in line for line in static_lines(app.screen, "#summary"))
        assert not app.screen.query_one("#next", Button).disabled
        assert "c" in [k for k, _, _ in _footer_keys(app)]
        await pilot.press("c")
        await pilot.pause()
        assert not isinstance(app.screen, AddWordWizard)
        assert sorted(t for t, _ in _cards(built)) == [
            *["meaning_de_de"] * 2,
            *["meaning_de_en"] * 2,
            *["meaning_en_de"] * 2,
        ]

    _drive(built, (40, 30), script)


def test_the_pairing_exception_shows_no_section(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, SCHAEMEN, 0))
        await pilot.press("space", "down", "space", "n")
        await pilot.pause()
        assert "-- reflexive: nothing listed" in _prompts(app)
        await pilot.press("space", "n")
        await pilot.pause()
        assert "-- transitive: nothing listed" in _prompts(app)
        await pilot.press("space", "n", "n")
        await pilot.pause()
        assert "Confirm" in _title(app)
        assert not any("Lacks a partner" in line for line in static_lines(app.screen, "#summary"))
        assert not app.screen.query_one("#next", Button).disabled
        assert "c" in [k for k, _, _ in _footer_keys(app)]

    _drive(built, (40, 30), script)


@pytest.mark.parametrize("size", SIZES)
def test_changing_the_usage_drops_picks_and_notes_that_no_longer_match(
    built: Workspace, size: tuple[int, int]
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, FREUEN, 0))
        await pilot.press("down", "space", "n")
        await pilot.pause()
        assert app.screen.query_one(SelectionList).highlighted == 1
        await pilot.press("h")
        await pilot.pause()
        app.screen.query_one(Input).value = "glad"
        await pilot.press("enter")
        await pilot.pause()
        assert _prompts(app)[1].startswith("2. ") and _prompts(app)[1].endswith("  + note")
        assert list(app.screen.query_one(SelectionList).selected) == [1]

        await pilot.press("b")
        await pilot.pause()
        assert "Usage" in _title(app)
        await pilot.press("space", "down", "space", "n")
        await pilot.pause()
        assert "English senses" in _title(app)
        assert [p.split(".")[0] for p in _prompts(app)] == ["-- transitive", "1"]
        assert not app.screen.query_one(SelectionList).selected
        assert_inside(app.screen, size)

        await pilot.press("b")
        await pilot.pause()
        await pilot.press("down", "space", "n")
        await pilot.pause()
        picker = app.screen.query_one(SelectionList)
        prompts = _prompts(app)
        english_2 = prompts.index("-- reflexive") + 1
        assert prompts[english_2].startswith("2. ")
        assert not any("+ note" in p for p in prompts)
        assert not picker.selected

    _drive(built, size, script)


def test_picks_that_still_match_survive_a_usage_change(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _push(app, pilot, AddWordWizard(built.config, ANZIEHEN, 0))
        await pilot.press("down", "space", "n", "n")
        await pilot.pause()
        assert "German definitions" in _title(app)
        assert _prompts(app)[2].startswith("[1] Kleidung anlegen")
        assert app.screen.query_one(SelectionList).highlighted == 2
        await pilot.press("h")
        await pilot.pause()
        app.screen.query_one(Input).value = "put on"
        await pilot.press("enter")
        await pilot.pause()

        await pilot.press("b", "b")
        await pilot.pause()
        assert "Usage" in _title(app)
        await pilot.press("space", "down", "space", "n", "n")
        await pilot.pause()
        assert "German definitions" in _title(app)
        prompts = _prompts(app)
        assert prompts[0] == "-- transitive"
        assert prompts[2] == "[1] Kleidung anlegen  + note"
        assert list(app.screen.query_one(SelectionList).selected) == [(0, 0)]

    _drive(built, (40, 30), script)


# One-page Add word, design spec-revision-one-page-add-word §11.
# 043 replaces the noun wizard pilots; 044-046 add to the page.


def _row(app: HaraldApp, prefix: str) -> int:
    return next(i for i, p in enumerate(_prompts(app)) if p.startswith(prefix))


def _status(app: HaraldApp) -> list[str]:
    return str(app.screen.query_one("#summary", Static).content).splitlines()


def _create_button(app: HaraldApp) -> Button:
    return app.screen.query_one("#create", Button)


def _create_visible(app: HaraldApp) -> None:
    create = _create_button(app)
    assert create.region.area, "Create is not on screen"
    assert create.region.bottom <= app.screen.query_one(Footer).region.y
    assert str(create.label).startswith("Create ")


async def _tick(app: HaraldApp, pilot: Pilot[None], row: int) -> None:
    app.screen.query_one(SelectionList).highlighted = row
    await pilot.pause()
    await pilot.press("space")
    await pilot.pause()


async def _open_page(app: HaraldApp, pilot: Pilot[None], word: str) -> None:
    await _open_entry(app, pilot, word)
    await pilot.press("a")
    await pilot.pause()
    assert isinstance(app.screen, AddWordScreen)


def _enabled(app: HaraldApp) -> list[int]:
    rows = app.screen.query_one(SelectionList)
    return [i for i in range(rows.option_count) if not rows.get_option_at_index(i).disabled]


@pytest.mark.parametrize("size", SIZES)
def test_das_band_adds_three_cards_from_one_page(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_entry(app, pilot, "Band")
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, PickEntryScreen)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        prompts = _prompts(app)
        assert "English senses (de->en, en->de)" in prompts
        assert "German definitions (de->de)" in prompts
        assert not any(p.startswith(("Tenses", "Usage")) for p in prompts)
        assert _create_button(app).disabled

        await _tick(app, pilot, _row(app, "1. "))
        await _tick(app, pilot, _row(app, "[2] "))
        assert isinstance(app.screen, AddWordScreen)
        assert str(_create_button(app).label) == "Create 3 cards"
        status = _status(app)
        assert status[0] == "Cards to create: 3"
        assert status[1:] == [
            "  1 x German -> English",
            "  1 x English -> German",
            "  1 x German -> German",
        ]
        assert_inside(app.screen, size, scrolls=True)
        assert_highlight_visible(app.screen)
        _create_visible(app)
        assert _cards(built) == []

        await pilot.press("c")
        await pilot.pause()
        assert isinstance(app.screen, EntryScreen)
        assert sorted(t for t, _ in _cards(built)) == [
            "meaning_de_de",
            "meaning_de_en",
            "meaning_en_de",
        ]

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_hund_status_and_cards(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        assert not any(p.startswith("Tenses") for p in _prompts(app))
        await pilot.press("space")
        await pilot.pause()
        assert str(_create_button(app).label) == "Create 2 cards"
        lines = static_lines(app.screen, "#summary")
        assert any("1 x German -> English" in line for line in lines)
        assert any("1 x English -> German" in line for line in lines)
        assert all(len(line) <= size[0] for line in lines)
        assert_inside(app.screen, size, scrolls=True)
        _create_visible(app)

        await pilot.press("c")
        await pilot.pause()
        assert [t for t, _ in _cards(built)] == ["meaning_de_en", "meaning_en_de"]

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_nothing_ticked_disables_create(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        initial = _status(app)
        assert "Nothing ticked: space ticks a row" in initial
        assert _create_button(app).disabled
        assert "c" not in [k for k, _, _ in _footer_keys(app)]
        _create_visible(app)
        await pilot.press("c")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        assert not built.config.learning_db.exists() or _cards(built) == []

        await pilot.press("space")
        await pilot.pause()
        assert not _create_button(app).disabled
        await pilot.press("space")
        await pilot.pause()
        assert _status(app) == initial
        assert _create_button(app).disabled
        assert "c" not in [k for k, _, _ in _footer_keys(app)]

    _drive(built, size, script)


def test_every_tick_and_untick_recomputes_the_status(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        totals = [_status(app)[0]]
        for keys in (("space",), ("down", "space"), ("up", "space")):
            await pilot.press(*keys)
            await pilot.pause()
            totals.append(_status(app)[0])
        assert totals == [
            "Cards to create: 0",
            "Cards to create: 2",
            "Cards to create: 4",
            "Cards to create: 2",
        ]

    _drive(built, (40, 30), script)


@pytest.mark.parametrize("size", SIZES)
def test_a_german_only_noun_shows_only_the_german_section(
    built: Workspace, size: tuple[int, int]
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Fernweh")
        prompts = _prompts(app)
        assert "German definitions (de->de)" in prompts
        assert not any(p.startswith("English senses") for p in prompts)
        await pilot.press("space")
        await pilot.pause()
        status = _status(app)
        assert "  1 x German -> German" in status
        assert not any("missing" in line for line in status)
        assert all(len(line) <= size[0] for line in static_lines(app.screen, "#summary"))
        assert_inside(app.screen, size, scrolls=True)
        await pilot.press("c")
        await pilot.pause()
        assert [t for t, _ in _cards(built)] == ["meaning_de_de"]

    _drive(built, size, script)


def test_rows_that_have_cards_are_marked_and_add_nothing(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("space", "c")
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        prompts = _prompts(app)
        assert "(has cards)" in prompts[1]
        assert "(has cards)" not in prompts[2]
        await pilot.press("space")
        await pilot.pause()
        status = _status(app)
        assert "  nothing new" in status
        assert "Already have: 2" in status
        assert _create_button(app).disabled
        await pilot.press("c")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        assert len(_cards(built)) == 2

    _drive(built, (40, 30), script)


async def _note(app: HaraldApp, pilot: Pilot[None], text: str) -> None:
    await pilot.press("h")
    await pilot.pause()
    app.screen.query_one(Input).value = text
    await pilot.press("enter")
    await pilot.pause()


@pytest.mark.parametrize("size", SIZES)
def test_notes_on_the_page(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("h")
        await pilot.pause()
        _note_box_fits(app, size)
        app.screen.query_one(Input).value = "the animal"
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        rows = app.screen.query_one(SelectionList)
        assert _prompts(app)[1].endswith("  + note")
        assert "+ note" not in _prompts(app)[2]
        assert list(rows.selected) == [("en", 0)]
        assert rows.highlighted == 1
        assert _status(app)[0] == "Cards to create: 2"
        await pilot.press("c")
        await pilot.pause()
        assert _notes(built) == [("meaning_de_en", "the animal"), ("meaning_en_de", "the animal")]

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_a_note_on_a_german_row(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Fernweh")
        await pilot.press("h")
        await pilot.pause()
        _note_box_fits(app, size)
        app.screen.query_one(Input).value = "wanderlust"
        await pilot.press("enter")
        await pilot.pause()
        assert any(p.endswith("  + note") for p in _prompts(app))
        assert len(app.screen.query_one(SelectionList).selected) == 1
        await pilot.press("c")
        await pilot.pause()
        assert _notes(built) == [("meaning_de_de", "wanderlust")]

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_escape_leaves_the_row_and_empty_enter_clears_the_note(
    built: Workspace, size: tuple[int, int]
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("h")
        await pilot.pause()
        app.screen.query_one(Input).value = "x"
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        assert not any("+ note" in p for p in _prompts(app))
        assert not app.screen.query_one(SelectionList).selected

        await _note(app, pilot, "keep")
        await pilot.press("h")
        await pilot.pause()
        assert app.screen.query_one(Input).value == "keep"
        app.screen.query_one(Input).value = ""
        await pilot.press("enter")
        await pilot.pause()
        assert not any("+ note" in p for p in _prompts(app))
        await pilot.press("c")
        await pilot.pause()
        assert _notes(built) == [("meaning_de_en", None), ("meaning_en_de", None)]

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_the_word_warning_keeps_the_note(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("h")
        await pilot.pause()
        assert static_lines(app.screen, "#note-hint") == ["Shown before you answer, both sides"]
        app.screen.query_one(Input).value = "a HUND, but small"
        await pilot.pause()
        assert static_lines(app.screen, "#note-hint") == ["Contains the word - Enter keeps it"]
        _note_box_fits(app, size)
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("c")
        await pilot.pause()
        assert _notes(built)[0] == ("meaning_de_en", "a HUND, but small")

    _drive(built, size, script)


def test_the_note_is_capped_at_36_characters(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("h")
        await pilot.pause()
        await pilot.press(*"x" * 40)
        assert app.screen.query_one(Input).value == "x" * 36

    _drive(built, (40, 12), script)


@pytest.mark.parametrize("size", SIZES)
def test_a_row_that_has_cards_refuses_a_note(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("space", "c")
        await pilot.pause()
        await pilot.press("a", "h")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        assert any("notes come with card editing" in n.message for n in app._notifications)
        assert not any("+ note" in p for p in _prompts(app))
        await pilot.press("down", "h")
        await pilot.pause()
        assert isinstance(app.screen, NoteScreen)

    _drive(built, size, script)


@pytest.mark.parametrize("size", SIZES)
def test_the_footer_keys_on_the_page(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        keys = _footer_keys(app)
        assert [(k, d) for k, d, _ in keys] == [("h", "Note"), ("esc", "Cancel")]
        assert keys[-1][2] <= min(size[0], 40)
        await pilot.press("space")
        await pilot.pause()
        keys = _footer_keys(app)
        assert [(k, d) for k, d, _ in keys] == [
            ("h", "Note"),
            ("c", "Create"),
            ("esc", "Cancel"),
        ]
        assert keys[-1][2] <= min(size[0], 40)

    _drive(built, size, script)


def test_esc_with_picks_and_a_note_writes_nothing(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "Hund")
        await pilot.press("space", "down")
        await _note(app, pilot, "n")
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, EntryScreen)
        assert not built.config.learning_db.exists() or _cards(built) == []

    _drive(built, (40, 30), script)


@pytest.mark.parametrize("size", SIZES)
def test_one_scroll_keeps_the_highlight_and_create_visible(
    built: Workspace, size: tuple[int, int]
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_entry(app, pilot, "Band")
        await pilot.press("a", "enter")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        rows = app.screen.query_one(SelectionList)
        body = app.screen.query_one("#body")
        enabled = _enabled(app)
        assert rows.highlighted == enabled[0]
        assert body.scroll_y == 0
        for row in enabled[1:]:
            await pilot.press("down")
            await pilot.pause()
            assert rows.highlighted == row
            assert_highlight_visible(app.screen)
            _create_visible(app)

        await pilot.press("end")
        await pilot.pause()
        assert rows.highlighted == enabled[-1]
        assert_highlight_visible(app.screen)
        summary = app.screen.query_one("#summary", Static)
        assert body.region.y <= summary.region.y < body.region.bottom
        _create_visible(app)

        await pilot.press("home")
        await pilot.pause()
        assert rows.highlighted == enabled[0]
        assert_highlight_visible(app.screen)
        assert body.scroll_y == 0

        for _ in range(len(enabled)):
            await pilot.press("pagedown")
            await pilot.pause()
            assert rows.highlighted is not None
            assert_highlight_visible(app.screen)
            if rows.highlighted == enabled[-1]:
                break
        assert rows.highlighted == enabled[-1]
        for _ in range(len(enabled)):
            await pilot.press("pageup")
            await pilot.pause()
            assert rows.highlighted is not None
            assert_highlight_visible(app.screen)
            if rows.highlighted == enabled[0]:
                break
        assert rows.highlighted == enabled[0]
        _create_visible(app)

    _drive(built, size, script)


def test_a_resize_keeps_the_highlight_visible(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_entry(app, pilot, "Band")
        await pilot.press("a", "enter", "end")
        await pilot.pause()
        assert_highlight_visible(app.screen)
        await pilot.resize_terminal(40, 12)
        await pilot.pause()
        await pilot.pause()
        assert_highlight_visible(app.screen)
        _create_visible(app)

    _drive(built, (40, 30), script)


@pytest.mark.parametrize("size", SIZES)
def test_anrufen_tenses_on_the_page(built: Workspace, size: tuple[int, int]) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "anrufen")
        prompts = _prompts(app)
        assert any(p.startswith("English senses") for p in prompts)
        assert any(p.startswith("Tenses") for p in prompts)
        assert not any(p.startswith("Usage") for p in prompts)
        first = _row(app, "Präsens")
        assert len(prompts) - first == 14
        assert not app.screen.query_one(SelectionList).selected
        await _tick(app, pilot, first)
        await _tick(app, pilot, first + 2)
        assert isinstance(app.screen, AddWordScreen)
        status = str(app.screen.query_one("#summary", Static).content)
        assert "1 x Conjugation" in status
        assert "Already have" not in status
        assert str(_create_button(app).label) == "Create 1 cards"
        _create_visible(app)
        assert_highlight_visible(app.screen)
        assert _cards(built) == []

        await pilot.press("c")
        await pilot.pause()
        assert _conjugation_cards(built) == [[*_slots("ind.pres"), *_slots("ind.perf")]]

    _drive(built, size, script)


def test_adding_a_tense_later_on_the_page(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "anrufen")
        first = _row(app, "Präsens")
        await _tick(app, pilot, first)
        await _tick(app, pilot, first + 2)
        await pilot.press("c")
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        first = _row(app, "Präsens")
        assert [
            i - first for i, p in enumerate(_prompts(app)) if "(has cards)" in p and i >= first
        ] == [
            0,
            2,
        ]
        await _tick(app, pilot, first)
        status = str(app.screen.query_one("#summary", Static).content)
        assert "nothing new" in status
        assert "Already have: 1" in status
        assert len(_conjugation_cards(built)) == 1
        await _tick(app, pilot, first + 1)
        assert "1 x Conjugation" in str(app.screen.query_one("#summary", Static).content)
        await pilot.press("c")
        await pilot.pause()
        assert _conjugation_cards(built) == [
            [*_slots("ind.pres"), *_slots("ind.pret"), *_slots("ind.perf")]
        ]
        assert [t for t, _ in _cards(built)].count("meaning_de_en") == 0

    _drive(built, (40, 30), script)


def _summary(app: HaraldApp) -> str:
    # static_lines cuts the lines the Static wraps
    return str(app.screen.query_one("#summary", Static).content)


def test_refusals_show_in_the_status_and_follow_the_ticks(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        loaded = LoadHeadword(built.config).execute("anrufen", "verb").unwrap().unwrap()
        bare = replace(loaded, entries=(replace(loaded.entries[0], conjugation={}),))
        await app.push_screen(AddWordScreen(built.config, bare, 0))
        await pilot.pause()
        first = _row(app, "Präsens")
        assert "Refused" not in _summary(app)
        await _tick(app, pilot, first)
        assert "Refused" in _summary(app)
        assert "Conjugation - missing: Präsens (all persons)" in _summary(app)
        assert "Nothing ticked" not in _summary(app)
        await _tick(app, pilot, first)
        assert "Refused" not in _summary(app)
        assert "missing" not in _summary(app)

        conj = {
            slot: forms
            for slot, forms in loaded.entries[0].conjugation.items()
            if slot not in ("ind.pres.1sg", "ind.pres.2sg", "ind.pres.1pl", "ind.pres.2pl")
        }
        partial = replace(loaded.entries[0], conjugation=conj)
        await app.push_screen(AddWordScreen(built.config, replace(loaded, entries=(partial,)), 0))
        await pilot.pause()
        await _tick(app, pilot, _row(app, "Präsens"))
        assert "Präsens (ich, du, wir, ihr)" in _summary(app)

    _drive(built, (40, 30), script)


def test_a_verb_without_principal_parts_names_stammformen_in_the_status(
    built: Workspace,
) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await app.push_screen(AddWordScreen(built.config, SCHLAFEN, 0))
        await pilot.pause()
        assert "Refused" not in _summary(app)
        await _tick(app, pilot, _row(app, "1."))
        assert "Stammformen - missing: Präsens, Präteritum, Partizip II, auxiliary" in _summary(app)

    _drive(built, (40, 30), script)


def test_routing_for_verbs_without_a_usage_step(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await app.push_screen(EntryScreen(built.config, SCHLAFEN))
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, AddWordScreen)
        prompts = _prompts(app)
        assert any(p.startswith("English senses") for p in prompts)
        assert any(p.startswith("German definitions") for p in prompts)
        assert any(p.startswith("Tenses") for p in prompts)
        assert not any(p.startswith("Usage") for p in prompts)
        await pilot.press("escape", "escape")
        await app.push_screen(EntryScreen(built.config, FREUEN))
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, AddWordWizard)

    _drive(built, (40, 30), script)


def test_the_tenses_scroll_at_40x12(built: Workspace) -> None:
    async def script(app: HaraldApp, pilot: Pilot[None]) -> None:
        await _open_page(app, pilot, "anrufen")
        rows = app.screen.query_one(SelectionList)
        await pilot.press("end")
        await pilot.pause()
        assert rows.highlighted == _enabled(app)[-1]
        assert str(rows.get_option_at_index(rows.highlighted).prompt) == "Konj. II Futur II"
        assert_highlight_visible(app.screen)
        summary = app.screen.query_one("#summary", Static)
        body = app.screen.query_one("#body")
        assert body.region.y <= summary.region.y < body.region.bottom
        _create_visible(app)

    _drive(built, (40, 12), script)


@pytest.mark.skip(reason="placeholder")
def test_freuen_usage_pairing_and_drop_on_the_page() -> None:
    # TODO 045 [SIZES], AddWordScreen(config, FREUEN, 0): usage rows transitive/reflexive/impersonal
    # unticked, sections "-- no usage ticked"; tick transitive+reflexive, note on English 1 (ticks
    # it), German [1] under reflexive: "Lacks a partner", "transitive - English only", "reflexive -
    # German only", Create disabled, c writes nothing; untick transitive: English 1 unlisted and
    # unticked, status names reflexive only; re-tick: English 1 unticked, no "+ note"
    ...


@pytest.mark.skip(reason="placeholder")
def test_picks_that_still_match_survive_unticking_a_usage_on_the_page() -> None:
    # TODO 045: ANZIEHEN German [1] ticked with a note under reflexive; tick transitive, untick
    # reflexive: [1] still ticked with "+ note"
    ...


@pytest.mark.skip(reason="placeholder")
def test_pairing_resolved_enables_create_on_the_page() -> None:
    # TODO 045: add English 2 under reflexive and German [3] under transitive: no "Lacks a partner",
    # Create enabled, c writes 2 of each meaning card type
    ...


@pytest.mark.skip(reason="placeholder")
def test_the_pairing_exception_on_the_page() -> None:
    # TODO 045: SCHAEMEN both usages ticked: "-- reflexive: nothing listed" in English,
    # "-- transitive: nothing listed" in German, no "Lacks a partner", Create enabled
    ...


@pytest.mark.skip(reason="placeholder")
def test_a_sense_under_two_usages_gives_its_cards_once_on_the_page() -> None:
    # TODO 045: WASCHEN intransitive+transitive: space on its first row ticks both rows,
    # selected holds ("en", 0) once, status shows one of each meaning card
    ...


@pytest.mark.skip(reason="placeholder")
def test_a_german_only_verb_on_the_page() -> None:
    # TODO 045: GERMAN_ONLY has Usage, German and Tenses sections and no English section
    ...


@pytest.mark.skip(reason="placeholder")
def test_every_headword_opens_the_page() -> None:
    # TODO 045: anrufen and FREUEN from Entry both open AddWordScreen
    ...


@pytest.mark.skip(reason="placeholder")
def test_the_long_verb_keeps_create_and_the_highlight_visible() -> None:
    # TODO 046 [SIZES]: labelled_verb with 15 English senses (alternating transitive/reflexive), 10
    # German definitions (half labelled), 14 tenses; tick both usages, down from the first row to the
    # last tense, after each key assert_highlight_visible and "Create N cards" visible; end shows the
    # status; pgdn reaches the last row and pgup the first
    ...


@pytest.mark.skip(reason="placeholder")
def test_the_long_verb_recomputes_the_status_on_every_tick() -> None:
    # TODO 046 [40x12]: ten times, space then one pause(); the status's first line equals the
    # expected total each time. No wall-clock assertion
    ...
