# [feat] Verbs without a usage step get their tenses on the page

For verbs that are not offered a usage step, such as `anrufen` and `schlafen`,
the one-page Add word gains a tenses section. The status lists the single
conjugation card and any refusals with their missing forms. Depends on 043.

Spec: `dev/specs/spec-revision-one-page-add-word.md`

## Acceptance Criteria

- `anrufen`: ticking Präsens and Perfekt changes the count without leaving the
  page, and the status lists one conjugation card.
- A refusal (Stammformen, or persons and tenses of the conjugation card) is
  named in the status with its missing forms, for example
  `Präsens (ich, du, wir, ihr)`, and updates on every tick.
- All ticked tenses go on one conjugation card, as today.
- Verbs offered a usage step still open the wizard and behave as before.
- The user guide describes the tenses section and the refusals in the status.
