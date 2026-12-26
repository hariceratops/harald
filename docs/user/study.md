# Cards and study

Everything here runs in the TUI:

```sh
harald
```

Cards live in `learning.db`, created on first use. Harald refuses one written
by a newer version.

## Add a word

Open an entry (`l`, search, pick a result), then press `a`.

Add word is one page, with a heading per section: English senses, then German
definitions, then tenses for a verb. A section with nothing to offer is left
out.

- English senses: each gives a **German → English** and an
  **English → German** card.
- German definitions: each gives a **German → German** card.
- Verbs also get a **Stammformen** card and a Tenses section (none ticked).
  All ticked tenses go into one **conjugation** card for the verb.
- Nouns get no article card. The article is part of the answer.

`space`, `enter` or a tap ticks a row. The Create button counts the cards as you
tick. The status after the last section lists them by type, and Create stays off
while nothing is ticked. `end` goes to the last row and shows the status, and
`pgup` / `pgdn` move a screen. Nothing is written until you create, so `esc`
costs nothing.

Verbs with usage labels still add in steps for now: `n` goes on and `b` back.

A verb whose senses are labelled with two or more usages (transitive,
intransitive, reflexive, impersonal) starts with a usage step. Tick one or
more.

- The pickers then list only the senses of the ticked usages, under a heading
  for each.
- A sense without a usage label is listed under every usage.
- A sense listed twice is ticked in both places and gives its cards once.
- A picker with nothing under the ticked usages says so, and `n` moves on.

For each ticked usage, English senses need a German definition of the same
usage, and the other way round, unless the other picker lists nothing under it.
The confirm step names a usage that lacks its partner, and Create waits until
it has one or its picks are gone.

Going back and changing the usages unticks the senses no longer listed, and
drops their notes.

<!-- docs: keys add-word -->
| Key | Does |
|---|---|
| `space` / `enter` | tick or untick a row |
| `h` | add a note to the row |
| `c` | create the cards |
| `end` | last row and the status |
| `pgup` / `pgdn` | a screen up or down |
| `n` / `b` | next / back (verbs) |
| `esc` | cancel |

- Rows that already have cards are marked `(has cards)`.
- A verb whose data lacks a principal part is refused the Stammformen card,
  and the status names the missing forms.
- On the conjugation card, a person with no form is left out, and so is a tense
  with no forms. The status names them. If no ticked tense has a form,
  the card is refused.

### Adding a tense later

Adding the same verb again marks the tenses its conjugation card holds
`(has cards)`. Tick another tense, say Präteritum on `anrufen`, which holds
Präsens and Perfekt, and Harald replaces the card with one holding all three.
The new card starts as new. The old card leaves study, and its review history is
kept. A tense can't be taken off a card this way.

## Notes

- `h` on a sense opens a one-line note, up to 36 characters:
  `to call someone on the phone`.
- `enter` keeps it and marks the row `+ note`. An empty `enter` removes it.
  `esc` leaves it as it was.
- If the note contains the word itself, the box warns
  `Contains the word - Enter keeps it`. The note is still kept.
- A sense that already has cards takes no note.
- The note shows as a dim row under the part of speech, on both sides of the
  card, until you grade it.

## Study

Press `s` on Home. Cards come due by FSRS. Each grade is saved at once, and a
summary ends the session.

| Card | You | Grades |
|---|---|---|
| English → German, German → German | type the word, `enter` | Again, Hard or Good, by Harald |
| German → English | type a guess, `enter`, then grade | `1` Again, `2` Good |
| Stammformen | type three forms | Again or Good, by Harald |
| Conjugation | type every person of each tense, `enter` between fields | Again, Hard or Good, by Harald |

<!-- docs: keys study -->
| Key | Does |
|---|---|
| `enter` | check the answer, then go on after the verdict |
| `space` | go on after the verdict |
| `1` / `2` | Again / Good on a self-graded card |
| `esc` | end the session |

- An empty answer counts as not knowing: Again.
- On a touch screen the same actions are buttons.

## Typing a word

- Nouns with a known gender take the article: `der Hund`. The field reads
  `Art. + noun`.
- Other words are typed alone: `laufen`. Names and nouns with no stored gender
  are typed without an article too, and the field reads `Word`.
- A verb may start with `sich`: `sich beeilen`.
- `ae`, `oe`, `ue`, `ss` count for `ä`, `ö`, `ü`, `ß`.
- Conjugation cards: no subject pronoun. Type `rufe an`, not `ich rufe an`. On a
  reflexive verb the reflexive pronoun is accepted after the first word:
  `freue` and `freue mich` both count.
- A conjugation card shows each of its tenses as a block with a field per
  person. `enter` moves to the next field and checks the card on the last one.
  The page scrolls to keep the field you are in on screen.
- Stammformen cards: 3rd person singular, Präteritum, Perfekt, such as
  `ruft an`, `rief an`, `hat angerufen`. Move between fields with `enter`.

## How a checked answer is graded

| You typed | Grade |
|---|---|
| the right word | Good |
| the right word, wrong or missing article | Hard |
| a wrong article again on the same card | Again |
| a one-letter slip that is not itself a German word | Good, with the right spelling shown |
| wrong capitalisation, other case is not a word | Good |
| wrong capitalisation, other case is a word (`essen` for `Essen`) | Again |
| another German word of the same part of speech | one retry |
| the right word on the retry | Hard |
| anything else, or nothing | Again |

- Slips: one wrong, missing, extra or swapped letter in words of 5 to 9
  letters, two in longer words, none in words of up to 4 letters.
- The retry shows a hint and clears the field: `Another noun. Try: H _ _ _`.
- A conjugation card is graded by how many of its forms are wrong, an empty
  field counting as wrong: none is Good, 1 or 2 is Hard, 3 or more is Again.
  Each wrong form is marked, with the expected one under it.
- A noun with no stored gender refuses a typed article: the card says so and
  you type again, ungraded.
- Checking needs `lexicon.db`. If it has gone, study returns to Home with a
  message.

## Audit your grades

After 200 checked reviews or two weeks, see how often Harald failed you
wrongly. Work on a copy:

```sh
cp ~/.local/share/harald/learning.db /tmp/learning-copy.db
python3 dev/audit/checked_answers.py /tmp/learning-copy.db
```

- It shows each failed answer beside the right one. Press `y` if you were
  right, `n` or `enter` if not, `q` to stop.
- It prints the share of checked reviews you marked `y`. Above 5%, the
  checking needs another look.
- It reads the copy only and stores nothing.
