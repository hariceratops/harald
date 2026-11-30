import time
import uuid
from collections.abc import Collection, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from rich.console import Group, RenderableType
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import Button, Footer, Header, Input, Static

from harald.config import Config
from harald.lexicon.model import PERSONS, TENSES
from harald.use_cases.lexicon import QueryLexiconInfo
from harald.use_cases.study import (
    AnswerConjugation,
    AnswerMeaning,
    AnswerStammformen,
    ConjugationCheck,
    FieldCheck,
    Grade,
    MeaningGraded,
    NextCard,
    NoArticleStored,
    SessionSummary,
    StammformenCheck,
    TryAgain,
)

# A double tap must not land on the button that appears in the same place under the thumb.
_TAP_GUARD_S = 0.3
_GRADES = ((1, "Again"), (2, "Good"))
_RATING = {1: 1, 2: 3}
_ARTICLES = {"m": "der", "f": "die", "n": "das"}
_TYPED = ("stammformen", "conjugation")
_CHECKED_MEANING = ("meaning_en_de", "meaning_de_de")
_DIGRAPHS = "ae/oe/ue/ss are accepted for ä/ö/ü/ß"
_STAMM_LABELS = ("er/sie/es", "Präteritum", "Perfekt")


def _word(content: dict[str, Any]) -> str:
    article = "/".join(_ARTICLES.get(g, "") for g in content.get("gender", ""))
    return f"{article} {content['lemma']}".strip()


def _gloss(content: dict[str, Any]) -> str:
    labels = content.get("labels")
    return f"[{', '.join(labels)}] {content['gloss']}" if labels else str(content["gloss"])


def _note_line(content: dict[str, Any], width: int) -> list[Text]:
    note = content.get("note")
    if not note:
        return []
    # one row only: a note longer than the body is cut, never wrapped
    room = width - 2
    cut = note if len(note) <= room else note[: room - 3].rstrip() + "..."
    return [Text(f"({cut})", style="dim")]


def _card_faces(
    card_type: str, content: dict[str, Any], width: int
) -> tuple[str, Sequence[str | Text], list[str]]:
    """Heading, front lines, back lines."""
    example = content.get("example") or {}
    note = _note_line(content, width)
    if card_type == "meaning_de_en":
        return (
            "German -> English",
            [
                _word(content),
                content["pos"],
                *note,
                *([""] + [example["text"]] if example else []),
            ],
            [_gloss(content), *([example["translation"]] if example else [])],
        )
    if card_type == "meaning_en_de":
        return (
            "English -> German",
            [
                _gloss(content),
                *([content["pos"]] if content.get("pos") else []),
                *note,
                *([""] + [example["translation"]] if example else []),
            ],
            [_word(content), *([example["text"]] if example else [])],
        )
    if card_type == "meaning_de_de":
        return (
            "German -> German",
            [content["definition"], *([content["pos"]] if content.get("pos") else []), *note],
            [_word(content)],
        )
    if card_type in _TYPED:
        front = [f"{content['infinitive']}  -  {content['hint']}"]
        return card_type.capitalize(), front, []
    return card_type, [_word(content)], []


def _by_tense(slots: Collection[str]) -> list[tuple[str, list[tuple[str, str]]]]:
    """Each tense that has slots here: its name, then (slot, person) in the persons' order."""
    blocks = []
    for stem, name in TENSES:
        persons = [
            (slot, label) for suffix, label in PERSONS if (slot := f"{stem}.{suffix}") in slots
        ]
        if persons:
            blocks.append((name, persons))
    return blocks


def _conjugation_rows(content: dict[str, Any]) -> list[Widget]:
    rows: list[Widget] = []
    for name, persons in _by_tense(content["slots"]):
        rows.append(Static(name, classes="tense"))
        rows += [
            # the slot is the name, not the id: the next card mounts the same slots again
            Horizontal(
                Static(label, classes="field-label"),
                Input(compact=True, name=slot),
                classes="field",
            )
            for slot, label in persons
        ]
    return rows


