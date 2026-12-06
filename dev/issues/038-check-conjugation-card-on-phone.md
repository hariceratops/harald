# [test] Check the conjugation card by hand on the phone

A card with several tenses may not be usable in Termux, where the soft keyboard
covers about half the screen. The user checks this by hand before more is built
on the layout. Depends on 037.

Spec: `dev/inbox/spec-revision-single-conjugation-card.md`

## Acceptance Criteria

- A card with two tenses and a card with four tenses are studied in Termux with
  the soft keyboard open: every field can be reached, seen while typing, and
  checked, and the feedback can be read.
- The result is recorded here.
- If the layout fails, the layout is revisited; one card per verb stays.
