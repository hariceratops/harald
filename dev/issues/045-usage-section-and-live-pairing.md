# [feat] Usage section with live pairing, and the wizard removed

The one-page Add word gains the usage section and the usage-grouped pickers.
Unticking a usage drops the picks and notes no longer listed, at once, and the
status names every usage lacking its partner. With every headword on the page,
the wizard and its Confirm step go. Depends on 044.

Spec: `dev/specs/spec-revision-one-page-add-word.md`

## Acceptance Criteria

- `freuen` with transitive and reflexive ticked, English 1 picked under
  transitive, and German [1] under reflexive: the status names transitive and
  reflexive as lacking a partner, and Create is disabled.
- Unticking transitive unpicks English 1 and drops its note at once, and the
  status then names reflexive only. Picks and notes that still match a ticked
  usage survive.
- A usage passes when it has picks in both editions, or when the other edition
  lists nothing under it. Create enables once every named usage is resolved.
- Only the senses of the ticked usages are listed, grouped by usage, with
  unlabelled senses under every usage, as today. A sense listed under two
  usages gives its cards once.
- With no usage ticked, the English and German sections list nothing and say
  so.
- The wizard, the Confirm step and the `n` and `b` keys are gone. The
  `add-word` key table in the guide and `tests/docs/test_key_tables.py` match
  the keys that remain.
- The user guide describes the usage section, the live pairing rule and the
  drop on unticking, and no longer mentions steps or the confirm step.
