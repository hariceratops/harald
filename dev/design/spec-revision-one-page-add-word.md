# Design: Add word on one page

Spec: `dev/specs/spec-revision-one-page-add-word.md`, frozen (9026f46).
Issues: `dev/issues/043` (Add word on one page), `044` (tenses on the page),
`045` (usage section and live pairing, wizard removed) and `046` (the page at
40x12).

This design amends `dev/design/harald-v1.md` and supersedes part of
`dev/design/spec-revision-reflexive-transitive-picks.md` (the usage-first
design). It doesn't rewrite either; §2 lists every part it supersedes. Line
numbers refer to `harald-v1.md` as it is on `main`, which is identical on this
branch.

**The user's guidance, which this design follows:**
- Harald is before v1.0, so nothing is designed for cards already in
  `learning.db`.
- The earlier briefs are read as the spec says. "Confirm" and "the confirm
  step" mean the status area. "Going Back to the usage step and changing it"
  means unticking a usage. This applies to
  `spec-revision-reflexive-transitive-picks.md` and
  `dev/inbox/spec-revision-single-conjugation-card.md`.
- Open Question 2 (where the status sits) is settled in §7. Open Question 1
  (moving through a long page on the phone) stays open for the user (§14).
- Where the spec is silent, the simplest option is taken and listed in §14,
  where each one can be vetoed.

**Verified, not assumed** (2026-12-26, against this branch and the installed
textual 8.2.8). Each finding comes from the source in `.venv` or from a probe:
a scratch screen pushed on `HaraldApp`, so `harald.tcss` and the `-short` and
`-narrow` breakpoints applied.
1. **`OptionList` keeps its highlight visible only inside itself.**
   `scroll_to_highlight` calls `self.scroll_to_region(...)`, and
   `Widget.scroll_to_region` moves only the widget it is called on. A list that
   doesn't scroll, inside a `VerticalScroll`, therefore leaves the highlighted
   row off screen. Probe: `end` on a 47-row list in a 10-row body left the body
   at scroll 0. This is §12.6's "scroll-into-view bug", and it is real.
2. **A `height: auto` list still scrolls inside its container.**
   - `OptionList.DEFAULT_CSS` sets `max-height: 100%`. Probe: the list stopped
     at 10 rows and scrolled itself (its own `max_scroll_y` was 37) inside the
     scrolling body. That is §12.6's nested scrolling.
   - TCSS rejects `max-height: none` and `auto`, and `initial` restores the
     100% cap. Only a number lifts it. Probe: `max-height: 999` gave a 47-row
     list with its own `max_scroll_y` 0.
3. **Page keys break on a list that doesn't scroll.** `OptionList._move_page`
   steps by the list's own height. Probe: `pgdn` jumped to the last row, and
   `pgup` from the last row set `highlighted = None`.
4. **A screen binding with `priority=True` wins over the focused list's
   binding.** Probe: `pgdn` and `pgup` reached the screen's action.
5. **Focusing can jump the page.**
   - `Screen.set_focus(widget)` defaults to `scroll_visible=True`. After a
     refresh, it calls `scroll_to_center(widget, origin_visible=True)` when the
     screen can't show the whole widget. Probe: blurring the list and calling
     `.focus()` scrolled the body back to 0, and the highlighted row left the
     screen.
   - These don't scroll: `.focus()` on the already-focused list, and popping a
     modal over it (probe).
   - A mouse-down focuses with `scroll_visible=False` (`screen.py` source).
6. **A resize can lose the row.** Going from 40x30 to 40x12 (the keyboard
   coming up) left the highlighted row off screen until it was followed again
   (probe).
7. **A wheel over a list that can't scroll reaches the page.**
   `_on_mouse_scroll_down` stops the event only if the widget scrolled. Probe:
   three wheel-downs over the list scrolled the body 6 rows, and the highlight
   stayed where it was.
8. **A region taller than the window keeps its top in view.**
   `Region.get_scroll_to_visible` crops the region to the window's size from
   its top. Probe: scrolling to "last row plus everything below it" at 40x12
   put the last row at the top, with 9 status rows under it.
9. **Keys and taps skip disabled rows.**
   - Cursor keys wrap from the last row to the first (`find_next_enabled`,
     `wrap=True`) and skip disabled rows.
   - A click on a disabled row does nothing (`OptionList._on_click`).
10. **`SelectionList` messages.**
    - `SelectionToggled` is posted only for explicit toggles: keys, taps and
      `toggle()`.
    - `SelectedChanged` is posted on every `_select`, including each row a
      rebuild ticks through `initial_state`.
    - `clear_options()` clears the ticks without a message, and sets
      `highlighted = None`.
11. **Measured layout** with the app's CSS. `#buttons` is docked at the bottom
    with `margin-bottom: 1`, which puts it above the docked footer.
    - 40x12 (`-short`): no header, a body of 10 rows, compact buttons on 1 row,
      and the footer.
    - 40x30 and 100x30: header 1, body 25, buttons 3, footer 1.
    - A row at 40 columns has 32 cells of text while the body scrolls: the
      scrollbar takes 2, the body's padding 2 and the checkbox gutter 4. It has
      34 when the body doesn't scroll.
12. **Measured status heights at 40 columns.** The test is the `freuen`
    criterion with today's Confirm text, run through the current wizard.
    - On the test verb, Confirm is 10 lines: its Stammformen refusal wraps to
      two.
    - On the real lexicon it is 8 lines plus `Refused` / `none`.
13. **Measured planner cost** on the desktop (Ryzen 7 7730U). The verb was
    synthetic: 15 English senses, 10 German definitions, 14 tenses with every
    slot filled, and `learning.db` in a temporary directory.
    - `PlanWordCards.execute` with every pick: median 7.2 ms, max 11 ms.
    - With dedupe dropping all 42 cards: median 8.3 ms.
    - `plan_word_cards` alone: 0.11 ms. About 98% of a recompute is opening
      `learning.db` (engine, revision check, dispose).
    - The marks at open (26 planner calls) took 202 ms.
14. **Layering.** `tests/unit/test_layering.py` still forbids `harald.learning`
    in `tui/`. The TUI reads a `CardPlan` only as the object `PlanWordCards`
    returns, and never names its type.
15. **Fixture words.**
    - `das Band` (entry 0) has 1 English sense and 4 German blocks. `[2]`
      appears only under der Band.
    - `anrufen` has 1 English sense, no German block and 25 conjugation slots.
    - `Fernweh` is German-only.
    - No fixture verb carries a usage label, so the pilots push
      `labelled_verb` headwords, as `tests/tui/test_usages.py` already does.
16. **No `dev/bench/` harness exists.** `harald-v1.md` §14.9 designs one, but
    it isn't built. Timing is therefore recorded here and on the phone (046),
    not in a benchmark.
17. **`static_lines` cuts a line that the Static wraps.** The refusal line came
    back cut at 36 cells. Pilots that assert on wrapped status text read
    `str(query_one("#summary", Static).content)`, as the tense-step pilot
    already does for its title.
18. **`#status` carries an unused TCSS rule** (`padding: 1 1 0 1`) that no
    screen composes. The page's status therefore keeps the id `#summary`,
    which has no rule.

---

## 1. Decisions at a glance

| # | Decision | Where |
|---|---|---|
| P1 | **One list, one scroll.** A single `SelectionList#rows` holds every section's heading and rows. Its height cap is lifted (`max-height: 999`), so it never scrolls itself. It sits with the status `Static#summary` inside the screen's one `VerticalScroll#body` | §4 |
| P2 | **Tagged row values:** `("usage", u)`, `("en", i)`, `("de", e, i)`, `("tense", stem)`, and `("label", n)` for every disabled row. Rows of one sense share one value, so they tick together | §4 |
| P3 | **Follow.** After every highlight change, toggle, rebuild and resize, `#body` scrolls to the highlighted row. The scroll also takes in the heading rows directly above that row and, on the last enabled row, everything below it, which is the status | §5 |
| P4 | **`pgup` / `pgdn`** are screen priority bindings that move the highlight by `#body`'s height | §5 |
| P5 | **Focus.** The list is the only focusable widget, and it is focused once, on mount | §5 |
| P6 | **Live status.** The status is today's Confirm text, without "b goes back". `_recompute()` builds it through `PlanWordCards` on every toggle and note change, synchronously, on the event loop | §6 |
| P7 | **The status sits in the scroll, after the last section**, at every height. `Create N cards` and `Cancel` are docked above the footer | §7 |
| P8 | **Sections exist by structure.** A section the ticked usages leave empty says so. With no usage ticked, the English and German sections list nothing | §4, §8 |
| P9 | **Unticking a usage** drops at once every pick and note whose sense is no longer listed. The usage toggle handler is the one place this happens | §8 |
| P10 | **Create gate.** Create needs at least one new card and no usage lacking its partner. Otherwise the button is disabled and `c` is hidden | §6 |
| P11 | **Migration.** The wizard is renamed `AddWordWizard`, and the page takes the name `AddWordScreen`. `EntryScreen._push_add_word` routes between them. 045 routes every headword to the page and deletes the wizard | §9 |
| P12 | **No change** to `learning/`, `use_cases/`, the schema or the fixtures. `harald.tcss` gains the page's rules and, in 045, loses the wizard's | §10 |

