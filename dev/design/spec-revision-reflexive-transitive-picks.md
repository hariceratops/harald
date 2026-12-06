# Design: consistent usage picks when adding a verb

Spec: `dev/inbox/spec-revision-reflexive-transitive-picks.md`. **It is not
frozen.** It still sits in `dev/inbox/` and can change under this design.
Issues: `dev/issues/040` (pick a usage first), `041` (pair picks per usage) and
`042` (changing the usage drops picks).

This design amends `dev/design/harald-v1.md`; it doesn't rewrite it. §2 lists
every part of that file it supersedes. Line numbers refer to that file as it is
on `main` (identical on this branch).

**The user's guidance, which this design follows:**
- Harald is before v1.0, so nothing is designed for cards already in
  `learning.db`.
- Open Question 1 is settled as the spec reads it: a usage that lacks its
  partner **blocks Create** (§5). It is not reopened.
- Where the spec is silent, the simplest option is taken and recorded in §12,
  where each one can be vetoed.

**Verified, not assumed** (2026-12-06, against this branch, the installed
textual 8.2.8 and the desktop `lexicon.db`):
- **`SelectionList` keys ticks by value, not by row.**
  - `_selected` is a `dict[value, None]`, and `render_line` draws a row ticked
    when `selection.value in self._selected`.
  - A probe with two rows sharing one value showed that ticking either row
    draws both ticked, unticking either unticks both, and `selected` lists the
    value once.
  - `_values[value]` keeps the last such row's index. It is read only for
    `SelectionToggled.selection_index`, which Harald doesn't handle.
- `OptionList.action_first()` highlights the first enabled row, or sets
  `highlighted = None` when every row is disabled. Space then does nothing.
