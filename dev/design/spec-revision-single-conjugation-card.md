# Design: one conjugation card per verb

Spec: `dev/inbox/spec-revision-single-conjugation-card.md`. **It is not frozen.**
It still sits in `dev/inbox/` and can change under this design. Issues: `dev/issues/037`
(one card per verb), `038` (check by hand on the phone) and `039` (add a tense later).

This design amends `dev/design/harald-v1.md`; it doesn't rewrite it. §2 lists
every part of that file it supersedes. Line numbers refer to that file as it is
on `main` (unchanged on this branch).

**The user's guidance, which this design follows** (2026-11-29): Harald is far
from v1.0, so corner cases about existing cards are not designed for. Existing
per-person cards are not converted ("drop the upgrade makes no sense until day
one"), and nothing handles old `learning.db` contents for compatibility. Where a
corner case arises, the simplest option is taken and recorded as a decision,
not raised as a question. §8 states, as a fact, what old rows do to the new
code, and gives the one-line remedy.

**Verified, not assumed** (2026-11-29, against this branch and the installed
textual 8.2.8):
- `Screen.set_focus(widget, scroll_visible=True)` (which `Input.focus()` goes
  through) schedules `scroll_to_center(widget, origin_visible=True)` whenever
  the widget isn't entirely visible. Nothing re-scrolls on a resize.
- `tests/tui/helpers.assert_inside` asserts `#body.max_scroll_y == 0`, so every
  study pilot today fails if a state needs scrolling.
- `_hide_deleted_cards` (`learning/db.py`) hides cards with `deleted_at` from
  every ORM select. Nothing in `src/` writes `deleted_at` yet (017 isn't
  built); one test sets it by SQL.
- `next_card` serves reviewed due cards first (earliest due), then new cards
  (oldest first).
- No schema change is needed. `card.content` is JSON, `conjugation` is already
  in the `card_type` CHECK, and `CARD_SCOPE["conjugation"]` is `conjugation`.
  `review.answer` is TEXT.
- `cards._key` keys conjugation cards by `slot`; `_ONCE_PER_WORD` holds
  `stammformen`. `AddWordScreen._mark_existing` finds "(has cards)" tenses by
  planning all 14 and seeing which plan no fresh per-person card. That trick
  only works with per-person identity.
- The fixture `anrufen` has all six Präsens forms (`rufe an` …) and all six
  Perfekt forms (`habe angerufen` …), so "12 fields" is testable on fixtures.
- 015 (cap, burying), 017 (edit, delete) and 021 (`check`) are not built.

---

## 1. Decisions at a glance

| # | Decision | Where |
|---|---|---|
| C1 | Content is `{infinitive, hint, separable_prefix, slots, reflexive?}`. `slots` maps each slot the card asks (`ind.pres.1sg`) to its forms, copied from `Entry.conjugation`. The tenses on a card are derived from its slot keys, not stored | §3 |
| C2 | A person with no form is not in `slots`; a tense with no forms has no key. Refusal text and placement at Confirm are as today. No card is planned when no ticked tense has a form | §4 |
| C3 | Dedupe identity: 037 makes conjugation once per word, like Stammformen. 039 changes it to the card's set of tenses | §3, §7 |
| C4 | `CardPlan.held_tenses`: the tenses of the verb's live conjugation card, read in `PlanWordCards`' transaction. Add word marks those rows "(has cards)" | §4 |
| C5 | `check_conjugation(content, given: Mapping[str, str]) -> ConjugationCheck(rating, fields)`, with `fields` keyed by slot. Each field is checked by today's per-slot rule. Wrong forms, empty fields included: 0 Good, 1–2 Hard, 3+ Again | §5 |
| C6 | One review row per check. Its `answer` is a JSON object from slot to typed text | §5 |
| C7 | Study builds the field rows per card into a `#conj` container: a tense-name row, then a labelled `Input` per slot (`name=slot`). Enter moves on, and Enter on the last field checks. Textual's focus scroll keeps the field visible, and `on_resize` re-scrolls it | §6 |
| C8 | Feedback puts the verdict (and the separable note, at most once) first, then every block with its wrong rows marked. After the check the page scrolls to the top | §6 |
| C9 | Adding a tense later (039): the planner covers the held tenses plus the ticked ones. `create_word_cards` deletes the verb's live conjugation card in the same transaction that inserts the new one (`delete_card`, which 017 reuses) | §7 |
| C10 | The old per-person rows break Study and Add word under the new code. The remedy is a one-off soft delete by SQL, not code | §8 |

---

## 2. What this supersedes in `harald-v1.md`

| Section | Lines | Superseded by |
|---|---|---|
| §7.2 table, `conjugation` row | 1683 | C1, §3. The `hint` bullet (1727–1733) stands |
| §7.3, planner signature note | 1751–1753 | §4: `held_tenses` on the plan; the planner gains it in 039 |
| §7.3, Dedupe bullet | 1779–1782 | adds C3 for conjugation; meaning and Stammformen are unchanged |
| §7.4, "Checked cards grade themselves" for conjugation | 1833–1834 | C5. Stammformen stays correct → Good, wrong → Again |
| §7.4, "Hard comes only from the meaning check" | 1847–1848 | Hard now also comes from the conjugation check |
| §7.5, Delete | 1872–1875 | unchanged in meaning. `delete_card` (§7) is its first writer, and 017 reuses it |
| §7.12 decision 1, "six cards per tense" | 2455–2468 | six fields per tense block. Persons, labels and order are unchanged, and the reasons for keeping `wir` and `sie/Sie` apart still hold for fields |
| §7.12 decision 5, "one typed field" | 2503–2510 | one field per slot. What a field accepts is unchanged |
| §7.12 decision 6, note condition and "up to 84 cards per verb" | 2520–2524 | the note shows at most once per card, on a wrong field in a tense whose forms end in ` <prefix>` (§6). No front badge (unchanged) |
| §7.12 decision 7, per-card refusal | 2560–2576 | C2 |
| §7.12 card content and identity | 2578–2600 | §3 |
| §7.12 interfaces: planner, checker, answering, use case, `check` | 2613–2635 | §4, §5, §9. The vocabulary move (2603–2612) stands |
| §7.12 TUI and wireframes | 2637–2708 | §4, §6 |
| §7.12 burying consequence | 2710–2718 | gone. A verb has one conjugation card, so burying among them can't arise, and the card takes one cap slot |
| §7.12 by category: "no per-tense bulk delete" | 2724–2725 | moot: a verb has one card. Removal is 017's delete |
| §7.12 size, order and AC clarifications | 2794–2834 | historical record of 013; §10 gives 037 and 039 |
| §8.1 status table | 3237–3242 | adds a conjugation row (§9) |
| §8.3 (b), fields overwritten | 3307–3311 | adds conjugation (§9) |
| §9, card template | 3421–3425 | adds the conjugation fields (§9) |
| §15 table, 013 row | 7577 | 013 superseded; rows for 037–039 (§11) |
| §16, "Sibling burying slows conjugation cards" | 7809–7811 | resolved by one card per verb |
| §16, "correct → Good, wrong → Again, for Stammformen and conjugation" | 7887 | amended: conjugation is graded by wrong count (C5) |

Unchanged and still in force from §7.12: the data facts (2421–2451),
decisions 2 (no imperative), 3 (all 14 tenses, none pre-ticked, fixed list), 4
(compound tenses with the auxiliary) and 6's split forms with no badge, the hint
rule, `reflexive`, and the `conjugation` scope. §12.5's "no Check button on
typed Stammformen and conjugation cards" also stands (§6).

---

## 3. Card content and identity

**Content** (`learning/content.py`):

```json
{"infinitive": "anrufen", "hint": "to call; to phone", "separable_prefix": "an",
 "slots": {"ind.pres.1sg": ["rufe an"], "ind.pres.2sg": ["rufst an"],
           "...": ["..."],
           "ind.perf.3pl": ["haben angerufen"]}}
```

- `slots` holds exactly the slots the card asks, each with its forms as
  `Entry.conjugation` lists them, so the card studies whatever happens upstream
  (spec). A slot's forms are copied verbatim, as in 013. The slot key is the
  §3.2 vocabulary that lookup and the build already use.
- `reflexive: true` is present only on a verb with a reflexive sense, as today
  (D3).
- **The card's tenses are derived:** the stems of its slot keys, in `TENSES`
  order. `conjugation_tenses(content) -> tuple[str, ...]` in `content.py` does
  this, for `cards.py` (identity, held tenses). Storing a `tenses` list as well
  would duplicate the keys and could disagree with them.
- **Display order is never read from the JSON.** The Study face and the checker
  walk `TENSES` × `PERSONS` and keep the slots the card has, so order holds
  however the JSON was written.
- No labels are stored (unchanged from 013): `slot` pins them.

**Identity** (`cards._key`):
- **037:** `conjugation` joins `_ONCE_PER_WORD`. A verb's second request is
  dropped as a duplicate, so 037 alone never makes a second live card. Ticking
  a new tense after 037 and before 039 gives "Already have: 1".
- **039:** the key becomes `("conjugation", ",".join(conjugation_tenses(content)))`.
  Because a later plan always covers the held tenses (§7), the planned card's
  tenses are a superset of the live card's. Equal keys mean nothing new;
  different keys mean the new card replaces the old.
- Forms, hint, `reflexive` and the prefix stay out of the key, for 013's reason:
  they change between builds and with the first sense picked.

---

## 4. Planning and Add word (037)

**Planner** (`plan_word_cards`). `_conjugation_cards` becomes
`_conjugation_card`, returning at most one card in a list (013's review chose a
list over `X | None`):
- It walks `TENSES` and keeps the stems in `tenses`, so blocks and refusals
  follow the list's order, not the order the rows were ticked.
- For each kept tense it copies every person that has forms into `slots`, and
  names the gaps exactly as today: `Präsens (ich, du, wir, ihr)`, or
  `Präteritum (all persons)`.
- A card is planned when `slots` is non-empty. Otherwise there is no card, and
  the refusal names every ticked tense. That is the spec's "the card is refused
  and named".
- `Refusal("conjugation", missing)` is produced whenever any ticked tense has a
  gap, whether or not the card is made. So Confirm keeps today's line under
  "Refused", `Conjugation - missing: Präsens (ich, du, wir, ihr)`, as the spec
  asks ("as today"). Confirm and the toast need no new code.

**`word_hint(headword, entry_index) -> WordHint`** is lifted out of
`plan_word_cards` (it is the one `WordHint(...)` expression), so `PlanWordCards`
can find the word before planning. It is an extraction, not a new concept.

**Held tenses.** `held_conjugation_tenses(ctx, hint) -> Result[tuple[str, ...],
LearningDbError]` in `learning/cards.py` reads the word's live conjugation card
and returns `conjugation_tenses` of its content, or `()` when there is none.
`PlanWordCards.execute` moves `plan_word_cards` inside its existing
`transact`: it reads `word_hint`, then held tenses, then plans, then
dedupes. It returns `CardPlan(word_hint, cards, refusals, held_tenses)`.
`CardPlan` gains `held_tenses: tuple[str, ...] = ()`.

**Add word** (`tui/addword.py`):
- Step title: `Conjugation tenses (all in one card)`; the 6-cards-each wording
  goes.
- `_mark_existing`'s tense part becomes one `PlanWordCards(…, [], [], [])` call,
  and `_tense_have = set(plan.held_tenses)`. The 14-tense trick goes; with one
  card per verb it no longer tells which tenses the card holds. Rows still read
  `Präsens  (has cards)`, the spec's wording, and are not pre-ticked.
- Confirm: `by_type` already prints `1 x Conjugation`. The "Already have" count
  stops counting forms (`requested_forms`) and counts the conjugation request as
  1 when any ticked tense has a form for the entry, otherwise 0. So a request
  the dedupe drops reads `Already have: 1`.
- The Create button and the toast count the card as one, with no change.

```
=============== Add word ===============
Step 3 of 4: Conjugation tenses (all in
one card)
space ticks a row, n goes on
 [ ] Präsens  (has cards)
 [ ] Präteritum
 [ ] Perfekt  (has cards)
 [ ] Plusquamperfekt
 [ ] Futur I
 …
+-----------------+ +------------------+
|     < Back      | |      Next >      |
+-----------------+ +------------------+
n Next  b Back  esc Cancel
```

---

## 5. Checking, grading and the review row (037)

**Checker** (`learning/answers.py`):

```python
@dataclass(frozen=True)
class ConjugationCheck:
    rating: Rating
    fields: Mapping[str, FieldCheck]   # by slot, in the card's TENSES x PERSONS order

def check_conjugation(content: dict[str, Any], given: Mapping[str, str]) -> ConjugationCheck
```

- Each field uses today's per-slot rule, kept as the private `_check_slot`:
  `answer_matches` against every listed form, so ae/oe/ue/ss pass, any listed
  form is right, and on a `reflexive` card the person's pronoun is accepted
  after the first word. `FieldCheck(label=person, given, correct, expected=
  "/".join(forms))` is unchanged.
- `given` has an entry for every slot on the card (the TUI sends them all). An
  empty string is wrong because it matches no form, so "an empty field counts
  as wrong" needs no special case.
- **The rule:** `wrong = sum(not f.correct …)`; `Rating.Good` if 0,
  `Rating.Hard` if 1 or 2, `Rating.Again` otherwise. It is one expression in
  `check_conjugation`. A proportional threshold later (spec risk 2) changes
  that expression only.
- `fields` is a slot-keyed `Mapping` in a frozen dataclass, as
  `Entry.conjugation` already is. The TUI groups it by tense with the same
  `TENSES` × `PERSONS` walk it uses for the rows, so no per-tense result type
  is needed.

**Answering** (`learning/study.py`): `answer_conjugation(ctx, card_id, given:
Mapping[str, str], now, session_id, duration_ms, scheduler_for) ->
Result[ConjugationCheck, LearningDbError]`. It goes through `_answer_checked`
with `Option.some(checked.rating)`, so `grade_card` writes one review row and
the new schedule in one transaction, as now.

**The stored answer** is `json.dumps(dict(given), ensure_ascii=False)`, for
example `{"ind.pres.1sg": "rufe an", "ind.pres.2sg": "rufst", …}`. Each typed
field sits under its slot, so the audit or an optimiser can recompute every
field's verdict against the card's content without knowing the order rule (spec,
Technical Approach). Stammformen's `" | "` join stays for Stammformen.

**Use case** (`use_cases/study.py`): `AnswerConjugation(config).execute(card_id,
given: Mapping[str, str], now, session_id, duration_ms=None) ->
Result[ConjugationCheck, LearningDbError]`. It re-exports `ConjugationCheck` for
the TUI, as it does `StammformenCheck`.

**Session summary:** unchanged. `rating != 1` already counts Hard as answered
correctly (spec).

---

## 6. Study screen (037)

**Structure** (`tui/study.py`, `harald.tcss`):
- `compose` adds an empty `Vertical(id="conj")` to `#body`, between `#fields`
  and `#digraphs`. `#fields` (Stammformen and the meaning cards) is untouched,
  and stays hidden on a conjugation card.
- `_conjugation_rows(content) -> list[Widget]` builds, for each tense on the
  card in `TENSES` order, a `Static(name, classes="tense")`, then for each
  person with a slot a `Horizontal(Static(label, classes="field-label"),
  Input(compact=True, name=slot), classes="field")`. The rows reuse 012's
  `.field` and `.field-label` rules. `name=slot` ties each Input to its slot
  without unique ids, so the rows can be replaced every card without id clashes.
- `.tense` is one bold row with no margin, at every size. `#conj` gets
  `height: auto; width: 100%`, like `#fields`.
- **Per card:** `_next()` becomes `async`. On a conjugation card it awaits
  `#conj.remove_children()` and `mount_all(_conjugation_rows(content))`, then
  focuses the first Input. Focusing before the mount completes would focus
  nothing. Its callers (`on_mount`, `action_continue`, `action_advance`,
  `on_button_pressed`) await it. The screen's state (`_feedback = None`, etc.) is
  reset before the await, so a second Next during the mount is refused by
  `check_action` as it is today.
- The front (`_card_faces`) is heading `Conjugation` and
  `infinitive  -  hint`. The tense names moved into the rows.

**Typing.** `on_input_submitted` on a conjugation card finds the Input's index
in `#conj`'s Inputs. On any field but the last it focuses the next one, as on
Stammformen. On the last it calls `_answer_conjugation`, which sends
`{i.name: i.value for i in inputs}`. A tap may focus any field; only Enter on
the last one checks.

**Keeping the focused field visible** (spec: "the focused field stays visible"):
- On focus change, Textual's `set_focus` already scrolls the field to the centre
  of `#body` when it isn't wholly visible. With centring, the block's tense
  name above its first field normally stays in view too. This is bought, not
  built.
- On resize (the soft keyboard rising turns 40×30 into about 40×12), `on_resize`
  already calls `_show()`. It now also calls `self.focused.scroll_visible(
  animate=False)` when a field is focused. That is the one thing Textual
  doesn't do.

**Feedback** (`_conjugation_feedback(check, content) -> list[str]`):
- The first line is the verdict: `RIGHT - graded Good`, or `{wrong} of {total}
  wrong - graded Hard` / `… - graded Again`.
- Then the main-clause note (today's two lines, `trennbar: the prefix an goes to
  the` / `end in main clauses`), **at most once**: when `separable_prefix` is set
  and some wrong field's tense has a form ending in ` <prefix>`. That is today's
  condition, applied per tense and shown once.
- Then a blank row (dropped under `-short`, as now), and for each tense its name
  and `_field_lines` for its fields: every row, with `WRONG` and
  `-> expected` under each wrong one, as on Stammformen.
- Rendered in `#card` as today's typed feedback is. `#conj` hides, and after
  `_show()` the body scrolls home (`scroll_home(animate=False)`), so the verdict
  is the first thing seen on a page that may scroll.
- **Verdict first is a departure** from Stammformen's verdict-last. On a
  12- or 24-field card at 40×12 a verdict at the bottom would be off-screen.
  Stammformen keeps its order: it fits on one screen.

**Errors.** A failing `AnswerConjugation` shows the toast and leaves the card,
its rows and every typed value as they were. Enter on the last field retries.

**Buttons and keys:** none added. Enter is on every soft keyboard, and §12.5's
undecided "Check button for typed cards" stays undecided. The study key table
in `docs/user/study.md` needs no row, so `tests/docs/test_key_tables.py`
is unaffected.

**Frames** (illustrative; the pilots measure). A two-tense card at 40×30, its
front:

```
============ Study - 2 done ============

              Conjugation

     anrufen  -  to call; to phone
 Präsens
 ich        [ rufe an_                ]
 du         [                         ]
 er/sie/es  [                         ]
 wir        [                         ]
 ihr        [                         ]
 sie/Sie    [                         ]
 Perfekt
 ich        [                         ]
 du         [                         ]
 er/sie/es  [                         ]
 wir        [                         ]
 ihr        [                         ]
 sie/Sie    [                         ]
 ae/oe/ue/ss are accepted for ä/ö/ü/ß

esc End
```

At 40×12 with the keyboard up, Enter has moved focus to Perfekt `du`, and the
body has scrolled to centre it (10 body rows):

```
 wir        [ rufen an                ]
 ihr        [ ruft an                 ]
 sie/Sie    [ rufen an                ]
 Perfekt
 ich        [ habe angerufen          ]
 du         [ hast angerufen_         ]
 er/sie/es  [                         ]
 wir        [                         ]
 ihr        [                         ]
 sie/Sie    [                         ]

esc End
```

Feedback at 40×30, two wrong (Hard), scrolled to the top; the rest scrolls:

```
============ Study - 3 done ============

              Conjugation

     anrufen  -  to call; to phone

 2 of 12 wrong - graded Hard
 trennbar: the prefix an goes to the
 end in main clauses

 Präsens
 ich         rufe an  ok
 du          rufst  WRONG
             -> rufst an
 er/sie/es   ruft an  ok
 wir         rufen an  ok
 ihr         ruft an  ok
 sie/Sie     rufen an  ok
 Perfekt
 ich         habe angerufen  ok
 du          hast angerufen  ok
+--------------------------------------+
|            Next  (enter)             |
+--------------------------------------+
space Next  enter Next  esc End
```

**Row budget.** Under `-short` the body has 10 rows at 40×12. A front takes 2
rows, plus 7 per tense, plus the digraph row: 17 for two tenses and 31 for
four. Only the focused field and its neighbours are in view at 40×12; that is
what 038 checks by hand (spec risk 1).

---

## 7. Adding a tense later (039)

- **The plan covers the held tenses plus the ticked ones.** `plan_word_cards`
  gains `held_tenses: Collection[str] = ()`. When `tenses` is non-empty, it
  plans the stems of `TENSES` that are in `tenses` or in `held_tenses`. When no
  tense is ticked, no conjugation card is planned and nothing is replaced, even
  if senses are picked. The union is a pure rule, tested without a database.
- **Identity** becomes the tense set (§3). So:
  - ticking Präteritum on a Präsens + Perfekt card plans a three-tense card. Its
    key differs, so the plan keeps it (the spec's testable criterion);
  - ticking only "(has cards)" tenses plans the held set again. Its key matches,
    so it is dropped: `nothing new`, `Already have: 1`;
  - ticking only a tense with no forms names it under Refused, and plans the held
    set, which is dropped the same way. The card is not replaced.
- **Replacement happens at create, in one transaction.** `create_word_cards`,
  after finding or adding the word and before inserting, checks whether the plan
  holds a `conjugation` card. If so, it calls `delete_card(ctx, card, now)` on
  each of the word's live conjugation cards. The global criteria already exclude
  deleted ones. Then it inserts.
  - `delete_card` (`learning/cards.py`, `@crud_update`) sets `deleted_at`. It is
    the spec's delete: the card leaves study and every listing through
    `_hide_deleted_cards`, and its `review` rows are untouched.
  - It is audited in the same operation group as the inserts.
  - 017's Delete is the same operation and reuses it.
  - The new card is inserted with a fresh FSRS state, so it starts as new and
    carries no schedule. Deck membership is per word, so nothing moves.
- **What the replacement copies:** everything fresh from `lexicon.db`, as any
  plan does: every slot, the hint (from this add's first sense picked, or the
  entry's first gloss), the prefix and `reflexive`. Nothing is copied from the
  old card. This is the simplest option. The cost: edits made to the old card
  (017, not built) are lost.
- **No tense can be dropped** from a card in this change. "(has cards)" rows are
  always kept, ticked or not. Removing a tense means deleting the card (017) and
  adding it again.
- **Confirm says nothing extra** when the card will be replaced. "(has cards)"
  on the tense step already says the card exists; that the new card starts as
  new is in the user guide.

---

## 8. Existing per-person rows: what breaks, and the remedy

**Fact.** Every conjugation card made since 013 has `{slot, forms: [...]}` and
no `slots`. Three new functions read `content["slots"]`: `_conjugation_rows`
(Study), `check_conjugation`, and `conjugation_tenses` (held tenses, and from
039 the identity key). So:
- The first such card that `NextCard` returns raises `KeyError` while its field
  rows are built, in the async `_next`. Textual ends the app with a traceback. Reviewed due cards come first
  and new cards oldest first, so any due or new per-person card makes Study
  unusable.
- Add word on a verb that has per-person cards raises the same `KeyError` in
  `PlanWordCards`' transaction. `DbTransaction.execute`'s broad catch turns it
  into a `StorageError`, so `_mark_existing` shows an error toast and leaves
  the screen. That verb can't be added to until the rows are gone.
- The schema, scheduling and every other card type are unaffected.

**Remedy (simplest, one-off, not code).** On each `learning.db` that holds
per-person cards (the phone's and any desktop copy), before first running the
037 build:

```sql
UPDATE card SET deleted_at = datetime('now')
WHERE card_type = 'conjugation' AND json_extract(content, '$.slot') IS NOT NULL;
```

Run it with the `sqlite3` CLI or Python's `sqlite3` module. It is the spec's
delete: the cards leave study and every listing, and their reviews stay. It is
reversible by setting `deleted_at` back to NULL. Meaning and Stammformen cards
are untouched; recreating `learning.db` would also work but loses them. It goes
in 037's PR description, not in the user guide, because it concerns
pre-release data only. The tests are unaffected: they build fresh databases.

The key is named `slots` rather than reusing `forms` so that an old row fails
loudly with `KeyError`. A reused `forms` key would hold a list, and could render
as a card with no fields that can never be answered.

---

## 9. What 017 and 021 must handle

The spec says both "must handle a multi-tense card". Neither issue's criteria
says so yet; that is user-owned wording (§11).

- **021 `check`, §8.1 status table**, new row: `conjugation` is changed unless,
  for every slot in `slots`, upstream `Entry.conjugation[slot]` lists the same
  forms, and `separable_prefix` is equal (spec). Only the card's own slots are
  compared. A person upstream gains later does not flag the card, since the
  card never asked it. The fingerprint is the canonical JSON of those slots'
  upstream forms plus the prefix.
- **021 §8.3 (b), accept upstream**, adds: conjugation overwrites the forms of
  its own slots, `separable_prefix` and `hint`. The per-field diff is one line
  per changed slot (`Präsens du: rufst an -> …`), so a multi-tense card is still
  one flagged card. The scheduling default is unchanged: a checked card whose
  expected answer changed resets to new.
- **017 edit, §9 card template:** a conjugation card's fields are `Hint:` and
  one line per slot it holds, labelled with tense and person (`Präsens ich: rufe
  an`), with several forms joined by ` / `. Validation: no empty form. Slots
  can't be added or removed by editing; adding a tense goes through Add word
  (§7). Delete reuses `delete_card`.

---

## 10. Files and commits

**037** (one card per verb):

| File | Change |
|---|---|
| `learning/content.py` | `slots` content; `_conjugation_card`; `word_hint`; `conjugation_tenses`; `CardPlan.held_tenses` |
| `learning/cards.py` | `conjugation` in `_ONCE_PER_WORD`; `held_conjugation_tenses` |
| `learning/answers.py` | `ConjugationCheck`; `check_conjugation` over all slots; `_check_slot`; the grade rule |
| `learning/study.py` | `answer_conjugation` takes the mapping, rates by the check, stores JSON |
| `use_cases/cards.py` | `PlanWordCards` plans inside its transaction, after reading held tenses |
| `use_cases/study.py` | `AnswerConjugation` signature; re-export `ConjugationCheck` |
| `tui/study.py`, `tui/harald.tcss` | `#conj`, `_conjugation_rows`, async `_next`, Enter routing, resize scroll, feedback, scroll home; `#conj` and `.tense` rules |
| `tui/addword.py` | step title; `_tense_have` from `held_tenses`; Confirm's request count |
| `tests/tui/helpers.py` | `assert_inside(screen, size, scrolls=False)`; `assert_focus_visible(screen)`: the focused widget lies wholly inside `#body`'s visible region |
| tests | per-person tests rewritten (§12) |
| `docs/user/study.md` | §13 |

Commits, each green:
1. The scrolling-screen test helpers. They are standalone, and nothing uses the
   new option yet.
2. The card end to end: content, planner, identity, held tenses, checker, grade
   rule, answering, use cases, the Study face and Add word, with their tests.
   This is the one wide commit. The content shape is produced in one place and
   read in five (Study face, checker, identity, held tenses, Add word marks), so
   a narrower commit either breaks a consumer or carries both shapes for a
   commit, and the commit rules exclude both. Its body should state the grade
   rule.
3. The user guide.

**039** (add a tense later):

| File | Change |
|---|---|
| `learning/content.py` | `plan_word_cards(…, held_tenses)`: the union |
| `learning/cards.py` | tense-set key; `delete_card`; `create_word_cards` deletes the live conjugation card when the plan holds one |
| `use_cases/cards.py` | passes the held tenses to the planner |
| `docs/user/study.md` | "Adding a tense later" |

Commits: (1) union, key, `delete_card` and replace-on-create, with component
tests; (2) docs.

---

## 11. Issue scope and order

- **037 takes over 039's first criterion.** Once a verb has one card, 013's
  "(has cards)" trick stops working, so 037 has to replace it. The replacement
  is the held-tenses read, which is exactly 039's criterion 1. 039 keeps it as a
  regression check.
- **037 gains** the test-helper change, the removal of the per-person code and
  tests, and the one-off remedy of §8, which must be run on the phone when 037
  is installed.
- **039 shrinks** to the union, the tense-set key, `delete_card` and
  replace-on-create, plus its docs paragraph.
- **Order:** 037 first. Then 038 and 039 in either order. 038 needs only a
  card with four tenses, which 037 makes, and 039 doesn't build on the layout,
  so it needn't wait for 038's verdict. If 038 fails, the layout is revisited in
  §6 only; content, checker and 039 stand.
- **013 is superseded** and kept as the record (spec).
- **015** is unaffected, except that §7.12's burying slowdown no longer exists.
  A verb's card takes one cap slot (spec).
- **017 and 021**: their criteria should say a conjugation card holds several
  tenses (§9). The wording is the user's to change.
- **§15's table** gains: `037 one conjugation card per verb | this design §3–§6,
  §8 | supersedes 013`; `038 check on the phone | §6 row budget | by hand,
  after 037`; `039 add a tense later | §7 | after 037`.

---

## 12. Tests

- **Unit** (`tests/unit/test_answers.py`): the rule at 0, 2 and 3 wrong on a
  two-tense card, and at 3 wrong on a one-tense card ("whatever the tenses");
  an empty field counts as wrong; digraphs, two auxiliaries, the reflexive
  pronoun and the missing prefix carried over per field. **039:** the union is
  in `TENSES` order and is empty when nothing is ticked.
- **Component** (`tests/component/test_card_use_cases.py`):
  - `anrufen` with Präsens and Perfekt plans one card with 12 slots, and
    `rufe an` and `habe angerufen` are right;
  - a 3rd-person-only verb gets a two-slot card and the refusal names the rest;
  - a verb with no table gets no card and every tense is named;
  - a second request is dropped (037);
  - `AnswerConjugation` writes one review with the JSON answer and the rule's
    rating;
  - `held_tenses` reflects the live card.
  - **039:** the spec's criterion (live Präsens + Perfekt with reviews, tick
    Präteritum: one live card, new, three tenses, every old review row still
    there, the old card's `deleted_at` set); ticking only held tenses, or only a
    formless tense, leaves the card alone.
- **Pilots** at `SIZES` (40×30, 40×12, 100×30): a two-tense `anrufen` card.
  - Typing all 12 fields with Enter moves focus each time, and
    `assert_focus_visible` holds after every move.
  - A resize from 40×30 to 40×12 with focus on field 8 keeps it visible.
  - The last Enter checks.
  - The feedback starts with the verdict; the note shows once on a wrong
    Präsens field and not on a wrong Perfekt-only card.
  - `assert_inside(…, scrolls=True)` checks widths.
  - Add word: the step title, "(has cards)" from the live card, and
    `1 x Conjugation`.
- **By hand:** 038.

---

## 13. User guide (`docs/user/study.md`)

- Lines 19–20: "Verbs also get a **Stammformen** card and offer tenses (none
  ticked). All ticked tenses go into one **conjugation** card."
- Lines 33–34 (refusals): a person with no form is left out and named at
  Confirm. A tense with no forms is left out. If none has a form, the card is
  refused.
- Line 58: `| Conjugation | type every person of each tense, enter between
  fields | Again, Hard or Good, by Harald |`.
- Lines 79–81: keep the pronoun rule, and add that `enter` moves to the next
  field and checks on the last.
- "How a checked answer is graded": a conjugation card counts its wrong forms,
  an empty field counting as wrong: none is Good, 1 or 2 Hard, 3 or more Again.
- **039:** a later Add word marks the card's tenses `(has cards)`. Ticking
  another tense replaces the card with one holding all of them. The new card
  starts as new, and the old card's history is kept.
- Examples use the sample lexicon's words (AGENTS.md). There are no console
  blocks and no key-table changes.

---

## 14. Decisions by category

### 14.1 State and data lifecycle
- **Add word is one transaction** (`CreateWordCards`, §7.3), now including the
  delete of the replaced card (039). The old card's delete and the new card's
  insert commit together or not at all, so zero or two live conjugation cards
  are never observable. Both are audited in one operation group (§7.8), so the
  replacement could later be undone from the log.
- **Planning reads, never writes.** `PlanWordCards` reads held tenses and live
  keys in one read-only transaction (no operation group is created, §7.7).
- **Answering:** nothing is written until the last Enter. Then one grade
  transaction writes one review row and the schedule. A kill with fields half
  filled loses only the keystrokes on screen (spec). The card is larger, but
  "at most the card on screen" still holds.
- **Auditable and replayable:** the JSON answer plus the card's content let any
  field's verdict be recomputed. Content changes only through 017 and 021, both
  audited with old values.
- **No schema change, no Alembic revision, no content migration** (the user's
  decision). Old rows: §8.

### 14.2 Error propagation
- The checker and planner return values: `ConjugationCheck`, and `Refusal` as
  plan data. Neither can fail.
- `learning/` returns `LearningDbError` (`StorageError`, `CardNotFound`) through
  the use cases unchanged. The TUI shows a toast, and the card keeps its rows
  and typed values. No new error type, and no new broad catch: the AGENTS.md
  seams are unchanged.
- The TUI knows `ConjugationCheck` and `FieldCheck` through `use_cases.study`
  re-exports, and the slot vocabulary through `lexicon.model`, as the layering
  test allows. It sees no session.
- Old per-person rows raise `KeyError`. Handling them is not designed, by the
  user's decision (§8).

### 14.3 Concurrency and ownership
- Single-threaded. The Textual event loop runs the study screen, and the awaited
  mount runs on the same loop. The TUI is the only writer of `learning.db`;
  `harald-cli backup` reads under WAL as before.
- `StudyScreen` owns `_card` and `_feedback`. `#conj` owns the field rows, which
  live only for one card. State is reset before the mount is awaited, so a
  repeated Next during it is refused.
- No shared mutable state is added.

### 14.4 Reuse
- **Used, not rebuilt:**
  - `answer_matches` and the reflexive acceptance, as `_check_slot`;
  - `FieldCheck`, `_field_lines`, `_answer_checked`, `grade_card`;
  - `CardPlan`, `Refusal` and the refusal text;
  - `drop_live_duplicates` and `_key`, `_ONCE_PER_WORD`;
  - `CreateWordCards`' transaction, `crud_update` auditing, and the
    deleted-card global criteria;
  - `PERSONS` and `TENSES`;
  - `.field` / `.field-label` CSS, the tap guard, and `#cont`.
- **Bought from Textual:** focus-driven scrolling (`set_focus` → `scroll_to_center`).
- **Factored for the next piece of work:**
  - `delete_card`, for 017's Delete;
  - `assert_inside(scrolls=…)` and `assert_focus_visible`, for any study state
    that may scroll (D42's German → English measurement could use the latter);
  - `held_tenses` on the plan, if Confirm ever needs to say more about an
    existing card.

### 14.5 Extension points
None new. The threshold is one expression (spec risk 2 names the likely
revision). The offered tenses are `TENSES`. Because `slots` is keyed by the
§3.2 slot vocabulary, an imperative (§7.12 decision 2, if ever wanted) would be
two more slot keys with no change to the content's shape. That is a property of
the shape, not a hook.

### 14.6 Build vs. buy
- **Scrolling to the focused field:** bought. Textual's `set_focus` covers every
  focus change. It does not re-scroll on a terminal resize, so `on_resize` adds
  one call.
- **Paging tenses:** `TabbedContent` / `ContentSwitcher` were evaluated. The spec
  fixes one page that scrolls.
- **Fields in a grid:** `DataTable` was evaluated. Its cells are not editable
  Inputs.
- **Everything else** is Harald's own: wiktextract's forms, fsrs' `Rating.Hard`,
  and SQLAlchemy JSON for the slot map. Nothing to buy.

### 14.7 Abstractions introduced
- `ConjugationCheck`: the result now carries a grade and many field verdicts.
  `FieldCheck` holds one, and `StammformenCheck` has no rating.
- `CardPlan.held_tenses`: Add word must show the live card's tenses, which the
  plan can no longer imply once a verb has one card.
- `conjugation_tenses(content)`: the card's tenses are derived. Identity and
  held tenses both need them, and two copies of the derivation could disagree.
- `delete_card`: the first writer of `deleted_at`, which must be audited like
  any update. 017 needs the same operation.
- `word_hint()`: `PlanWordCards` must know the word before it plans. This is an
  extraction of an existing expression.
- `_conjugation_rows()`: the rows vary per card, so `compose` can't build them.
  This is a plain function, not a widget class.
- **Not introduced:**
  - a per-tense result type (`fields` grouped by the `TENSES` walk);
  - a widget subclass for the rows;
  - a new use case for held tenses (it rides on `PlanWordCards`);
  - a new error type, module or table.

### 14.8 Alternatives rejected
- **Converting or reading old per-person cards** (an Alembic data revision, or
  code accepting both shapes). The user ruled both out. Practising a migration
  is a possible side quest.
- **A partial unique index**, `UNIQUE(word_id) WHERE card_type = 'conjugation'
  AND deleted_at IS NULL`. It needs revision 0002, which fails on any database
  still holding per-person rows: exactly the data handling ruled out. One
  insertion path with a single writer keeps the invariant.
- **`forms` as the slot map's key.** Old rows would read as a list and could
  render an unanswerable card instead of failing loudly (§8).
- **A nested `{stem: {person: forms}}` content.** The flat slot map mirrors
  `Entry.conjugation` and §3.2, so `check` compares key by key and nothing is
  split or joined.
- **Storing a `tenses` list.** It is redundant with the slot keys.
- **`" | "`-joined answers, as on Stammformen.** They are positional, so reading
  them needs the order rule, and a typed `|` would corrupt them. JSON names
  each slot.
- **84 field rows pre-composed** and shown or hidden per card. That composes
  about 250 widgets on every Study open, even with no conjugation card due.
  Mounting per card costs only when one is shown.
- **Making `#fields` dynamic for every card type.** It churns Stammformen and the
  meaning cards for no requirement.
- **The union computed in the TUI.** It is a rule, the spec's criterion is at
  the use-case level, and front-ends carry no rules.
- **Carrying the old card's id in the plan for the delete.** Re-finding the
  word's live conjugation card inside the create transaction is simpler, and
  keeps the one-card invariant in the function that inserts cards.
- **Copying the old card's forms into the replacement.** It is more code, and
  the user dropped the question. A fresh plan is what every add does.
- **Pre-ticking "(has cards)" rows and letting an untick drop a tense.** That
  needs untick semantics the spec doesn't ask for.
- **A Confirm line warning of the replacement.** The user dropped the question,
  and "(has cards)" already shows the card exists.
- **Verdict last, as on Stammformen.** On a scrolling card it would be
  off-screen.
- **Feedback with only the wrong rows.** The spec marks wrong rows among all of
  them, and the whole paradigm is what the card drills.
- **A `Check (enter)` button on the card.** Enter on the last field suffices,
  and §12.5 left typed cards without one.
- **A blank row between tense blocks.** It costs a row per tense at 40×12; bold
  names separate the blocks.
- **Per-tense review rows or sub-grades.** The spec asks for one row per check
  (risk 3 records the cost).

---

## 15. Left unspecified by the spec: the readings taken

None blocks a slice. Each is decided here and can be vetoed.
1. **"Covering all ticked tenses" means the held tenses plus the ticked ones.**
   The spec's testable criterion (tick Präteritum, get three tenses) requires
   it; the Goals wording alone could be read as the ticked ones only.
2. **The Hard verdict's wording**, `2 of 12 wrong - graded Hard`, and **verdict
   first** in the feedback (§6). The spec gives neither.
3. **The answer's storage format** is a JSON object by slot. The spec asks only
   that it hold every typed field.
4. **Resizing keeps the focused field visible** (the soft keyboard rising). The
   spec's "never hidden" is read to cover the resize as well as Enter.
5. **021 compares only the card's own slots** (§9). A person upstream gains
   does not flag the card. That is 021's design step to confirm.

The add-a-tense corner cases the user removed from the spec (what the
replacement copies, unticking, a formless new tense, a Confirm warning) are
settled in §7 by the simplest option. They are not open questions.
