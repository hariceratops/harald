# [feat] Study one conjugation card per verb

Add word makes one conjugation card per verb, holding every ticked tense, and
the study screen checks and grades it as one card. This supersedes the
per-(tense, person) cards of issue 013. Existing per-person cards are not
converted.

Spec: `dev/inbox/spec-revision-single-conjugation-card.md`

## Acceptance Criteria

- Adding `anrufen` with Präsens and Perfekt ticked creates exactly one
  conjugation card with 12 fields, counted as one card at Confirm. `rufe an`
  and `habe angerufen` are among the right answers.
- The card shows `infinitive - hint`, then one block per tense in the tense
  list's order, each with a labelled field per person.
- Enter moves to the next field and checks the card on the last one. The page
  scrolls and the focused field is never hidden.
- Each field is checked as a conjugation answer is today.
- Counting wrong forms across the card, an empty field counting as wrong: none
  is Good, 1 or 2 is Hard, 3 or more is Again. One review row stores every
  typed field.
- The feedback marks each wrong row and shows the expected form under it. The
  main-clause note for separable verbs shows at most once per card, under its
  current condition.
- A person with no form is left out and named at Confirm. A tense with no forms
  is left out and named. If no ticked tense has a form, the card is refused and
  named.
- Add word on a verb that has a conjugation card shows that card's tenses as
  "(has cards)".
- A two-tense card studies at 40x30, 40x12 and 100x30.
- `docs/user/study.md` describes the one card per verb.
