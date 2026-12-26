import re
from collections import Counter
from collections.abc import Collection, Sequence
from datetime import UTC, datetime

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.content import Content
from textual.geometry import Region
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Header, Input, OptionList, SelectionList, Static
from textual.widgets.option_list import Option
from textual.widgets.selection_list import Selection

from harald.config import Config
from harald.lexicon.model import PERSONS, TENSES, USAGES, Headword
from harald.text import fold
from harald.use_cases.cards import CreateWordCards, PlanWordCards

_ARTICLES = {"m": "der", "f": "die", "n": "das"}
_CARD_NAMES = {
    "meaning_de_en": "German -> English",
    "meaning_en_de": "English -> German",
    "meaning_de_de": "German -> German",
    "stammformen": "Stammformen",
    "conjugation": "Conjugation",
}


def entry_label(hw: Headword, entry_index: int) -> str:
    entry = hw.entries[entry_index]
    article = "/".join(_ARTICLES.get(g, "") for g in entry.gender)
    parts = [f"{article} {hw.lemma}".strip()]
    if entry.plural:
        parts.append(f"pl. {entry.plural}")
    if entry.senses:
        parts.append(entry.senses[0].gloss)
    return "  ".join(parts)


def _matches(labels: tuple[str, ...], usages: Collection[str]) -> bool:
    return any(u in labels for u in usages) or (
        bool(usages) and not any(u in labels for u in USAGES)
    )


def offered_usages(headword: Headword, entry_index: int | None) -> tuple[str, ...]:
    if headword.pos != "verb":
        return ()
    labels = {
        label
        for sense in (headword.entries[entry_index].senses if entry_index is not None else ())
        for label in sense.labels
    } | {
        label
        for de_entry in headword.german
        for de_sense in de_entry.senses
        if de_sense.index is not None
        for label in de_sense.labels
    }
    offered = tuple(u for u in USAGES if u in labels)
    return offered if len(offered) >= 2 else ()


def listed_under(
    headword: Headword, entry_index: int | None, usages: Collection[str]
) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]:
    senses = headword.entries[entry_index].senses if entry_index is not None else ()
    en = tuple(i for i, sense in enumerate(senses) if _matches(sense.labels, usages))
    de = tuple(
        (e, i)
        for e, de_entry in enumerate(headword.german)
        for i, de_sense in enumerate(de_entry.senses)
        if de_sense.index is not None and _matches(de_sense.labels, usages)
    )
    return en, de


def unpaired_usages(
    headword: Headword,
    entry_index: int | None,
    usages: Sequence[str],
    en_picked: Collection[int],
    de_picked: Collection[tuple[int, int]],
) -> tuple[tuple[str, str], ...]:
    unpaired: list[tuple[str, str]] = []
    for usage in usages:
        en, de = listed_under(headword, entry_index, (usage,))
        en_has = any(i in en_picked for i in en)
        de_has = any(p in de_picked for p in de)
        if en_has and not de_has and de:
            unpaired.append((usage, "English"))
        if de_has and not en_has and en:
            unpaired.append((usage, "German"))
    return tuple(unpaired)


class PickEntryScreen(ModalScreen[int | None]):
    BINDINGS = [Binding("escape", "dismiss(None)", "Cancel")]

    def __init__(self, headword: Headword) -> None:
        super().__init__()
        self._headword = headword

    def compose(self) -> ComposeResult:
        yield OptionList(
            *(
                Option(Content(entry_label(self._headword, i)))
                for i in range(len(self._headword.entries))
            ),
            id="pick-entry",
        )
        yield Footer(compact=True)

    def on_mount(self) -> None:
        picker = self.query_one(OptionList)
        picker.border_title = "Add which entry?"
        picker.highlighted = 0

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option_index)


