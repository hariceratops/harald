# [feat] Add word on one page for words without verb options

Add word shows the English senses and German definitions as headed sections of
one scrolling page, with a live status of the cards to create, for headwords
that need no usage or tenses step. Verbs keep the wizard until 044 and 045.

Spec: `dev/specs/spec-revision-one-page-add-word.md`

## Acceptance Criteria

- `das Band`: after choosing das Band in the "Add which entry?" modal, one
  page shows the English and German sections. Ticking English 1 and German [2]
  shows "Create 3 cards" in the footer without leaving the page.
- The status area lists the cards to be created by type and their total, and
  updates on every tick and untick.
- Create is disabled while nothing is ticked.
- A section with nothing to offer is left out. The sections share one scroll
  and the focused row is always visible.
- `(has cards)` and `+ note` marks, the `h` note and the rule that a sense with
  cards takes no note are unchanged. The modal is unchanged.
- `esc` from the page with picks made leaves `learning.db` unchanged.
- The page fits 40 columns at 40x12, 40x30 and 100x30.
- The status sits in the scroll after the last section, and `end` shows it.
- `pgup` and `pgdn` move a screen and keep the highlighted row visible. The
  list never scrolls inside the page, and the highlighted row stays visible
  after a resize.
- Verbs still open the wizard and behave as before.
- The user guide (`docs/user/study.md`, Add a word) describes the page for these
  words.