---

## 2. What this supersedes

**In `dev/design/harald-v1.md`:**

| Section | Lines | Superseded by |
|---|---|---|
| §7.3, the `CreateWordCards` bullet | 1786–1790 | Refusals are shown in the live status, recomputed on every tick, not "before the user confirms". `execute(plan, now)` takes no `deck_ids`, as built (§7.9) |
| §7.14, Add word: the `h` bullet, the notes bullet and the footer bullet | 3112–3130 | `h` works on an English or German sense row, not per step. An unticked sense keeps its note until unticking a usage unlists it (§8). Footer: `h Note  c Create  esc Cancel` (§4) |
| §12 screen table, Add word row | 3977 | "One scrolling page. Headed sections in one `SelectionList`: usage (some verbs), English senses, German definitions, tenses (verbs). After the last section, the status: cards by type and total, refusals, usages lacking a partner, recomputed on every tick. `Cancel` and `Create N cards` docked. `h` adds a note to a sense (§7.14)" |
| §12.1, global keys, "cancels the Add-word wizard" | 4013–4015 | "cancels Add word" |
| §12.2, navigation map: the Add word branch and the `n / b` legend | 4042–4049, 4062–4064 | Add word is one page: `space` ticks, `c` creates, `esc` cancels |
| §12.3, Pick entry: "German-edition-only headwords go straight to wizard step 2" | 4245 | They open the page without an English section |
| §12.3, the wizard's notes and its three frames | 4255–4355 | §4 and §7. The "Add which entry?" modal (4247–4253) stays |
| §12.4, the Add word row and its 80x12 frames of steps 1 and 3 | 4901, 4941–4973 | "One scroll gives the list the whole body: 10 rows at 40x12. Compact `Cancel` and `Create N cards` sit above the footer. The status follows the last section." Frames in §4 and §8 |
| §12.5, "buttons appear only in the Add-word wizard (Back/Next/Create)" | 5032 | "on the Add word page (Cancel, Create)" |
| §12.6, decision row "Add word as a three-step wizard" | 5094 | §3 |
| §12.8, the Add word wizard row and its frames: steps 1–3, the note frame, and the 40x12 steps 1 and 3 | 5141, 5326–5407, 5415–5440, 6134–6164 | "Add word page \| yes \| one scroll, headed sections; rows end in `…` after 32 cells; Cancel and Create `1fr` each". Frames in §4 and §8. The note box frames (5442–5473) stay |
| §15 table | 7527– | Gains rows for 043–046 (§15) |

**In `dev/design/spec-revision-reflexive-transitive-picks.md`:**

| Part | Superseded by |
|---|---|
| U2, the usage step, and §4's step list, step title, nothing-ticked toast and footer | The usage section comes first on the page. There is no Next and no toast. With no usage ticked, the sense sections list nothing (§8) |
| U4, grouped pickers | The English and German sections, grouped the same way (§8) |
| U6, an empty picker that Next moves past | The section says so. There is nothing to move past |
| U7, Confirm's `Lacks a partner (b goes back)` | The status's `Lacks a partner`, recomputed live. The gate is unchanged (§6, §8) |
| U8 and §6, the drop when leaving the usage step | The drop when a usage is unticked (§8) |
| §4, `action_first()` on every picker step | Once, on mount |
| §12 readings 1, 4 and 7 | 1: the section says so. 4: with none ticked, nothing is listed. 7: new wording (§14). Reading 8 (a blocked Create hides `c`) holds |

**Unchanged and still in force:**
- The planner and its use cases: `PlanWordCards`, `plan_word_cards` and
  `CreateWordCards` (§7.3).
- How picks behave:
  - dedupe and `(has cards)`;
  - one pick per sense (U5);
  - unlabelled senses listed under every ticked usage (U3);
  - pairing blocks Create, and is not enforced below the TUI.
- The modals: `NoteScreen` with D34, and `PickEntryScreen`.
- The usage rules as pure module-level functions (U9). §8 changes one case.
- Add word's one transaction (§14.1).
- `content["reflexive"]`, and the Stammformen card on any sense pick.

---

## 3. §12.6's reasons, answered

The 2026-10 design rejected one scrolling form for four reasons. The probes
show the first three are real Textual behaviour (Verified 1–6), so each answer
names the mechanism that removes it.

1. **"Two scrollable `SelectionList`s plus a deck list in one scroll container
   means nested scrolling."**
   - There is one `SelectionList`, and no deck list (spec non-goal).
   - The list's `max-height: 100%` default is lifted, so it never scrolls
     itself (Verified 2). The screen's one `VerticalScroll#body` scrolls it and
     the status together.
   - Pilots assert that the list's own `max_scroll_y` is 0 at every size.
2. **"Focus jumps."**
   - The list is the only widget that can take focus:
     - the buttons are `can_focus = False`, as in every screen;
     - `#body` is `can_focus = False`, so tapping the status can't take focus
       from the list.
   - Up and down move the highlight across sections inside one widget. Focus
     never moves between widgets.
   - Focus is set once, on mount. Textual's own focus-scroll would otherwise
     scroll the list's top into view (Verified 5). Modals return focus without
     scrolling.
3. **"Scroll-into-view bugs."**
   - The bug exists: `OptionList` scrolls only itself (Verified 1), and its
     page keys step by the whole list (Verified 3).
   - The answer is two small seams, each with a pilot after every key path at
     `SIZES`:
     - `_follow()` scrolls `#body` to the highlighted row after every
       highlight change, toggle, rebuild and resize (Verified 6);
     - `pgup` and `pgdn` move the highlight by `#body`'s height (§5).
4. **"At 12 rows no list would get more than about 4 rows."**
   - The one list gets the whole body: 10 rows at 40x12 (Verified 11).
   - The wizard left its list about 5, after the step title, the hint line and
     the border.
   - Section headings cost one row each, and scroll away.

The remaining two points of the row still hold:
- **The editions stay apart.** A heading per section keeps them distinct, and
  the numbering differs: `1.` for English, `[1]` for German.
- **Nothing is written before Create,** so `esc` and Cancel cost nothing.

**The revised row** for §12.6:

| Decision | Rationale | Rejected |
|---|---|---|
| Add word as **one scrolling page** with a heading per section (revised 2026-12-26, `spec-revision-one-page-add-word`) | One `SelectionList` holds every section's rows and doesn't scroll itself (its `max-height: 100%` default is lifted). It sits inside the screen's one `VerticalScroll`, so nothing scrolls inside anything. It is the only focusable widget and is focused once, so focus never moves between widgets. Keys move the highlight across sections. `OptionList` scrolls only itself, so `_follow` scrolls the page to the highlighted row after every move, toggle and resize, and the page keys step by the page's height. At 12 rows the list gets the whole body (10 rows), more than the wizard's step lines left it. Headings keep the editions apart (`1.` English, `[1]` German). The status follows the last section, and Create with its count is docked. Nothing is written before Create, so `esc` costs nothing | the three-step wizard (paging forward to see what an add makes, and back to change it); a list per section; the status pinned beside Create; tabs per picker; one focusable checkbox per row |

---

## 4. The page (043; 044 and 045 add sections)

**Composition** (`tui/addword.py`, class `AddWordScreen`):

```
Header(icon="")
VerticalScroll#body          can_focus = False; the shared #body rule: height 1fr, padding 0 1
    SelectionList#rows       every heading and row of every section
    Static#summary           the status (§6)
Horizontal#buttons           docked bottom, as today
    Button#cancel "Cancel"           can_focus = False
    Button#create "Create N cards"   can_focus = False
Footer(compact=True)
```

- **Header.** `TITLE = "Add word"` and `sub_title = entry_label(...)`, as
  today. It is hidden under `-short`.
