# Spec revision: Add word on one page

Flavor: minimal (single user, who is both operator and consumer).

Raised 2026-11-30 as finding 1 of `dev/inbox/week-one-findings.md`: "We can have all the inputs needed by Harald to create a deck in the same page." Harald has no named decks, because issue 016 was never built, so "create a deck" means Add word. The user decided on 2026-12-26 that the finding asks for the Add word wizard on one page, and settled the layout, navigation and usage questions below. Line numbers refer to `dev/specs/harald-v1.md`, `dev/design/harald-v1.md` and `docs/user/study.md` as they are on main.

The user applies this after moving the spec out of `dev/specs/`.

## Overview

Add word is a wizard today: an optional usage step, the English senses, the German definitions with the tenses, then a Confirm step that lists the cards and refusals before Create. The user has to page forward to see what an add makes and page back to change it. This revision puts every input on one scrolling page with a heading per section. The summary the Confirm step shows moves into a status area that updates on every tick, beside "Create N cards". The Confirm step goes away. What a pick produces stays the same.

## Goals

- **Entry first.** For a headword with more than one entry, the "Add which entry?" modal still comes first, unchanged. The page opens on the chosen entry.
- **One page, headed sections.** In order: usage (only for verbs that get the usage step today), English senses, German definitions, and tenses (verbs only). A section with nothing to offer is left out. If the ticked usages leave a section empty, the section says so.
- **One scroll.** The sections share a single scroll. No list scrolls inside another. The focused row is always visible.
- **Live status.** A status area shows what the Confirm step shows today, recomputed on every tick and untick:
  - the cards to be created, by type, and their total;
  - the refusals with their missing forms, for Stammformen and the conjugation card's missing persons and tenses (`Präsens (ich, du, wir, ihr)`);
  - every usage that lacks its partner.
- **Footer.** The footer keeps Create and its card count visible at every scroll position. Create stays disabled while nothing is ticked, or while a usage lacks its partner.
- **Unticking a usage** drops at once every sense pick, and its note, that is no longer listed. This is the rule the frozen `dev/specs/spec-revision-reflexive-transitive-picks.md` applies when going Back, with no Back.
- **Kept from today:**
  - only the senses of the ticked usages are listed, grouped by usage;
  - English and German picks pair per usage;
  - all ticked tenses go on one conjugation card;
  - rows show "(has cards)" and "+ note", and `h` adds a note;
  - nothing is written before Create, so `esc` costs nothing;
  - everything fits at 40 columns.

**Testable criteria**
- `das Band`: after choosing das Band in the modal, one page shows the English and German sections. Ticking English 1 and German [2] shows "Create 3 cards" in the footer without leaving the page.
- `freuen`, with transitive and reflexive ticked, English 1 picked under transitive, and German [1] under reflexive: the status names transitive and reflexive as lacking a partner, and Create is disabled. Unticking transitive unpicks English 1 and drops its note at once, and the status then names reflexive only.
- `anrufen`: ticking Präsens and Perfekt changes the count without leaving the page, and the status lists one conjugation card.
- At 40x12 on the phone, Create and its count stay visible while scrolling to the last row of the longest section. The same holds at 40x30 and 100x30.
- `esc` from the page with picks made leaves `learning.db` unchanged.

## Non-Goals

- No named decks and no deck field on the page. Issue 016 and deck import and export stay separate work. The README roadmap row for decks is untouched.
- No change to which cards a pick produces.
- No CLI add.
- Nothing about cards that already exist beyond today's "(has cards)" marks (pre-v1.0 rule).
- No change to the "Add which entry?" modal.
- No change to the notes rules. A sense that already has cards still takes no note.

## Technical Approach

These are requirements. How to meet them is the architect's decision.
- The design rejected one scrolling form in §12.6 (line 5094): nested scrolling, focus jumps and scroll-into-view bugs, and about 4 rows per list at 12 rows. That decision is overturned by the user's choice, so the design has to answer each reason. One scroll with flat rows and no nested lists removes the nesting. Dropping the deck list removes one of the three lists.
- The planner's input stays positional picks per edition, with tenses and notes. The live status is the same `CardPlan` the Confirm step renders today (§7.3), recomputed on each change. On a verb with many senses and tenses the recompute must keep up with ticking at the phone's speed.
- The `n`/`b` keys and the per-step header lines lose their purpose. `space`, `h`, `c` and `esc` stay.

## Open Questions

1. **Moving through a long page at 40x12.** The user chose one scroll with headed sections, and no jump keys. On a verb with a usage section, 15 English senses, 10 German definitions and 14 tenses, reaching the tenses is a long scroll. Check by hand on the phone. If it is too slow, a key that jumps to the next heading is the obvious addition.
2. **Where the status area sits.** At 12 rows the status and the footer together may leave little room for the rows. Whether the status sits in the scroll (after the last section) or is pinned beside Create is for the design to settle, measured at 40x12.

## Lines to replace in `dev/specs/harald-v1.md`

**Lines 63-66** ("The user picks senses from either edition, or both…") stays. After it, and after the usage text the frozen reflexive and transitive spec inserts there, insert:
- "Add word is one scrolling page with a heading per section: usage (where offered), English senses, German definitions and tenses. A status area lists the cards to create, the refusals and any usage lacking a partner, and updates on every tick. The footer keeps Create and its count visible. Unticking a usage drops the picks and notes no longer listed at once."

**Lines 152-154**
- "…and the confirm step names it…" becomes "…and the Add word page names it…".

**Lines 212-223, Testable criteria**, add the first two criteria from Goals above.

Other briefs say "Confirm" or "the confirm step" for what is now the status area, and "going Back to the usage step" for unticking a usage. Read them that way when applying them:
- `dev/specs/spec-revision-reflexive-transitive-picks.md`, Goals and its inserted text;
- `dev/inbox/spec-revision-single-conjugation-card.md`, Goals and its replacement for lines 152-154.

## What follows the spec

- Design, for the architect:
  - §7.3 Adding a word (from line 1749): refusals "shown before the user confirms" become the live status; `CreateWordCards` takes no `deck_ids`.
  - The Add word wireframes and their notes (lines 4255-4355): the three-step wizard, the per-step header lines and "Nothing was ticked" line, and Step 3 with its deck list. The "Add which entry?" modal (lines 4244-4253) stays.
  - §12.4 reduced height: the Add word row and its 80x12 frames of steps 1 and 3.
  - §12.8 portrait: the Add word wizard row and the 40-column frames of steps 1-3.
  - The screen table row for Add word (line 3977).
  - §12.6, the decision row "Add word as a three-step wizard" (line 5094), revised with its reasons answered.
  - §7.14 notes flow, where a usage change drops notes without going Back.
- Issues: a new issue covers this. 010, 026 and 040-042 stay as the record of the wizard as built. Issue 016 (decks) is untouched.
- User guide, `docs/user/study.md`: Add a word (lines 12-39), which describes steps, `n` moving on and "the confirm step"; the `add-word` key table (from line 41), where `n` / `b` go; and the notes under it (lines 48-54) that say "the confirm step".
- README roadmap, which follows the briefs in `dev/inbox/`.
- Rename triage row 4 in `dev/inbox/week-one-findings.md` from "Deck creation page" to "One-page Add word", and mark it interviewed. Its open question for finding 1 is answered by this brief.