- **`SelectionList`'s default CSS is `text-wrap: nowrap; text-overflow:
  ellipsis`, and `harald.tcss` doesn't override it.** Long rows end in `…`;
  the frames in `harald-v1.md` §12.8 that show wrapping are idealised.
  - At 40 columns a row has 34 cells after the list's padding (2) and the
    checkbox gutter (4), or 32 while the list scrolls.
- **The lexicon matches the spec.**
  - `freuen`: English 1 `[impersonal, transitive]` and 2–5 `[reflexive]`;
    German [1] and [2] `[reflexive]`, and [3] `[impersonal, transitive]`.
  - `waschen`: one sense in each edition, labelled intransitive, reflexive and
    transitive.
  - `anziehen`: 18 English senses, all labelled; 9 German definitions, none
    labelled.
  - `schlafen`: no English usage label; German [1], [3] and [4] intransitive.
- **Labels are already on the model.** The importer keeps `transitive`,
  `intransitive`, `reflexive` and `impersonal` (`build/wiktextract_en.LABELS`)
  for both editions. They reach `Sense.labels` and `GermanSense.labels` in the
  order wiktextract gave them.
- **Layering.** `tests/unit/test_layering.py` lets `tui/` import
  `harald.lexicon.model`, but not `harald.learning`.
- **Fixtures.**
  - No verb in `tests/fixtures/` or `docs/examples/` carries a usage label, so
    no existing pilot's step count changes.
  - `AddWordScreen` takes a `Headword` and afterwards reads only `learning.db`
    (`PlanWordCards`, `CreateWordCards`). Pilots can push a synthetic headword,
    as `test_a_tense_with_no_forms_is_refused_…` already does.
- **What already filters hidden picks.** `_capture` sets the step's picks from
  `picker.selected`. A pick with no row on the step is therefore dropped when
  the user leaves that step. The wizard is linear, so every picker step is
  passed before Confirm.

---

## 1. Decisions at a glance

| # | Decision | Where |
|---|---|---|
| U1 | `USAGES = ("transitive", "intransitive", "reflexive", "impersonal")` in `lexicon/model.py`, beside `TENSES`. It fixes which labels are usages and the order they are offered in | §3 |
| U2 | **The usage step.** A verb gets it when the senses the pickers can tick carry at least two distinct usages. Those senses are the chosen English entry's and every German definition; heading lines are not senses. It is the first step, with one row per offered usage, none ticked. Next needs at least one | §3, §4 |
| U3 | **What a sense matches.** A sense is listed under the ticked usages it is labelled with. A sense with none of the four usage labels is listed under every ticked usage | §3 |
| U4 | **Grouped pickers.** For each ticked usage, in `USAGES` order, a disabled heading row `-- reflexive` comes first. Today's rows follow for the senses listed under that usage. German entry blocks appear under a usage only when they have a listed definition | §4 |
| U5 | **One pick per sense.** Every row of a sense carries the sense's own value (`i`, or `(e, i)`). `SelectionList` therefore ticks the rows together and `selected` yields the sense once. The planner's input is unchanged | §4 |
| U6 | **Empty picker.** Each heading reads `-- reflexive: nothing listed`, no row is highlighted, and Next goes on. The step is not removed | §4 |
| U7 | **Pairing.** `unpaired_usages` names each ticked usage that has picks in one edition only, while the other edition lists something under it. Confirm shows them under `Lacks a partner (b goes back)`. Create is disabled and `c` is hidden until none remain | §5 |
| U8 | **Changing the usage.** Leaving the usage step drops every pick and note whose sense is no longer listed under a ticked usage | §6 |
| U9 | The usage rules are module-level pure functions in `tui/addword.py`. There is no planner, use-case, schema or CSS change | §3, §11.7 |

---

## 2. What this supersedes in `harald-v1.md`

| Section | Lines | Superseded by |
|---|---|---|
| §7.3, the two-pickers bullet | 1774–1778 | Still true. Gains: for a verb with two or more usages, a usage step comes first, and both pickers list only the senses matching a ticked usage, grouped by usage (§4). German-only headwords get the step too |
| §7.3, Notes bullet | 1783–1785 | Adds: leaving the usage step drops the notes of senses no longer listed (§6) |
| §7.14, Add word: the bullet ending "only ticked senses pass theirs to the plan" | 3120–3125 | `h` ticks every row of the sense (U5), and `+ note` shows on each of them. An unticked sense keeps its note until a usage change unlists it (§6) |
| §12.1 screen table, Add word row | 3977 | The wizard gains a usage step for some verbs (§4) |
| §12.3, "A step with nothing to pick is skipped" | 4258 | Steps exist by structure, as the code has always built them: an English entry with senses, a German edition, a verb. A picker that the ticked usages leave empty is shown, says so, and Next goes on (U6) |
| §12.6 decision row, "Add word as a three-step wizard" | 5094 | It is now a wizard of one list per step: usage (some verbs), English senses, German definitions, tenses (verbs), then Confirm. The rationale is unchanged, and the usage step is one more single list |
| §12.8, Add word frames | 5326–5407 | Gain the usage step, grouped pickers, the empty picker, and Confirm with the pairing section (§4, §5) |
| §15 table | 7527– | Gains rows for 040–042 (§8) |

**Unchanged and still in force:**
- `PlanWordCards`, `plan_word_cards` and `CreateWordCards` (§7.3).
- Dedupe and "(has cards)".
- The note box and D34.
- The Stammformen card and the tense step on every verb add.
- `content["reflexive"]` on the conjugation card, still set when any English
  sense of the entry is reflexive.
- §14.1's one transaction for Add word.

---

## 3. The rules (040, 041)

**Vocabulary** (`lexicon/model.py`):

```python
USAGES = ("transitive", "intransitive", "reflexive", "impersonal")
```

- The importer writes these labels, and the runtime reads them as usages.
  That is the same relation `TENSES` and `PERSONS` have to §3.2's slots, so
  `USAGES` sits beside them.
- The order is the spec's. It fixes the order of the usage step's rows and of
  the groups.

**Functions** (`tui/addword.py`, module level, beside `entry_label` and
`_labelled`):

```python
def offered_usages(headword: Headword, entry_index: int | None) -> tuple[str, ...]
def listed_under(
    headword: Headword, entry_index: int | None, usages: Collection[str]
) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]
def unpaired_usages(
    headword: Headword,
    entry_index: int | None,
    usages: Sequence[str],
    en_picked: Collection[int],
    de_picked: Collection[tuple[int, int]],
) -> tuple[tuple[str, str], ...]
```

- **`_matches(labels, usages)`** is the one expression of U3: `any(u in labels
  for u in usages) or not any(u in labels for u in USAGES)`. "Unlabelled" means
  none of the four usage labels. A `[colloquial]` sense with no usage label is
  unlabelled for this purpose. Only labels count; definition text is never
  read.
- **`offered_usages`** returns the `USAGES` that label at least one sense the
  pickers can tick:
  - the chosen English entry's senses;
  - every German definition with an `index`. Heading lines can't be ticked,
    so their labels don't count.
  - It returns `()` when the word is not a verb, or when fewer than two usages
    are found. An empty result means no usage step.
  - A German-only headword (`entry_index is None`) counts its German
    definitions only.
- **`listed_under`** returns the positions the pickers list under any of
  `usages`:
  - English: indexes into the chosen entry's senses.
  - German: `(e, i)` pairs, heading lines excluded.
  - Positions are in picker order, the same shape `PlanWordCards` takes.
  - It has three callers, and they must agree on what "listed" means:
    - the grouped rows (§4), called with one usage;
    - the pairing exception (§5), "the other edition lists nothing";
    - the drop on a usage change (§6), called with all ticked usages.
- **`unpaired_usages`** walks `usages` in order. For each usage `u` it calls
  `listed_under(…, (u,))` to get `en` and `de`:
  - `en_has` is true when some position in `en` is picked, and `de_has`
    likewise for `de`;
  - `(u, "English")` is added when `en_has and not de_has and de`;
  - `(u, "German")` is added when `de_has and not en_has and en`.
  - The second element names the edition that has picks, which is what
    Confirm prints (§5).
  - A German-only word has `en == ()` for every usage, so it is never
    unpaired. That is the spec's "no English picker means there is no pairing
    to check".
- **A pick is a pick.** A ticked row marked "(has cards)" counts for pairing,
  as it already counts at Confirm. Nothing special is designed for it
  (pre-v1.0 rule).

---

## 4. The wizard (040)

**Steps** (`AddWordScreen.__init__`):
- `self._offered = offered_usages(headword, entry_index)`.
- `_steps` gains `"usage"` first when `_offered` is non-empty. The rest is
  unchanged: `en` when the chosen entry has senses, `de` when there is a
  German edition, `tense` for a verb, then `confirm`.
- Steps for each case:
  - `freuen` has five steps.
  - `schlafen`, `anrufen` and every fixture verb keep three or four.
  - Nouns keep two.
  - A German-only verb with two usages has four: usage, German, tenses and
    Confirm.

**State added** (all owned by `AddWordScreen`):
- `_offered: tuple[str, ...]`, fixed after `__init__`.
- `_usages: list[str]`: the ticked usages in `USAGES` order. It stays empty
  when there is no usage step, which leaves the pickers ungrouped and makes
  pairing a no-op.
- `_unpaired: tuple[tuple[str, str], ...]`, set by `_show_confirm` (§5).

**The usage step:**
- Title: `Usage (pickers list only these)`. The existing hint line `space
  ticks a row, n goes on` follows it.
- One row per offered usage. The value is the usage string, ticked when it is
  in `_usages`.
- `_capture` on this step sets `self._usages = [u for u in self._offered if u
  in picker.selected]`. The order is normalised, so the groups never follow
  the order the rows were ticked in.
- **Next with nothing ticked** stays on the step and shows the warning toast
  `Tick at least one usage`, the same pattern as the note refusal. The spec has
  the user tick "one or more", and treating none as "all" would reopen the
  mismatch (§11.8).
- `h` isn't offered (`check_action` allows it on `en` and `de` only). The
  footer reads `n Next  b Back  esc Cancel`. On step 1, Back is Cancel, as
  today.

**Grouped pickers** (`_show`, `en` and `de` steps):
- **Groups.** There is one group per ticked usage, in `_usages` order. With no
  usage step there is a single group, without a heading, holding every sense:
  exactly today's list. Both pickers build from that group list, so there is
  one code path.
- **Heading row.** Each group starts with `Selection(Content(f"-- {usage}"),
  usage, disabled=True)`. The value is the usage string, which `_capture`'s
  `isinstance` filters already ignore on both picker steps.
  - When `listed_under(…, (usage,))` gives this edition nothing, the heading
    reads `-- {usage}: nothing listed`. At most 31 cells
    (`-- intransitive: nothing listed`), so it fits 40 columns even while the
    list scrolls.
- **English rows.** For each listed `i`, today's row:
  `f"{i + 1}. {_labelled(…)}"`, plus `(has cards)` or `+ note`, with value
  `i`.
- **German rows.** For each German entry with a listed definition in this
  group:
  - its label row comes first, as today (`(e, -1)`, disabled);
  - then its senses in order: heading lines as today (disabled), and the
    listed definitions as today's rows with value `(e, i)`;
  - unlisted definitions are skipped.
  - A block with no listed definition is not shown. Heading lines inside a
    shown block are kept as they are, whatever follows them (simplest; verbs
    rarely have them).
- **A sense under two ticked usages** gets a row in each group, and both rows
  carry its value. Ticking either draws both ticked (verified above), and
  `selected` yields the sense once. So "picking it under any of them gives
  its cards once" holds with no sync code and no dedupe before the planner.
  `+ note` and `(has cards)` show on every row of the sense. `h` on either row
  edits the same note and ticks both rows.
- **Highlight.** Every picker step ends with `picker.action_first()` in place
  of today's `highlighted = 0` (`en`, `tense`) and the German step's
  `next(…)`. It skips the heading rows. On an empty picker it highlights
  nothing, and space and `h` do nothing (`action_note` already returns when
  nothing is highlighted).
- **Empty picker (U6).** Every heading on the step carries `: nothing
  listed`, and Next goes on as usual. The step stays in `_steps`, so step
  numbers don't shift when the ticks change.

**Frames** (illustrative; the pilots measure). Heading rows render with the
dimmed checkbox gutter that German entry-label rows have today. They are drawn
indented here, as `harald-v1.md` §12.8 draws those.

The usage step for `freuen` at 40×30:

```
=============== Add word ===============
 Step 1 of 5: Usage (pickers list only
 these)
 space ticks a row, n goes on
