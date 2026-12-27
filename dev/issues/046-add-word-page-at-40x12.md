# [feat] A long Add word page stays usable at 40x12

On a verb with many senses and tenses, the footer keeps Create and its count
visible while the page scrolls, and ticking stays fast. This confirms the
design's placement of the status area on the long verb. Depends on 045.

Spec: `dev/specs/spec-revision-one-page-add-word.md`

## Acceptance Criteria

- On a verb with a usage section, 15 English senses, 10 German definitions and
  14 tenses, Create and its count stay visible while scrolling to the last row
  of the longest section, at 40x12, 40x30 and 100x30.
- The focused row is always visible, and no list scrolls inside another.
- The status area, in the scroll after the last section as the design decides,
  is reachable on the long verb at 40x12 and leaves the rows room.
- Ticking recomputes the status without a delay a pilot test can see on the
  long verb.
- A check by hand on the phone is recorded in the issue: whether reaching the
  tenses is too slow without a jump key, whether ticking keeps up, and how long
  the long verb takes to open. If it is, a key that jumps to the next
  heading is a follow-up issue.