def _field_lines(fields: tuple[FieldCheck, ...]) -> list[str]:
    lines: list[str] = []
    for f in fields:
        given = f.given or "(empty)"
        lines.append(f"{f.label:<11} {given}  {'ok' if f.correct else 'WRONG'}")
        if not f.correct:
            lines.append(f"{'':<11} -> {f.expected}")
    return lines


def _conjugation_feedback(check: ConjugationCheck, content: dict[str, Any]) -> list[str]:
    # the verdict comes first: at the foot of a card that scrolls it would be out of sight
    wrong = [slot for slot, f in check.fields.items() if not f.correct]
    lines = [
        f"{len(wrong)} of {len(check.fields)} wrong - graded {check.rating.name}"
        if wrong
        else "RIGHT - graded Good"
    ]
    prefix = content["separable_prefix"]
    split = {
        slot.rsplit(".", 1)[0]
        for slot, forms in content["slots"].items()
        if any(f.endswith(f" {prefix}") for f in forms)
    }
    if prefix and any(slot.rsplit(".", 1)[0] in split for slot in wrong):
        lines.append(f"trennbar: the prefix {prefix} goes to the")
        lines.append("end in main clauses")
    lines.append("")
    for name, persons in _by_tense(check.fields):
        lines.append(name)
        lines += _field_lines(tuple(check.fields[slot] for slot, _ in persons))
    return lines


def _field_label(content: dict[str, Any]) -> str:
    # a proper noun's article is optional, so it is typed as a plain word
    return "Art. + noun" if content.get("pos") == "noun" and content.get("gender") else "Word"


def _retry_cue(retry: TryAgain, width: int) -> str:
    start = f"Another {retry.pos}. Try: "
    blanks = " ".join([retry.first_letter, *"_" * (retry.length - 1)])
    if len(start) + len(blanks) <= width:
        return start + blanks
    return f"{start}{retry.first_letter}... ({retry.length} letters)"


def _meaning_verdict(graded: MeaningGraded) -> str:
    if graded.word == "empty":
        return "No answer - graded Again"
    if graded.word == "other_case_word":
        return "WRONG, capitalisation - graded Again"
    if graded.word == "wrong":
        return "WRONG - graded Again"
    if graded.repeated_article:
        return "Wrong article twice - graded Again"
    if graded.second_try:
        return "RIGHT on the second try - graded Hard"
    missing = graded.article in ("wrong", "missing")
    if graded.word == "slip" and missing:
        return "RIGHT, typo and article - graded Hard"
    if graded.article == "wrong":
        return "RIGHT, wrong article - graded Hard"
    if graded.article == "missing":
        return "RIGHT, no article - graded Hard"
    if graded.word == "slip":
        return "RIGHT, typo - graded Good"
    return "RIGHT - graded Good"


def _stammformen_feedback(check: StammformenCheck, content: dict[str, Any]) -> list[str]:
    lines = _field_lines(check.fields)
    lines.append("")
    lines.append("RIGHT - graded Good" if check.correct else "WRONG - graded Again")
    if content["separable_prefix"]:
        lines.append(f"trennbar: the prefix {content['separable_prefix']} goes to the")
        lines.append("end in main clauses")
    return lines


