# Week-one findings

Raised 2026-11-27 after a week of real use. The user ran the phone build at `dc0abcc6` (PR #18, 2026-11-03); `main` was 48 commits ahead, only three of them touching `src/` (CLI help wording, reflexive pronoun accepted in conjugation answers, building the lexicon where Harald runs). Re-check each finding on current `main` before specifying it.

This is a brief, not a spec. Each row below becomes its own `product-owner` interview, in the order given. Nothing here is decided except finding 7.

## Findings, as the user wrote them

1. We can have all the inputs needed by Harald to create a deck in the same page.
2. Too much detail in the CLI and hard for scrolling. For example we can drop examples and references, especially the references.
3. The printing can be optimised so that pronunciation, plural, trennbar hint and type of word are on separate lines for readability.
4. We need statistics of learning, trends of progress and misses, possibly as a graph.
5. How about audio locally for pronunciation first, for hearing, later if possible for listening.
6. Daily reminder for practice.
7. Importantly, all conjugation going forward in a single card, since there is a card explosion now.

Raised later, 2026-11-30:

8. "If a verb is both transitive and reflexive then when user is creating card then it is possible to choose reflexive for German and transitive for English or vice versa." Never discussed before: reflexive verbs came up only for checking typed answers.

## Triage

| Order | Spec | Findings | State |
|---|---|---|---|
| 1 | Single conjugation card | 7 | Interviewed. PRD in `dev/inbox/spec-revision-single-conjugation-card.md`. Add-a-tense decided: a new all-tense card replaces the old one, history kept. Not frozen. |
| 2 | Consistent reflexive and transitive picks | 8 | Built (issues 040–042). Spec frozen in `dev/specs/spec-revision-reflexive-transitive-picks.md`. |
| 3 | Leaner lookup output | 2, 3 | Not interviewed. Might fit `change` if it stays a few rendering tweaks. |
| 4 | Deck creation page | 1 | Not interviewed. Overlaps `harald-data-and-modes.md`, which treats decks as import/export. |
| 5 | Learning statistics | 4 | Not interviewed. Review history already holds the data. |
| 6 | Practice reminder | 6 | Not interviewed. Likely phone-only. |
| 7 | Pronunciation audio | 5 | Not interviewed. Costs data size. |

## Open before each interview

- **2 and 3 (lookup output):** which surface (the `lookup` CLI output, the TUI entry screen, or both) do "examples" and "references" refer to? Which fields get their own line: pronunciation, plural, trennbar hint and word type is the working reading.
- **1 (deck page):** does "all the inputs needed to create a deck" mean one screen with name, source words and options instead of a multi-step flow?
- **4 (statistics):** which numbers (reviews per day, retention, misses per word or card type) and where they show. A graph at 40 columns means text bars or sparklines, not a real chart.
- **5 (reminder):** how a reminder reaches the phone. On Termux that likely means Termux:API notifications plus a scheduler.
- **6 (audio):** the source: an offline text-to-speech engine on the phone, or recordings. Data size is the cost; playback is the easy part. Listening practice comes later.
- **8 (reflexive and transitive):** the two pickers are separate by spec, because the editions number senses differently, so only sense labels can connect them. Check how reliably both editions label usage. Options put to the user, none chosen: show each card's usage; warn at Confirm when the picks differ; choose the usage before the senses. Related: the conjugation card accepts the reflexive pronoun if any sense of the English entry is reflexive, whichever senses were picked.

## Constraints

- The app implementation pause ended with this list. Work goes through `new_feature` per spec, not as one batch.
- The content pass on `docs/user/study.md` and `docs/user/getting-started.md` waits for the study-related specs (1 and 4 at least).
