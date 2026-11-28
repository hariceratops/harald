# Spec revision: one conjugation card per verb

Flavor: minimal (single user, who is both operator and consumer).

Raised 2026-11-27 from the user's week of use: "importantly all conjugation going forward in single card since there is a card explosion now". Issue 013 makes six cards per ticked tense, so three tenses on ten verbs add 180 cards. The user decided the four questions below on 2026-11-27. They later decided how a tense added to an existing card behaves (recorded 2026-11-28; see "Adding a tense later" under Goals). Line numbers refer to `dev/specs/harald-v1.md` and `dev/design/harald-v1.md` as they are on main.

The user applies this after moving the spec out of `dev/specs/`.

## Overview

A verb gets at most one conjugation card. It holds every tense the user ticked for that verb, each as a block of six persons, and it is answered and graded as one card. The per-(tense, person) cards of issue 013 are replaced, in new adds and in the existing `learning.db`.

## Goals

- **One card per verb.** At Add word the user still ticks tenses from the 14, none ticked by default. All ticked tenses go into one conjugation card for that verb. Confirm counts it as one card.
- **Layout.** The card shows `infinitive - hint`, then one block per tense in the tense list's order. Each block has the tense name and six labelled fields: ich, du, er/sie/es, wir, ihr, sie/Sie. Enter moves to the next field, as on Stammformen, and Enter on the last field checks the card. The page scrolls, and the focused field stays visible. Everything fits at 40 columns.
- **Answers.** Each field is checked as a conjugation answer is today: the form without the pronoun, any form listed for that slot, exact apart from ae/oe/ue/ss for ä/ö/ü/ß, and the reflexive pronoun accepted after the first word. Separable verbs are split in simple tenses and joined in compound ones. There is still no trennbar badge or hint.
- **Grading.** Count the wrong forms on the whole card. An empty field counts as wrong.
  - none wrong: Good;
  - 1 or 2 wrong: Hard;
  - 3 or more wrong: Again.

  The feedback marks each wrong row and shows the expected form under it. The main-clause note for separable verbs shows at most once per card, and only under its current condition: a wrong answer in a tense whose forms end in the prefix.
- **Missing forms.** A tense block holds only the persons the data has. `nieseln` Präsens gets er/sie/es and sie/Sie. Confirm names the missing ones, as today (`Präsens (ich, du, wir, ihr)`). A ticked tense with no forms at all is left out and named (`Präteritum (all persons)`). If no ticked tense has a form, the card is refused and named.
- **Existing cards are replaced.** When `learning.db` is upgraded, every verb that has live per-person conjugation cards gets one new conjugation card. It holds the tenses those cards covered and the persons they had.
  - The old cards are deleted in the spec's sense: they leave study and every listing, and their review history is kept.
  - The new card starts as new, with no schedule carried over.
  - It is built from the old cards' own copies (forms, hint, separable prefix, reflexive flag), so the upgrade needs no `lexicon.db` and takes no upstream content.
- **Adding a tense later.** A later Add word on a verb that already has a conjugation card shows that card's tenses as "(has cards)". If it ticks a tense the card lacks, a new conjugation card covering all ticked tenses replaces the old card. Schedule and history go as on upgrade:
  - the old card is deleted in the spec's sense, and its review history is kept;
  - the new card starts as new, with no schedule carried over.

  What the new card copies, and the edge cases, are open questions 4-7.
- **Unchanged:**
  - the Stammformen card, which stays its own card;
  - the `conjugation` FSRS scope and card type;
  - the 14-tense list, with no imperative;
  - no notes on conjugation cards.

**Testable criteria**
- Adding `anrufen` with Präsens and Perfekt ticked creates exactly one conjugation card with 12 fields. `rufe an` and `habe angerufen` are among the right answers.
- On one card, no wrong forms grades Good, 2 wrong grades Hard, and 3 wrong grades Again, whatever the tenses.
- Take a `learning.db` with 12 per-person cards for `anrufen` (Präsens, Perfekt), 6 for `laufen` (Präsens), and their reviews. After the upgrade it has two live conjugation cards. Both are new, they hold those tenses, and every earlier review row is still there.
- Take a live `anrufen` conjugation card (Präsens, Perfekt) with reviews. A later Add word that ticks Präteritum leaves one live conjugation card for `anrufen`. It is new, it holds Präsens, Perfekt and Präteritum, and every review row of the old card is still there.
- An upgrade that is interrupted leaves `learning.db` as it was before.
- A two-tense card studies at 40x30, 40x12 and 100x30, and the focused field is never hidden behind the scroll.

## Non-Goals

- No per-tense or per-person conjugation cards, not even as an option.
- No schedule carried over from the old cards, on upgrade or when a tense is added later.
- No merging of Stammformen into the conjugation card.
- No change to which tenses are offered, and no imperative.
- No per-person choice within a tense.
- Building issue 015 (the new-card cap and sibling burying) is not part of this. A verb's conjugation card takes one cap slot however many tenses it holds.
- The other week-of-use findings are separate specs: the deck-creation page, leaner CLI output, stats, audio and reminders.

## Technical Approach

These are requirements. How to meet them is the architect's decision.
- The card's content is its own copy of every slot it asks, as today, so it studies whatever happens upstream. `harald check` treats the card as changed when any of its slots, or its separable prefix, differs from upstream.
- One review row per check. Its `answer` holds every typed field, so the audit and later optimisation can still see which forms failed.
- A grade is still stored the moment it is given. A kill while fields are half filled loses only those keystrokes. That is still "at most the card on screen", but the card is now larger.
- The upgrade is the first real `learning.db` migration of stored cards. It is all or nothing, and the backup written before any upgrade (issue 010) still applies.
- Hard now comes from conjugation cards as well as meaning cards. The summary already counts Hard as answered correctly.

