# [feat] Pair English and German picks per usage at Confirm

For each ticked usage, English picks need a German pick of the same usage and
the other way round. Confirm names each usage that lacks its partner and
Create stays disabled until it is resolved. Depends on 040.

Spec: `dev/specs/spec-revision-reflexive-transitive-picks.md`

## Acceptance Criteria

- `freuen` with transitive and reflexive ticked, English 1 picked under
  transitive and German [1] under reflexive: Confirm names both transitive and
  reflexive as lacking a partner, and Create is disabled.
- A usage passes when it has picks in both editions, or when the other edition
  lists nothing under it.
- Create enables once every named usage gets its partner or loses its picks.
- The user guide describes the pairing rule.

## Review 2026-12-26
- The `Spec:` line points to `dev/inbox/`; the spec is frozen in `dev/specs/`.