class NoteScreen(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "dismiss(None)", "Cancel")]

    def __init__(self, lemma: str, note: str) -> None:
        super().__init__()
        self._lemma = fold(lemma)
        self._note = note

    def compose(self) -> ComposeResult:
        yield Input(self._note, max_length=36, id="note")
        yield Static(id="note-hint")
        yield Footer(compact=True)

    def on_mount(self) -> None:
        self.query_one(Input).border_title = "Note for this sense"
        self._hint(self._note)

    def _hint(self, note: str) -> None:
        contains = re.search(rf"(?<!\w){re.escape(self._lemma)}(?!\w)", fold(note))
        self.query_one("#note-hint", Static).update(
            "Contains the word - Enter keeps it"
            if contains
            else "Shown before you answer, both sides"
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        self._hint(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.dismiss(event.value.strip())


class AddWordScreen(Screen[None]):
    TITLE = "Add word"
    BINDINGS = [
        Binding("h", "note", "Note"),
        Binding("c", "create", "Create"),
        Binding("escape", "cancel", "Cancel"),
        # the list doesn't scroll itself, so its own page keys would step by its whole height
        Binding("pagedown", "page(1)", show=False, priority=True),
        Binding("pageup", "page(-1)", show=False, priority=True),
    ]

    def __init__(self, config: Config, headword: Headword, entry_index: int | None) -> None:
        super().__init__()
        self._config = config
        self._headword = headword
        self._entry_index = entry_index
        self._offered = offered_usages(headword, entry_index)
        self._have: set[tuple[object, ...]] = set()
        self._en_notes: dict[int, str] = {}
        self._de_notes: dict[tuple[int, int], str] = {}
        self._new_count = 0
        self._unpaired: tuple[tuple[str, str], ...] = ()

    def compose(self) -> ComposeResult:
        yield Header(icon="")
        body = VerticalScroll(id="body")
        body.can_focus = False
        with body:
            yield SelectionList[object](id="rows")
            yield Static(id="summary")
        with Horizontal(id="buttons"):
            yield _button("Cancel", "cancel")
            yield _button("Create 0 cards", "create")
        yield Footer(compact=True)

    def on_mount(self) -> None:
        self.sub_title = (
            entry_label(self._headword, self._entry_index)
            if self._entry_index is not None
            else self._headword.lemma
        )
        if not self._mark_existing():
            self.app.pop_screen()
            return
        self._rebuild()
        rows = self.query_one("#rows", SelectionList)
        rows.action_first()
        rows.focus()
        self._recompute()

    def _mark_existing(self) -> bool:
        """Senses whose cards all exist already: their plan, after dedupe, is empty."""
        entry = self._headword.entries[self._entry_index] if self._entry_index is not None else None
        for i in range(len(entry.senses) if entry else 0):
            planned = PlanWordCards(self._config).execute(
                self._headword, self._entry_index, [i], []
            )
            if planned.is_err:
                self.notify(str(planned.unwrap_err()), severity="error")
                return False
            if not planned.unwrap().cards:
                self._have.add(("en", i))
        for e, de_entry in enumerate(self._headword.german):
            for i, sense in enumerate(de_entry.senses):
                if sense.index is None:
                    continue
                planned = PlanWordCards(self._config).execute(
                    self._headword, self._entry_index, [], [(e, i)]
                )
                if planned.is_err:
                    self.notify(str(planned.unwrap_err()), severity="error")
                    return False
                if not planned.unwrap().cards:
                    self._have.add(("de", e, i))
        if self._headword.pos == "verb":
            planned = PlanWordCards(self._config).execute(
                self._headword, self._entry_index, [], [], []
            )
            if planned.is_err:
                self.notify(str(planned.unwrap_err()), severity="error")
                return False
            self._have.update(("tense", stem) for stem in planned.unwrap().held_tenses)
        return True

    def _picks(self) -> tuple[list[str], list[int], list[tuple[int, int]], list[str]]:
        """Ticked usages (USAGES order), English and German positions, tense stems."""
        selected = self.query_one("#rows", SelectionList).selected
        usages = [u for u in USAGES if ("usage", u) in selected]
        en = [v[1] for v in selected if v[0] == "en"]
        de = [(v[1], v[2]) for v in selected if v[0] == "de"]
        tenses = [v[1] for v in selected if v[0] == "tense"]
        return usages, en, de, tenses

    def _rebuild(self) -> None:
        rows = self.query_one("#rows", SelectionList)
        picked = set(rows.selected)
        at = rows.highlighted
        rows.clear_options()
        rows.add_options(self._sections(picked))
        rows.highlighted = at

    def _sections(self, picked: Collection[object]) -> list[Selection[object]]:
        out: list[Selection[object]] = []

        def label(content: Content) -> None:
            out.append(Selection(content, ("label", len(out)), disabled=True))

        def mark(value: tuple[object, ...], note: str) -> str:
            if value in self._have:
                return "  (has cards)"
            return "  + note" if note else ""

        entry = self._headword.entries[self._entry_index] if self._entry_index is not None else None
        any_en, any_de = listed_under(self._headword, self._entry_index, USAGES)
        ticked = [u for u in self._offered if ("usage", u) in picked]
        if self._offered:
            label(Content.styled("Usage (lists only these)", "bold"))
            for usage in self._offered:
                out.append(Selection(Content(usage), ("usage", usage), usage in ticked))
        groups: list[tuple[str | None, tuple[str, ...]]] = (
            [(u, (u,)) for u in ticked] if self._offered else [(None, USAGES)]
        )

        def heading(usage: str | None, listed: bool) -> None:
            if usage is not None:
                label(Content(f"-- {usage}" if listed else f"-- {usage}: nothing listed"))

        if any_en and entry is not None:
            label(Content.styled("English senses (de->en, en->de)", "bold"))
            if self._offered and not ticked:
                label(Content("-- no usage ticked"))
            for group_usage, group in groups:
                en_listed, _ = listed_under(self._headword, self._entry_index, group)
                heading(group_usage, bool(en_listed))
                for i in en_listed:
                    sense = entry.senses[i]
                    text = f"{i + 1}. {_labelled(sense.labels, sense.gloss)}"
                    text += mark(("en", i), self._en_notes.get(i, ""))
                    out.append(Selection(Content(text), ("en", i), ("en", i) in picked))
        if any_de:
            label(Content.styled("German definitions (de->de)", "bold"))
            if self._offered and not ticked:
                label(Content("-- no usage ticked"))
            for group_usage, group in groups:
                _, de_listed = listed_under(self._headword, self._entry_index, group)
                heading(group_usage, bool(de_listed))
                for e, de_entry in enumerate(self._headword.german):
                    if not any(le == e for le, _ in de_listed):
                        continue
                    label(Content(de_entry.label))
                    for i, de_sense in enumerate(de_entry.senses):
                        if de_sense.index is None:
                            label(Content(f"    {de_sense.gloss}"))
                            continue
                        if (e, i) not in de_listed:
                            continue
                        text = f"[{de_sense.index}] {_labelled(de_sense.labels, de_sense.gloss)}"
                        text += mark(("de", e, i), self._de_notes.get((e, i), ""))
                        out.append(Selection(Content(text), ("de", e, i), ("de", e, i) in picked))
        if self._headword.pos == "verb":
            label(Content.styled("Tenses (all in one card)", "bold"))
            for stem, name in TENSES:
                text = f"{name}{mark(('tense', stem), '')}"
                out.append(Selection(Content(text), ("tense", stem), ("tense", stem) in picked))
        return out

    def _recompute(self) -> None:
        usages, en, de, tenses = self._picks()
        self._unpaired = unpaired_usages(self._headword, self._entry_index, usages, en, de)
        planned = PlanWordCards(self._config).execute(
            self._headword, self._entry_index, en, de, tenses, self._en_notes, self._de_notes
        )
        summary = self.query_one("#summary", Static)
        if planned.is_err:
            self._new_count = 0
            summary.update(Content(str(planned.unwrap_err())))
        else:
            plan = planned.unwrap()
            by_type = Counter(c.card_type for c in plan.cards)
            entry = (
                self._headword.entries[self._entry_index] if self._entry_index is not None else None
            )
            asks_conjugation = entry is not None and any(
                entry.conjugation.get(f"{stem}.{suffix}")
                for stem in tenses
                for suffix, _ in PERSONS
            )
            picked = 2 * len(en) + len(de) + asks_conjugation
            lines = [f"Cards to create: {len(plan.cards)}"]
            lines += [f"  {n} x {_CARD_NAMES[t]}" for t, n in by_type.items()]
            if picked and not plan.cards:
                lines.append("  nothing new")
            if not (en or de or tenses):
                lines.append("Nothing ticked: space ticks a row")
            if picked > len(plan.cards):
                lines.append(f"Already have: {picked - len(plan.cards)}")
            if self._unpaired:
                lines.append("Lacks a partner")
                lines += [f"  {usage} - {edition} only" for usage, edition in self._unpaired]
            if plan.refusals:
                lines.append("Refused")
                lines += [
                    f"  {_CARD_NAMES.get(r.card_type, r.card_type)} - missing: "
                    f"{', '.join(r.missing)}"
                    for r in plan.refusals
                ]
            self._new_count = len(plan.cards)
            summary.update(Content("\n".join(lines)))
        create = self.query_one("#create", Button)
        create.label = f"Create {self._new_count} cards"
        create.disabled = self._new_count == 0 or bool(self._unpaired)
        self.refresh_bindings()

    def _follow(self) -> None:
        """Scroll #body to the highlighted row, with the headings right above it, and,
        on the last enabled row, everything below it."""
        rows = self.query_one("#rows", SelectionList)
        body = self.query_one("#body", VerticalScroll)
        row = rows.highlighted
        if row is None:
            return
        top = row
        while top > 0 and rows.get_option_at_index(top - 1).disabled:
            top -= 1
        last = max(i for i in range(rows.option_count) if not rows.get_option_at_index(i).disabled)
        start = rows.virtual_region.y + top
        end = body.virtual_size.height if row == last else rows.virtual_region.y + row + 1
        body.scroll_to_region(
            Region(0, start, body.size.width, end - start), animate=False, immediate=True
        )

    def on_selection_list_selection_highlighted(
        self, event: SelectionList.SelectionHighlighted[object]
    ) -> None:
        self.refresh_bindings()
        self.call_after_refresh(self._follow)

    def on_selection_list_selection_toggled(
        self, event: SelectionList.SelectionToggled[object]
    ) -> None:
        value = event.selection.value
        if isinstance(value, tuple) and value[0] == "usage":
            self._drop_unlisted()
            self._rebuild()
        self._recompute()
        self.call_after_refresh(self._follow)

    def _drop_unlisted(self) -> None:
        # notes go too, ticked or not, so an unlisted sense's note can't return with its usage
        rows = self.query_one("#rows", SelectionList)
        usages, en_picked, de_picked, _ = self._picks()
        en, de = listed_under(self._headword, self._entry_index, usages)
        for i in en_picked:
            if i not in en:
                rows.deselect(("en", i))
        for pair in de_picked:
            if pair not in de:
                rows.deselect(("de", *pair))
        self._en_notes = {i: note for i, note in self._en_notes.items() if i in en}
        self._de_notes = {p: note for p, note in self._de_notes.items() if p in de}

    def on_resize(self) -> None:
        self.call_after_refresh(self._follow)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "note":
            rows = self.query_one("#rows", SelectionList)
            if rows.highlighted is None:
                return False
            value = rows.get_option_at_index(rows.highlighted).value
            return isinstance(value, tuple) and value[0] in ("en", "de")
        if action == "create":
            return self._new_count > 0 and not self._unpaired
        return True

    def action_page(self, direction: int) -> None:
        rows = self.query_one("#rows", SelectionList)
        body = self.query_one("#body", VerticalScroll)
        if rows.highlighted is None:
            return
        enabled = [i for i in range(rows.option_count) if not rows.get_option_at_index(i).disabled]
        target = rows.highlighted + direction * body.scrollable_content_region.height
        target = min(max(target, enabled[0]), enabled[-1])
        beyond = [i for i in enabled if (i >= target if direction > 0 else i <= target)]
        rows.highlighted = beyond[0] if direction > 0 else beyond[-1]

    def action_note(self) -> None:
        rows = self.query_one("#rows", SelectionList)
        if rows.highlighted is None:
            return
        value = rows.get_option_at_index(rows.highlighted).value
        assert isinstance(value, tuple)
        if value in self._have:
            self.notify("This sense has cards - notes come with card editing", severity="warning")
            return
        current = (
            self._en_notes.get(value[1], "")
            if value[0] == "en"
            else self._de_notes.get((value[1], value[2]), "")
        )

        def stored(note: str | None) -> None:
            if note is None:
                return
            if value[0] == "en":
                self._en_notes[value[1]] = note
            else:
                self._de_notes[(value[1], value[2])] = note
            if note:
                rows.select(value)
            self._rebuild()
            self._recompute()

        self.app.push_screen(NoteScreen(self._headword.lemma, current), stored)

    def action_cancel(self) -> None:
        self.app.pop_screen()

    def action_create(self) -> None:
        _, en, de, tenses = self._picks()
        planned = PlanWordCards(self._config).execute(
            self._headword, self._entry_index, en, de, tenses, self._en_notes, self._de_notes
        )
        if planned.is_err:
            self.notify(str(planned.unwrap_err()), severity="error")
            return
        plan = planned.unwrap()
        created = CreateWordCards(self._config).execute(plan, datetime.now(UTC))
        if created.is_err:
            self.notify(str(created.unwrap_err()), severity="error")
            return
        refused = "".join(
            f" {r.card_type} refused - missing: {', '.join(r.missing)}." for r in plan.refusals
        )
        self.notify(f"{len(created.unwrap())} cards created.{refused}")
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "create":
            self.action_create()
        else:
            self.action_cancel()


def _button(label: str, id: str) -> Button:
    button = Button(label, id=id)
    button.can_focus = False
    return button


def _labelled(labels: tuple[str, ...], gloss: str) -> str:
    return f"[{', '.join(labels)}] {gloss}" if labels else gloss