## Open Questions and risks

1. **Usability of N × 6 fields at 40x12 in Termux.** The soft keyboard covers about half the screen. Stammformen's three fields were never checked by hand there. With four tenses the card has 24 fields. Check by hand on the phone before building on it. If it fails, the layout needs revisiting, not the one-card rule.
2. **"1 or 2 wrong" is lenient on large cards.** Two wrong forms out of 6 is a third of the card. Out of 24 it is a twelfth. Either way the grade is Hard, never Again. If the audit or real use shows weak tenses surviving on Hard, a proportional threshold is the obvious revision.
3. **Missed-tense granularity is lost to FSRS.** One schedule now covers every tense on the card, so a tense that keeps failing pulls the strong ones back with it. This is the cost of the user's choice, and it is recorded here so it can be revisited.

Items 4-7 follow from the decision on adding a tense later. The decision does not settle them, and they need the user's answer before this is applied.

4. **What the replacement card copies.** The newly ticked tense comes from `lexicon.db`. For the tenses the old card already held, the replacement could copy the old card's own forms, as the upgrade does, or take them fresh from `lexicon.db`. The same goes for the hint, separable prefix and reflexive flag, and for persons the old card lacked that upstream now has. A fresh copy takes upstream changes, and loses edits made to the old card (issue 017), without `harald check` ever reporting them.
5. **Unticking a "(has cards)" tense.** The rule says the new card covers all ticked tenses. It does not say whether the old card's tenses can be unticked at the later Add word, nor, if they can, whether the replacement drops them.
6. **A newly ticked tense with no forms.** Such a tense is left out and named. If every newly ticked tense is left out, the replacement would hold the same tenses as the old card but start as new. Whether the card is still replaced, or left alone, is not decided.
7. **Warning at Confirm.** Adding a tense throws away the card's schedule. Whether Confirm says that the existing card will be replaced and start as new is not decided.

## Lines to replace in `dev/specs/harald-v1.md`

**Lines 93-94**
- "On request, per verb, Harald also creates per-(tense, person) cards for tenses the user chooses." becomes "On request, per verb, Harald also creates one conjugation card holding the tenses the user chooses."

**After lines 95-96** ("Conjugation answers are typed and checked exactly…"), insert:
- "A conjugation card is graded by its wrong forms, an empty field counting as wrong: none is Good, 1 or 2 is Hard, 3 or more is Again. The feedback marks each wrong row with the expected form."

**Lines 136-145** (the per-(tense, person) bullet), replace with:
- "Conjugation cards: the user picks tenses per verb, and the verb gets one card holding all of them. Each tense is a block of six persons: ich, du, er/sie/es, wir, ihr and sie/Sie. The formal Sie is not a separate person, because sie/Sie shares the 3rd person plural form. There are 14 tenses: the indicative Präsens, Präteritum, Perfekt, Plusquamperfekt, Futur I and Futur II; Konjunktiv I in the present, Perfekt, Futur I and Futur II; and Konjunktiv II in the preterite, Plusquamperfekt, Futur I and Futur II. There is no imperative. The card shows `infinitive - hint`, then each tense with a field per person, on one page that scrolls; Enter moves to the next field. The user types each form without the pronoun, and any form the data lists for that slot is accepted."

**Lines 152-154**
- "If the data lacks a form for a (tense, person), only that card is refused, and the confirm step names it (for example `Präsens (ich, du, wir, ihr)`). The other cards are still created." becomes "If the data lacks a form for a (tense, person), the card leaves that person out and the confirm step names it (for example `Präsens (ich, du, wir, ihr)`). A tense with no forms is left out the same way."

**Lines 172-185, Study and card management**, add:
- "Per-person conjugation cards made before this change are replaced on upgrade by one conjugation card per verb, holding the tenses they covered. The new card starts as new; the old cards are deleted and their review history is kept."
- "If a later Add word ticks a tense that a verb's conjugation card lacks, a new conjugation card covering all ticked tenses replaces it the same way: the new card starts as new, and the old card is deleted with its review history kept."

**Lines 212-223, Testable criteria**, add the first four criteria from Goals above.

**Lines 354-355, open question 5**
- "Resolved; see the requirements on per-(tense, person) cards and separable verbs above." becomes "Resolved; see the requirements on conjugation cards and separable verbs above. Revised 2026-11-27: one card per verb."

**Open Questions**, add items 1 and 2 of "Open Questions and risks" above, and any of items 4-7 still open when this is applied.

Lines 146-151 (separable verbs), 155-156 (a card type refused over missing forms) and 174-176 (sibling burying by card type) stay as they are.

## What follows the spec

- Design, for the architect:
  - §7.4: lines 1833-1834, "Stammformen and conjugation: correct → Good, wrong → Again".
  - §7.12: decisions 1, 5, 6 ("on up to 84 cards per verb", lines 2522-2524) and 7 (lines 2560-2576).
  - §7.12 card content and dedupe identity, which is `(conjugation, slot)` today (lines 2578-2600).
  - §7.12 checker, answering and use case (lines 2618-2635).
  - §7.12 TUI and wireframes (lines 2637-2705).
  - §7.12 burying consequence (lines 2711-2718) and "no per-tense bulk delete" (lines 2720-2725).
  - §16: lines 7809-7811 and 7887.
  - §7.6: the first stored-card migration.
- Issues: 013 is superseded, and is kept as the record of what was built, as 011 was. A new issue covers this. 017 (card editing) and 021 (`check`) must handle a multi-tense card.
- User guide, `docs/user/study.md`: lines 19-20 (six cards per tense), lines 57-58 (the Conjugation row of the study table: "type one form", "Again or Good") and lines 79-81.
- README roadmap, which follows the briefs in `dev/inbox/`.
