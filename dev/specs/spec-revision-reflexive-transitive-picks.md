# Spec revision: consistent usage picks when adding a verb

Flavor: minimal (single user, who is both operator and consumer).

Raised 2026-11-30 as finding 8 of `dev/inbox/week-one-findings.md`: "If a verb is both transitive and reflexive then when user is creating card then it is possible to choose reflexive for German and transitive for English or vice versa." The user decided the approach on 2026-12-06: choose the usage first, then pick senses grouped by usage, English and German picks paired per usage. Line numbers refer to `dev/specs/harald-v1.md` and `dev/design/harald-v1.md` as they are on main.

The user applies this after moving the spec out of `dev/specs/`.

## Overview

Add word has two independent sense pickers, one per edition, because the editions number senses differently. Nothing stops an add from combining a transitive English sense (`freuen`, "to gladden") with a reflexive German definition (`freuen` [1], "Freude erleben"). Their cards then drill two different verbs. Usage labels are the only link between the editions, so a verb with more than one usage gets a usage step first. The pickers then group senses by the ticked usages, and every ticked usage that has English picks also needs German picks, and the other way round.

## Goals

- **Usage step.** For a verb whose senses carry at least two different usages, counting both editions, Add word starts with a usage step before the sense pickers. It offers whichever of transitive, intransitive, reflexive and impersonal occur on the verb's senses. The user ticks one or more. Other verbs, and every other part of speech, skip the step and keep today's flow.
- **What a sense matches.**
  - A sense matches each usage it is labelled with. `waschen` has one sense labelled intransitive, reflexive and transitive, and it matches all three.
  - An unlabelled sense matches any usage, in either edition, and is never hidden.
  - Only labels count. Usage is never guessed from definition text.
- **Grouped pickers.** The English and German pickers show only senses that match a ticked usage, grouped under each ticked usage. A sense that matches several ticked usages is listed under each. Picking it under any of them gives its cards once. The inline labels (`[reflexive] gloss`), notes and "(has cards)" marks stay as they are.
- **Pairs per usage.** For each ticked usage, picks come as a pair or group: English senses picked under a usage need at least one German definition picked under the same usage, and the other way round. The exception is when the other edition lists nothing under that usage. Confirm names every usage that lacks its partner (see Open Question 1).
- **Changing the usage.** Going Back to the usage step and changing it drops every sense pick, and its note, that no longer matches a ticked usage.
- **Empty picker.** If the ticked usages leave a picker with nothing to list, the picker says so and Next skips past it.
- Everything fits at 40 columns, as the rest of the wizard does. Nothing is written before Create.

**Testable criteria**
- `freuen`: English senses 2-5 are reflexive and 1 is impersonal and transitive. German [1] and [2] are reflexive and [3] is impersonal and transitive. The usage step offers transitive, reflexive and impersonal. Ticking only reflexive leaves English 2-5 and German [1] and [2] in the pickers.
- `freuen` with transitive and reflexive ticked, English 1 picked under transitive and German [1] under reflexive: Confirm names both transitive and reflexive as lacking a partner.
- `anziehen`: the German edition labels none of its definitions, so every German definition is listed under every ticked usage.
- `schlafen`: the only usage label on its senses is intransitive, so Add word has no usage step.
- Ticking reflexive, picking a reflexive sense, then going Back and ticking only transitive leaves that sense unpicked and its note gone.

## Non-Goals

- No change to the conjugation card's reflexive pronoun. It is still accepted when any English sense of the entry is reflexive, whatever was picked, and never required.
- No change to cards already in `learning.db` (pre-v1.0 rule).
- Usage is never inferred from German definition text such as "sich ...".
- No new labels on cards. The German -> German front and the Stammformen and conjugation hint stay as they are.
- No change for non-verbs.
- The Stammformen card and the tense step are still offered on every verb add, whatever usages are ticked.

## Technical Approach

These are requirements. How to meet them is the architect's decision.
- Usage comes only from the labels the importer already keeps (`transitive`, `intransitive`, `reflexive`, `impersonal` in `LABELS`). No new data and no rebuild is needed.
- Labelling is uneven, which is why unlabelled senses match any usage. On the current lexicon, for the 552 verbs with German definitions that the English edition labels both reflexive and transitive:
  - the English edition labels 93% of senses;
  - the German edition labels 56% of definitions;
  - 115 of these verbs (21%) have no German usage label at all.

  The gaps are in the source data, not dropped by the importer. The German edition marks reflexive much more often than transitive.
- German-edition-only headwords (no English entry) still get the usage step when their definitions carry two usages. No English picker means there is no pairing to check.
- The planner's input stays positional picks per edition. The usage step changes what is listed and checked in the wizard, not which cards a pick yields.

## Open Questions

1. **Does a missing partner block Create?** The user confirmed that Confirm names the usage that lacks a partner, and said an add "shall be always in pair or group". This spec reads that as blocking: Create stays disabled until each named usage gets its partner or loses its picks. If the user meant a warning only, Create stays enabled.
2. **Unlabelled senses dilute the pairing.** An unlabelled German definition matches any usage, so picking one satisfies the pairing for any ticked usage. That is the user's choice (never hide an unlabelled sense). On verbs whose German entry has no labels, such as `anziehen`, the pairing check therefore catches little. Revisit if real adds still come out mismatched.

## Lines to replace in `dev/specs/harald-v1.md`

**Lines 65-66**
- "The user picks senses from either edition, or both. The two pickers are separate because the editions number their senses differently." stays. After it, insert:
- "For a verb whose senses carry at least two usages (transitive, intransitive, reflexive, impersonal) across both editions, the user first ticks one or more usages. Both pickers then list only senses matching a ticked usage, grouped by usage; a sense matches each usage it is labelled with, and an unlabelled sense matches any. For each ticked usage, English picks need a German pick of the same usage and the other way round, unless the other edition lists none; Confirm names a usage that lacks one. Changing the usage drops picks and notes that no longer match. Usage is taken only from labels."

**Lines 212-223, Testable criteria**, add the first two criteria from Goals above.

## What follows the spec

- Design, for the architect:
  - §7.3 Adding a word (from line 1749), the bullet on the two separate pickers (lines 1774-1777).
  - The decision row "Add word as a three-step wizard" (line 5094): the wizard gains a step for some verbs.
  - §7.14 notes flow: notes dropped when a usage change unpicks their sense.
- Issues: a new issue covers this. 010 and 026 are the record of the pickers and notes as built.
- User guide, `docs/user/study.md` lines 14-21 (Add a word): the usage step, grouped pickers and the pairing rule. The `add-word` key table (lines 23-30) changes only if the step adds a key.
- README roadmap, which follows the briefs in `dev/inbox/`. Update the triage row for finding 8 in `dev/inbox/week-one-findings.md` to "Interviewed".