- **`#body`** follows the pattern of Entry, Study and Summary
  (`VerticalScroll(id="body")`), so the shared `#body` rule supplies the
  height and the padding.
- **`harald.tcss` gains:**

  ```css
  #rows {
      height: auto;
      /* OptionList caps itself at 100%, which would make it scroll inside #body */
      max-height: 999;
      border: none;
      padding: 0;
  }
  ```

  It also adds `#cancel` and `#create` to the `Screen.-narrow #buttons …`
  `1fr` rule. The existing `-short` rule already makes the buttons compact.
- **Buttons.** `#cancel` calls `action_cancel`, and `#create` calls
  `action_create` through `on_button_pressed`. The label is always `Create N
  cards`, including today's `Create 1 cards`.

**Sections**, in this order. Each one exists by structure, as the wizard's
steps did:

| Section | Exists when | Heading row (bold) | Issue |
|---|---|---|---|
| Usage | `offered_usages(headword, entry_index)` is non-empty | `Usage (lists only these)` | 045 |
| English senses | the chosen entry has senses | `English senses (de->en, en->de)` | 043 |
| German definitions | `headword.german` is non-empty | `German definitions (de->de)` | 043 |
| Tenses | `headword.pos == "verb"` | `Tenses (all in one card)` | 044 |

- Headings are at most 31 cells, inside the 32 a row has while the body
  scrolls. They render as `Content.styled(text, "bold")`.
- Every heading is a disabled row and carries the dim checkbox gutter that the
  German entry labels already have. That is why the frames below indent them.

**Rows and their values.** Every `Selection` value is a tuple whose first item
is its kind:

| Row | Prompt (formats unchanged from today) | Value |
|---|---|---|
| usage | `transitive` | `("usage", "transitive")` |
| English sense | `1. [reflexive] gloss`, then `  (has cards)` or `  + note` | `("en", i)` |
| German definition | `[1] [labels] definition`, then the same marks | `("de", e, i)` |
| tense | `Präsens`, then `  (has cards)` | `("tense", "ind.pres")` |
| section heading, usage group heading, German entry label, German heading line, `nothing listed` lines | as today | `("label", n)`, where `n` is the row's index, disabled |

- **Why tagged values** (§13.7). One list now holds what were separate steps.
  `SelectionList` keys ticks by value (Verified in the usage-first design).
  - The wizard's group heading `-- reflexive` carried the value `"reflexive"`.
    In one list, it would be drawn ticked whenever the usage row `reflexive`
    is ticked.
  - A usage and a tense stem are both `str`, so `isinstance` can't tell them
    apart.
  - Disabled rows get a value no pick ever has.
- **The planner's input is unchanged.** `_picks()` reads the list's
  `selected`, in its order, as `_capture` did:

  ```python
  def _picks(self) -> tuple[list[str], list[int], list[tuple[int, int]], list[str]]:
      """Ticked usages (USAGES order), English and German positions, tense stems."""
  ```

**Keys and footer:**

```python
BINDINGS = [
    Binding("h", "note", "Note"),
    Binding("c", "create", "Create"),
    Binding("escape", "cancel", "Cancel"),
    # the list doesn't scroll itself, so its own page keys would step by its whole height
    Binding("pagedown", "page(1)", show=False, priority=True),
    Binding("pageup", "page(-1)", show=False, priority=True),
]
```

- **From `SelectionList` and `OptionList`, unchanged:**
  - `space`, `enter` and a tap tick or untick the highlighted row;
  - `up` and `down` skip disabled rows and wrap;
  - `home` and `end` go to the first and last enabled rows.
- **`check_action`:**
  - `note` is allowed when the highlighted row is an English or German sense.
    The `SelectionHighlighted` handler calls `refresh_bindings()`, so the
    footer reads `h Note` only on those rows, as it read only on the picker
    steps before.
  - `create` is allowed when `self._new_count > 0 and not self._unpaired`.
- **Footer:**
  - on a sense row, with something to create: `h Note  c Create  esc Cancel`,
    28 cells;
  - on a usage or tense row: `c Create  esc Cancel`;
  - with nothing to create or a usage unpaired: `c` is hidden.
- **Removed:** `n`, `b`, the per-step title and its hint line (spec).

**`das Band` at 40x30** (043). These are the fixture's rows, with English 1 and
der Band [2] ticked. The frames are illustrative; the pilots measure.

```
=============== Add word ===============
     English senses (de->en, en->de)
 [X] 1. ribbon, tape
     German definitions (de->de)
     das Band
 [ ] [1] dasjenige, was verbindet oder…
     Plural »Bänder«:
 [ ] [1a] [colloquial] schmales Stück…
     das Band
 [ ] [1] [poetic] Fessel Kette
     der Band
 [ ] [1] gebundene Buchausgabe
 [X] [2] Teil eines mehrbändigen Werks
     die Band
 [ ] [1] Gruppe von Musikern
 Cards to create: 3
   1 x German -> English
   1 x English -> German
   1 x German -> German







+-----------------+ +------------------+
|     Cancel      | |  Create 3 cards  |
+-----------------+ +------------------+
h Note  c Create  esc Cancel
```

**The same page at 40x12** (`-short`), opened. Rows end in `…` after 32 cells
because the body scrolls:

```
     English senses (de->en, en->de)
 [ ] 1. ribbon, tape
     German definitions (de->de)
     das Band
 [ ] [1] dasjenige, was verbindet o…
     Plural »Bänder«:
 [ ] [1a] [colloquial] schmales St…
     das Band
 [ ] [1] [poetic] Fessel Kette
     der Band
        Cancel         Create 0 cards
h Note  esc Cancel
```

---

## 5. Scrolling and focus (043)

**`_follow()`** is the one place `#body` is scrolled on the user's behalf:

```python
def _follow(self) -> None:
    """Scroll #body to the highlighted row, with the headings right above it, and,
    on the last enabled row, everything below it."""
```

- **Region.** The rows from `top` to `bottom` in `#body`'s content, where:
  - `y = rows.virtual_region.y + rows.highlighted`, one line per option,
    which is `SelectionList.render_line`'s own assumption under `nowrap`;
  - `top` is the first row of the run of disabled rows directly above the
    highlighted row. Arriving at a section's first row, by `home` or `up`,
    therefore shows its heading. That run is at most 4 rows (section heading,
    usage group heading, German entry label, German heading line), against a
    body of at least 10 rows at the 12-row floor.
  - `bottom` is `y + 1`. For the last enabled row it is the end of `#body`'s
    content, so the status comes with it. This is the keyboard's way to the
    status: `end`, or `down` to the last row.
- **Call.** `body.scroll_to_region(Region(0, top, body.size.width, bottom -
  top), animate=False, immediate=True)`. A region taller than the body keeps
  its top in view (Verified 8), so the highlighted row stays visible even when
  the status doesn't fit.
- **When.** It is called through `call_after_refresh`, because a rebuild
  changes the content height first. The callers are:
  - `on_selection_list_selection_highlighted`;
  - `on_selection_list_selection_toggled`, so that `space` on a row the user
    swiped away brings it back;
  - `on_resize`, the `StudyScreen` pattern (Verified 6).
  - A rebuild restores the highlight, which posts `SelectionHighlighted`.
- **Nothing highlighted** (every row disabled): it returns.

**`action_page(direction)`** stands in for `OptionList`'s page keys:
- The target row is `rows.highlighted + direction * body.scrollable_content_region.height`,
  clamped between the first and last enabled rows.
- From there it searches in `direction` for an enabled row and highlights it.
- The highlight never becomes `None` (Verified 3), and `_follow` scrolls to it.

**Focus:**
- `on_mount` calls `rows.focus()` once. That is safe there, because the body
  is at scroll 0.
- Nothing calls `focus()` again. The list is the only focusable widget, so
  it keeps focus, and a popped `NoteScreen` returns it without scrolling
  (Verified 5).
- If a later change needs to move focus programmatically, it uses
  `set_focus(rows, scroll_visible=False)`.

**Swipes** scroll `#body` (Verified 7) and leave the highlight where it is. "The
focused row is always visible" is read as: after every key, and after every
tap, which highlights the row tapped. A swipe is reading, so it may move the
highlighted row out of sight, as swiping the wizard's list does today. The next
key brings it back.

---

## 6. The live status (043; 044 and 045 add to its inputs)

**Content.** These are today's `_show_confirm` lines, with these changes:
- the total goes in the first line;
- "(b goes back)" is gone;
- the nothing-ticked hint is rewritten;
- `Refused` shows only when something is refused.

