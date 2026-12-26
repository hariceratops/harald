# [feat] A long Add word page stays usable at 40x12

On a verb with many senses and tenses, the footer keeps Create and its count
visible while the page scrolls, and ticking stays fast. This settles where the
status area sits. Depends on 045.

Spec: `dev/specs/spec-revision-one-page-add-word.md`

## Acceptance Criteria

- On a verb with a usage section, 15 English senses, 10 German definitions and
  14 tenses, Create and its count stay visible while scrolling to the last row
  of the longest section, at 40x12, 40x30 and 100x30.
- The focused row is always visible, and no list scrolls inside another.
- The status area's place (in the scroll after the last section, or pinned
  beside Create) is decided by measuring at 40x12, and the design records why.
- Ticking recomputes the status without a delay a pilot test can see on the
  long verb.
- A check by hand on the phone is recorded in the issue: whether reaching the
  tenses is too slow without a jump key. If it is, a key that jumps to the next
  heading is a follow-up issue.
