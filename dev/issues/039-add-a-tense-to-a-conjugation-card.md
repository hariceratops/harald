# [feat] Add a tense to an existing conjugation card

A later Add word that ticks a new tense replaces the verb's conjugation card
with one holding all the ticked tenses. Depends on 037.

Spec: `dev/inbox/spec-revision-single-conjugation-card.md`

## Acceptance Criteria

- Add word on a verb that has a conjugation card shows that card's tenses as
  "(has cards)".
- Given a live `anrufen` card (Präsens, Perfekt) with reviews, ticking
  Präteritum leaves exactly one live conjugation card for `anrufen`. It is new
  and holds Präsens, Perfekt and Präteritum.
- The old card leaves study and every listing, and every one of its review rows
  is still there.
- The user guide describes adding a tense later.