```
Cards to create: 4                       always; the total
  1 x German -> English                  per card type, as today
  1 x English -> German
  1 x German -> German
  1 x Stammformen
  nothing new                            picks made, no new card (replaces the type lines)
Nothing ticked: space ticks a row        no sense and no tense ticked
Already have: 1                          when dedupe dropped picked cards, as today
Lacks a partner                          045, when unpaired_usages(...) is non-empty
  transitive - English only
  reflexive - German only
Refused                                  044, only when plan.refusals is non-empty
  Conjugation - missing: Präsens (ich,
  du, wir, ihr)
```

- At most 33 cells unwrapped (`Nothing ticked: space ticks a row`), inside the
  36 the status has at 40 columns. Longer refusals wrap, because a `Static`
  wraps.

**Recompute** (`_recompute()`, on the screen):
1. `usages, en, de, tenses = self._picks()`.
2. `self._unpaired = unpaired_usages(self._headword, self._entry_index,
   usages, en, de)`. It is computed before planning, as today, so it is set
   even when the plan fails.
3. `PlanWordCards(self._config).execute(headword, entry_index, en, de,
   tenses, self._en_notes, self._de_notes)`, the same call and the same
   `CardPlan` that Confirm renders today.
4. The status text, `self._new_count`, `#create`'s label and `disabled`
   (`self._new_count == 0 or bool(self._unpaired)`), then
   `refresh_bindings()`.

**Where the planner is called.**
- The screen calls the `PlanWordCards` use case (`use_cases/cards.py`), as the
  wizard does. `use_cases/cards.py` calls `learning.content` and
  `learning.cards`.
- The TUI imports nothing from `harald.learning` (Verified 14).
- No `CardPlan` is kept on the screen. Annotating one would need its type,
  which would mean an import across the layering rule or a new re-export.

**When it runs:**
- on mount;
- on every `SelectionToggled` (after the drop and rebuild for a usage row,
  §8);
- after a note is stored or cleared.
- **Not on `SelectedChanged`.** A rebuild posts one per re-ticked row
  (Verified 10), which would plan once per row.

**Create** re-plans from the same picks and runs `CreateWordCards` in one
transaction, as `action_create` does today. That gives a fresh dedupe at the
moment of writing, and the screen holds no plan.

**Timing.**
- A recompute costs about 7–8 ms on the desktop, even on the worst verb
  (Verified 13).
- §14.9 takes the phone as about 4x the desktop, so about 30 ms per tick. That
  is under the 50 ms phone target that §14.9 gives `warm.grade` and far under
  its 300 ms "keypress feels broken" line.
- It therefore runs synchronously in the handler, with no worker and no
  debounce (§13.3). 046's phone check confirms it by feel.
- If ticking lags on the phone, the fallback is §13.8's "plan against a
  snapshot".

**Failures** (§13.2):
- a failed recompute puts the error text in the status, sets the count to 0
  and disables Create, as Confirm does today;
- a failure at Create shows a toast, and the page stays.

---

## 7. Where the status sits (Open Question 2, settled)

**Decision: in the scroll, after the last section, at every height.** Only
`Cancel` and `Create N cards` are pinned, docked above the footer. The count on
Create is what the spec needs at every scroll position.

**Measured at 40x12** (Verified 11, 12). The body has 10 rows: no header,
compact buttons on 1 row, the footer on 1.

| Spec criterion | Status lines at 40 columns | Rows left for the list if the status is pinned |
|---|---|---|
| `das Band`, English 1 and German [2] | 4 | 6 |
| `anrufen`, Präsens and Perfekt | 2 | 8 |
| `freuen`, transitive and reflexive unpaired (real lexicon) | 8 | 2 |
| `freuen` on the test verb (Stammformen refused) | 10 | 0 |

- Pinned, the status fails the spec's own `freuen` criterion at 40x12: the
  rows to untick have no room.
- In the scroll, the list keeps all 10 rows. `end` shows the last row and the
  status below it: at 40x12, the probe gave the last row plus 9 status rows.

**Pinned at normal height and in the scroll under `-short`** was the
alternative. `#summary` is inside `#body`, so it would only take a `dock:
bottom` rule under `-normal`. It fails between 16 and 20 rows:
- `-normal` starts at 16 rows. There the body is 11 rows: 16, less the header
  (1), the buttons (3) and the footer (1).
- An 8–10 line status would leave the list 1–3 rows. The phone with the
  keyboard up is estimated at 18–22 rows (§12.8).
- A third breakpoint would be app-wide machinery for one screen.

**The cost.** While ticking near the top of a long page, the user sees the
count on Create change, but not the status's detail. Two things say why Create
is disabled:
- the button greys out and `c` leaves the footer;
- the status, one `end` away, names the reason.

§14 offers a one-row pinned summary as a veto.

**Frames at 40x12, `freuen`** (045). Transitive and reflexive are ticked,
English 1 is ticked under transitive and German [1] under reflexive, and
Create is disabled. At the top, the highlight is on English 1:

```
     Usage (lists only these)
 [X] transitive
 [X] reflexive
 [ ] impersonal
     English senses (de->en, en->de)
     -- transitive
 [X] 1. [impersonal, transitive] to …
     -- reflexive
 [ ] 2. [reflexive] to be glad, plea…
 [ ] 3. [reflexive] to look forward …
        Cancel         Create 4 cards
h Note  esc Cancel
```

After `end`:

```
 [ ] Konj. II Futur I
 [ ] Konj. II Futur II
 Cards to create: 4
   1 x German -> English
   1 x English -> German
   1 x German -> German
   1 x Stammformen
 Lacks a partner
   transitive - English only
   reflexive - German only
        Cancel         Create 4 cards
esc Cancel
```

---

## 8. Usage section, live pairing and the drop (045)

**The usage section** comes first when `offered_usages(...)` is non-empty, as
U2 decided:
- one row per offered usage, none ticked at open;
- the highlight starts on its first row.

**Grouping** is U4, unchanged, applied to the English and German sections:

| Ticked usages | Each sense section holds |
|---|---|
| no usage section (non-verbs, and verbs without two usages) | one ungrouped group: `listed_under(..., USAGES)`, exactly today's list |
| one or more | per ticked usage, in `USAGES` order: `-- {usage}`, or `-- {usage}: nothing listed`, then the rows listed under it (German entry labels and heading lines as today) |
| none (a usage section with nothing ticked) | one row: `-- no usage ticked` |

**`listed_under` with no usage lists nothing.**
- `_matches(labels, usages)` becomes `any(u in labels for u in usages) or
  (bool(usages) and not any(u in labels for u in USAGES))`. "An unlabelled
  sense is listed under every *ticked* usage", and with none ticked, under
  none.
- No caller passes an empty tuple today: the wizard required a usage before
  Next. The page does pass one, when the last usage is unticked, and the drop
  then has to clear every pick.
- It changes in `listed_under` so that its three callers still agree (U9's
  reason).
- The tenses section doesn't depend on usages.

**The drop**, in `on_selection_list_selection_toggled`, when the toggled value
is a usage:
1. `usages = ` the ticked usages; `en, de = listed_under(..., usages)`.
2. Every ticked `("en", i)` not in `en`, and every `("de", e, i)` not in `de`,
   is unticked with `rows.deselect(...)`. That posts `SelectedChanged`, which
   is ignored.
3. `_en_notes` and `_de_notes` keep only the senses in `en` and `de`. Notes go
   whether or not the sense was ticked, for the usage-first design's §6
   reason.
4. `_rebuild()`, then `_recompute()`.
- **Ticking a usage** runs the same steps. Adding a usage only widens the
  listing, so nothing is dropped, and one code path serves both.
- **It is not undoable,** as the spec chose ("Drop at once"). Re-ticking the
  usage lists the senses again, unticked and without notes.

**`_rebuild()`** rebuilds every row from the screen's state:
1. It reads `_picks()` and the highlighted index.
2. It calls `clear_options()`, then adds the sections with `initial_state`
   from the picks.
3. It restores `highlighted`. The usage section is first, so a usage row
   keeps its index across a rebuild. Notes change labels only, so a sense row
   keeps its index too.

It has three callers: mount, the usage toggle, and a stored note.

**Pairing** is `unpaired_usages`, unchanged, recomputed on every change (§6).
- The status lists each usage as `  {usage} - {edition} only`, under `Lacks a
  partner`.
- Create enables once every named usage has its partner, or has lost its
  picks.
- A ticked row marked `(has cards)` still counts as a pick.