class StudyScreen(Screen[None]):
    TITLE = "Study"
    BINDINGS = [
        # one binding for space: Textual stops at the first binding for a key even when its
        # check_action refuses, so a second "continue" binding on space is never reached
        Binding("space", "advance", "Next"),
        Binding("enter", "continue", "Next"),
        # the grade buttons already name their keys, and more hints overflow 40 columns
        *(Binding(str(n), f"grade({n})", show=False) for n in (1, 2)),
        Binding("escape", "end", "End"),
    ]

    def __init__(self, config: Config) -> None:
        super().__init__()
        self._config = config
        self._session_id = uuid.uuid4().hex
        self._card: tuple[int, str, dict[str, Any]] | None = None
        self._revealed = False
        self._attempt = ""
        self._first_try: str | None = None
        self._retry: TryAgain | None = None
        self._feedback: list[str] | None = None
        self._expected: str | None = None
        self._hint = _DIGRAPHS
        self._graded = 0
        self._front_at = 0.0
        self._shown_at = 0.0

    def compose(self) -> ComposeResult:
        yield Header(icon="")
        with VerticalScroll(id="body"):
            yield Static(id="card")
            with Vertical(id="fields"):
                for i, label in enumerate(_STAMM_LABELS):
                    with Horizontal(classes="field", id=f"row{i}"):
                        yield Static(label, classes="field-label", id=f"lbl{i}")
                        yield Input(compact=True, id=f"sf{i}")
            yield Vertical(id="conj")
            yield Static(_DIGRAPHS, id="digraphs")
        with Horizontal(id="buttons"):
            yield self._button("Show answer", "reveal")
            yield self._button("Check (enter)", "check")
            for n, name in _GRADES:
                yield self._button(f"{n} {name}", f"grade{n}")
            yield self._button("Next  (enter)", "cont")
        yield Footer(compact=True)

    @staticmethod
    def _button(label: str, id: str) -> Button:
        button = Button(label, id=id)
        button.can_focus = False
        return button

    async def on_mount(self) -> None:
        # the lexicon can go while the TUI is open (a sync, a rebuild); checking needs it
        queried = QueryLexiconInfo(self._config).execute()
        if queried.is_err:
            self.notify(
                f"Checking answers needs lexicon.db: {queried.unwrap_err()}", severity="error"
            )
            self.app.pop_screen()
            return
        await self._next()

    def on_resize(self) -> None:
        self._show()
        # Textual scrolls to a field when it takes focus, not when the keyboard shrinks the screen
        if isinstance(self.focused, Input):
            self.focused.scroll_visible(animate=False)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if self._card is None:
            return action in ("end",)
        checked = self._card[1] in _TYPED or self._card[1] in _CHECKED_MEANING
        if action == "advance":
            return self._feedback is not None
        if action == "reveal":
            return not checked and not self._revealed
        if action == "continue":
            return self._feedback is not None
        if action == "grade":
            number = parameters[0]
            return not checked and self._revealed and self._feedback is None and number in (1, 2)
        return True

    async def _next(self) -> None:
        asked = NextCard(self._config).execute(datetime.now(UTC))
        if asked.is_err:
            self.notify(str(asked.unwrap_err()), severity="error")
            self.app.pop_screen()
            return
        found = asked.unwrap()
        if found.is_none:
            self._finish()
            return
        card = found.unwrap()
        self._card = (card.id, card.card_type, card.content)
        self._revealed = False
        self._attempt = ""
        self._first_try = None
        self._retry = None
        self._feedback = None
        self._expected = None
        self._hint = _DIGRAPHS
        self._shown_at = time.monotonic()
        self._front_at = time.monotonic()
        self._show()
        if card.card_type == "conjugation":
            await self._mount_conjugation(card.content)
        else:
            self._focus_fields(card.card_type, card.content)

    async def _mount_conjugation(self, content: dict[str, Any]) -> None:
        rows = self.query_one("#conj", Vertical)
        await rows.remove_children()
        await rows.mount_all(_conjugation_rows(content))
        rows.query(Input).first().focus()

    def _conj_inputs(self) -> list[Input]:
        return list(self.query("#conj Input").results(Input))

    def _show(self) -> None:
        if self._card is None:
            return
        _, card_type, content = self._card
        typed = card_type in _TYPED
        meaning = card_type in _CHECKED_MEANING
        heading, front, back = _card_faces(card_type, content, self.size.width - 2)
        if self._expected is not None:
            back[0] = self._expected
        short = self.has_class("-short")
        if short:
            front = [line for line in front if line]
            feedback = [line for line in self._feedback or [] if line]
        else:
            feedback = self._feedback or []
        gap = [] if short else [Text("")]
        parts: list[RenderableType] = [
            Text(heading, style="dim", justify="center"),
            *gap,
            Text("\n", justify="center").join(
                line if isinstance(line, Text) else Text(line) for line in front
            ),
        ]
        if self._feedback is not None:
            parts += [
                *gap,
                Text("\n".join(feedback), justify="left" if typed else "center"),
            ]
        if self._revealed:
            parts += [Text("-" * 20, style="dim", justify="center")]
            if not typed:
                parts += [Text(f"you: {self._attempt or '(no answer)'}", justify="center")]
            parts += [Text("\n".join(back), justify="center")]
        self.query_one("#card", Static).update(Group(*parts))
        self.sub_title = f"{self._graded} done"
        grading = not typed and self._revealed and self._feedback is None
        asking_text = not self._revealed and not self._feedback
        conjugating = card_type == "conjugation"
        self.query_one("#fields").display = asking_text and not conjugating
        self.query_one("#conj").display = asking_text and conjugating
        hint = _retry_cue(self._retry, self.size.width - 2) if self._retry else self._hint
        self.query_one("#digraphs", Static).update(hint)
        self.query_one("#digraphs").display = asking_text and (typed or meaning)
        self.query_one("#reveal").display = not typed and not meaning and not self._revealed
        self.query_one("#check").display = meaning and asking_text
        self.query_one("#buttons").set_class(grading, "-grading")
        for n, _ in _GRADES:
            self.query_one(f"#grade{n}").display = grading
        self.query_one("#cont").display = self._feedback is not None
        self.refresh_bindings()

    def _focus_fields(self, card_type: str, content: dict[str, Any]) -> None:
        single = card_type != "stammformen"
        for i in range(len(_STAMM_LABELS)):
            self.query_one(f"#sf{i}", Input).value = ""
            self.query_one(f"#row{i}").display = not (single and i > 0)
        if card_type in _CHECKED_MEANING:
            label = _field_label(content)
        else:
            label = "Answer" if single else _STAMM_LABELS[0]
        self.query_one("#lbl0", Static).update(label)
        self.query_one("#sf0", Input).focus()

    async def action_reveal(self) -> None:
        self._attempt = self.query_one("#sf0", Input).value.strip()
        self._revealed = True
        self._shown_at = time.monotonic()
        if self._attempt:
            self._show()
            self.set_focus(None)
        elif not await self._grade(1, "No answer - graded Again"):
            self._revealed = False

    async def action_continue(self) -> None:
        await self._next()

    async def action_advance(self) -> None:
        await self._next()

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if self._card is None:
            return
        if self._card[1] == "conjugation":
            inputs = self._conj_inputs()
            at = inputs.index(event.input)
            if at < len(inputs) - 1:
                inputs[at + 1].focus()
            else:
                self._answer_conjugation()
            return
        number = int(cast(str, event.input.id).removeprefix("sf"))
        if self._card[1] in _CHECKED_MEANING:
            self._answer_meaning()
        elif self._card[1] not in _TYPED:
            await self.action_reveal()
        elif number < len(_STAMM_LABELS) - 1:
            self.query_one(f"#sf{number + 1}", Input).focus()
        else:
            self._answer_stammformen()

    def _answer_meaning(self) -> None:
        if self._card is None or self._feedback is not None:
            return
        card_id, _, _ = self._card
        given = self.query_one("#sf0", Input).value.strip()
        duration_ms = int((time.monotonic() - self._front_at) * 1000)
        answered = AnswerMeaning(self._config).execute(
            card_id, given, self._first_try, datetime.now(UTC), self._session_id, duration_ms
        )
        if answered.is_err:
            self.notify(str(answered.unwrap_err()), severity="error")
            return
        self._shown_at = time.monotonic()
        match answered.unwrap():
            case NoArticleStored():
                self._retry = None
                self._hint = "No article stored - type the word alone"
                self._show()
            case TryAgain() as retry:
                self._first_try = given
                self._retry = retry
                self.query_one("#sf0", Input).value = ""
                self._show()
            case MeaningGraded() as graded:
                self._attempt = given
                self._expected = graded.expected
                self._revealed = True
                self._feedback = [_meaning_verdict(graded)]
                self._graded += 1
                self._show()
                self.set_focus(None)

    def _answer_conjugation(self) -> None:
        if self._card is None or self._feedback is not None:
            return
        card_id, _, content = self._card
        given = {cast(str, i.name): i.value for i in self._conj_inputs()}
        duration_ms = int((time.monotonic() - self._front_at) * 1000)
        answered = AnswerConjugation(self._config).execute(
            card_id, given, datetime.now(UTC), self._session_id, duration_ms
        )
        if answered.is_err:
            self.notify(str(answered.unwrap_err()), severity="error")
            return
        self._feedback = _conjugation_feedback(answered.unwrap(), content)
        self._graded += 1
        self._shown_at = time.monotonic()
        self._show()
        self.set_focus(None)
        self.query_one("#body", VerticalScroll).scroll_home(animate=False)

    def _answer_stammformen(self) -> None:
        if self._card is None or self._feedback is not None:
            return
        card_id, _, content = self._card
        a, b, c = (self.query_one(f"#sf{i}", Input).value for i in range(len(_STAMM_LABELS)))
        duration_ms = int((time.monotonic() - self._front_at) * 1000)
        answered = AnswerStammformen(self._config).execute(
            card_id, (a, b, c), datetime.now(UTC), self._session_id, duration_ms
        )
        if answered.is_err:
            self.notify(str(answered.unwrap_err()), severity="error")
            return
        self._feedback = _stammformen_feedback(answered.unwrap(), content)
        self._graded += 1
        self._shown_at = time.monotonic()
        self._show()
        self.set_focus(None)

    async def action_grade(self, rating: int) -> None:
        if self._card is None:
            return
        await self._grade(_RATING[rating])

    async def _grade(self, rating: int, feedback: str | None = None) -> bool:
        if self._card is None:
            return False
        duration_ms = int((time.monotonic() - self._front_at) * 1000)
        graded = Grade(self._config).execute(
            self._card[0],
            rating,
            datetime.now(UTC),
            self._session_id,
            duration_ms,
            self._attempt,
        )
        if graded.is_err:
            self.notify(str(graded.unwrap_err()), severity="error")
            return False
        self._graded += 1
        if feedback is None:
            await self._next()
            return True
        self._feedback = [feedback]
        self._shown_at = time.monotonic()
        self._show()
        self.set_focus(None)
        return True

    def action_end(self) -> None:
        self._finish()

    def _finish(self) -> None:
        self.app.switch_screen(SummaryScreen(self._config, self._session_id))

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        button_id = event.button.id or ""
        if time.monotonic() - self._shown_at < _TAP_GUARD_S:
            return
        if button_id == "reveal":
            await self.action_reveal()
        elif button_id == "check":
            self._answer_meaning()
        elif button_id == "cont":
            await self.action_continue()
        else:
            await self.action_grade(int(button_id.removeprefix("grade")))


class SummaryScreen(Screen[None]):
    TITLE = "Session finished"
    BINDINGS = [
        Binding("enter", "home", "Home"),
        Binding("escape", "home", "Home", show=False),
    ]

    def __init__(self, config: Config, session_id: str) -> None:
        super().__init__()
        self._config = config
        self._session_id = session_id

    def compose(self) -> ComposeResult:
        yield Header(icon="")
        with VerticalScroll(id="body"):
            yield Static(id="summary")
        with Horizontal(id="buttons"):
            home = Button("Home (enter)", id="home")
            home.can_focus = False
            yield home
        yield Footer(compact=True)

    def on_mount(self) -> None:
        summed = SessionSummary(self._config).execute(self._session_id)
        if summed.is_err:
            self.notify(str(summed.unwrap_err()), severity="error")
            return
        counts = summed.unwrap()
        noun = "card" if counts.reviewed == 1 else "cards"
        self.query_one("#summary", Static).update(
            Text(
                f"\n{counts.reviewed} {noun} reviewed\n{counts.correct} answered correctly",
                justify="center",
            )
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.action_home()

    def action_home(self) -> None:
        self.app.pop_screen()
