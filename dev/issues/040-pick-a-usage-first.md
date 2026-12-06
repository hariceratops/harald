# [feat] Pick a usage first, then see only matching senses

When a verb's senses carry at least two usages across both editions, Add word
starts with a usage step. The user ticks one or more usages, and both pickers
list only matching senses, grouped by usage.

Spec: `dev/inbox/spec-revision-reflexive-transitive-picks.md`

## Acceptance Criteria

- `freuen` offers transitive, reflexive and impersonal. Ticking only
  reflexive leaves English senses 2-5 and German [1] and [2] in the pickers.
- A sense matches each usage it is labelled with (`waschen` matches all
  three). An unlabelled sense matches any usage, in either edition, and is
  never hidden: every `anziehen` German definition shows under every ticked
  usage.
- A sense listed under two ticked usages gives its cards once.
- `schlafen` (only intransitive), other verbs and non-verbs skip the step and
  keep today's flow.
- A picker left with nothing to list says so, and Next skips it.
- A German-only headword gets the step when its definitions carry two usages.
- The step and the grouped pickers fit 40 columns. Inline labels, notes and
  "(has cards)" marks are unchanged. Nothing is written before Create.
- The user guide (`docs/user/study.md`, Add a word) describes the usage step
  and the grouped pickers.