**A sense under two ticked usages** has a row in each group, both carrying
`("en", i)`. One tick draws both, and `selected` yields the sense once (U5).

**`freuen` at 40x30, opened** (045):

```
=============== Add word ===============
     Usage (lists only these)
 [ ] transitive
 [ ] reflexive
 [ ] impersonal
     English senses (de->en, en->de)
     -- no usage ticked
     German definitions (de->de)
     -- no usage ticked
     Tenses (all in one card)
 [ ] Präsens
 [ ] Präteritum
 …
```

**`anrufen` at 40x30** (044), with Präsens and Perfekt ticked. There is no
German block in the fixture, and the highlight is on a tense row:

```
=============== Add word ===============
     English senses (de->en, en->de)
 [ ] 1. to call; to phone
     Tenses (all in one card)
 [X] Präsens
 [ ] Präteritum
 [X] Perfekt
 [ ] Plusquamperfekt
 …
 [ ] Konj. II Futur II
 Cards to create: 1
   1 x Conjugation
…
+-----------------+ +------------------+
|     Cancel      | |  Create 1 cards  |
+-----------------+ +------------------+
c Create  esc Cancel
```

---

## 9. Migration across 043–046

**Who opens what.** `EntryScreen` has three push sites: no entry, one entry,
and the modal's callback. They become one helper:

```python
def _push_add_word(self, entry_index: int | None) -> None:
```

`_picked_entry` keeps its `None` check, because there `None` means the modal
was cancelled, while `_push_add_word(None)` is a German-only headword.

| After | Pushes `AddWordScreen` (the page) | Pushes `AddWordWizard` | The helper's condition for the wizard |
|---|---|---|---|
| 043 | every headword that is not a verb | every verb | `self._headword.pos == "verb"` |
| 044 | non-verbs, and verbs with `offered_usages(...) == ()` (`anrufen`, `schlafen`) | verbs offered a usage step (`freuen`) | `bool(offered_usages(self._headword, entry_index))` |
| 045 | every headword | (deleted) | none: the helper pushes the page |

**Shared between the page and the wizard during 043–044.** Only what
`addword.py` already holds at module level, unchanged:
- `entry_label`, `PickEntryScreen`, `NoteScreen`;
- `_CARD_NAMES`, `_labelled`;
- `_matches`, `offered_usages`, `listed_under`, `unpaired_usages`;
- the `#buttons` TCSS rules.

**Not shared.** The page owns its own `_mark_existing`, `action_note`,
`action_create`, `_rebuild`, `_recompute` and `_follow`, written for the page.
The wizard keeps its own, frozen, until 045 deletes it. The duplicates are
`_mark_existing` and `action_create`, about 50 lines, and they live for two
slices. Extracting them would change code that 045 deletes (§13.8).

**The rename (043, first commit).** `AddWordScreen` becomes `AddWordWizard`,
mechanically:
- `addword.py` and `entry.py`;
- `tests/docs/checker.py`: the import, and `KEY_SCREENS["add-word"] =
  (AddWordWizard, (SelectionList,))`;
- the tests that push or check the wizard.

Nothing else changes, so the suite stays green. The page then takes the
established `*Screen` name.

**The guide's key table during 043–044** describes the wizard's keys:
- They are a superset of the page's: `space`, `h`, `c` and `esc` are on both,
  and `n` / `b` (verbs) only on the wizard.
- That is why `KEY_SCREENS` maps to the wizard until 045. The checker requires
  every visible binding of the mapped class to have a row, and every row to be
  handled by the class or its widgets.
- 043 adds `end` and `pgup` / `pgdn`. `SelectionList`'s own bindings
  (`OptionList`) handle them on both classes, so the checker passes.

**Deleted in 045:**
- the class `AddWordWizard`, and the module function `_heading`, which gives a
  heading row the usage string as its value;
- in `EntryScreen._push_add_word`, the condition;
- in `harald.tcss`, `#step`, `#picker` and `#confirm`, and `#back` and `#next`
  from the `-narrow` `1fr` rule. Only the wizard composed them;
- in the tests:
  - the wizard pilots in `tests/tui/test_add_word.py`, each replaced by a page
    pilot (§11);
  - `KEY_SCREENS["add-word"]` reverts to `(AddWordScreen, (SelectionList,))`;
- in `docs/user/study.md`, the `n` / `b` row and every mention of steps and
  of the confirm step.

