# [feat] Changing the usage drops picks that no longer match

Going Back to the usage step and changing the ticked usages removes every sense
pick, and its note, that no longer matches. Depends on 040.

Spec: `dev/specs/spec-revision-reflexive-transitive-picks.md`

## Acceptance Criteria

- Tick reflexive, pick a reflexive sense with a note, go Back and tick only
  transitive: the sense is unpicked and its note is gone.
- Picks and notes that still match a ticked usage survive the change.
- The user guide describes that a usage change drops picks.

## Review 2026-12-26
- The `Spec:` line points to `dev/inbox/`; the spec is frozen in `dev/specs/`.