────────────────────────────────────────
 [X] transitive
 [X] reflexive
 [ ] impersonal




+-----------------+ +------------------+
|     Cancel      | |      Next >      |
+-----------------+ +------------------+
n Next  b Back  esc Cancel
```

English senses, with transitive and reflexive ticked:

```
=============== Add word ===============
 Step 2 of 5: English senses (each gives
 a de->en and an en->de card)
 space ticks a row, n goes on
────────────────────────────────────────
     -- transitive
 [X] 1. [impersonal, transitive] to gl…
     -- reflexive
 [ ] 2. [reflexive] to be glad, pleas…
 [ ] 3. [reflexive] to look forward to
 [ ] 4. [reflexive] to be happy for s…
 [ ] 5. [reflexive] to take delight in

+-----------------+ +------------------+
|     < Back      | |      Next >      |
+-----------------+ +------------------+
n Next  h Note  b Back  esc Cancel
```

German definitions, same ticks:

```
────────────────────────────────────────
     -- transitive
     freuen
 [ ] [3] [impersonal, transitive] jem…
     -- reflexive
     freuen
 [X] [1] [reflexive] Freude erleben o…
 [ ] [2] [reflexive] bei dem Gedanken…
```

`waschen` with intransitive and transitive ticked. Its one sense is listed
twice, and one tick shows on both rows:

```
     -- intransitive
 [X] 1. [intransitive, reflexive, tra…
     -- transitive
 [X] 1. [intransitive, reflexive, tra…
```

A picker that the ticked usages leave empty:

```
 Step 3 of 5: German definitions (each
 gives a de->de card)
 space ticks a row, n goes on
────────────────────────────────────────
     -- impersonal: nothing listed
```

**At 40×12** (`-short`): the usage step has at most four rows, so it fits as
the tense step does. The grouped pickers scroll as the pickers do today.

---

## 5. Pairing at Confirm (041)

- **`_show_confirm`** sets `self._unpaired = unpaired_usages(self._headword,
  self._entry_index, self._usages, self._en_picked, self._de_picked)` before
  it plans. It is therefore set even when the plan fails. These are the same
  picks `action_create` plans from, and Confirm has no picker, so nothing can
  change them in between.
- **The section** goes after "Cards to create" (and "Already have"), before
  "Refused", only when `_unpaired` is non-empty:

  ```
  Lacks a partner (b goes back)
    transitive - English only
    reflexive - German only
  ```

  It is at most 29 cells. Each row names the usage and the edition that has
  the picks, so the user knows which picker to go back to, or which usage to
  untick.
- **Blocking (Open Question 1, as the spec reads it):**
  - `check_action("create")` returns `last and self._new_count > 0 and not
    self._unpaired`. `False` hides `c` from the footer, as a plan of 0 cards
    already does.
  - `_show` sets `advance.disabled = step == "confirm" and (self._new_count ==
    0 or bool(self._unpaired))`. The label still reads `Create N cards`.
  - Create enables once each named usage gets its partner, or loses its picks
    (unticked senses, or an unticked usage, §6). Both are reached by going
    Back, and Confirm recomputes on return.
  - **If the user meant a warning only,** the change is to delete `not
    self._unpaired` from those two conditions. The section stays as it is.
- **Not enforced below the TUI.** `CreateWordCards` doesn't check pairing.
  - Cards don't carry the ticked usages, so the planner couldn't check it
    without a new input that changes no card.
  - The only caller already gates Create.
  - A second check would be defensive code for a case that can't occur.

Confirm for the spec's criterion (`freuen`; transitive and reflexive ticked;
English 1 and German [1] picked), with Create disabled:

```
 Step 5 of 5: Confirm
────────────────────────────────────────
 Cards to create
   1 x German -> English
   1 x English -> German
   1 x German -> German
   1 x Stammformen
 Lacks a partner (b goes back)
   transitive - English only
   reflexive - German only
 Refused
   none
+-----------------+ +------------------+
|     < Back      | |  Create 4 cards  |
+-----------------+ +------------------+
b Back  esc Cancel
```

---

## 6. Changing the usage, and the notes flow (042)

- **One point.** In `action_next`, after `_capture` and the nothing-ticked
  check, leaving the usage step runs the drop:

  ```python
  en, de = listed_under(self._headword, self._entry_index, self._usages)
  ```

  It then keeps only the picks in `en` and `de`, and only the notes whose
  sense is in `en` or `de`. It does this for `_en_picked`, `_de_picked`,
  `_en_notes` and `_de_notes`. On the first pass nothing is picked, so it
  changes nothing.
- **What survives.** A pick or note survives when its sense is still listed
  under some ticked usage: labelled with one, or unlabelled. That is the
  spec's "no longer matches a ticked usage", applied per sense.
- **Notes are dropped whether or not the sense is ticked.** An unticked sense
  can hold a note (026: "an unticked row keeps its note in the dict"). If it
  kept that note after a usage change unlisted it, the note would come back,
  marked `+ note`, when the usage was ticked again. The spec says the note is
  gone.
- **Not undoable.** The user re-ticks, and re-types the note. Cancel still
  discards everything, as today.
- **Between 040 and 042** nothing wrong reaches a card:
  - `_capture` already drops a pick that has no row on its step;
  - only ticked senses pass their notes to the plan.
  - What 040 alone gets wrong is that a note reappears when its usage is
    ticked again. 042 is that fix, made explicit at the step where the spec
    places the rule.
- **§7.14 notes flow, amended:**
  - `h` stores the note per sense, as before, and ticks every row of that
    sense;
  - an unticked sense keeps its note until leaving the usage step unlists
    that sense;
  - only ticked senses pass notes to the plan (unchanged).

---

## 7. Files and commits

| File | Change | Issue |
|---|---|---|
| `lexicon/model.py` | `USAGES` | 040 |
| `tui/addword.py` | `_matches`, `offered_usages`, `listed_under`. `_offered` and `_usages`; the `usage` step in `_steps`, `_capture` and `_show`; grouped rows; `action_first()`; the nothing-ticked toast | 040 |
| `tui/addword.py` | `unpaired_usages`; `_unpaired`; the Confirm section; the Create gate in `check_action` and `_show` | 041 |
| `tui/addword.py` | the drop when leaving the usage step | 042 |
| `tests/tui/helpers.py` | `labelled_verb(lemma, en, de, german_only=False) -> Headword`: one sense per label tuple, glosses as given | 040 |
| `tests/tui/test_usages.py` | rule tests, synchronous, no pilot (§9) | 040, 041 |
| `tests/tui/test_add_word.py` | pilots (§9) | 040–042 |
| `docs/user/study.md` | §10 below | 040–042 |

There is no change to `learning/`, `use_cases/`, `harald.tcss`, the schema or
the fixtures. The `add-word` key table is unchanged, so
`tests/docs/test_key_tables.py` is unaffected.

**Commits** (several per slice, each green):
- **040:**
  1. `USAGES`, `offered_usages` and `listed_under`, with `labelled_verb` and
     their tests.
  2. The usage step and the grouped pickers, with pilots.
  3. The guide.
- **041:**
  1. `unpaired_usages` and its tests.
  2. The Confirm section and the Create gate, with pilots.
  3. The guide.
- **042:**
  1. The drop, with its pilot.
  2. The guide.

---

## 8. Issue scope and order

- **Order:** 040 first. 041 and 042 each depend on 040 only, and not on each
  other (§6 says why 040 alone lets nothing wrong reach a card). The numbered
  order, 040, 041, 042, works.
- **Not design work.** The spec's "What follows the spec" also lists the README
  roadmap and the triage row for finding 8 in `dev/inbox/week-one-findings.md`.
  Both are for whoever moves the spec; this design changes neither.
- **010 and 026** stay as the record of the pickers and notes as built (spec).
- **§15's table** gains three rows:
  - `040 pick a usage first | this design §3, §4 | after 039`;
  - `041 pair picks per usage | §3, §5 | after 040`;
  - `042 changing usage drops picks | §6 | after 040`.

---

## 9. Tests

**Synthetic headwords.** `labelled_verb` builds the spec's verbs from the
labels in "Verified" above. The glosses are the real ones, shortened where
long:
- `freuen`, `waschen` and `schlafen`;
- `anziehen`, cut to a few English senses and three unlabelled German ones;
- a German-only verb with one reflexive and one transitive definition;
- a verb whose German edition has only reflexive definitions, for the empty
  picker and the pairing exception.

Real lexicon rows can't be added to the fixtures without shifting lookup and
build tests. Add word needs only the `Headword`.

**Rules** (`tests/tui/test_usages.py`):
- `USAGES` is a subset of `build.wiktextract_en.LABELS`. That ties the
  runtime's list to the labels the importer keeps (spec, Technical Approach).
- **`offered_usages`:**
  - `freuen` gives `("transitive", "reflexive", "impersonal")`;
  - `schlafen` gives `()`, and so does a noun;
  - the German-only verb gives two usages;
  - a heading line's label doesn't count.
- **`listed_under`:**
  - `freuen` under reflexive gives English `(1, 2, 3, 4)` and German
    `((0, 0), (0, 1))`;
  - `waschen`'s sense is listed under each of its three usages;
  - every `anziehen` German definition is listed under each usage;
  - a `[colloquial]` sense with no usage label is listed under every usage.
- **`unpaired_usages`:**
  - the spec's `freuen` criterion gives `(("transitive", "English"),
    ("reflexive", "German"))`;
  - picks in both editions under a usage give `()`;
  - the other edition listing nothing under the usage gives `()`;
  - the German-only verb is never unpaired;
  - no ticked usage gives `()`.

**Pilots** (`tests/tui/test_add_word.py`, at `SIZES` where layout matters).
Each pushes `AddWordScreen(built.config, labelled_verb(…), 0)`.
- **040:**
  - `freuen` shows `Step 1 of 5`, and its usage rows are transitive,
    reflexive and impersonal.
  - Ticking reflexive leaves English 2–5 and German [1] and [2] under one
    heading. `assert_inside` holds on each step.
  - Next with nothing ticked stays on the step and shows the toast.
  - `waschen` with intransitive and transitive: space on the first sense row
    ticks both rows, and `selected` is `[0]`. Confirm then shows `1 x German
    -> English` and `1 x English -> German`.
  - The empty picker shows `-- reflexive: nothing listed`, nothing is
    highlighted, and `n` moves to the next step.
  - The German-only verb shows `Step 1 of 4: Usage`, and `schlafen` shows
    `Step 1 of 4: English senses`.
- **041:**
  - The `freuen` criterion: Confirm lists both lines, `#next` is disabled,
    `c` writes nothing, and `c` is not in the footer.
  - Going back to pick German [3] and English 2 enables Create, and `c`
    writes the cards.
  - The pairing exception shows no section, and Create is enabled.
- **042:**
  - The spec's criterion: tick reflexive, put a note on English 2 with `h`,
    then go back and tick only transitive. English 2 is not listed. Going back
    again and re-ticking reflexive shows English 2 unticked and without
    `+ note`.
  - An `anziehen` German definition, ticked with a note under reflexive,
    survives a change to transitive with its tick and `+ note`.

The existing Add word pilots need no change. No fixture verb has a usage
label, so their step counts hold.

---

## 10. User guide (`docs/user/study.md`, Add a word)

Each issue adds its part in its own PR. There are no console blocks, no
key-table rows, and no example words outside the sample lexicon (AGENTS.md).
The text names no verb.

- **040**, after the bullets on what each pick gives:
  - "A verb whose senses are labelled with two or more usages (transitive,
    intransitive, reflexive, impersonal) starts with a usage step. Tick one
    or more.
  - The pickers then list only the senses of the ticked usages, under a
    heading for each.
  - A sense without a usage label is listed under every usage.
  - A sense listed twice is ticked in both places and gives its cards once.
  - A picker with nothing under the ticked usages says so, and `n` moves
    on."
- **041:** "For each ticked usage, English senses need a German definition of
  the same usage, and the other way round, unless the other picker lists
  nothing under it. The confirm step names a usage that lacks its partner,
  and Create waits until it has one or its picks are gone."
- **042:** "Going back and changing the usages unticks the senses no longer
  listed, and drops their notes."

---

## 11. Decisions by category

### 11.1 State and data lifecycle
- **Nothing is written before Create** (unchanged). Create stays the single
  `CreateWordCards` transaction. A blocked Create writes nothing, and an
  enabled one is all-or-nothing, so no partial add is observable.
- **The ticked usages are never stored.** Cards carry no usage (spec non-goal),
  so neither the database nor the audit trail can tell which usage an add was
  made under. Nothing reads that, so nothing is lost. The audit records the
  cards exactly as today.
- **The wizard's in-memory state is one unit owned by the screen:** ticked
  usages, picks and notes. Its invariant: after the usage step, every pick and
  note belongs to a sense listed under a ticked usage. It is established at
  one point (§6) and rebuilt from scratch on each pass.
- **The pairing check and the plan read the same state,** and Confirm has no
  picker to change it between them, so the shown verdict and the created
  cards can't disagree.
- **A usage change is not reversible** (the user re-ticks), and is not meant
  to be. Cancel discards everything.

### 11.2 Error propagation
- **No new failure path.**
  - The three rule functions are total on any `Headword`: they generate
    positions from the headword they are given.
  - `PlanWordCards` and `CreateWordCards` errors show a toast, as today.
- **User states, not errors.** "No usage ticked" and "lacks a partner" are
  shown in the screen. They are not `Result`s or exceptions, and no
  `LearningDbError` is added.
- **The TUI learns nothing new about the layers below.** It reads labels
  through `harald.lexicon.model`, as it reads `TENSES` today, and the AGENTS.md
  broad-catch seams are untouched.

### 11.3 Concurrency and ownership
- **Single-threaded.** Textual's event loop runs the wizard, and
  `NoteScreen`'s callback runs on that same loop.
- **`AddWordScreen` owns** `_offered` (fixed after `__init__`), `_usages`,
  the picks, the notes, `_unpaired` and `_new_count`.
- **The `SelectionList` owns only the current step's ticks.** `_capture`
  copies them out on every step change and before a note is stored, as today.
- **No shared mutable state.** The rule functions are pure and module-level,
  so a later caller can use them without the screen.

### 11.4 Reuse
- **Used, not rebuilt:**
  - from `SelectionList`: value-keyed ticks (one pick per sense across its
    rows) and disabled rows (headings, as the German entry labels already
    are);
  - `OptionList.action_first()`, which replaces the German step's hand-written
    first-enabled search;
  - `_labelled`, the `(has cards)` and `+ note` marks, `_capture`, the `#step`
    hint line, the warning-toast pattern, and Confirm's sectioned summary;
  - `PlanWordCards`, unchanged, for both the plan and the marks.
- **Factored for the next piece of work:**
  - `listed_under` serves three callers now;
  - `USAGES` serves any later code that reads usage labels, for example a
    revisit of Open Question 2, or a usage shown on a card if a later spec
    asks for one. Moving the rule functions down a layer then is a cut and
    paste, because they are already pure.

### 11.5 Extension points
None. These changes are each one local edit, not a hook:
- revisiting Open Question 2 (which senses an unlabelled pick satisfies)
  changes `_matches` or `unpaired_usages`, one expression each;
- a warning-only pairing deletes two conditions (§5);
- a new usage label adds to `USAGES` and the importer's `LABELS`.

### 11.6 Build vs. buy
- **A grouped multi-select list: bought.** It is `SelectionList` with disabled
  heading rows, already in use.
  - `Tree`, evaluated: it has no checkboxes, and expanding groups adds keys.
  - `Collapsible` per usage with a `SelectionList` in each, evaluated: it
    brings nested scrolling and focus jumps at 40×12, the reason `harald-v1.md` §12.6 gives
    for one list per step.
  - `TabbedContent` per usage, evaluated: `harald-v1.md` §12.6 rejected tabs. A sense under
    two usages would sit in two lists, needing sync code.
- **The same tick on every row of a sense: bought.** `SelectionList` keys its
  state by value. A `SelectionToggled` handler syncing sibling rows was the
  alternative, and it is code for something the widget already does.
- **The first enabled row: bought** (`action_first`).
- **The rules: built.** They are four labels and three short functions, and
  nothing in the dependency set models them.

### 11.7 Abstractions introduced
- **`USAGES`.** Which labels are usages, and the order to offer them in. Both
  the step and the matching rule need them.
- **`_matches`.** One expression of U3, used for both editions inside
  `listed_under`.
- **`offered_usages`.** It decides whether the step exists and what it
  offers. It is a pure function so the spec's `freuen`, `schlafen` and
  German-only criteria test without a pilot.
- **`listed_under`.** Three callers (rows, the pairing exception, the drop)
  must agree on what is listed under a usage. A second copy of the filter
  could disagree, and the pairing exception would then contradict the screen.
- **`unpaired_usages`.** Confirm's section and the Create gate both need it,
  and the spec's pairing criterion tests without a pilot.
- **The `"usage"` step name** extends the existing `_steps` pattern. It is not
  a new abstraction.
- **Not introduced:**
  - a `Usage` enum (labels are strings everywhere);
  - a per-(usage, sense) pick type;
  - a new use case or a `CardPlan` field;
  - a widget subclass;
  - CSS, an error type, or a stored usage.

**Why the rules live in `tui/addword.py`.** The 039 design rejected computing
the tense union in the TUI ("front-ends carry no rules"). The difference is
what the rule decides:
- The union decided which card is written, which is planner output.
- These rules decide only what the wizard lists and whether Create is
  enabled. The spec says so: "the usage step changes what is listed and
  checked in the wizard, not which cards a pick yields", and "the planner's
  input stays positional picks per edition".
- Listing needs them on every render, before any plan exists, while
  `PlanWordCards` opens a `learning.db` transaction.
- The TUI may import neither `harald.learning`, nor a use case that is a bare
  function (AGENTS.md: each use case is a class with `execute()`).

### 11.8 Alternatives rejected
- **Picks per (usage, sense) row**, so that a sense ticked under transitive
  isn't also ticked under reflexive. This pairs unlabelled picks more
  precisely, but has three costs:
  - every row needs its own value;
  - the planner's input must be deduped;
  - a surviving pick needs re-homing on a usage change (an unlabelled sense
    ticked under reflexive, with reflexive swapped for transitive, still
    matches, but its row is gone).

  The spec's 042 wording ("drops every sense pick … that no longer matches"),
  Open Question 2 ("picking one satisfies the pairing for any ticked usage")
  and "positional picks" all read per sense. §12 item 3 records what that
  reading costs.
- **Unlabelled picks only satisfy, never ask** (a wildcard). It is kinder
  with two usages ticked, but it contradicts the Goals: "English senses picked
  under a usage need at least one German definition". It is one expression
  away if the user prefers it (§12 item 3).
- **The rules in `learning/content.py` behind `PlanWordCards`**
  (`CardPlan.unpaired`, a `usages` argument). It adds a planner input that
  changes no card, routes a pure listing rule through a database transaction,
  and the TUI would still need the matching rule before any plan exists.
- **The rules in `lexicon/model.py`.** That module holds the shapes and
  vocabulary that build, lookup and learning share. Listing rows and pick
  pairing belong to Add word alone. Only the vocabulary, `USAGES`, goes there.
- **Pairing enforced in `CreateWordCards`.** It would be defensive: there is
  one caller, it already gates Create, and the plan has no usages to check.
- **No usage ticked means "list everything".** It reopens the mismatch the
  spec closes.
- **Every offered usage pre-ticked.** Tenses aren't pre-ticked either. It
  would also list every unlabelled sense once per usage by default: 27 rows
  for `anziehen`'s 9 German definitions.
- **Removing an empty picker from the steps.** The spec says the picker "says
  so", and step numbers would shift as the ticks change.
- **Hiding usage groups that are empty in one edition.** The `nothing listed`
  heading is what shows the user why that usage needs no partner.
- **One row per sense, listing its other usages in the label, or listing it
  under its first usage only.** The spec lists it under each.
- **Dropping picks live, as a usage is unticked on the usage step.** The
  outcome is the same as dropping when the step is left, with more call sites.
  Ticks on the usage step mean nothing until Next.
- **A dedicated "Usage:" prefix or upper-case headings.**
  `Usage: intransitive - nothing listed` is 36 cells, over the 34 a row has
  at 40 columns. Upper case shouts beside the inline `[reflexive]` labels.
  `-- ` sets headings apart from the German entry labels at 31 cells at most.
- **Usage counts on the usage step's rows** (`reflexive (4 en, 2 de)`). The
  spec doesn't ask for them, and they cost width.
- **Inferring usage from "sich …" in German definitions.** Spec non-goal.
- **Storing the ticked usage on cards, or showing it there.** Spec non-goal
  ("no new labels on cards").
- **The step for non-verbs.** Spec non-goal.

---

## 12. Left unspecified by the spec: the readings taken

None blocks a slice. Each is decided here and can be vetoed.
1. **The empty picker is shown,** with `: nothing listed` on its headings, and
   Next goes on. "Says so and Next skips past it" is read as the step staying
   in the sequence, not being removed.
2. **"Unlabelled" means no usage label.** A sense with only `[colloquial]` is
   listed under every usage.
3. **Picks are per sense.** A picked sense counts under every ticked usage it
   is listed under, on both sides of the pairing. The consequence:
   - With two usages ticked, an unlabelled pick in one edition asks for a
     partner under both, unless the other edition lists nothing there.
   - Example: `anziehen` with transitive and reflexive ticked, English 3
     (transitive) and German [1] (unlabelled) picked. Confirm names
     `reflexive - German only`.
   - The remedy is on screen: untick the usage you are not adding.
   - This is the literal reading of the Goals. Open Question 2's "satisfies
     the pairing for any ticked usage" is its other half.
   - If the user wants unlabelled picks only to satisfy, `unpaired_usages`
     counts labelled picks for the need and listed picks for the partner. That
     is one expression.
4. **Next on the usage step needs a tick.** Otherwise it shows the toast `Tick
   at least one usage`.
5. **The usages offered** come from the senses the pickers can tick. German
   heading lines are excluded.
6. **German heading lines** stay inside any shown entry block, whatever
   follows them.
7. **Wording.** All of it is the design's, and the pilots pin it:
   - the step title `Usage (pickers list only these)`;
   - the headings `-- reflexive` and `-- reflexive: nothing listed`;
   - Confirm's `Lacks a partner (b goes back)` and `  transitive - English
     only`;
   - the toast.
8. **A blocked Create hides `c`,** as a plan of 0 cards already does, rather
   than showing it disabled.