**Unchanged by 045:** `listed_under` (beyond §8's empty case),
`offered_usages`, `unpaired_usages`, `NoteScreen` and `PickEntryScreen`.

**046** adds no production code unless its phone check asks for a follow-up
issue (§14).

---

## 10. Files and commits

| File | Change | Issue |
|---|---|---|
| `src/harald/tui/addword.py` | rename the wizard to `AddWordWizard` | 043 |
| `src/harald/tui/addword.py` | `AddWordScreen`, the page: composition, English and German sections, tagged values, `_picks`, `_rebuild`, `_recompute`, `_follow`, `action_page`, `on_resize`, the Create gate, `action_note`, `action_create`, `action_cancel` | 043 |
| `src/harald/tui/addword.py` | the tenses section, `("tense", stem)` picks, tense marks in `_mark_existing` | 044 |
| `src/harald/tui/addword.py` | `_matches`'s empty case; the usage section, grouping, the drop, pairing in the status; delete `AddWordWizard` and `_heading` | 045 |
| `src/harald/tui/entry.py` | `_push_add_word` with 043's condition | 043 |
| `src/harald/tui/entry.py` | the condition becomes `offered_usages(...)` | 044 |
| `src/harald/tui/entry.py` | the condition goes | 045 |
| `src/harald/tui/harald.tcss` | `#rows`; `#cancel` and `#create` in the `-narrow` rule | 043 |
| `src/harald/tui/harald.tcss` | remove `#step`, `#picker`, `#confirm`, `#back`, `#next` | 045 |
| `tests/tui/helpers.py` | `assert_highlight_visible(screen)` (§11) | 043 |
| `tests/tui/test_add_word.py` | page pilots replace wizard pilots, issue by issue (§11) | 043–046 |
| `tests/tui/test_usages.py` | `listed_under(..., ())` rule test | 045 |
| `tests/docs/checker.py` | `KEY_SCREENS` to `AddWordWizard` (043), back to `AddWordScreen` (045) | 043, 045 |
| `docs/user/study.md` | §12 | 043–045 |
| `dev/issues/046-…md` | the phone check, recorded by hand | 046 |

There is no change to `learning/`, `use_cases/`, the schema, the fixtures or
`docs/examples/`.

**Commits** (several per slice, each green):
- **043:**
  1. Rename the wizard to `AddWordWizard`.
  2. The page for words without verb options, together with the routing.
     This covers the sections, live status and Create gate, and the one
     scroll: `#rows` CSS, `_follow`, page keys, `on_resize`, the focus rule.
     It includes `assert_highlight_visible` and the pilots that replace the
     noun wizard pilots. The scroll lands with the page, because lifting the
     list's cap without the follow would leave the highlight off screen.
  3. Notes on the page: `h` on sense rows, `+ note`, the D34 refusal. The note
     pilots move here.
  4. The guide and the key table.
- **044:**
  1. The tenses section, and verbs without a usage step routed to the page,
     with pilots.
  2. The guide.
- **045:**
  1. `listed_under` lists nothing for no ticked usage, with its rule test.
  2. The usage section, grouping, the drop and live pairing, with pilots that
     push the page.
  3. Every headword routed to the page; the wizard, its CSS and its pilots
     deleted; `KEY_SCREENS` switched.
  4. The guide and the key table without `n` / `b`.
- **046:**
  1. The long-verb pilots.
  2. The phone check, recorded in the issue.

---

## 11. Tests

Rule tests stay synchronous with no pilot (`tests/tui/test_usages.py`). Pilots
run at `SIZES` (40x30, 40x12, 100x30) wherever layout matters, through
`_drive`.

**Helper** (`tests/tui/helpers.py`, 043):

```python
def assert_highlight_visible(screen: Screen[Any]) -> None:
    """The list doesn't scroll itself, and its highlighted row is inside #body's visible rows."""
```

- It asserts that `rows.max_scroll_y == 0` and that `highlighted is not None`.
- It computes the row's screen y as `body.region.y + rows.virtual_region.y +
  highlighted - round(body.scroll_y)`, the probe's formula, and asserts it is
  within `body.region`.
- `assert_focus_visible` doesn't fit here: the focused widget is the whole
  list.

The pilots also assert that `#create` stays visible: its region has an area,
its bottom is at or above the footer's top, and its label starts with
`Create `. Page pilots call `assert_inside(..., scrolls=True)` where the body
scrolls.

**043** (`tests/tui/test_add_word.py`). These replace the noun wizard pilots
1–4, 6–8 and 11–20:
- **The `das Band` criterion** [SIZES]:
  - From Entry, `a` opens `PickEntryScreen`, and `enter` opens
    `AddWordScreen`.
  - The prompts include both section headings and no `Tenses` or `Usage`
    heading.
  - Tick English 1 and der Band [2]. `#create` reads `Create 3 cards`, the
    status starts `Cards to create: 3` with the three type lines, and the
    screen is still `AddWordScreen`. No cards are written yet.
  - `c` writes 3 cards and returns to Entry.
- **`Hund`** [SIZES]: `space` gives `Create 2 cards` and both type lines,
  every status line fits the width, and `c` writes `meaning_de_en` and
  `meaning_en_de`.
- **Nothing ticked** [SIZES]:
  - The status shows `Nothing ticked: space ticks a row`, `#create` is
    disabled, `c` is not in the footer, and `c` writes nothing.
  - Tick, then untick: the page is back to this state.
- **Every tick and untick recomputes:** `Hund` goes 0, 2, 4, 2 as rows 1 and
  2 are ticked and row 1 unticked.
- **`Fernweh`** [SIZES]: only the German section; ticking gives `1 x German
  -> German` and no `missing`; `c` writes `meaning_de_de`.
- **`Hund`** has no Tenses section.
- **`(has cards)`:**
  - Add `Hund` 1, then reopen: row 1 reads `(has cards)` and row 2 doesn't.
  - Ticking row 1 gives `nothing new` and `Already have: 2`, Create disabled,
    and `c` writes nothing.
- **Notes** (pilots 12–19, without `n`):
  - The note box fits, at every size.
  - `enter` stores the note, ticks the row, adds `+ note` and keeps the
    highlight, and the status recomputes. `c` writes the notes.
  - A note on a German row.
  - `esc` leaves the row as it was, and an empty `enter` clears the note.
  - The word warning still keeps the note.
  - The 36-character cap.
  - A row that has cards refuses `h` with the toast.
- **Footer** [SIZES]:
  - On a sense row with nothing ticked: `h Note`, `esc Cancel`.
  - After a tick: `h Note`, `c Create`, `esc Cancel`.
  - The last key ends within 40 columns.
- **`esc` with picks and a note** leaves `learning.db` without cards (spec
  criterion).
- **One scroll** [SIZES], on `das Band`, which scrolls at 40x12:
  - `down` through every row, with `assert_highlight_visible` and the Create
    check after each key;
  - `end`: the last row is visible and `#summary`'s first line is on screen;
  - `home`: the first row and its heading are visible;
  - `pgdn` until the last row, then `pgup` until the first: the highlight is
    never `None` and always visible.
- **Resize:** at 40x30, `end`, then resize to 40x12. The highlight is still
  visible.
- **Routing:** `anrufen` from Entry still opens `AddWordWizard`, with
  `Step 1 of 3`.
- `tests/docs` passes with `KEY_SCREENS` on the wizard and the new rows.

**044:**
- **The `anrufen` criterion** [SIZES]:
  - The page has an English and a Tenses section, with 14 tense rows, none
    ticked.
  - Tick Präsens and Perfekt: `Create 1 cards`, `1 x Conjugation` with no
    `Already have`, still on the page.
  - `c` writes one card holding the `ind.pres` and `ind.perf` slots. This
    replaces the wizard's tense pilot.
- **Adding a tense later** (replaces the marks pilot):
  - After that add, reopen: Präsens and Perfekt read `(has cards)`.
  - Ticking Präsens alone gives `nothing new` and `Already have: 1`.
  - Ticking Präteritum too gives `1 x Conjugation`, and `c` leaves one card
    with pres, pret and perf.
- **Refusals in the status, updated on every tick.** These read
  `str(#summary.content)`, because the lines wrap:
  - A bare `anrufen` (empty conjugation), pushed directly: tick Präsens, and
    the status shows `Refused` and `Conjugation - missing: Präsens (all
    persons)`. Untick, and both are gone. Replaces the wizard's no-forms
    pilot.
  - `anrufen` with the `ind.pres` 1sg, 2sg, 1pl and 2pl slots removed:
    `Präsens (ich, du, wir, ihr)`.
  - `SCHLAFEN`, which has no principal parts: tick an English sense, and the
    status shows `Stammformen - missing: Präsens, Präteritum, Partizip II,
    auxiliary`.
- **Routing:**
  - `EntryScreen(config, SCHLAFEN)`, then `a`, opens the page with English,
    German and Tenses sections and no Usage section.
  - `EntryScreen(config, FREUEN)`, then `a`, opens `AddWordWizard`.
- **The tenses scroll** at 40x12: `end` reaches the last tense with the
  status, under `assert_highlight_visible`.

**045:**
- **Rule test** (`test_usages.py`): `listed_under(FREUEN, 0, ()) == ((), ())`.
  The existing tests are unchanged.
- **The `freuen` criterion** [SIZES], pushing `AddWordScreen(config, FREUEN,
  0)`:
  - At open: the usage rows are transitive, reflexive and impersonal, none
    ticked, and both sense sections read `-- no usage ticked`.
  - Tick transitive and reflexive. Put a note on English 1 with `h` (which
    ticks it), and tick German [1] under reflexive.
  - The status shows `Lacks a partner`, `  transitive - English only` and
    `  reflexive - German only`. `#create` is disabled, `c` is not in the
    footer, and `c` writes nothing.
  - Untick transitive: English 1 is no longer listed and not in `selected`,
    and the status names `reflexive - German only` only.
  - Re-tick transitive: English 1 is listed, unticked, without `+ note`.
- **Survivors** (`ANZIEHEN`): German [1] ticked with a note under reflexive.
  Tick transitive and untick reflexive, and [1] is still ticked with `+ note`.
- **Pairing resolved:** add English 2 under reflexive and German [3] under
  transitive. `Lacks a partner` is gone, Create is enabled, and `c` writes 2
  of each meaning card type.
- **The pairing exception** (`SCHAEMEN`, both usages ticked):
  - `-- reflexive: nothing listed` in English, and `-- transitive: nothing
    listed` in German;
  - no `Lacks a partner`, Create enabled.
- **One sense under two usages** (`WASCHEN`, intransitive and transitive):
  `space` on its first row ticks both rows, `selected` holds `("en", 0)`
  once, and the status shows one of each meaning card.
- **German-only verb** (`GERMAN_ONLY`): Usage, German and Tenses sections, no
  English section.
- **Routing:** `anrufen` and `EntryScreen(config, FREUEN)`, then `a`, both
  open `AddWordScreen`.
- **Deleted:** the wizard's usage pilots (`test_freuen_starts_with_a_usage_step`
  through `test_picks_that_still_match_survive_a_usage_change`), each one
  replaced above.
- `tests/docs`: `KEY_SCREENS` on the page, and the table without `n` / `b`.

**046:**
- **The long verb.** `labelled_verb` with 15 English senses (alternating
  `transitive` and `reflexive`), 10 German definitions (half labelled) and
  the 14 tenses. It is pushed directly, at SIZES:
  - Tick both usages, then `down` from the first row through the last
    English row (the longest section) to the last tense.
  - After every key: `assert_highlight_visible`, and `Create N cards`
    visible.
  - `end` shows the status. `pgdn` reaches the last row and `pgup` the
    first.
- **Recompute without a visible delay,** at 40x12 on the long verb: ten
  times, `space` then a single `pause()`. Each time the status's first line
  equals the expected total. The recompute is synchronous, so no extra wait
  is needed.
- No wall-clock assertion. Timing on CI runners is noise, and the phone check
  measures the thing that matters.

---

## 12. User guide (`docs/user/study.md`, Add a word)

Each issue changes the guide in its own PR. There are no console blocks.
Examples stay within the sample lexicon's words.

- **043:**
  - Replace the opening bullets with: "Add word is one page, with a heading
    per section: English senses, then German definitions. A section with
    nothing to offer is left out."
  - Keep the bullets on what each pick gives.
  - Then: "`space`, `enter` or a tap ticks a row. The Create button counts
    the cards as you tick. The status after the last section lists them by
    type, and Create stays off while nothing is ticked. `end` goes to the last
    row and shows the status, and `pgup` / `pgdn` move a screen. Nothing is
    written until you create, so `esc` costs nothing."
  - Prefix the verb paragraphs with "Verbs still add in steps for now: `n`
    goes on and `b` back." They otherwise stay as they are.
  - Key table rows:
    - `space` / `enter` tick or untick a row;
    - `h` add a note to the row;
    - `c` create the cards;
    - `end` last row and the status;
    - `pgup` / `pgdn` a screen up or down;
    - `n` / `b` next / back (verbs);
    - `esc` cancel.
- **044:**
  - "Verbs also get a **Stammformen** card and a Tenses section (none ticked).
    All ticked tenses go into one **conjugation** card."
  - The notes under the key table: "the confirm step names" becomes "the
    status names", for the missing principal parts and for the persons and
    tenses left out.
  - "Verbs with usage labels still add in steps."
- **045:**
  - The usage paragraphs, rewritten for the page:
    - "A verb whose senses are labelled with two or more usages (transitive,
      intransitive, reflexive, impersonal) starts with a Usage section. Tick
      one or more. The English and German sections then list only the senses
      of the ticked usages, under a heading for each. With none ticked they
      list nothing."
    - "A sense without a usage label is listed under every ticked usage. A
      sense listed twice is ticked in both places and gives its cards once. A
      usage with nothing in a section says so."
    - "For each ticked usage, English senses need a German definition of the
      same usage, and the other way round, unless the other section lists
      nothing under it. The status names a usage that lacks its partner, and
      Create waits until it has one or its picks are gone."
    - "Unticking a usage at once unticks the senses no longer listed and
      drops their notes."
  - Every mention of steps and of the confirm step goes, and so does the
    `n` / `b` row.
- **046:** nothing, unless the phone check leads to a follow-up issue.

---

## 13. Decisions by category

### 13.1 State and data lifecycle
- **Nothing is written before Create** (unchanged).
  - Create is one `CreateWordCards` transaction: all of the cards or none.
  - `esc` and Cancel discard the screen and its state (spec criterion).
- **The ticks are owned by the list.**
  - `SelectionList.selected` is the single source of picks. There are no
    `_en_picked` copies to drift, which removes the wizard's `_capture` step.
  - The screen owns the notes and the marks (fixed at mount).
  - `_new_count` and `_unpaired` are derived, recomputed after every change
    and never stored beyond the screen.
- **Invariant (045):** after any usage toggle, every pick and note belongs to
  a sense listed under a ticked usage.
  - It is established at one point, the usage toggle handler, before the
    rebuild and the recompute.
  - Unticking is not reversible, by the spec's choice.
- **A rebuild is one handler's work.**
  - It reads the selection, clears the list, adds the rows and restores the
    highlight. Textual handles one message at a time, so nothing interleaves.
  - The `SelectedChanged` messages it posts are not handled.
- **The status and Create plan from the same picks.** Create re-plans (fresh
  dedupe, as today) rather than reusing the status's plan:
  - nothing on the page can change the picks between the last recompute and
    Create;
  - holding the plan would need the `CardPlan` type in the TUI.
- **Audit:** cards are audited at Create exactly as today. The ticked usages
  are never stored (usage-first design §11.1).

### 13.2 Error propagation
- **No new failure path.**
  - At mount, a failed `PlanWordCards` shows a toast and pops the screen, as
    today.
  - A failed recompute puts the error text in the status, sets the count to 0
    and disables Create. That is today's Confirm behaviour, now live.
  - At Create, a failure shows a toast and the page stays, as today.
- **The TUI sees only `Result` and `str(err)`.** `LearningDbError` stays below
  `use_cases/`, the layering is unchanged, and the AGENTS.md broad-catch seams
  are untouched.
- **States the user sees are not errors.** Nothing ticked, nothing listed, no
  usage ticked and lacking a partner are status or row text, not `Result`s.
- **The scrolling code has no failure path.** `_follow` and `action_page`
  return when nothing is highlighted. They act on the geometry Textual
  reports.

### 13.3 Concurrency and ownership
- **Single-threaded.**
  - Textual's event loop runs the page.
  - `_recompute` runs synchronously in the toggle handler (§6 timing).
  - `NoteScreen`'s callback runs on the same loop.
  - `_follow` is deferred with `call_after_refresh`, which is still the same
    loop.
- **Owners:**
  - `SelectionList#rows`: the ticks and the highlight;
  - `AddWordScreen`: `_offered`, the marks, the notes, `_new_count` and
    `_unpaired`;
  - `#body`: the scroll offset, which only `_follow`, `action_page` and the
    user's swipe move.
- **No worker.** A recompute in a thread would need ordering, so that a tick's
  plan can't overwrite a later one's, and it would cost more than the 7–8 ms
  it saves. This is the decision to revisit first if the phone check finds
  lag, and then not with a worker (§13.8).
- **During 043–044** the page and the wizard share no mutable state. They are
  separate screens, and the shared module functions are pure.

### 13.4 Reuse
- **Used, not rebuilt:**
  - from `SelectionList`: value-keyed ticks across rows, disabled rows,
    `space`, `enter`, taps, and `home` / `end`;
  - the `VerticalScroll#body` pattern and its TCSS rule (Entry, Study,
    Summary);
  - buttons with `can_focus = False`, and the `-short` and `-narrow` button
    rules;
  - `StudyScreen`'s `on_resize` re-scroll;
  - `PlanWordCards` and `CreateWordCards`, unchanged;
  - the module-level helpers: `offered_usages`, `listed_under`,
    `unpaired_usages`, `_labelled`, `_CARD_NAMES` and `entry_label`;
  - `NoteScreen` and `PickEntryScreen`;
  - today's Confirm text and row formats;
  - the test helpers: `assert_inside`, `static_lines`, `labelled_verb`,
    `_drive` and `SIZES`.
- **Factored for the next piece of work:**
  - `assert_highlight_visible`, for any later list inside a scroll;
  - `listed_under`'s empty case, which serves all three callers.
- **Not factored, because there is one user:** `_follow` and `action_page` as
  a `SelectionList` subclass. When a second screen puts a list inside a
  scroll, move both into one then. They are already self-contained.

### 13.5 Extension points
None.
- **Open Question 1's follow-up, if the phone check asks for it,** is a jump
  to the next heading: a binding, plus an action that highlights the first
  enabled row after the next section heading. That follow-up would tag the
  section headings `("section", name)` instead of `("label", n)`, a one-line
  change in the row builder. It is not added now.
- **A different status placement** changes `#summary`'s CSS, not the code.

### 13.6 Build vs. buy
- **One scroll with a checkbox list: bought,** with three seams written: the
  height cap, `_follow`, and the page keys. Evaluated:
  - **The `SelectionList` as the scroll, with the status pinned.** All the
    scrolling would be native, but the status can't stay pinned at 40x12
    (§7), and there is nowhere else for it.
  - **The status as disabled rows inside the scrolling list.** Rows don't wrap
    (`nowrap`, `ellipsis`), so the refusal forms would be cut. Every line
    would carry a checkbox gutter. And keys could never reach it:
    `scroll_to_highlight` stops at the last enabled row.
  - **One focusable `Checkbox` per row in a `VerticalScroll`.** Textual's
    focus-scroll would keep the focused row visible for free. But:
    - value-keyed ticks are lost, so a sense under two usages needs sync code;
    - `up` and `down` need bindings to move focus;
    - every usage tick mounts and unmounts widgets;
    - the page keys scroll without moving focus.
  - **A `SelectionList` per section.** At each boundary, `down` wraps to the
    same list's top (Verified 9), so moving between sections needs focus
    code. Each list would also need the follow and page-key seams.
  - **An `OptionList` with hand-drawn `[X]`.** It reimplements toggling.
  - **`TabbedContent` and `Collapsible`.** Rejected already in §12.6 and in
    the usage-first design §11.6.
- **The live status: bought.** It is `PlanWordCards`, called per change. The
  measured cost needs nothing built.
- **Debounce or worker: not built** (§13.3).

### 13.7 Abstractions introduced
- **The tagged row values.** One list holds every section. A heading or a
  usage row sharing a value with another row would share its tick, and a
  usage and a tense stem are both `str` (§4).
- **`_follow()`.** `OptionList` scrolls only itself (Verified 1), and a
  resize loses the row (Verified 6).
- **`action_page()` and its two priority bindings.** `OptionList`'s page keys
  step by the list's height, and `pgup` can leave nothing highlighted
  (Verified 3).
- **`#rows { max-height: 999 }`.** `OptionList`'s 100% cap makes the list
  scroll inside the page, and TCSS can't express "none" (Verified 2).
- **`_picks()`.** The status, the drop, the rebuild and Create each read
  picks from the list.
- **`_rebuild()`.** Mount, the usage toggle and a stored note must produce
  identical rows.
- **`_recompute()`.** Mount, every toggle and every note change must render
  the same status and gate.
- **`EntryScreen._push_add_word`.** Three push sites need the interim routing
  condition. After 045 it still deduplicates them.
- **The rename to `AddWordWizard`.** The page takes the established
  `*Screen` name without renaming tests twice.
- **`assert_highlight_visible`.** Every page pilot needs the same row-level
  check, and the existing `assert_focus_visible` works at widget level.
- **Not introduced:**
  - a widget subclass, a use case, or a `CardPlan` re-export;
  - a worker, or a status function at module level (the pilots test the
    text);
  - a jump key, a config setting, a new error type, or a new CSS breakpoint.

### 13.8 Alternatives rejected
- **The status pinned beside Create.** At 40x12 it leaves the list 0–2 rows on
  the `freuen` criterion (§7).
- **Pinned at normal height, in the scroll under `-short`.** At 16–20 rows,
  inside `-normal`, a pinned 8–10 line status leaves 1–3 rows. A third
  breakpoint would be app-wide for one screen (§7).
- **A one-line pinned summary plus the full status in the scroll.** It is two
  renderings of one status, and costs a row at every height, while Create
  already carries the count. It is offered in §14 as a veto.
- **The status at the top of the page.** The spec offers only the two places.
  It would also push the rows down by the status's height at every open.
- **Recompute in a worker, or debounced.** Ordering problems for 7–8 ms
  (§13.3).
- **Plan against a snapshot.** A use case would load the held tenses and the
  live card keys once, and the page would call a pure planner per tick (0.11
  ms against 7.2 ms). It adds a use case and a snapshot that can go stale.
  This is the fallback if the phone check shows ticking lag.
- **One transaction for the marks at open** (§7.9's cleanup). On the long
  verb, open costs 26 planner calls, about 200 ms on the desktop and about
  0.8 s estimated on the phone, the same as the wizard today. That is outside
  this spec. Open it as a follow-up if 046's phone check minds the wait.
- **Extracting the wizard's marks, note and create into shared functions in
  043.** It changes code that 045 deletes, and the page's wording differs, so
  the functions would need parameters. Copying about 50 lines for two slices
  is cheaper.
- **One class with a page mode and a wizard mode.** Two layouts and two key
  sets would sit behind a flag for three slices.
- **The final name `AddWordPage`.** It breaks the `*Screen` naming of every
  other screen. Renaming it in 045 would rewrite the page tests twice.
- **Handling `SelectedChanged` to recompute.** A rebuild posts one per
  re-ticked row (Verified 10), so it would plan once per row.
- **Reusing the status's plan at Create.** It would hold a `CardPlan` in the
  TUI, and lose the fresh dedupe at the moment of writing.
- **A hint row at the top, `space ticks a row`.** It costs one of 10 rows at
  40x12. The hint's forcing problem was reaching Confirm with nothing ticked,
  and there is no Confirm to reach. `enter` and taps tick too, and the status
  says it while nothing is ticked. Offered in §14 as a veto.
- **No usage ticked lists everything, ungrouped.** It reopens the mismatch
  that the usage-first spec closed (usage-first design §11.8).
- **`n` and `b` kept as jumps between sections.** The spec says they lose
  their purpose. Jump keys wait for the phone check (Open Question 1).
- **`h` always shown, doing nothing off a sense row.** That is one fewer
  `refresh_bindings()`, but the footer would then claim a key that does
  nothing on 14 tense rows.
- **Keeping the `#back` and `#next` ids for Cancel and Create.** `#next`
  would name a step that no longer exists. The new ids cost one TCSS line now
  and one deletion in 045.

---

## 14. Open items for the user

**Open Question 1, left to you: moving through a long page at 40x12.**
046's check by hand on the phone uses a verb with a Usage section, about 15
English senses, 10 German definitions and the 14 tenses. Please record three
things in 046:
1. **Reaching the tenses.** Is it too slow without a jump key, given `end`,
   `pgdn` and swiping? If it is, the follow-up is a key that jumps to the next
   heading (§13.5).
2. **Ticking.** Does the count keep up while you tick quickly? If not, the
   follow-up is planning against a snapshot (§13.8).
3. **Opening.** Is the long verb slow to open (the marks, §13.8)? If so, the
   follow-up is one transaction for the marks.

**Readings taken where the spec is silent.** Each can be vetoed with a local
change:
1. **The status sits in the scroll at every height** (§7). Veto: a one-row
   pinned summary above the buttons, for example `4 new, 2 lack a partner`,
   costing one row.
2. **No hint row.** The status says `Nothing ticked: space ticks a row`.
   Veto: a hint row at the top of the scroll, costing one row until scrolled
   away.
3. **With no usage ticked, the sense sections list nothing** and read `-- no
   usage ticked`. Veto: list them ungrouped. This reopens the mismatch.
4. **`Refused` shows only when something is refused.** Today's `Refused` /
   `none` costs 2 rows at 40x12.
5. **The total in the first line,** `Cards to create: N`, as the spec lists
   "their total". It repeats the Create button.
6. **`h` is shown only on English and German rows.**
7. **Wording.** The pilots pin all of it:
   - the headings `Usage (lists only these)`, `English senses (de->en,
     en->de)`, `German definitions (de->de)` and `Tenses (all in one card)`;
   - `-- no usage ticked`;
   - `Nothing ticked: space ticks a row`;
   - `Lacks a partner` (without "b goes back").
8. **A mis-tapped usage drops picks and notes at once, irreversibly.** That
   is the spec's choice. It is noted here because on the phone a tap lands
   easily.

---

## 15. Issue scope and order

**Order:** 043, 044, 045, 046, as numbered. Each depends on the one before,
because each adds a section or a check to one page.

**Discoveries that change the issues:**
1. **The scroll mechanics belong to 043, not 046.**
   - `das Band` already scrolls at 40x12: 14 list rows plus the status,
     against a 10-row body.
   - 043 already requires "one scroll, focused row always visible" at all
     three sizes.
   - So the height cap, `_follow`, the page keys, the resize follow and the
     status's place all land in 043.
   - 046 shrinks to the long-verb pilots and the phone check.
   - **Change `dev/issues/043-add-word-on-one-page.md`:** add these criteria:
     - "The status sits in the scroll after the last section; `end` shows
       it."
     - "`pgup` / `pgdn` move a screen and keep the highlighted row visible."
     - "The list never scrolls inside the page."
     - "After a resize (keyboard up) the highlighted row is still visible."
2. **The status's place is settled by this design (§7), before 043 builds
   it.** 046 can't decide it, because 043 needs a status from the start.
   **Change `dev/issues/046-add-word-page-at-40x12.md`:**
   - the intro's "This settles where the status area sits" becomes "This
     confirms on the long verb the status's place that the design settled
     (in the scroll, after the last section)";
   - the third criterion becomes "The pilot at 40x12 confirms the design's
     placement of the status";
   - the phone check also records whether ticking keeps up and how long the
     long verb takes to open (§14).
3. **During 043–044 the guide's key table follows the wizard** (§9).
   `KEY_SCREENS` maps to the wizard until 045. No issue text changes: 045
   already requires the table and `test_key_tables.py` to match the remaining
   keys.
4. **With no usage ticked, the sense sections list nothing** (§8, a reading).
   If the user keeps it, **add to `dev/issues/045-usage-section-and-live-pairing.md`:**
   "With no usage ticked, the English and German sections list nothing and say
   so."
5. **The `das Band` criterion uses the fixture's der Band [2].** In the
   fixture, `[2]` is under der Band, not das Band (Verified 15). The count is
   the same, 3 cards, so the issue text needs no change.

**Rows for `harald-v1.md` §15:**
- `043 add word on one page | spec-revision-one-page-add-word §3–§7, §9 | after 042`
- `044 tenses on the page | same design, §6, §8 (anrufen frame), §9 | after 043`
- `045 usage section and live pairing, wizard removed | same design, §8, §9 | after 044`
- `046 the page at 40x12 | same design, §5, §7, §11, §14 | after 045; records the phone check`

**Not design work, for whoever applies the spec:**
- the README roadmap row "Pick a usage first in Add word";
- `dev/inbox/week-one-findings.md` triage row 4, which still reads "PRD in
  `dev/inbox/…`. Not frozen." The spec has since moved to `dev/specs/` and
  been frozen (9026f46).
