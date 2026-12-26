# Harald v1: design

Spec: `dev/specs/harald-v1.md` (frozen). Issues: `dev/issues/001`–`027`.
Change 3 (typed meaning checks and sense notes, issues 023–027) was settled in
`dev/inbox/change3-typed-meaning-check.md`; its decisions are cited here by their
numbers in that brief's log (D1–D44, P1–P64, F1–F14).
Background read: `dev/inbox/harald-data-and-modes.md`. `german_learning_app_design.md`
is superseded, and only its rejected ideas matter here (see §14.8).

**Names used here.** The databases are `lexicon.db` (Wiktionary entries, the
search indexes and the Tatoeba pairs; formerly `dictionary.db`) and
`learning.db` (cards, phrases, decks and the review log; formerly
`user.db`). Their packages are `harald/lexicon/` and `harald/learning/`. The
spec, the issues and AGENTS.md use the new names too.

This document settles how v1 is built: module boundaries, both database
schemas, the build pipeline, lookup and search algorithms, the study loop, and
why each choice beat its alternatives. Where the spec leaves a question open,
the design says whether it is **blocked** (no answer is invented) or takes a
**provisional default** that the user can overturn cheaply. §16 collects
everything that needs the user's decision.

---

## 0. Verified facts this design rests on

These were checked against live data and package sources on 2026-10-18, not
assumed. The implementer can rely on them, and test fixtures should be cut
from the same records.

**kaikki / wiktextract, English edition** (`https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz`,
2.98 GB, `Last-Modified` and `ETag` headers present):
- One JSON object per line, serialised with `", "` / `": "` separators, so the
  bytes `"lang_code": "de"` appear verbatim. Some lines are redirect records
  (`{"title", "redirect", "pos"}`) with no `lang_code`.
- German verb `forms` come in two groups. Rows without `source` come from the
  head template: `läuft [present, singular, third-person]`, `lief [past]`,
  `gelaufen [participle, past]`, `sein [auxiliary]`. Rows with
  `source: "conjugation"` come from the full table, with tense tags
  `present`, `preterite`, `subjunctive-i`, `subjunctive-ii`, `perfect`,
  `pluperfect`, `future-i`, `future-ii`, `imperative`, plus
  `multiword-construction` on compound tenses (`ist gelaufen`), and
  `subordinate-clause` on separable verbs' dependent forms (`anrufe`).
- Separable verbs give main-clause forms already split: `ruft an`, `rief an`,
  with `angerufen` as the participle.
- Bookkeeping rows: `table-tags`, `inflection-template`, `class` (their `form`
  is not a word). Duplicate rows occur (`auxiliary` appears up to 4 times).
  Variant markers ride on real forms: `formal`, `rare` (on Konjunktiv II
  `riefe an`), `nonstandard`, `figuratively`, `poetic`. `error-unknown-tag`
  and `error-unrecognized-form` mark rows wiktextract could not fully tag.
- **There is no separate Sie row**, and the imperative has only 2sg (`lauf`,
  `laufe`) and 2pl (`lauft`). `formal` in this data is a register marker, not
  the Sie person. This matters for open question 5.
- Gender appears in every noun sense's `tags` (`masculine` / `feminine` /
  `neuter`) and in the head template (`de-noun`, arg `1` = `m,es:s,e`).
  Plural: head-template row tagged exactly `[plural]`, with variants carrying
  extra tags (`Hünde [error-unknown-tag, plural]`).
- Band has three English-edition noun entries (n `Bänder`, m `Bände`,
  f `Bands`), **two of which share `etymology_number` 1**. Gender plus plural
  is what tells them apart.
- Inflected forms also exist as their own entries (`lief`, a verb whose only
  sense has `form_of: [{word: laufen}]` and tag `form-of`): about 20% of
  German entries in a 40 MB sample.
- English entries carry German translations at the **entry level**
  (`translations[]` with `lang_code: "de"` and a `sense` string such as
  `"employ, apply"`), not per sense. In the sample, 3,950 English entries had
  German translations and none had them per sense.
- Examples: `{text, translation | english, type: example | quotation, ref?,
  bold_text_offsets}`.

**kaikki, German edition** (`https://kaikki.org/dictionary/downloads/de/de-extract.jsonl.gz`,
309 MB. The spec's filename is right, but it lives under `/dictionary/downloads/de/`,
not `/dewiktionary/`):
- About 1.0M `lang_code == "de"` records, of which about two thirds are
  form-of pages (`senses[].form_of`). Content entries have `pos` names that
  match the English edition (`noun`, `verb`, `adj`), entry-level gender in
  `tags`, and senses with `sense_index` (`"1"`, `"1a"`).
- Some senses have no `sense_index` and are headings (`Plural »Bänder«:`).
- Examples are `{text, ref?}` and untranslated. Band has 4 German-edition
  noun entries, matching the spec.
- Streaming and fully parsing the whole file took 81 s on the desktop.

**Tatoeba** per-language exports (`downloads.tatoeba.org/exports/per_language/`):
`deu/deu_sentences.tsv.bz2` (12 MB), `eng/eng_sentences.tsv.bz2` (25 MB) and
`deu/deu-eng_links.tsv.bz2` (3.5 MB, 585,892 links). That gives 585,745 usable
pairs. Formats are `id\tlang\ttext` and `deu_id\teng_id`.

**fsrs 6.3.2** (pure Python, MIT): `Scheduler(parameters=DEFAULT_PARAMETERS,
desired_retention=0.9, learning_steps=(1m,10m), relearning_steps=(10m,),
enable_fuzzing=True)`. `review_card(card, rating, review_datetime: UTC-aware,
review_duration: ms) -> (Card, ReviewLog)`. `Card(card_id, state, step,
stability, difficulty, due, last_review)` has `to_dict`/`from_dict`.
`Optimizer` is lazily imported and needs torch, which is irrelevant to v1.

**Textual 8.2.8**: `App.suspend()` is a context manager that hands the
terminal to a child process (`with self.suspend(): subprocess.run(...)`) and
raises `SuspendNotSupported` only on Textual Web.

**Termux**: `libsqlite` 3.54.1 is built with `--enable-fts5`. rapidfuzz ships
no wheel Termux's bionic Python can install (only manylinux, musllinux, macOS
and Windows), so on the phone it would need a C++ build from source.

**The build on the phone** (the user's run, 2026-11-03, a Pixel 9 in Termux):
`harald-cli build --fetch` fetched the sources in about 200 s and built
`lexicon.db` in about 460 s with the forkserver pool, about 11 minutes in
all against 7 m 14 s for the same command on the desktop (issue 009). Peak
free space, peak memory and throttling were not recorded; issue 009 still
asks for them.

**Measurements** (desktop, 979k folded German keys; the phone is assumed to be
about 3–5× slower):

| Candidate generation for fuzzy lookup | Size | Query time |
|---|---|---|
| FTS5 trigram, OR of query trigrams, bm25 | 21 MB | 45–1,553 ms |
| Plain trigram table, count ranking | 177 MB | 28–376 ms |
| Symmetric delete, distance 1, full key | 313 MB | <0.5 ms, misses multi-edit |
| **Symmetric delete, first 7 chars only** | **130 MB** | **0.2–15 ms** |
| rapidfuzz over all keys in memory | – | 790 ms load + 190–280 ms |

Reranking with a pure-Python banded OSA (Damerau) distance at k ≤ 2 took
0.4–52 ms per query, worst case on a `verschl…` compound with 3,311
candidates.

| Phrase search on 585k pairs (FTS5, porter) | Time |
|---|---|
| `"repeats itself"` (phrase) / `repeats itself` (AND) | 0.7 / 0.2 ms, 9 hits, top = "History repeats itself." |
| OR over all words of "and the pattern then repeats itself" | 429 ms, 151,890 hits |
| OR over only the uncommon words (`pattern OR repeats OR itself`) | 2.5 ms, same top hit |

**Added with the Alembic, Result and parallel-build revisions** (checked
2026-10-18):
- **SQLAlchemy 2.1.5** publishes a pure-Python wheel (`py3-none-any`), and
  greenlet is only in its `asyncio` extra. **SQLAlchemy 2.0.x** (kohle pins
  2.0.46) still requires greenlet on `aarch64`, which has no wheel Termux can
  use. Harald therefore requires `SQLAlchemy>=2.1`.
- **Alembic 1.20 and Mako 1.4** ship pure-Python wheels. **MarkupSafe 3.0.4**,
  Mako's dependency, has no pure wheel, but its sdist's `setup.py` retries
  without the C speedups when compiling fails, so on Termux it installs as
  plain Python if there is no compiler.
- Alembic imports Mako as soon as `alembic` is imported (through
  `alembic.util.pyfiles`). It accepts `package:dir` script locations through
  `importlib.resources`, but its source notes there are no tests for that path.
- **`VACUUM INTO` output is canonical.** Three builds with identical content
  (explicit ids, FTS built in one fixed step) but different row orders and
  table interleavings gave three different files before `VACUUM INTO` and one
  byte-identical file after it, on SQLite 3.45.
- **The real English dump** (2.98 GB, 2026-10-03) decompresses to 25.6 GB of
  JSON in 10.9M lines. The byte prefilter keeps 459,333 lines (2.0 GB), which
  yield 92,651 German content entries. Build-stage timings on the desktop (4
  cores, WSL2, 15 GB RAM) are in §3.7. The English edition gives 448,346
  distinct folded keys, which make 3.47M fuzzy-delete rows (60 MB), far fewer
  than the 2M keys first assumed.
- **Runtime cost of SQLAlchemy.** Measured with SQLAlchemy 2.0.46 from kohle's
  venv, run read-only: installing 2.1 here was not permitted, and the two
  import alike. The C extensions were on, then off, which emulates Termux's
  pure-Python install.
  - Fresh-interpreter medians over a 21 ms Python baseline: `sqlite3` with
    open and query +6 ms; `rich` +59 ms; SQLAlchemy Core with engine and query
    +186 ms; SQLAlchemy ORM with a declarative model and a session query
    +241 ms; `alembic.command` +278–296 ms; `textual.app` +172–179 ms. Turning
    the C extensions off made no difference to import time.
  - Per query, on a synthetic lexicon-shaped database (442k keys, 3.4M
    delete rows, FTS5 over 300k rows):

    | Query | sqlite3 | Core | ORM |
    |---|---|---|---|
    | fuzzy candidates | 57 µs | 116–124 µs | – |
    | FTS5 `MATCH … LIMIT 50` | 1.35 ms | 1.41–1.43 ms | – |
    | 3,000-row read | 1.2 ms | 2.1 ms (3.2 ms without C extensions) | – |
    | headword load (33 rows) | 63 µs | 236 µs | 1.3 ms (selectin relationships) |
  - The phone is assumed to be 3–5× slower than the desktop. That factor is an
    estimate for issue 009 to measure.
- **ORM for both databases, measured after the user's decision.** Same
  interpreter, C extensions off. These runs came in a slower machine state:
  the bare-Python baseline measured 51 ms here against 21 ms earlier on the
  same desktop.
  - **Cold lookup-shaped flow** (fuzzy candidates plus one headword load,
    with `rich` imported; medians of 9): `sqlite3` 205 ms, Core `text()`
    571 ms, ORM with 19 read-only mapped classes 827 ms.
  - **In-process breakdown of the ORM flow:** `rich` 117–140 ms; importing
    `sqlalchemy.orm` 361–407 ms; defining 19 mapped classes 42–44 ms;
    `configure_mappers` 22–24 ms; engine plus first fuzzy query (compiling
    the statement) 21–22 ms; first headword load with `selectinload`
    (compiling) 35–50 ms; both repeated from SQLAlchemy's statement cache
    3.6–5 ms.
  - **ORM grade transaction** (card update plus review insert, WAL,
    `synchronous=FULL`, commit per grade): median 6.4 ms, p90 7.7 ms.
  - **3,000 rows:** ORM entities 37 ms; a column select through the session
    11 ms.
  - **Machine-state drift** between sessions is about 2×, so benchmark
    comparisons must be normalised (§14.9).
- **Audited grade** (kohle-style `OperationGroup` plus two `Operation` rows,
  one carrying the before-state; WAL, `synchronous=FULL`): median 8.2–8.5 ms,
  against 7.5–8.0 ms without the audit rows, in two runs. That is +0.2–0.9
  ms, with the same single fsync.
- **Proper nouns (`pos == name`), measured on the 2026-10-03 dumps:**
  - **Entries:** 10,004 in the English edition (11,470 senses, 709 examples,
    20.4 MB of JSON lines) and 17,711 in the German edition (20,418 senses,
    39,274 examples, 56.3 MB). Against 92,651 and 180,551 content entries,
    that is about 10% of entries. The 40 MB sample's "a quarter" was skewed.
  - **A lexicon-shaped build without and with names** (entries, senses,
    examples, search keys, fuzzy rows): 203.3 MB → 214.9 MB vacuumed
    (+11.6 MB, +5.7%). Headwords grow by 22,367, search keys by 26,287
    (+4.8%), fuzzy rows by 196,107 (+4.6%). Parsing costs about 1.1 s more,
    and write time shows no measurable change (14.3 s → 13.7 s, noise).
  - **Precision.** Of 29,520 random single-edit typos of the 3,000 richest
    common lemmas, 5.88% already spell another common word exactly. Only
    0.38% spell a proper-noun-only key exactly, the one case where a name
    would rank first. Fuzzy candidate sets grow 2% (90.7 → 92.5 per query),
    still 0.05 ms per query.

**Added with the click revision** (checked 2026-10-20 in kohle's venv, click
8.3.1 on Python 3.12; nothing was installed into Harald's):
- **click 8.3.1 is a pure-Python wheel** (`py3-none-any`). Its only
  dependency is `colorama`, and only on Windows, so it passes the phone rule
  of §2.
- **Import cost.** `python -X importtime` puts `click` at 10.5 ms cumulative
  when `rich.console`, `rich.table` and `sqlalchemy.orm` are already loaded,
  which is the one-shot `lookup` situation. On its own it costs 32–39 ms,
  because it pulls in `enum`, `gettext`, `shutil`, `locale` and `uuid`,
  which `rich` and SQLAlchemy load anyway. The bare-Python baseline was
  45 ms in this session, the slower machine state.
- **Wall clock** (fresh `-I` processes, interleaved): importing the lookup
  set with click instead of argparse moved the median from 628 to 640 ms
  (N = 15), and from 612 to 638 ms (N = 30). Both differences sit inside the
  run's own p10–p90 spread of about 70 ms.
- **Behaviour §11.1 relies on**, read in click 8.3.1's `Command.main` and
  checked with a probe script:
  - with `standalone_mode=False`, `main` returns the command's return value,
    returns the code of an `Exit` (so `--help` gives 0), and re-raises
    `ClickException` and `Abort`;
  - `KeyboardInterrupt` and `EOFError` become `Abort` in both modes. In
    standalone mode that prints "Aborted!" and exits 1;
  - a group called with no subcommand raises `NoArgsIsHelpError`, a
    `UsageError` (exit 2). Unknown commands and missing arguments are
    `UsageError`s too;
  - the group callback runs **before** the subcommand parses its arguments,
    so it also runs for `harald lookup --help`;
  - an `envvar` whose value is the empty string counts as unset, which is
    how `HARALD_CONFIG` is treated today;
  - `click.edit` starts the editor through `subprocess.Popen(...,
    shell=True)` and reports failure by raising `ClickException`.

**Added with the Option revision** (checked 2026-10-24 in Harald's venv,
Python 3.12; nothing was written to the project):
- **Per-call cost** of returning a value and checking it, with `timeit`
  (best of 5):

  | Shape | Some | none |
  |---|---|---|
  | `T \| None` | 0.17 µs | 0.15 µs |
  | kohle's `Option` (frozen dataclass, `object()` sentinel) | 0.82 µs | 0.77 µs |
  | frozen, slotted, `none()` returning one instance | 0.68 µs | 0.31 µs |

  A frozen, slotted variant with a `bool` flag and a single `none` instance
  measured 0.67 µs for Some and 0.07 µs for `none` in a leaner harness. So
  the flag costs nothing over the sentinel, and an `Option.some` costs about
  0.5 µs more than returning the value.
- **The hot call sites, for scale:**
  - `parse_line` took about 104 µs per line on the fixture's 14 parseable
    lines. Real kept lines average about 280 µs (128 s of parse CPU over
    459,333 lines, §3.7).
  - `_table_slot` took 2.6 µs per call.
  - `osa_within` averaged 63 µs over five test pairs, one of them 16
    characters long. §0's rerank figure (52 ms over 3,311 candidates) puts
    the real average nearer 16 µs.
- **Pickling.** kohle's `object()` sentinel loses its identity in a pickle
  round trip: an unpickled `none()` reads as Some. A `bool` flag survives
  it.
- **Typing.** mypy's optional `truthy-bool` error code passes on today's
  code unchanged (33 files in `src`, 54 with `tests`). A prototype of the
  §14.10 shape, with a typed `ok_or` returning Harald's `Result`, passes
  `mypy --strict`.

---

## 1. Shape of the solution

```
on the device that runs Harald: the phone first (Termux), a desktop the same way

  kaikki.org, tatoeba.org ──build --fetch──► sources/  (about 3.4 GB; prune deletes them)
  sources/ ──build──► staging/ ──atomic rename──► lexicon.db  (read-only at runtime)
  learning.db (written only by Harald) ──backup --to PATH──► PATH/learning-<stamp>.db
```

- **Mobile first, one device at a time.** Each device that runs Harald
  builds its own `lexicon.db` with `harald-cli build --fetch` (§3.8) and
  keeps its own `learning.db`. Nothing syncs between devices: the spec rules
  out two-way sync and studying on more than one device. The only copy that
  leaves a device is a backup the user writes with `harald-cli backup --to
  PATH` (§10).
- One Python package, `harald`, with a `src/` layout, installed with uv, with
  the console scripts `harald` (the TUI) and `harald-cli` (§11).
- **The importer** (`harald.build`) is the only code that reads source files.
  Everything else reads `lexicon.db` through `harald.lexicon`. It runs
  as a task graph: worker processes parse sources into shard files, and one
  writer merges them, with byte-deterministic output (§3.5, §3.7).
- `harald.lexicon.schema` is the contract between the two: DDL,
  `SCHEMA_VERSION`, and the vocabularies both sides interpret (slot names,
  folding rules, the fuzzy key algorithm).
- `learning.db` is owned by `harald.learning`. Cards are self-contained copies. The
  link back to the lexicon is a re-resolvable hint, never a row id. It is
  accessed through SQLAlchemy with kohle's infrastructure (declarative models,
  `UnitOfWork`/`DbTransaction`, `DbTransactionContext`, and its audit trail,
  §7.8), in mirrored module paths so a later lift into a shared package stays
  cheap (§7.7, informational). Its schema
  evolves through Alembic revisions shipped inside the package (§7.6).
- `lexicon.db` is read through the SQLAlchemy ORM as well: one data-access
  style, the user's choice. It sits behind the `lexicon/` package
  interface, so callers never see a `Session` (§4.4). The startup cost is
  watched by a benchmark harness with explicit budgets and a per-path Core
  fallback (§14.9). The build is the one place that writes through stdlib
  `sqlite3`, and its schema still comes from the same table definitions
  (§3.5).
- Operations that can fail return `Result[T, E]` with `Exception` subclasses
  as error values. Only six named seams turn arbitrary exceptions into `Err`
  (§14.2). A value that may be absent is an `Option[T]` wherever a public
  function or a use case returns it (§14.10).
- The CLI (click) and the TUI are thin front-ends over the same use cases
  (`harald.use_cases`, §11.2). This is kohle's layering: front-ends call use
  cases, use cases compose the per-database packages (`lexicon/`,
  `learning/`, `build/`), and only those packages touch a session, a
  connection or a file. Both front-ends display lookups through one concrete
  Rich rendering (`harald.render`). That is not a Renderer abstraction: Rich
  is Textual's own rendering type, so there is nothing to swap.

---

## 2. Package layout

```
pyproject.toml          name = "harald", scripts: harald = "harald.cli:main",
                        deps: textual>=8.2,<9 ; fsrs>=6.3,<7 ; rich>=14 ;
                              alembic>=1.18 ; SQLAlchemy>=2.1,<2.2 ; click>=8.3,<9
                        (nothing else at runtime;
                        rich comes with textual, declared because render.py imports it;
                        SQLAlchemy is pinned to 2.1+ because 2.0 pulls greenlet on aarch64, §0)
alembic.ini             dev only, not in the wheel: script_location = src/harald/learning/migrations
src/harald/
  __init__.py
  __main__.py           python -m harald
  cli.py                click group; each command loads config, opens handles, calls one
                        use case and renders; use-case modules imported lazily (§11.1)
  config.py             Config dataclass, XDG paths, TOML loading
  text.py               fold(), answer_matches(), tokenize(): shared normalisation
  render.py             model dataclasses -> Rich renderables (CLI and TUI)
  editor.py             $EDITOR key/value template loop (phrase entry, card edit)
  core/result.py        Result[T, E] (mirrors kohle/core/result.py; shared candidate, §7.7)
  core/option.py        Option[T] (mirrors kohle/core/option.py; typed, picklable flag; §14.10)
  db/connection.py      make_engine(path, pragmas), make_session_factory(engine), PRAGMA
                        connect hook (mirrors kohle/db/connection.py, as a factory; §7.7)
  infrastructure/       mirrors kohle/infrastructure/, including its audit trail (§7.8)
    crud.py             crud_create / crud_update / crud_delete / crud_retrieve (kohle's)
    infra_errors.py     InfrastructureError, UniqueViolation, check_if_unique_constraint_failed
    transaction_context.py   DbTransactionContext: run(op), record_transaction_step()
    uow.py              DbTransaction.execute(use_case), UnitOfWork[T, E]
  use_cases/            what front-ends call (§11.2); one module per area; __init__ empty;
                        every use case a class, called as X(handles).execute(values)
    lexicon.py          LookUpGerman, QueryLexiconInfo; later LookUpEnglish, LoadHeadword,
                        FindPhrases
    build.py            BuildLexicon: the build, then the info report; BuildDone
    cards.py            PlanWordCards; CreateWordCards, SavePhrase, EditCard, SetSuspended,
                        DeleteCard (UnitOfWork subclasses; all from issue 010)
    study.py            NextCard, Grade, AnswerStammformen, AnswerConjugation,
                        AnswerMeaning (§7.14), SessionSummary
    decks.py            CreateDeck, DeleteDeck, SetDeckMembership
    check.py            the check listing and its three repairs (§8)
    prune.py            PruneSources: plan() lists, execute() deletes (§3.8)
    backup.py           BackUp (§10)
  build/                IMPORTER: the only package that reads source files
    errors.py           BuildError family (§14.2)
    graph.py            task graph, process pool, job wrapper run_job (§3.7)
    sources.py          registry: name, url, filename, licence, attribution
    fetch.py            --fetch: conditional GET, .part + sidecar, atomic replace
    records.py          plain dataclasses produced by parse jobs
    forms.py            wiktextract tag sets -> slots; unmapped-tagset tally
    reader.py           gzip source -> decompress thread -> block scan -> 4 MB chunks
    wiktextract_en.py   en.parse job: German entries + English->German translations
    wiktextract_de.py   de.parse job: definitions + examples
    tatoeba.py          tatoeba.parse job, tatoeba.lemmas
    writer.py           merge nodes: ATTACH shards, id offsets, keys, FTS, finalize, VACUUM
    publish.py          fingerprint, lock, byte compare, atomic replace
    run.py              build(config, fetch, force) -> Result[BuildReport, BuildError]
    prune.py            prunable(), prune_sources(): the fetched files, under the build lock (§3.8)
  lexicon/              runtime, read-only access to lexicon.db
    schema.py           SCHEMA_VERSION, slot vocabulary
    models.py           Base(DeclarativeBase) + read-only mapped classes (lazy="raise") + FTS5 DDL
                        on Base.metadata: THE lexicon schema; package-private (§4.4)
    errors.py           LexiconError family
    db.py               open_lexicon(path) -> Result[Lexicon, LexiconError];
                        Lexicon = read-only engine + session factory
    model.py            public result dataclasses: Headword, Entry, Sense, Example, ...
    fuzzy.py            fuzzy_deletes(key), osa_within(a, b, k)   (also used by build)
    lookup.py           lookup_de(), lookup_en(), load_headword(), known_words() (§5.1)
    phrases.py          search_phrases(), de_lemma_tokens()     (also used by build)
  learning/             learning.db
    errors.py           LearningDbError family
    models.py           Base(DeclarativeBase): Word, Phrase, Card, Review, Deck, DeckMember, FsrsParams
    db.py               open_learning_db(path) -> Result[LearningDb, LearningDbError]; learning.db PRAGMAs;
                        deleted-card global criteria
    migrate.py          HEAD revision constant; fast-path check; programmatic upgrade (§7.6)
    migrations/         Alembic script directory, shipped in the package
      env.py            online only; target_metadata = Base.metadata; connection from attributes
      script.py.mako    template for `alembic revision` (dev only)
      versions/0001_initial.py    reviewed autogenerate output for the models
    content.py          per-card-type content dataclasses (JSON in card.content)
    cards.py            card services: *_service(ctx, …) over DbTransactionContext (§7.7)
    answers.py          check_meaning(), check_stammformen(), check_conjugation(): pure
                        (§5.1, §7.14)
    study.py            study services; FSRS scopes
    decks.py            deck services
    check.py            re-resolution for `harald check` (§8.1)
    backup.py           back_up(): VACUUM INTO a .partial in the target folder, fsync, rename (§10)
  tui/
    app.py              HaraldApp; holds Lexicon + LearningDb opened by cli;
                        screens call use_cases/ (§11.2)
    home.py lookup.py entry.py add_word.py study.py phrases.py cards.py decks.py info.py
    harald.tcss
tests/                  (layers settled by the tdd step)
dev/bench/              benchmark harness: bench.py, queries.toml, budgets.toml and the two
                        baselines committed; results/ gitignored (§14.9)
dev/audit/              checked_answers.py: the read-only audit of checked answers
                        (issue 027, §7.14)
```

`main.py` is deleted. pyproject's `name = "german"` becomes `harald`. The
build backend is uv's default (`uv_build`). Dev tools go in a
`[dependency-groups] dev` group.

**Phone-side dependencies must be pure Python, or build as plain Python when
no compiler is present.** This is a design constraint, not a preference:
Termux's Python cannot use manylinux wheels, so every compiled-only dependency
becomes a C/C++ build on the phone. It is the reason rapidfuzz is not used
(§14.6). The current set (§0): textual and its tree, fsrs, SQLAlchemy 2.1
(pure wheel; greenlet only in the `asyncio` extra; the runtime ORM for
both databases, where the pure-Python build cost nothing measurable at
Harald's query sizes), Alembic, Mako and click (pure wheels), and MarkupSafe, which has no pure wheel but whose source build falls
back to plain Python when its C speedups can't compile. A new phone-side
dependency must be checked against this rule before it is added.

---

## 3. `lexicon.db`

### 3.1 Schema (`harald/lexicon/models.py`; version in `schema.py`)

```sql
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
  -- 'schema_version' only. No build time and no Harald version: see §3.5.
CREATE TABLE source (name TEXT PRIMARY KEY, title TEXT NOT NULL,
  licence TEXT NOT NULL, attribution TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE source_file (filename TEXT PRIMARY KEY, source TEXT NOT NULL,
  source_date TEXT NOT NULL, sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE build_stat (metric TEXT PRIMARY KEY, numerator INTEGER NOT NULL,
  denominator INTEGER) WITHOUT ROWID;         -- coverage.*, bad_lines.*
CREATE TABLE unmapped_tagset (pos TEXT NOT NULL, tagset TEXT NOT NULL,
  occurrences INTEGER NOT NULL, example_word TEXT NOT NULL, example_form TEXT NOT NULL,
  PRIMARY KEY (pos, tagset)) WITHOUT ROWID;

CREATE TABLE headword (id INTEGER PRIMARY KEY, lemma TEXT NOT NULL, pos TEXT NOT NULL,
  richness INTEGER NOT NULL, UNIQUE (lemma, pos));   -- one row per (word, pos), either edition

CREATE TABLE entry (id INTEGER PRIMARY KEY,           -- English edition, content entries only
  headword_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  gender TEXT NOT NULL,          -- '' or a subset of 'mfn' in that order, e.g. 'mn'
  plural TEXT, genitive TEXT, ipa TEXT,
  discriminator TEXT NOT NULL,   -- hint-key part, §8.2
  separable_prefix TEXT);        -- verbs: 'an' for an.rufen, else NULL (§3.3)
CREATE TABLE sense (id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  gloss TEXT NOT NULL, context TEXT, labels TEXT NOT NULL /*JSON array*/, qualifier TEXT);
CREATE TABLE example (id INTEGER PRIMARY KEY, sense_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  text TEXT NOT NULL, translation TEXT,
  kind TEXT NOT NULL CHECK (kind IN ('example','quotation')), ref TEXT);
CREATE TABLE verb_form (entry_id INTEGER NOT NULL, slot TEXT NOT NULL, ord INTEGER NOT NULL,
  form TEXT NOT NULL, variant TEXT NOT NULL, PRIMARY KEY (entry_id, slot, ord)) WITHOUT ROWID;

CREATE TABLE de_entry (id INTEGER PRIMARY KEY, headword_id INTEGER NOT NULL,
  ord INTEGER NOT NULL, label TEXT NOT NULL);        -- display label, e.g. 'das Band'
CREATE TABLE de_sense (id INTEGER PRIMARY KEY, de_entry_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  sense_index TEXT /*NULL = heading*/, gloss TEXT NOT NULL, labels TEXT NOT NULL);
CREATE TABLE de_example (id INTEGER PRIMARY KEY, de_sense_id INTEGER NOT NULL,
  ord INTEGER NOT NULL, text TEXT NOT NULL, ref TEXT);

CREATE TABLE en_word (id INTEGER PRIMARY KEY, word TEXT NOT NULL, pos TEXT NOT NULL, ord INTEGER NOT NULL);
CREATE TABLE en_translation (en_word_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  sense TEXT NOT NULL, german TEXT NOT NULL, gender TEXT NOT NULL, note TEXT,
  PRIMARY KEY (en_word_id, ord)) WITHOUT ROWID;

CREATE TABLE search_key (id INTEGER PRIMARY KEY, lang TEXT NOT NULL CHECK (lang IN ('de','en')),
  key TEXT NOT NULL, UNIQUE (lang, key));
CREATE TABLE key_headword (key_id INTEGER NOT NULL, headword_id INTEGER NOT NULL,
  kind INTEGER NOT NULL /*0 lemma, 1 inflected form*/, PRIMARY KEY (key_id, headword_id)) WITHOUT ROWID;
CREATE TABLE key_en_word (key_id INTEGER NOT NULL, en_word_id INTEGER NOT NULL,
  PRIMARY KEY (key_id, en_word_id)) WITHOUT ROWID;
CREATE TABLE fuzzy_delete (d TEXT NOT NULL, key_id INTEGER NOT NULL,
  PRIMARY KEY (d, key_id)) WITHOUT ROWID;

CREATE TABLE tatoeba_pair (id INTEGER PRIMARY KEY, de_id INTEGER NOT NULL, en_id INTEGER NOT NULL,
  de TEXT NOT NULL, en TEXT NOT NULL, UNIQUE (de_id, en_id));
CREATE VIRTUAL TABLE tatoeba_en_fts USING fts5(en, content='tatoeba_pair', content_rowid='id',
  tokenize='porter unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE tatoeba_de_fts USING fts5(lemmas, content='',
  tokenize='unicode61 remove_diacritics 0');
CREATE TABLE phrase_common_token (lang TEXT NOT NULL, token TEXT NOT NULL,
  PRIMARY KEY (lang, token)) WITHOUT ROWID;
```

Secondary indexes (`entry(headword_id, ord)`, `sense(entry_id, ord)`,
`example(sense_id, ord)`, `de_entry(headword_id, ord)`,
`de_sense(de_entry_id, ord)`, `de_example(de_sense_id, ord)`) are created
after the bulk load.

**The `headword` table exists because of a spec requirement.** German-edition
definitions must be grouped once per (word, pos) across all entries. Lookup
results are grouped the same way: Band (noun) is one result containing three
English entries and one German block. English entries, German entries and
search keys all hang off `headword`.

**Defined once.** The DDL above is what `lexicon/models.py` produces: the
declarative models, their `Index` objects in `__table_args__`, and the FTS5
statements attached as `DDL` to `Base.metadata` (§4.4).
- The build creates the staging file with `Base.metadata.create_all`, which
  emits the FTS5 DDL through the metadata's `after_create` hook (§3.5).
- The runtime reads through the same classes.
- The build's shard stage tables are derived from the same models (§3.5),
  so no column list is written twice.
- **Drift check:** build the fixture lexicon, then run
  `alembic.autogenerate.compare_metadata` against `Base.metadata`, excluding
  the FTS5 virtual and shadow tables; it must report nothing. Since
  `create_all` makes the tables, this catches the build altering the schema
  on its own, such as an extra index or column changed in `finalize`, or
  stage tables leaking into the output.

**`SCHEMA_VERSION`** (an integer) covers everything both sides interpret: the
table definitions, `fold()`, `fuzzy_deletes()`, the slot vocabulary, the label vocabulary,
and `de_lemma_tokens()`. Changing any of them means bumping the version,
because a mismatched pair returns wrong answers silently rather than failing.

### 3.2 Slot vocabulary (Harald's own, written by the importer, read by runtime)

| wiktextract tags (after removing variant markers) | slot |
|---|---|
| head row `present singular third-person` / `past` / `participle past` / `auxiliary` | `pp.pres3sg` / `pp.pret` / `pp.part2` / `pp.aux` |
| `indicative present` | `ind.pres.<p>` |
| `indicative preterite` | `ind.pret.<p>` |
| `indicative perfect multiword-construction` | `ind.perf.<p>` |
| `indicative pluperfect …` | `ind.plup.<p>` |
| `indicative future future-i …` / `future-ii` | `ind.fut1.<p>` / `ind.fut2.<p>` |
| `subjunctive subjunctive-i` (no perfect or future) | `subj1.pres.<p>` |
| `subjunctive perfect …` | `subj1.perf.<p>` |
| `subjunctive-i future-i` / `future-ii` | `subj1.fut1.<p>` / `subj1.fut2.<p>` |
| `subjunctive subjunctive-ii` (no future) | `subj2.pret.<p>` |
| `subjunctive pluperfect …` | `subj2.plup.<p>` |
| `subjunctive-ii future-i` / `future-ii` | `subj2.fut1.<p>` / `subj2.fut2.<p>` |
| `imperative` | `imp.2sg` / `imp.2pl` |
| `infinitive` / `infinitive infinitive-zu` / `participle present` / `participle past` / `auxiliary` | `inf` / `inf.zu` / `part1` / `part2` / `aux` |
| `infinitive future future-i/-ii multiword-construction` | `inf.fut1` / `inf.fut2` |

`<p>` is one of `1sg 2sg 3sg 1pl 2pl 3pl`. A `subordinate-clause` tag adds a
`.sub` suffix. `variant` holds the variant-marker tags in sorted order, or
`''`. Rows with the same slot keep their source order in `ord`, and the first
row with `variant == ''` is the primary form.

### 3.3 Importer rules (`harald/build/`)

**Streaming.** Nothing is ever decompressed to disk. Each gzip source is
decompressed in a thread and scanned in blocks for the bytes
`b'"lang_code": "de"'`. Only matching lines are cut into chunks for the parse
jobs (§3.7). On the English edition that keeps German entries and English
entries holding German translations: 459,333 of 10.9M lines, or 2.0 GB of
25.6 GB (§0). After parsing, only records with `lang_code` `de` or `en` are
kept.
Lines that fail to decode are counted (`build_stat` `bad_lines.<source>`), not
fatal.

**Guard against format drift.** If the byte prefilter stops matching (say, the
serialisation changes), the build would quietly publish a near-empty
lexicon over a good one. So the build refuses to publish when it
finds fewer than `build_min_entries` German English-edition entries. That is a
config key defaulting to 50,000 (the 2026-10-03 dump has 92,651); tests set it
to 0.

**What becomes an entry.**
- English edition, `lang_code == "de"`. Skip form-of entries (every sense has
  `form_of` or the `form-of` tag). Their `word → form_of.word` pairs feed the
  search index as inflected forms instead.
- Skip `pos` in `{character, symbol, punct}`.
- **Proper nouns (`pos == "name"`) are imported**, by the user's decision, so
  that lookups of Deutschland, Berlin, Rhein and Müller work.
  - **Cost, measured (§0):** 10,004 English-edition and 17,711
    German-edition entries (about 10%), +11.6 MB (+5.7%), about 1 s more
    parsing.
  - **Kept quiet by ranking and labelling** (§4.1), not by exclusion. They
    stay in the fuzzy index because measurement showed no real harm: only
    0.38% of single-edit typos spell a name exactly, and candidate sets grow
    2%.
  - **Cards:** meaning cards only (German → English, English → German, and
    German → German when the German edition defines the name). The meaning
    check's article rules (§5.1) and the Stammformen card apply to `noun` and
    `verb` only. On a name the article is optional and never changes the
    grade (the user's decision, 2026-11-01): one typed is accepted whether or
    not it matches the gender the importer stores (`is_noun` covers `name`),
    and none typed passes as well.
- German edition, `lang_code == "de"`: the same form-of and pos rules.

**Per English-edition entry:**
- **Gender**: ordered union of `masculine`/`feminine`/`neuter` across sense
  tags. If that is empty, fall back to the `m`/`f`/`n` tokens after the lemma
  in `head_templates[0].expansion` (`"Band n (strong, …"`). Stored as a subset
  of `mfn`.
- **Plural**: the first head-template row (no `source`) whose tags are exactly
  `{plural}`. If there is none, the first such row with variant markers.
  Otherwise `NULL`. The genitive follows the same rule with `{genitive}`.
- **IPA**: the first `sounds[].ipa` starting with `/` (phonemic), else the
  first `ipa`.
- **Senses**: `gloss` = the last element of `glosses`. Earlier elements (the
  parent gloss of a nested sense) go into `context`. `labels` = sense tags
  mapped through `REGISTER_LABELS` (`colloquial`, `informal`, `formal`,
  `slang`, `vulgar`, `derogatory`, `offensive`, `humorous`, `euphemistic`,
  `archaic`, `obsolete`, `dated`, `rare`, `poetic`, `literary`, `figuratively`,
  `idiomatic`, `regional`, `dialectal`, `nonstandard`, `childish`, regional
  tags such as `Austria`, `Switzerland`, `Southern-Germany`) plus
  `transitive`/`intransitive`/`reflexive`/`impersonal`. `qualifier` =
  `raw_tags` joined with `", "` (`of a fluid`). The importer maps tags to
  labels, so the runtime never sees wiktextract vocabulary.
- **Examples**: `text` stored verbatim (quotations keep their typos, and no
  whitespace or Unicode normalisation is applied), `translation` from
  `translation` or else `english`, `kind` from `type` (default `example`),
  plus `ref`.
- **Forms** (`forms.py`):
  - Bookkeeping rows (`table-tags`, `inflection-template`, `class`) are
    dropped.
  - Derivational rows are dropped: `diminutive`, a bare gender counterpart
    (`Hündin [feminine]`), `alternative`, `abbreviation`, `canonical`. These
    are separate words with their own entries, not inflections.
  - Every other row's surface form goes into the search index, as long as it
    is a single token, or is a separable split form like `ruft an` (contains a
    space, has no `multiword-construction`). Strip a trailing `!`.
  - Verb rows also go through the slot table. Noun and adjective declension
    rows are index-only, since declension display is a non-goal.
- **Unmapped tag sets.** A row is recorded in `unmapped_tagset` (sorted tag
  set, count, first example word and form) when it contains a tag outside
  `KNOWN_TAGS`, carries an `error-*` tag, or is a verb row whose known tags
  fit no slot. `KNOWN_TAGS` is the union of the slot tags, variant markers,
  bookkeeping tags, derivational tags and declension tags (cases, numbers,
  `definite`/`indefinite`, `strong`/`weak`/`mixed`, `with-article`,
  `includes-article`, `without-article`, `predicative`, `comparative`,
  `superlative`, genders). Recorded rows are still indexed. They just never
  fill a display slot.
- **Principal parts**: head rows first. If one is missing, fall back to the
  primary `ind.pres.3sg`, `ind.pret.3sg`, `part2` and `aux` table slots.
- **Separable prefix** (verbs): taken from the head template's first
  argument, where a dot marks the separable prefix: `an.rufen<rief,gerufen>`
  gives `an` (seen in the anrufen record, §0). If there is no dot it is
  `NULL`. Inseparable homographs such as umfahren (drive around) have no dot,
  and their separable twins (`um.fahren`) do, so the two entries differ here
  as well as in their discriminators.
- **Discriminator** (§8.2): nouns `"<gender>|<plural or ''>"`, verbs the
  primary `pp.part2`, everything else `''`.

**English → German** (from `lang_code == "en"` records): German translations
come from the top-level `translations` and also from `senses[].translations`
(cheap robustness if wiktextract moves them). Keep those with
`lang_code == "de"`. Each one stores `sense` (or `''`), `german` = `word`,
`gender` from `tags`, and `note` = the `english` qualifier. Order is source
order. An `en_word` row is written only if it has at least one German
translation.

**German edition**:
- One `de_entry` per content entry, under the `headword` (lemma, pos).
  `headword` is created if missing: German-edition-only words exist and are
  searchable.
- `label` = article plus lemma for nouns, using entry `tags` gender
  (`das Band`, `der/das Liter`), otherwise the lemma. Every German → German
  card takes its gender back from its own entry's label, since each card's
  gender comes from the entry its sense came from (§7.2).
- `de_sense` comes from senses in order: `sense_index` as given (`NULL` for
  headings), `gloss` = glosses joined with `" "`, `labels` mapped like the
  English edition.
- `de_example` comes from `examples[]`: `text`, `ref`.
- **Nothing else is read from the German edition.** Gender, plural,
  conjugation and IPA come only from the English edition, as the spec scopes
  the German edition to definitions and examples. The one exception is the
  display label, whose article also gives each German → German card its
  gender (§7.2).

**Tatoeba**:
- Read the links first. Load only the German and English sentences they
  reference.
- Pairs are inserted sorted by `(de_id, eng_id)`. Direct links only, with no
  indirect chains through a third language.
- `tatoeba_de_fts.lemmas` = `de_lemma_tokens(de, lemma_of)`, with
  `lemma_of` backed by the staging connection (the
  `tatoeba.lemmas` node, §3.7), cached per
  `de_id`.
- `phrase_common_token`: per language, tokens whose document frequency is
  above 1% of pairs, counted in Python with `text.tokenize()` (English tokens
  lowercased, German tokens as lemma tokens).

**Keys and fuzzy index** (`fuzzy.py`, shared with runtime):
- `fold(s)` = NFC, then `casefold()` (which already turns ß into ss), then
  ä→ae, ö→oe, ü→ue.
- German search keys: folded lemmas from both editions (kind 0) and folded
  index forms (kind 1). Kind 0 wins when a key is both. English search keys:
  folded `en_word.word`.
- `fuzzy_deletes(key)` = `{p} ∪ {p minus one char}` with `p = key[:7]`. Every
  search key gets rows in `fuzzy_delete`.

**Richness** = senses across both editions for the headword. It is the
tie-break proxy for how common a word is, since wiktextract carries no
frequency data.

### 3.4 Coverage (informational, never gates the build)

Written to `build_stat`, printed at the end of the build, and shown by
`harald info`:
- `coverage.stammformen`: verb entries with all four principal parts, out of
  all verb entries.
- `coverage.noun_gender`: noun entries with non-empty gender, out of all noun
  entries.
- `coverage.translated_example`: English-edition senses with at least one
  example that has a translation, out of all senses.
- All three exclude proper nouns, so the figures stay comparable with the
  first report.

### 3.5 Build, publish, determinism (issues 004a and 004b)

`build(config, fetch, force) -> Result[BuildReport, BuildError]`:

1. Take an exclusive `fcntl.flock` on `staging_dir/.lock`. A second
   concurrent build returns `Err(BuildLocked(lock))` at once.
2. Delete leftover `staging_dir/*.db` files (staging and shard files from
   crashed runs). The staging directory belongs to Harald.
3. Check that `staging_dir` and the published path share a filesystem
   (`st_dev`). If not, return `Err(StagingNotSameFilesystem(staging, target))`.
4. If `fetch` is set, run `fetch_all(config.sources_dir)` (§3.6). Files are
   fetched one at a time in `SOURCE_FILES` order. The first failure stops
   the fetch and aborts the build, so nothing is published.
   - **The failed file keeps its previous copy.** Files fetched before it
     in the same run have already been replaced by their new copies, and
     they stay replaced. Files after it are not attempted.
   - An earlier wording said the previous source copies all stay in place.
     `fetch_all` never did that (corrected 2026-10-20).
   - *Why that is acceptable:* each copy is complete and has its own
     sidecar, so a later build records each file's own date. The next
     `--fetch` gets a 304 for the files already current and retries the
     rest.
   - No test pins this yet. One belongs with issue 005's review fixes: two
     `SourceFile`s on the local server, with the second failing, should
     leave the first at its new copy with its sidecar, and the second at
     its previous copy.
5. **Fingerprint** = sha256 over:
   - `SCHEMA_VERSION`;
   - every `.py` file of the installed `harald` package, as sorted
     (relative path, bytes) pairs;
   - the sha256 of each source file, read in full on every build (seconds
     against a build of minutes).
6. **Fast path**: if `staging_dir/last_build.json` holds the same fingerprint
   *and* the sha256 of the published `lexicon.db`, report "unchanged" and
   stop. The file is never opened for writing. `--force` skips this step.
7. **Run the task graph** (§3.7) into `staging_dir/lexicon.<pid>.db`
   (`journal_mode=OFF`, `synchronous=OFF`; atomicity comes from step 10, so
   the staging file needs no journal). It starts by creating the schema with
   `lexicon.models.Base.metadata.create_all(engine)` on a short-lived
   SQLAlchemy engine (the FTS5 virtual tables come from the same call), then
   disposes of that engine. The build runs for minutes, on the phone as on
   the desktop, so importing the ORM there costs nothing that matters.
   Worker processes write their own shard
   files beside it, and the main process is the only writer of the staging
   file. The graph ends with the `finalize` node: `meta`,
   `source`, `source_file`, `build_stat` and `unmapped_tagset`, dropping the
   stage tables, the minimum-entries guard, and
   `VACUUM INTO staging_dir/lexicon.final.<pid>.db`. VACUUM INTO writes in
   rollback-journal mode with page size 4096.
8. Delete the shard files and the unvacuumed staging file.
9. **Byte compare** the final staging file with the published file. If they
   are identical, delete the staging file. The published file is untouched,
   with the same mtime and hash.
10. Otherwise `fsync` the staging file, `os.replace()` it onto the published
    path, and `fsync` the directory.
11. Write `last_build.json` (fingerprint, sha256 of the published file)
    atomically (temp file plus replace).

**The build is the one place that writes through stdlib `sqlite3`.**
- **What it does:** workers write shard files, and the main process merges
  with `executemany`, `ATTACH`, `INSERT … SELECT` and `VACUUM INTO`.
- **Why not SQLAlchemy:**
  - it's bulk SQL in a command that runs for minutes, not a runtime path;
  - routing rows through the ORM's unit of work, or even Core's
    statement layer, adds per-row cost exactly where §3.7 measured the
    bottleneck: one writer doing `executemany` already plateaued at 16 s;
  - nothing in it benefits from mapped classes.
- **What keeps the schema defined once:**
  - the output schema comes from `Base.metadata.create_all` (step 7);
  - the drift check (§3.1) guards it;
  - the shard **stage tables** are not a second definition.
    `build/stage.py` derives each one from its model's `__table__` columns,
    adding `stream`, `seq` and `local_id` and swapping foreign-key ids for the
    natural keys the merge resolves.
- **What workers receive:** the derived DDL and the merge's column lists, as
  text. Workers stay plain `sqlite3`, and the main process alone imports the
  models.
- **If index upkeep shows up in issue 004b's per-node timings,** create the
  secondary indexes in `finalize` instead of in `create_all`. Use the same
  `Index` objects from the models, so it is still one definition.

**Failure and interruption.** Any task failure, a worker killed outright
(`BrokenProcessPool`), Ctrl-C, or disk full stops the graph:
- pending tasks are cancelled and the pool is shut down;
- staging and shard files are deleted in `finally`;
- `build` returns `Err` (for Ctrl-C, the `KeyboardInterrupt` propagates after
  cleanup).

The published file can only change in step 10, which is a single rename, so
nothing partial is ever published.

**Staging shares the published file's filesystem.** `os.replace` is only
atomic within one filesystem, hence step 3. It never falls back to copying.
The defaults (`~/.cache/harald/staging` and `~/.local/share/harald/lexicon.db`)
share one filesystem on a desktop and in Termux's private storage alike.

**Rules the implementer must hold for determinism.** The output must be
byte-identical whatever the worker count and whatever order tasks complete
in.
- **Every row gets its final id from a rule, never from completion order:**
  - source order, through per-chunk offsets (§3.7);
  - sorted natural keys, for `headword` and `search_key`;
  - `(de_id, en_id)` order, for Tatoeba pairs.
- **FTS tables are filled by the writer in one fixed step** from complete
  content, then `optimize`d. They are never filled incrementally as results
  arrive.
- **`VACUUM INTO` is the last step.** Measured (§0): identical content
  inserted in three different row orders and table interleavings gives three
  different files before `VACUUM INTO` and one identical file after it. With
  rule 1 holding, how the writer interleaves tables does not reach the output.
- **Aggregates returned by tasks** (unmapped-tagset tallies, coverage
  counters) are merged by key and inserted in sorted order.
- **Never iterate a `set` or `dict` built from strings into an insert or an
  output without sorting first.** Python randomises string hashing per
  process (and now per worker), so an unsorted set produces a different file
  on every run. Example: the `KNOWN_TAGS` check is fine, but writing the
  `unmapped_tagset` rows needs `sorted()`.
- No timestamps, no random numbers, no `ANALYZE`.
- Tag sets are stored sorted and labels in mapping order.
- The same SQLite library across runs. A different SQLite version may change
  bytes. The file is then republished once, which is acceptable.

**Tests that hold these rules:**
- issue 004a (single process): `--force` twice from the same fixtures gives
  byte equality and an unchanged mtime; Ctrl-C leaves the previous file
  intact; a schema mismatch is refused, naming both versions;
- issue 004b (parallel graph):
  - `build_workers = 0` (inline) and `build_workers = 3` give identical
    bytes;
  - a test hook that delays tasks in reverse order gives the same bytes;
  - a task made to fail returns `Err`, leaves no staging or shard file, and
    leaves the published file untouched;
  - per-node timings are printed.

**Why the fingerprint is not stored inside `lexicon.db`.** If it were, any
code change would change the file's bytes even when its content didn't. The
rule is simple: **the file changes if and only if its content changes**. For
the same reason `meta` holds no Harald version and no build time. What the
rule buys:
- the spec's criterion that rebuilding from the same local files leaves
  `lexicon.db` byte-for-byte untouched;
- a sha256 that names the content. The fast path (step 6) compares it, and
  the audit records it to recompute verdicts against the lexicon the
  reviews were graded with (§7.14), so a code-only rebuild doesn't make the
  lexicon look different;
- no rewrite of about 470 MB of the phone's flash after a code-only update,
  which the fingerprint sends past the fast path to the byte compare
  (step 9).

**Version check**, `open_lexicon(path) -> Result[Lexicon,
LexiconError]`:
- Open with `file:<path>?mode=ro&immutable=1` (`&uri=true` in the SQLAlchemy
  URL). That means no locking and no
  `-wal`/`-shm` files, which is safe because the file is replaced by rename
  and never modified in place.
- Read `meta.schema_version`. If it differs from `SCHEMA_VERSION`, return
  `Err(SchemaMismatch(found=…, expected=…, harald_version=…))`. Its message
  reads, for example, "lexicon.db has schema 3, but Harald 0.5.0 needs
  schema 4. Run 'harald-cli build' to rebuild it, or update Harald." The
  CLI prints it and
  exits with code 2 before Textual is imported.
- A missing file returns `Err(LexiconMissing(path))`, and a file that
  isn't SQLite returns `Err(NotALexicon(path, detail))`
  (`sqlalchemy.exc.DatabaseError`, caught by type).
- It opens through `make_engine(path, read_only=True)`, and reads the version
  with the ORM (§4.4).

An open `immutable` connection keeps reading the old inode when a rebuild
renames a new file over it, as `harald-cli build` in a second Termux session
does while the TUI is open. The TUI opens the lexicon per call (§12.9), so
its next lookup or check reads the new file.

### 3.6 Fetch (issue 005)

- `sources.py` lists five files under three sources:
  - `raw-wiktextract-data.jsonl.gz` (wiktionary-en);
  - `de-extract.jsonl.gz` (wiktionary-de);
  - `deu_sentences.tsv.bz2`, `eng_sentences.tsv.bz2` and
    `deu-eng_links.tsv.bz2` (tatoeba).
- Each download uses `urllib.request` with `If-None-Match`/`If-Modified-Since`
  taken from the sidecar. A 304 means "already current" and nothing is
  downloaded.
- **The conditional headers are sent only if the sidecar can be read and
  the data file's size equals the sidecar's `size`** (decided in issue
  005). Each header is added only if the sidecar recorded a value for it
  (`etag`, `last_modified`). Every other case gets an unconditional
  download: no sidecar, an unreadable or malformed one, a missing data
  file, or a size mismatch.
  - *Why size and not sha256:* checking the hash would read the whole
    file on every fetch, 2.98 GB for the English dump (§0), and §3.5
    step 5 reads it again for the fingerprint straight afterwards. The
    size check costs one `stat`.
  - *What it gives up:* a file altered without changing its size still
    gets a conditional request, and a 304 leaves the altered copy in
    place. The build still catches it: step 5's sha256 no longer matches
    the sidecar, so the date becomes `unknown` and the build warns.
    Deleting the data file or its sidecar forces a full download on the
    next `--fetch`.
- The response is streamed to `<file>.part`, hashing as it goes. Then the
  sidecar `<file>.meta.json` (`url`, `etag`, `last_modified`, `sha256`,
  `size`) is written to `.part`, followed by `os.replace` of the data file and
  then of the sidecar. Only the most recent copy exists.
- Any exception during one file's download deletes its `.part` file and
  returns `Err(FetchFailed(file, detail))`. This is one of the broad-catch
  seams (§14.2): network failures arrive as many unrelated exception types
  (`URLError`, `HTTPError`, `TimeoutError`, `ssl.SSLError`,
  `http.client.IncompleteRead`, `OSError`), and the one thing that matters is
  that the previous copy survives.
- **`fetch_all(sources_dir, files=SOURCE_FILES)`** takes the directory and
  an optional sequence of `SourceFile`s, instead of reading `Config` and
  the registry itself (decided in issue 005). The build passes only
  `config.sources_dir`. Tests pass a temporary directory and a
  `SourceFile` whose URL points at a stdlib `http.server` on `127.0.0.1`.
  The download, the 304, a truncated body and the `.part` cleanup all run
  without the network. The cost: those tests never touch the real URLs in
  `SOURCE_FILES` (issue 005's review, 2026-10-20).
- The source date is the `Last-Modified` date (`YYYY-MM-DD`) from the sidecar,
  used only if the sidecar's sha256 matches the file. Otherwise it is
  `unknown` and the build warns. File mtimes are never used, because they
  would make the build nondeterministic.
- **One date per source**, which `harald info` and the Info screens show,
  is the **newest trusted date** among that source's `source_file` rows.
  - It is `unknown` only when none of the source's files has a trusted
    date. That includes a source none of whose files the build has used
    yet: Wiktionary (de) and Tatoeba until issues 007 and 018.
  - `load_info` has computed it this way since issue 005. This section
    didn't state the rule until 2026-10-20.
  - *What it hides:* a source whose files disagree shows only its newest
    date. That happens when one file's date is `unknown`, which the build
    warns about file by file. It also happens after a fetch that failed
    partway (§3.5 step 4), which can leave a new `deu_sentences.tsv.bz2`
    beside an older `deu-eng_links.tsv.bz2`, for example. The per-file
    truth stays in `source_file`.
  - *Why newest:* it answers the question `info` is read for, which is
    whether the last fetch and build picked up the new dumps. An untrusted
    file is already reported by the build's per-file warning.
  - *Alternatives:* `unknown` whenever any file is untrusted, or the oldest
    date. Each is a one-line change in `load_info`. The user kept newest
    (2026-10-24, §16).
  - A component test pins the rule (§11.3).
- **`UNKNOWN_DATE` is part of the contract between the build and the
  runtime**, so it belongs in `lexicon/schema.py` next to `SCHEMA_VERSION`.
  `build/fetch.py` and `lexicon/info.py` import it from there. Issue 005's
  review found it defined in both of them.
- Before issue 005 lands, issue 001 relies on the user placing the English
  dump in `sources_dir` by hand, so its date shows as `unknown`.

Attribution as displayed:
- Wiktionary: "Wiktionary contributors, extracted by wiktextract (kaikki.org)",
  CC BY-SA 4.0.
- Tatoeba: "Tatoeba contributors (tatoeba.org)", CC BY 2.0 FR. The spec says
  "CC-BY"; 2.0 FR is the precise version Tatoeba publishes.

**Sources are listed in name order** (decided in issue 005): tatoeba,
wiktionary-de, wiktionary-en, shown as Tatoeba, Wiktionary (de), Wiktionary
(en). `load_info` reads them with `ORDER BY source.name`.
- *Why:* the order is fixed by the query. It does not depend on the order
  of `SOURCES` in `sources.py`, which is also the order `finalize` inserts
  the rows. Without an `ORDER BY`, SQLite promises no order at all.
- The Info wireframes (§12.3, §12.8) follow this order.

Harald never uploads the built database anywhere.

### 3.7 Build task graph (issue 004b onwards)

The user has asked for a parallel build: populating `lexicon.db` is a
graph of tasks with explicit dependencies, and unrelated tables populate in
parallel with multiprocessing. This section designs it around SQLite's single
writer, and keeps every guarantee of §3.5.

**Shape: workers parse and write shards, one writer merges.**
- The main process runs the scheduler, the source readers, and the **only
  connection that writes the staging file**.
- A `concurrent.futures.ProcessPoolExecutor` with `build_workers` processes
  runs the CPU-heavy jobs. Each worker opens its own shard file
  (`staging_dir/shard-<pid>.db`, stage tables only, created from the DDL the
  main process derived from the models, §3.5) in the pool initializer,
  writes every job's rows into it, and commits at the end of each job.
- A job returns only a small `Result[JobOutput, TaskFailed]` to the main
  process: row counts, tallies, timing.
- The writer later `ATTACH`es the shards and merges them with
  `INSERT … SELECT` at C speed, assigning final ids by rule.
- No row data ever crosses the process boundary by pickling.

This shape was chosen on measurements (§0):
- Returning rows to the writer plateaued at **16 s for the English parse at
  any worker count above 2**, because unpickling plus `executemany` in the
  single writer became the ceiling.
- For the fuzzy index on the real English keys, shards plus an ATTACH merge
  took **4 s, against 8 s returning rows and 14 s sequentially**.

**Sources are read in the main process, overlapped.** For each gzip source:
- one thread decompresses into a bounded queue of 16 MB blocks (zlib releases
  the GIL);
- a second thread scans the blocks with `bytes.find` for the prefilter needle
  and cuts the matching lines into **4 MB chunks**, each tagged with a
  sequence number;
- the main thread submits each chunk as a parse job.

Measured on the English dump, this reading costs **45 s**, against 63 s for
the same block scan without the thread and 72 s for Python line iteration.
Decompression alone is 33 s, so 45 s is near the floor for a single gzip
stream. Chunk boundaries come from the reader, not the worker count, and
they don't affect the output anyway (rule 1 of §3.5).

**The graph.** Nodes, what they depend on, and where they run:

| Node | Runs in | Depends on | Produces |
|---|---|---|---|
| `en.read` | main (2 threads) | source file | 4 MB chunks of matching lines |
| `en.parse` (one job per chunk) | pool | its chunk | in the shard: `entry_stage`, `sense_stage`, `example_stage`, `verb_form_stage`, `key_stage` (folded keys with lemma, pos, kind; includes form-of pairs), `en_word_stage`, `en_translation_stage`; returns counts per stage table, unmapped tallies, coverage counters |
| `de.read`, `de.parse` (per chunk) | main / pool | source file | in the shard: `de_entry_stage`, `de_sense_stage`, `de_example_stage`, `key_stage` (German-edition lemmas) |
| `tatoeba.parse` (one job) | pool | the three source files | in the shard: `tatoeba_pair_stage` with final ids (sorted by `(de_id, en_id)` inside the job); returns English token counts |
| `lexicon.merge` | writer | every `en.parse` and `de.parse` | `headword` (ids in sorted `(lemma, pos)` order), `entry`, `sense`, `example`, `verb_form`, `de_entry`, `de_sense`, `de_example`, `en_word`, `en_translation`, `richness` |
| `keys.merge` | writer | `lexicon.merge` | `search_key` (ids in sorted `(lang, key)` order), `key_headword`, `key_en_word` |
| `fuzzy` (`build_workers` jobs) | pool | `keys.merge` | in the shard: `fuzzy_stage(d, key_id)` for a contiguous key-id range passed as a list |
| `tatoeba.lemmas` | main, while `fuzzy` runs | `keys.merge`, `tatoeba.parse` | lemma-token documents and German common tokens, through the same `de_lemma_tokens(text, lemma_of)` the runtime uses (§4.3), with `lemma_of` querying the merged staging file through `sqlite3` with a per-token cache |
| `tatoeba.merge` | writer | `tatoeba.parse`, `tatoeba.lemmas` | `tatoeba_pair`; `tatoeba_en_fts` rebuild and `tatoeba_de_fts` insert in one step each, then `optimize`; `phrase_common_token` |
| `fuzzy.merge` | writer | every `fuzzy` job | `fuzzy_delete` (`INSERT … SELECT … ORDER BY d, key_id` over the attached shards) |
| `finalize` | writer | everything | §3.5 step 7 |

What runs in parallel:
- **Phase 1:** `en.*`, `de.*` and `tatoeba.parse` all at once. The English
  stream is the critical path.
- **Phase 2:** the `fuzzy` jobs alongside `tatoeba.lemmas` in the main
  process.

The writer works through its merge nodes in the fixed order shown. Because of
§3.5's id rules and `VACUUM INTO`, that order is for readable logs and
timings, not for correctness.

**Ids from offsets.**
- Every stage row carries `(stream, seq, local_id)`, where `local_id` counts
  from 1 within its chunk.
- When phase 1 ends, the main process knows each chunk's row counts from the
  job results. It computes `offset[stream, seq]` as the running sum in `seq`
  order, then stores the offsets in a small table in the staging file.
- The merge then inserts `offset + local_id AS id` with
  `ORDER BY seq, local_id`. Child rows (`sense` → `entry`) resolve their
  parent with the same arithmetic.
- The result is source-order ids, whichever worker parsed which chunk and
  whenever it finished.

**Worker count.** Config key `build_workers`, default `os.cpu_count() - 1`,
minimum 1. That gives 3 on the user's 4-core desktop, because the main
process keeps about one core busy reading and merging. `build_workers = 0`
runs every job inline in the main process through the same shard-and-merge
path. Tests use it and it helps debugging, and its output is byte-identical
to the parallel build. Above 2–3 workers the English stream is bound by
reading, not parsing (measured in issue 004b, see Timings).

**Start method: `forkserver`**, passed explicitly as the pool's
`mp_context`. The main process already runs reader threads when the pool
starts, and forking a threaded process can deadlock. Python 3.14 makes
forkserver the Linux default anyway. Jobs get their data only through
arguments, never through inherited state.

**Memory bound.**
- Each stream allows at most `2 × build_workers` chunks in flight: about
  24 MB of input at 3 workers, plus about 10× that while a worker holds a
  chunk's parsed JSON.
- The decompression queue holds at most 8 blocks (128 MB).
- `tatoeba.parse` holds the sentences it needs (about 950k, a few hundred
  MB). `tatoeba.lemmas` holds a per-token cache (one entry per distinct
  German token).
- Nothing holds a whole source, and stage rows go straight to disk.
- The expected peak is well under 2 GB across all processes, on a 15 GB
  desktop. On the phone the default runs more workers (7 on 8 cores), so
  more chunks are in flight; its peak is unmeasured (issue 009).

**SQLite's attach limit** (10 by default). The writer attaches at most 8
shards at a time and loops for larger pools. It detaches after each merge
node, so no shard is attached while workers write to it.

**Failure propagation, all through `Result`:**
- `run_job` is a broad-catch seam (§14.2). Inside each worker it turns any
  exception into `Err(TaskFailed(task, detail))`.
- Reader threads catch decompression errors by type (`EOFError`,
  `zlib.error`, `OSError`) and post `Err(SourceUnreadable(file, detail))`
  into a slot the scheduler polls.
- On the first `Err`, or on a `BrokenProcessPool`, the scheduler:
  1. sets a stop event that readers check between blocks;
  2. calls `executor.shutdown(wait=True, cancel_futures=True)`;
  3. deletes staging and shard files;
  4. returns `Err(BuildFailed(stage, detail))`.
- Nothing publishes, because publishing comes after the graph.

**Timings.**

| Measured (desktop, 4 cores, real 2026-10-03 English dump) | |
|---|---|
| English: decompress only, 25.6 GB of JSON | 33 s |
| English: decompress + line iteration + byte prefilter (459,333 of 10.9M lines kept, 2.0 GB) | 72 s |
| English: block scan with `find` / plus decompression thread | 63 s / **45 s** |
| English: parse + write of the kept lines (emulated mapping; 92,651 entries, 3.83M form rows, 162k translations), inline / 2 / 3 / 4 workers, rows returned to the writer | 29 / 18 / 17 / 16 s |
| German edition: decompress only / prefilter (1.11M of 1.33M lines) | 7 s / 38 s, including writing the kept lines to disk |
| German edition: parse + write, inline / 3 workers (emulation also wrote 8.9M form rows, which the design doesn't store) | 59 / 38 s |
| Fuzzy index, 448,346 English keys → 3.47M rows (60 MB): sequential / rows to writer, 4 workers / shards + merge, 4 workers | 14 / 8 / **4** s |
| Tatoeba: three bz2 files to 585,745 pairs | 18 s |
| `VACUUM INTO` canonicalisation (§0) | verified |

**End to end (estimated before issue 004b):**
- Sequential: about 63 + 29 (English) + 45 (German, upper bound) + 18
  (Tatoeba) + 14 (fuzzy) s, plus merges, FTS and `VACUUM`. Roughly 3½–4
  minutes.
- Graph: phase 1 bound by the English read (about 45–50 s), then 30–40 s of
  merges, fuzzy, FTS and `VACUUM`. Roughly 1½ minutes, about **2.5× faster**.

**Measured in issue 004b (English stream only, `--force`, desktop with 4
cores).** The dump used was 2.98 GB gzipped and gave 102,635 entries and a
253.6 MB `lexicon.db`. Output is byte-identical between 0 and 3 workers.

| Build | Wall time |
|---|---|
| Issue 004a code, single process, everything in memory | 369 s |
| Task graph, `build_workers = 0` | 270 s |
| Task graph, `build_workers = 3` | 168 s |

Speedup over `build_workers = 0` is **1.61×**, not 2.5×. Per-node wall time,
workers 0 / 3, in seconds:

| Node | 0 workers | 3 workers |
|---|---|---|
| `en.read+parse` | 202 | 115 |
| `lexicon.merge` | 4.7 | 4.8 |
| `keys.merge` | 14.8 | 14.6 |
| `fuzzy` | 21 | 10 |
| `fuzzy.merge` | 12 | 14.7 |
| `finalize` | 3.5 | 4.0 |

What this says:
- Parse CPU time is about 128 s in both runs, so at 3 workers parsing alone
  would take about 43 s. `en.read+parse` takes 115 s, so it is bound by
  decompress and scan on the main process, not by parsing.
- The 45 s read figure above does not hold for this dump and machine.
- The three serial merges add about 35 s that nothing can overlap.
- The next optimisation target is the read, not the worker count.

The graph built so far has only the English German-entries stream:
`en.read`, `en.parse`, `lexicon.merge`, `keys.merge`, `fuzzy`, `fuzzy.merge`,
`finalize`. The `de.*` and `tatoeba.*` nodes arrive with their own slices, so
the full-build figure will change.

**The phone.** The build runs where Harald runs, the phone included (§3.8).
Termux's Python runs the same forkserver pool, and the default
`build_workers` gives 7 workers on an 8-core phone such as the Pixel 9. The
build needs only the standard library and the models (SQLAlchemy, already a
runtime dependency), so the pure-Python rule (§2) holds. `harald.build` stays off the runtime code paths
(lazy imports, §11): lookup and the TUI never import it.

### 3.8 Where the build runs, disk use, and `prune` (mobile first, 2026-11-04)

The lexicon is built where Harald runs (spec). On the phone and on a
desktop alike:

```sh
harald-cli build --fetch   # download the sources (§3.6), then build (§3.5)
harald-cli prune           # delete the sources once lexicon.db works
```

- **Measured on a Pixel 9 in Termux** (§0): about 200 s of fetch and 460 s
  of build. The same `build --fetch` took 7 m 14 s on the desktop (issue
  009).
- **Disk use:**

  | What | Size |
  |---|---|
  | sources: the five files of §3.6 and their sidecars | about 3.4 GB |
  | `lexicon.db` (the 2026-10-25 build) | 468 MB |
  | peak during a build: the sources, shard and staging files, the vacuumed final file, and the published file until the rename | about 5 GB expected; issue 009 measures it on the phone |
  | after `prune` | `lexicon.db` and `learning.db` |

- **`harald-cli prune [--yes]`** (`build/prune.py`, `use_cases/prune.py`;
  built through the `change` door in b0eabbf):
  - deletes only the names the fetch writes: each `SOURCE_FILES` data
    file, its `.meta.json` sidecar, and their `.part` leftovers. Anything
    else in `sources_dir` is the user's and stays;
  - refuses unless `lexicon.db` opens (`QueryLexiconInfo`), because the
    sources are the only way to rebuild it. It checks when listing and
    again before deleting;
  - takes the build's `flock` (`build_lock(staging_dir)`), so it refuses
    with `BuildLocked` while a build reads the sources, and a build refuses
    while prune deletes them;
  - lists each file with its size and asks, unless `--yes`;
  - stops at the first failed delete with `PruneFailed(file, detail,
    deleted)`, which says how many files were already gone. A rerun
    finishes the rest, since it lists only what still exists;
  - never touches `lexicon.db`, `learning.db` or the staging files.
- **Its use case has two methods.** `PruneSources(config).plan() ->
  Result[list[Prunable], LexiconError]` lists, and `execute() ->
  Result[int, BuildError | LexiconError]` deletes and returns the bytes
  freed. The CLI asks for confirmation between the two, which a single
  `execute` (§11.2) can't do without taking a callback. It is the only use
  case with a second method.
- **Exit codes:** a lexicon that won't open is a refusal (2); `BuildLocked`
  and `PruneFailed` are failures (1), from the existing `exit_code`.
- **After a prune:**
  - `harald-cli build` without `--fetch` returns `SourceMissing`, whose
    message points at `--fetch`;
  - `build --fetch` downloads every file unconditionally, because no
    sidecar is left (§3.6): about 3.4 GB again;
  - if upstream hasn't changed, the new copies hash the same, the
    fingerprint matches `last_build.json`, and the fast path leaves
    `lexicon.db` untouched (§3.5 step 6). If it has changed, a new lexicon
    is published, and `harald check` lists the cards whose entries moved
    (§8);
  - keeping the sources is how a dump is pinned (open question 2), so
    pruning is the user's call each time. Harald never prunes on its own.

---

## 4. Lookup

### 4.1 German (issues 001–003)

`lookup_de(dic, query) -> LookupResult`. With `k = fold(query.strip())`, with
internal whitespace collapsed:

1. **Exact.** `search_key(lang='de', key=k)` joined to `key_headword` gives
   distance 0, kind 0 or 1.
2. **Fuzzy, always run.** `fuzzy_delete.d IN fuzzy_deletes(k)` gives candidate
   keys. Keep those with `osa_within(k, cand, K) is not None`, where `K = 1`
   when `len(k) ≤ 4` and `K = 2` otherwise. Join them to `key_headword`.
3. **Merge** by headword, keeping the best (distance, kind). Sort by
   `(distance, is_name, kind, -richness, lemma, pos)` and cap at 20.
   Proper nouns rank after every common word at the same distance, including
   inflected-form matches: for `band`, Band (noun) and binden (form: band)
   come before Band (name). A name still ranks first when it is the only
   exact match (`Berlin`).

`osa_within` is a banded restricted-Damerau (OSA) distance that stops early
once a row's minimum exceeds `K`, so transpositions count as 1 (`bnad` →
Band). It is a pure function, which makes it the natural first target for the
anticipated Rust rewrite.

The result records how each headword matched: lemma, form (and which form,
e.g. `lief → laufen`), or fuzzy.

**Display policy.** Every headword in the best (distance, kind) tier is shown
in full, up to 3; for example `essen` (verb) and `Essen` (noun). A proper
noun is shown in full only when no common-word headword shares that tier.
Otherwise it goes in the "Also" line. Proper nouns always carry the label
`proper noun`, in results, in the Pick-entry modal and in the entry header.
Pick-entry lists the entries of one headword, which share their pos, so Band
the surname never appears among Band the noun's entries.

Tests for this:
- `lookup Deutschland` and `lookup Berlin` find the proper noun, labelled;
- `lookup band` lists Band (noun) and binden (form: band) before Band
  (name);
- a typo of a common word that is also a name's exact spelling still lists
  the common word in the same result. The rest go
on one line, "Also: Bande, Bank, …", up to 8. When the top match came through
an inflected form, a header line names it: `lief → laufen (verb)`.

**Headword display order:**
1. Each English entry: article + lemma, plural, IPA, principal parts for
   verbs, then numbered senses with `[labels] (qualifier) gloss` and their
   examples (`text — translation`; quotations verbatim with their `ref`).
2. The verb conjugation (§6).
3. A block headed "German definitions (de.wiktionary)": one sub-block per
   `de_entry` label, with senses numbered by their own `sense_index` and
   headings unnumbered.
4. A block headed "German examples (untranslated)": per `de_entry` label,
   each example prefixed with the German-edition sense index it came from.
   That is the German edition's own numbering, never matched to English
   senses.

### 4.2 English → German (issue 008)

`lookup_en(dic, word) -> EnLookupResult`: an exact match on the English
`search_key`, plus fuzzy matching by the same mechanism (confirmed by the user; formerly open
question 7). Each `en_word` is shown as `word (pos)`, then one line per
`sense` group: `employ, apply: benutzen, verwenden, gebrauchen, nutzen`. Nouns
carry their article (`die Benutzung`). In the TUI, choosing a German word runs
`lookup_de` on it.

Decisions made while implementing 008, where the design above was silent:

- **Rendering.** The sense is a line of its own with the German words one per
  line beneath it, rather than `sense: w1, w2` on one line, so long glosses
  wrap at 40 columns. Translations with an empty sense (the per-sense case in
  the source) form a group with `sense == ''`, printed directly under the
  `word (pos)` line without a sense header. Notes are dimmed in parentheses.
- **Ranking and cap.** `en_word` has no richness, so results are ordered by
  `(distance, id)`. Only the best-distance tier is shown, capped at 20
  (`_RESULT_CAP`). There is no "also" list.
- **Fuzzy mechanism.** `_key_distances(session, lang, key)` is shared with
  `lookup_de`; English keys are `search_key` rows with `lang='en'`, linked by
  `key_en_word`.
- **`en_word.ord`.** The ordinal among `en_word` rows with the same word, in
  source order. `en_word` ids come from chunk offsets (`en_word_off` in
  `offset_stage`).
- **Which translations are kept.** Top-level `translations` and
  `senses[].translations` from `lang_code == "en"` entries, only
  `lang_code == "de"` with a word. An entry with none is skipped. Gender comes
  from the translation's tags; the `english` field is kept as the note.
- **No dedupe.** Duplicate translations are kept as the source gives them.
- **Schema.** `SCHEMA_VERSION` 6 → 7 (`en_word`, `en_translation`,
  `key_en_word`). A lexicon at version 6 is refused until `harald build`.
- **Not measured.** Build time and lexicon size at the full 25.6 GB scale.

### 4.3 Phrase search (issue 018)

`search_phrases(dic, text) -> list[PhrasePair]`. The input language is not
detected; both indexes are searched.

- **English tokens**: `text.tokenize()` lowercased.
- **German tokens**: `de_lemma_tokens(text, lemma_of)`. Per token: if the
  folded token is itself a lemma key, keep it. Otherwise map it to the lemma
  of the richest headword it is an inflected form of. Otherwise keep it as
  is. Exactly one token per position, so phrase queries keep working.
  - `lemma_of(folded_token) -> str | None` is supplied by the caller. At
    runtime it is an ORM query through the call's session; in the build it
    is a `sqlite3` query on the staging file with a per-token cache.
  - The parameter exists because the build is the `sqlite3` exception
    (§3.5). Tokenising, folding and choosing the lemma stay in one function,
    so indexing and querying can't drift apart; only the key lookup
    differs.
- **Tiers, per index, deduplicated across tiers, capped at 50 in total:**
  1. phrase (`"t1 t2 …"`; English only, since German lemma order is less
     meaningful);
  2. all terms (implicit AND);
  3. any term (`OR`) over tokens **not** in `phrase_common_token`. Skipped if
     none remain.
  Within each tier, results are ordered by bm25.
- **User input never reaches `MATCH` raw.** Tokens come from a
  `\w+` regex and are each wrapped in double quotes, so `-`, `AND`, `*` and
  quotes cannot become FTS syntax.

This meets the testable criterion: `repeats itself` hits the AND tier and
returns "History repeats itself. / Geschichte wiederholt sich." first. It also
handles the case the spec describes, where exact wording misses: "and the
pattern then repeats itself" falls through to the OR tier over
`pattern repeats itself` (2.5 ms measured). The tiers matter because porter
stems `use` to `us`, so without the phrase tier "make use of" ranks
"That makes two of us." first (measured).

**Known limitation.** A separable verb split across a sentence
(`ruft … an`) is indexed as `rufen … an`, so the query `anrufen` misses it,
while `ruft an` matches. This is accepted for v1.

### 4.4 Data access to `lexicon.db`: ORM, with a mechanical Core fallback

The user has chosen the SQLAlchemy ORM for both databases, for readability in
review and one data-access style. The startup cost (§0) is accepted under the
budgets of §14.9.

**Package boundary.** Everything SQLAlchemy stays inside `harald/lexicon/`.
- The public functions (`open_lexicon`, `lookup_de`, `lookup_en`,
  `load_headword`, `known_words`, `search_phrases`) take a `Lexicon` and
  return the frozen dataclasses of `lexicon/model.py`.
- Callers never see a `Session`, a mapped class or a `Row`. Results are
  converted inside the package before the session closes.
- So a later swap to Core, or to a Rust extension, stays local to the package.

**Declarative models, in the same style as `learning.db`.**
`lexicon/models.py` defines `class Base(DeclarativeBase)` and read-only
mapped classes: `Headword`, `Entry`, `Sense`, `Example`, `VerbForm`,
`DeEntry`, `DeSense`, `DeExample`, `EnWord`, `EnTranslation`, `SearchKey`,
`KeyHeadword`, `FuzzyDelete`, `TatoebaPair`, `Meta`, `Source`, `SourceFile`,
`BuildStat`, `UnmappedTagset`.
- They use typed `Mapped[...] = mapped_column(...)` columns, as kohle and
  `learning/models.py` do.
- Indexes live in `__table_args__`.
- Every relationship is `lazy="raise"`.
- The two FTS5 `CREATE VIRTUAL TABLE` statements are `DDL` attached to
  `Base.metadata`'s `after_create` event, so `create_all` makes the whole
  schema.

`lexicon` has its own `Base`, separate from `learning`'s. Each database
keeps its own metadata, and `lookup` never configures `learning`'s mappers.

This is the single definition of `lexicon.db`'s schema: the build creates
from it (§3.5), the runtime reads through it, and the drift check compares
a built fixture against it (§3.1).

**Query shapes**, the ones benchmarked in §0. Each fallback is a mechanical
swap inside the package:

| Path | ORM form (default) | Core fallback |
|---|---|---|
| exact and fuzzy candidates | 2.0-style `select(SearchKey.key, KeyHeadword.headword_id).distinct().join(…).where(FuzzyDelete.d.in_(deletes))` through `session.execute` | the same `select()` over `Model.__table__.c` columns through `connection.execute`; identical SQL |
| headword load (entries, senses, examples, verb forms, German block) | `select(Headword)…options(selectinload(…))` with explicit loaders, since `lazy="raise"` forbids accidental N+1 lazy loads | column `select()`s per `__table__`, the same few statements selectin loading emits, assembled into the same dataclasses |
| English → German | `select(EnWord)….options(selectinload(EnWord.translations))` | column selects, assembled |
| FTS5 phrase tiers | `session.execute(text("SELECT rowid FROM tatoeba_en_fts WHERE tatoeba_en_fts MATCH :q ORDER BY rank LIMIT :n"), …)`, then `select(TatoebaPair).where(TatoebaPair.id.in_(ids))` | the same `text()` through `connection.execute`; pairs by a column select |
| version check | `select(Meta.value).where(Meta.key == "schema_version")` | a column select |
| known word (the meaning check, §5.1) | `select(Headword.lemma, Headword.pos, KeyHeadword.kind)` joined through `KeyHeadword` to `SearchKey`, `where(SearchKey.lang == "de", SearchKey.key == fold(word))`. The `(lang, key)` unique index must drive it, so `_candidate_keys`' `lang \|\| ''` workaround is not copied; a component test asserts that the plan opens with `search_key_lang_key` | the same `select()` through `connection.execute` |

FTS5 goes through `text()` because `MATCH`, `rank`, `bm25()` and virtual
tables have no ORM expression. Mapping a virtual table would buy nothing
when the query only needs rowids, and its DDL can't come from a mapped
class. That is why the DDL rides on `Base.metadata` as `DDL`. Everything else stays ORM-native, which is
the point of the user's choice. User input still never reaches `MATCH` raw:
the quoted token string travels as the `:q` bind parameter (§4.3).

**Engine and sessions.**
- `make_engine(path, read_only=True)` (§7.7) builds
  `sqlite+pysqlite:///file:<path>?mode=ro&immutable=1&uri=true`, with no
  PRAGMAs, since the file is immutable.
- `make_session_factory(engine)` is the same factory `learning.db` uses.
- `Lexicon` holds the engine and the factory. Each public function opens
  one short session and closes it after conversion, so no identity map grows
  across lookups in a long TUI session.
- `open_lexicon` returns `Err(NotALexicon(…))` on
  `sqlalchemy.exc.DatabaseError`, caught by type.

---

## 5. Normalisation and answer checking (`harald/text.py`)

- `fold(s)` (§3.3) is used only for lookup and search keys. It is part of
  `SCHEMA_VERSION`.
- `answer_matches(given, expected) -> bool`:
  - NFC, strip, collapse internal whitespace;
  - map ä→ae, ö→oe, ü→ue, ß→ss and the capital forms on **both** sides;
  - then compare exactly, **case-sensitive**.

  This is the spec's "checked exactly, except that ae/oe/ue/ss are always
  accepted for ä/ö/ü/ß". Folding both sides in one direction means a typed
  `ae` is accepted for `ä`, and so is `ä` itself. The only over-acceptance is
  something like `daürt` for `dauert`, which is harmless.
- `tokenize(s)` = `re.findall(r"\w+", s)`.
- `normalise_answer(s)` is `answer_matches`' normalisation (NFC, strip,
  collapsed whitespace, ä/ö/ü/ß and their capitals to digraphs), lifted
  out of it unchanged, because the meaning check compares in the same form
  (§5.1). `answer_matches` itself does not change.

### 5.1 Checked meaning answers (issues 023–025)

The spec's "Checked meaning answers" block, as one function:
`check_meaning(content, given, first_try, previous, known) -> MeaningCheck`
in `learning/answers.py`. It grades English → German and German → German
answers. It is pure apart from `known`, the caller's exact lexicon lookup
(`known_words`, §4.4), passed in the way §4.3 passes `lemma_of`. `given` is
the answer, `first_try` the first answer when this is the retry, and
`previous` the `answer` of the card's latest review. Interfaces and the
study flow are in §7.14.

**Parse**, once, before any rule:
- **Article**, on nouns and proper nouns (`pos` `noun` or `name`). When the
  answer has two or more words and the first, in any case, is one of `der`,
  `die`, `das`, `ein`, `eine`, `einen`, `einem`, `einer`, `eines`, `den`,
  `dem` or `des`, that is the article and the rest is the word `W` (the
  user's decision, 2026-11-01). So `Der Hund`, as an autocapitalising
  keyboard types it, has the article `der`, and `ein Hund` has an article
  that is wrong for the card.
- **`sich`**, on `pos == "verb"` only: a leading `sich` is dropped from `W`
  unless the lemma itself starts with it (`sich auf den Weg machen`). D2
  allowed it on any lemma; the spec allows it on verbs, and the spec wins.
  It is matched as typed, in lower case only. Whether `Sich` should count
  too, as articles do in any case, is open (§16).

**Rules, in order; the first that applies decides.** `L` is the card's
lemma. The slip allowance `k` follows `L`'s length as written (NFC, so
Löwe has 4 letters): none up to 4 letters, 1 from 5 to 9, 2 from 10.
Distances are OSA (`osa_within`, §4.1) between the `normalise_answer`
forms, case-sensitive.

| # | Condition | Result |
|---|---|---|
| 1 | the answer is empty after stripping | Again |
| 2 | a noun (not a name) whose gender is `""`, and an article was typed | refused: no grade; `No article stored - type the word alone`; the text stays (D19). Plural-only nouns are here (`die Leute`, D38) |
| 3 | `answer_matches(W, L)` | the word is right |
| 4 | `W` and `L` differ only in case, and a lemma row (not a form) of `known(W)` matches `W` exactly | Again: another word (`essen` for `Essen`, `arm`, `laut`; D23) |
| 5 | `W` and `L` differ only in case | a slip (`hund` for `Hund`), at any length |
| 6 | `known(W)` has a row of the card's part of speech that is not a form of `L` itself | first try: one retry with the cue; second try: Again (D24) |
| 7 | `known(W)` is not empty | Again: another word or word form |
| 8 | the distance from `W` to `L` is within `k` | a slip (D22) |
| 9 | anything else | Again |

- **Then the article**, for a word that is right or a slip. On a noun with
  a gender, only the definite article of one of the card's genders is right
  (`ARTICLES`; Band, See and Leiter accept any of theirs), and gives Good.
  Any other recognised article (`die` for `Hund`, `ein`, `den`) is wrong;
  a wrong or missing one gives Hard, or Again when the previous answer also
  had a wrong or missing article (D12). On a proper noun the article is
  ignored: typed or not, matching the stored gender or not, the word alone
  decides, and a right word is Good. Any other card gives Good.
- **The previous answer** is its last ` | ` segment, parsed and judged by
  the same rules, `known` included. It "had a wrong article" only when its
  word was right or a slip and its article was wrong or missing. An empty
  or `NULL` answer, or a wrong word, does not count (the brief's Round 4).
  A same-day learning re-show is a previous review like any other.
- **The second try** caps the result at Hard: a pass is Hard, an Again
  stays Again, and rule 6 gives Again. A refusal (rule 2) on the second try
  refuses again and keeps the retry open.
- **The cue** is the first letter and the length of `L`, never of the
  article (the TUI's wording is in §7.14).
- **What it grades**: Again, Hard or Good, never Easy (spec). Hard comes
  only from the article and the second try.
- **Consequences of the order**, which follow from the spec's wording
  rather than from choices made here:
  - a known key is never a slip, so `schon` for `schön` is Again (rule 7);
  - a form of the card's own word is not "another word", so `Hunde` for
    `Hund` is Again, with no retry (rules 6 and 7);
  - capitalisation plus one more slip is two slips: `madchen` for
    `Mädchen` is Again;
  - rule 4 sees lemmas only. Keys are case-folded, so an inflected form
    whose other-case spelling is a word (`fliege` for `Fliege`) passes as
    a slip. The spec says "itself a German word", and its examples are
    lemmas.

These consequences, the article escalation and the `sich` rule were checked
against `learning/answers.py` on 2026-11-07 and are settled (§16).

Rules 1–3 and the article need no lexicon. Issue 023 builds them; 024 adds
`known` and rules 4–8 (§7.14).

---

## 6. Width-adaptive rendering (`harald/render.py`)

The phone runs the TUI in **portrait**, the user's decision (§12.8):
**40 columns is the minimum width**, and desktop or SSH use keeps 80 or
more. Rendering is therefore width-adaptive, and the CLI and the TUI still
share it.

- **Shared renderables.** `render_lookup()`, `render_headword()`,
  `render_conjugation(conj, full)`, `render_en_lookup()`,
  `render_phrase_pairs()`, `render_info()` and `render_check()` return
  small renderable classes that implement Rich's
  `__rich_console__(console, options)`. Each picks its layout from
  `options.max_width` at render time.
  - In the CLI, `rich.console.Console()` passes the terminal width (80 and
    no colour when piped).
  - In the TUI, the `Static` widget passes its own width.

  So the same object lays itself out for a 40-column portrait phone, a
  60-column landscape-ish window and a 100-column desktop. The CLI never
  imports Textual.
- **The wrap rule.** Text wraps at the available width. There is no
  80-column floor any more. Below 40 columns nothing is designed: Rich still
  folds, but layouts may degrade. Quotations still render verbatim; wrapping
  never alters their characters.
- **Layout switches, one rule for all renderables:**
  - `narrow` below 60 columns: one column, labels above values, tables
    stacked;
  - `wide` from 60 columns up.
- **Conjugation.** The principal-parts line is always shown
  (`läuft / lief / ist gelaufen`). Tenses are laid side by side, as many as
  fit: `tenses_per_row = max(1, (width - 11) // 23)`. That is 1 at 40
  columns, 2 at about 60 and 3 at 80. At 40, each tense is its own stacked
  block: a heading, then six "person form" rows, each 11 + about 28 columns.
  - The default set (Präsens, Präteritum, Perfekt, Imperativ) and the full
    set (`--conj`, `c`) are unchanged. In portrait they simply stack and
    scroll; no paging keys are needed.
  - Separable verbs show the data's split forms (`rufe an`), and the entry
    header carries the **TRENNBAR an|rufen** badge, from `separable_prefix`
    (§3.3). Cards no longer show it (§7.12, decision 6).
  - Subordinate-clause forms are stored but not shown.
- **Width-parametrised test hook**, replacing the 80-column hook.
  - Render each function into `Console(width=w, record=True,
    file=io.StringIO())` for `w` in 40, 60, 80 and 100.
  - Assert two things: every line of `export_text()` is at most `w`
    characters; and nothing is lost — every form, gloss and example of the
    fixture appears in the text.
  - Fixtures: Band, laufen, anrufen, verschlimmbessern and Deutschland (a
    proper noun).

---

## 7. `learning.db`

### 7.1 Schema v1 (created complete in issue 010)

```sql
-- The schema the models in learning/models.py express (§7.7); created by Alembic revision 0001
-- (§7.6), which alembic_version records. Timestamp columns are SQLAlchemy DateTime and
-- card.content is sqlalchemy.JSON, so the emitted DDL names those types; affinities match.
CREATE TABLE word (id INTEGER PRIMARY KEY,
  lemma TEXT NOT NULL, pos TEXT NOT NULL, discriminator TEXT NOT NULL,   -- the hint key
  created_at TEXT NOT NULL, UNIQUE (lemma, pos, discriminator));
CREATE TABLE phrase (id INTEGER PRIMARY KEY,
  en TEXT NOT NULL, de TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  tatoeba_de_id INTEGER, tatoeba_en_id INTEGER,      -- provenance; NULL when hand-written
  created_at TEXT NOT NULL);
CREATE TABLE card (id INTEGER PRIMARY KEY,
  word_id INTEGER REFERENCES word(id), phrase_id INTEGER REFERENCES phrase(id),
  card_type TEXT NOT NULL CHECK (card_type IN ('meaning_de_en','meaning_en_de','meaning_de_de',
     'stammformen','conjugation','phrase_en_de')),   -- 'article' dropped in place, §7.6
  content TEXT NOT NULL,                 -- JSON, §7.2: the card's own copy
  created_at TEXT NOT NULL,
  suspended INTEGER NOT NULL DEFAULT 0, deleted_at TEXT,
  fsrs_state INTEGER NOT NULL, fsrs_step INTEGER, stability REAL, difficulty REAL,
  due TEXT NOT NULL, last_review TEXT,   -- last_review IS NULL means new
  link_state TEXT NOT NULL DEFAULT 'linked' CHECK (link_state IN ('linked','unlinked')),
  check_ack TEXT,                        -- fingerprint of a dismissed check flag (§8.3)
  CHECK ((word_id IS NULL) <> (phrase_id IS NULL)));
CREATE INDEX card_due ON card(due) WHERE deleted_at IS NULL AND suspended = 0;
CREATE INDEX card_word ON card(word_id);
CREATE INDEX card_phrase ON card(phrase_id);
-- Deleted cards are hidden by the session's global criteria (§7.7), not by a view.
CREATE TABLE review (id INTEGER PRIMARY KEY, card_id INTEGER NOT NULL REFERENCES card(id),
  session_id TEXT NOT NULL, reviewed_at TEXT NOT NULL,
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4), scope TEXT NOT NULL,
  duration_ms INTEGER, answer TEXT,      -- typed answer or attempt (§7.4, §7.13)
  state_before TEXT NOT NULL, state_after TEXT NOT NULL);   -- fsrs Card.to_dict() JSON
CREATE INDEX review_card ON review(card_id, reviewed_at);
CREATE INDEX review_time ON review(reviewed_at);
CREATE INDEX review_session ON review(session_id);
CREATE TABLE deck (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE TABLE deck_member (deck_id INTEGER NOT NULL REFERENCES deck(id) ON DELETE CASCADE,
  word_id INTEGER REFERENCES word(id), phrase_id INTEGER REFERENCES phrase(id),
  CHECK ((word_id IS NULL) <> (phrase_id IS NULL)));
CREATE UNIQUE INDEX deck_member_word ON deck_member(deck_id, word_id) WHERE word_id IS NOT NULL;
CREATE UNIQUE INDEX deck_member_phrase ON deck_member(deck_id, phrase_id) WHERE phrase_id IS NOT NULL;
CREATE TABLE fsrs_params (scope TEXT PRIMARY KEY, parameters TEXT NOT NULL,
  desired_retention REAL NOT NULL);      -- empty in v1, so defaults; a future optimiser writes here
CREATE TABLE operation_groups (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at DATETIME NOT NULL);
CREATE TABLE operations (id INTEGER PRIMARY KEY AUTOINCREMENT,      -- kohle's columns (§7.8)
  group_id INTEGER NOT NULL REFERENCES operation_groups(id),
  entity_type TEXT NOT NULL, entity_id INTEGER NOT NULL, action TEXT NOT NULL,
  field TEXT,                            -- changed attribute names (Harald fills it)
  state TEXT);                           -- JSON of the old values (Harald fills it)
```

- **Two partial unique indexes, not `UNIQUE(deck_id, word_id, phrase_id)`**,
  because SQLite treats NULLs as distinct in UNIQUE constraints, so the
  single constraint would never fire.
- **The whole v1 schema is created in issue 010**, by Alembic revision
  `0001`, rather than grown slice by slice. It is fully designed here, and the user will study on the phone
  between slices. Per-slice migrations would mean shipping and testing schema
  changes against real data with no benefit. `conjugation` is in the
  `card_type` CHECK now because changing a CHECK later means rebuilding the
  table. Until about v0.9 a change like that edits `0001` in place instead
  (D9, §7.6); change 3 did so to drop `article`.
- **Connection settings**, set by the engine's connect hook (§7.7):
  `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=FULL`,
  `busy_timeout=5000`. WAL lets `harald backup` read
  while the TUI writes. FULL means a grade survives an OS crash or power loss,
  not only a process kill, at the cost of one fsync per grade, which is
  negligible.
- **Timestamps**: naive-UTC `DateTime` columns, as in kohle. SQLAlchemy
  stores them as fixed-width ISO text, so string order is time order. They
  are converted to aware UTC at the fsrs boundary.
- **Migrations**: Alembic, with `target_metadata` from the models, a
  pre-migration backup, and a fast path that skips importing Alembic (§7.6).
- **All access goes through kohle's `UnitOfWork` / `DbTransaction.execute`**
  (§7.7): commit on `Ok`, roll back on `Err` or on any exception. Services do
  their persistence through `DbTransactionContext.run`, which maps
  `IntegrityError` to `UniqueViolation`. Both are broad-catch seams, with
  kohle's Override (§14.2). The runtime engine keeps kohle's default pysqlite
  transaction handling. The earlier draft's explicit `BEGIN IMMEDIATE` was
  dropped: the TUI is the only writer, and `busy_timeout` covers a concurrent
  `harald backup` reader.

### 7.2 Card content (`learning/content.py`): the card's own copy

| card_type | content JSON | FSRS scope | answer |
|---|---|---|---|
| `meaning_de_en` | `lemma, pos, gender, gloss, labels, example?, note?` | meaning | typed attempt, then self-graded (below); front: article + lemma, pos, note, German example, and an Answer field; back: `[labels] gloss` (+ translation) |
| `meaning_en_de` | same | meaning | checked (§5.1); front: `[labels] gloss`, pos, note, the example's translation, and a field labelled `Art. + noun` or `Word`; back: article + lemma (+ German example) |
| `meaning_de_de` | `lemma, pos, gender, definition, labels, note?` | meaning | checked (§5.1); front: German definition, pos, note, and the field; back: article + lemma |
| `stammformen` | `infinitive, hint, pres3sg, preterite, participle, auxiliaries, separable_prefix` | conjugation | front: infinitive and hint; three typed fields: er/sie/es Präsens, Präteritum, Perfekt (`ruft an` / `rief an` / `hat angerufen`); all must match |
| `conjugation` | `infinitive, hint, separable_prefix, slot, forms` (§7.12) | conjugation | front: infinitive, hint, tense; one typed field labelled with the person; any of `forms` matches |
| `phrase_en_de` | `{}`: the `phrase` row is the copy | phrase | typed attempt, then self-graded; front: English (+ note) and an Answer field, back: German |

- **Self-graded** (German → English and phrase cards), since 2026-10-28
  (§7.13): the front carries one Answer field, the reveal shows the attempt
  as `you: …` above the back, and the learner grades `1` Again or `2` Good.
  An empty attempt is graded Again at once. The attempt is stored as the
  review's `answer` but never compared, as the spec's non-goal, no typed
  checking of German → English or phrase answers, requires.
- **Checked** (English → German and German → German), since change 3: the
  answer is the word, with its article on a noun with a gender, graded by
  the rules of §5.1 (Again, Hard or Good). The field is labelled
  `Art. + noun` on such a noun and `Word` on every other checked card (D16,
  D17). The review's `answer` is the typed text, or `first | second` after
  a retry.
- **`note`** (issue 026; D27–D36): the learner's one-line hint or mnemonic,
  at most 36 characters (D30), stored only when one was written. Both cards
  of an English sense carry the same note, and a German sense's note goes on
  its German → German card. It is one dim row in parentheses under the part
  of speech and above the example, on the front. The front stays on screen
  through the reveal, the check and the retry, so the note is visible on
  both sides (D36). Duplicate detection ignores it (§7.3). Stammformen and
  conjugation cards take none (D35). The phrase note keeps its column on
  the `phrase` table and gets the same look (D33).
- **`labels`.** English senses' labels were always copied; the English →
  German front now shows them as `[colloquial] gloss`, like the German →
  English back (D37). German → German content gains the German sense's
  `labels` (D37), stored for repairs (§8.3) but not shown in v1, since the
  spec lists what that front shows. A card without the key reads as having
  no labels.
- **`gender`** is taken per card, from the entry its own sense came from
  (the user's decision, 2026-11-01, widening D20). The two cards of an
  English sense take the chosen English entry's gender. A German → German
  card takes its own German entry's, parsed from that entry's label (`das
  Band` → `n`, `der/das Liter` → `mn`, a bare lemma → `""`) by inverting
  `ARTICLES`. So a German sense picked from `der Band` beside English senses
  of `das Band` expects `der Band`. The code today gives every card the
  chosen English entry's gender, or `""` without one.
- `CARD_SCOPE` is a single dict from card type to scope. Moving
  `meaning_de_de` to its own scope is the one-line change the spec promises.
- `example` is the sense's first translated `kind == 'example'` example,
  copied at creation. It exists because several German → English cards of
  one word would otherwise show identical fronts with nothing to say which
  sense is being asked for.
- `hint` (Stammformen; conjugation cards follow the same rule, §7.12) is the
  word's first chosen English gloss, or its first chosen German definition
  when only German senses were picked, copied at creation. Without it,
  homograph verbs show identical fronts while expecting different answers:
  umfahren (`fährt um` vs `umfährt`). Found while laying out the study
  screens (§12.6). The article card, which copied a hint and the plural for
  Band n/m/f, See and Leiter, is gone (§7.14).
- **Separable verbs** (open question 5 part 2; revised by the user on
  2026-10-27, §7.12 decision 6):
  - the answers are the data's main-clause split forms (`ruft an`,
    `rief an`, `hat angerufen`);
  - the front gives no sign that the verb is separable. 012 shipped a
    **TRENNBAR an|rufen** badge there; the user dropped it from Stammformen
    and conjugation cards alike, and the 013 slice removes it;
  - `separable_prefix` (`"an"`) is still copied at creation from the entry
    (§3.3). It drives the feedback's note that the prefix moves to the end
    in main clauses, and `check` compares it like the forms (§8.1);
  - lookup keeps the badge in the entry header (§6).
- The Perfekt field expects `<aux 3sg> <participle>`, using
  `{"haben": "hat", "sein": "ist"}`. That mapping is German grammar, not
  source knowledge. Verbs with two auxiliaries accept either.

### 7.3 Adding a word (issues 010–014)

`PlanWordCards(dic).execute(headword, entry | None, en_sense_ids, de_sense_ids) -> CardPlan`
(issue 013 adds a `tenses` argument, §7.12; issue 026 adds `en_notes` and
`de_notes`, §7.14)
returns `CardPlan(word_hint, cards: list[NewCard], refusals: list[Refusal(card_type, missing: list[str])])`.
- `PlanWordCards` is a plain use-case class in `use_cases/cards.py`
  (§11.2), because as designed here it reads only the lexicon.
- If issue 010 puts the dedupe against live cards (below) in the planner
  rather than in `CreateWordCards`, the planner reads `learning.db`. It
  then becomes a `UnitOfWork` subclass, with the lexicon passed to
  `execute`.

- Every chosen English-edition sense gives one `meaning_de_en` and one
  `meaning_en_de` card. Every chosen German-edition sense (only those with a
  `sense_index`; headings can't be picked) gives one `meaning_de_de` card.
  Each card's `gender` comes from the entry its own sense came from (§7.2).
- The Stammformen card (verbs) is added **once per word**, whenever any sense
  is added. It is refused with the missing items named: `missing:
  Präteritum, auxiliary`. German labels are used for forms, because that is
  what the learner sees on the card.
- **Nouns get no article card** (spec revision of 2026-11-01, D25). The
  article is part of the typed English → German and German → German answer
  (§5.1), so a noun without a gender is refused nothing; its checked cards
  are typed without an article (D16).
- The two pickers are separate: English-edition senses of the chosen English
  entry, and German-edition senses of the whole (lemma, pos) group, grouped
  under each `de_entry` label. German-edition-only headwords (no English
  entry) can be added. They get `meaning_de_de` cards only, with hint
  `(lemma, pos, '')`.
- **Dedupe**: a planned card identical in `(word, card_type, content)` to a
  live card is dropped. The pickers mark senses that already have cards.
  `note` is left out of the comparison (`cards._key`), so a noted card still
  matches its sense's plan and keeps its "(has cards)" mark (issue 026).
- **Notes** are entered on the pickers with `h` (D28, D29) and passed to the
  planner as `en_notes` and `de_notes`. A sense that already has cards takes
  none (D34). The flow is in §7.14.
- `CreateWordCards(session).execute(plan, deck_ids) -> Result[list[int],
  LearningDbError]` runs in **one transaction** (`DbTransaction.execute`, §7.7):
  upsert the `word` row by hint key, insert the cards (fsrs state from a
  fresh `Card(card_id=<new id>)`), insert deck memberships. Refusals are
  shown before the user confirms, and they never block the other cards.

### 7.4 Study (issues 010, 012, 015, 016, 023–025)

`NextCard(session).execute(now, session_id, deck_id | None) ->
Result[Option[StudyCard], LearningDbError]` (§14.10). Like every `learning.db` access it runs through
`DbTransaction` (§7.7). Eligible
cards are live, not suspended, in the deck if a filter is set, and **not
sibling-buried**.
1. Cards that have been reviewed before and have `due ≤ now`, earliest due
   first. This includes learning-step re-shows.
2. Otherwise a new card (`last_review IS NULL`), oldest first, if fewer than
   `new_cards_per_day` cards had their first review today.
3. Otherwise a Learning or Relearning card due within the next 20 minutes
   (learn-ahead), so a card just graded Again still comes back before the
   session ends.
4. Otherwise return `Option.none()`, which ends the session and shows the summary.

- **Day**: local time, starting at `day_starts_at` (default 04:00). "Today"
  means `reviewed_at ≥` the start of the current study day, converted to UTC.
- **Sibling burying is computed, never stored**: a card is excluded if any
  *other* card with the same `word_id` or `phrase_id` **and the same
  `card_type`** has a review today (D11; the spec's wording, D40). So a
  noun's German → English and English → German cards can come up on the
  same day, while two English → German cards of one word bury each other.
  "Card type" here is the `card_type` value (`meaning_de_en`,
  `meaning_en_de`, `meaning_de_de`, `stammformen`, `conjugation`,
  `phrase_en_de`), not the FSRS scope (the user's decision, 2026-11-01), so
  a word's German → English and English → German cards may appear on the
  same day. Computing it leaves nothing to clean up, it
  survives a kill, and burying across deck filters follows automatically.
  Not built yet: `next_card` has neither burying nor the cap (issue 015).
- `Grade(session).execute(card_id, rating, now, session_id, duration_ms,
  answer) -> Result[None, LearningDbError]` runs in **one transaction**
  (`DbTransaction.execute`): read the card's fsrs state, call
  `scheduler_for(scope).review_card(card, rating, review_datetime=now_utc,
  review_duration=duration_ms)`, update the card's fsrs columns, and insert
  the `review` row with both state snapshots. On commit, the grade is
  durable. On `Err` nothing was written: the TUI shows the error and keeps
  the card on screen, so "loses at most the card on screen" still holds.
  `answer` is what the learner gave: a checked card's answer, or a
  self-graded card's attempt (`''` when empty, §7.13). Self-graded reviews
  from before 2026-10-28 have `NULL`, because no attempt was asked for.
- **Checked cards grade themselves.** Stammformen and conjugation: correct →
  `Rating.Good`, wrong → `Rating.Again`, so a failed check is a lapse.
  English → German and German → German: Again, Hard or Good from
  `check_meaning` (§5.1). D8 amends the confirmed "correct → Good, wrong →
  Again" for these two. `_answer_checked` takes the rating from its caller,
  or none for a refusal or a retry, which write nothing (§7.14).
- **`AnswerMeaning` reads both databases**: the card and its previous answer
  from `learning.db`, the typed word's rows from the lexicon (issue 024),
  then writes at most one review in the same transaction. Study checks that
  the lexicon opens before the first card (F10). The retry's first answer
  lives on the screen only.
- **Self-graded cards** (German → English, phrase) **are graded Again or
  Good** (since 2026-10-28, §7.13). The learner types an attempt before the
  reveal, and an empty attempt is graded Again without a further keypress.
  The learner is never offered Hard or Easy; Hard comes only from the
  meaning check. `Grade` and FSRS still accept all four ratings, the
  `rating` CHECK is unchanged, and earlier reviews keep the Hard and Easy
  grades they were given.
- **Session summary** = `SessionSummary(session).execute(session_id)`, computed from the
  review log. "Reviewed" counts distinct cards. "Answered correctly" counts
  cards whose first grade in the session was not Again. Because it comes from
  durable rows, a summary is exact even when the session ran across learning
  steps. `session_summary` counts `rating != 1`, so a Hard from the meaning
  check (a wrong article, a second try) counts as answered correctly, and an
  escalated Again does not. Refusals and first tries write no row, so a card
  counts only once its final grade is written.
- **Schedulers**: one `fsrs.Scheduler` per scope, built from the
  `fsrs_params` row or the package defaults and cached per process. Fuzzing
  stays on. Tests pass `enable_fuzzing=False` through a factory argument.
- `now` is always a parameter. Nothing in `learning/` calls `datetime.now()`
  itself, so day boundaries, caps and burying can be tested.

### 7.5 Card management (issues 016, 017)

- **Edit**: the card's content fields, plus the `phrase` row for phrase
  cards, open in the `$EDITOR` template (§9). Validation is per type: no
  empty required field, gender drawn from `mfn`. FSRS state is kept, since an
  edit is a correction, not a new card.
- **Suspend and unsuspend**: a flag.
- **Delete**: set `deleted_at`. The session's global criteria (§7.7) hide
  deleted cards from every ORM query unless it opts in with `include_deleted`,
  so "removed from every listing" lives in one place. Review rows remain,
  with their foreign keys intact.
- **Decks**: create and delete (membership rows cascade, cards are
  untouched), and toggle an item's membership from the add screen or the
  cards screen. The scheduler never reads deck tables. Only `NextCard`'s
  filter does.

### 7.6 Migrations (Alembic)

Alembic is the user's choice, as in kohle. It replaces the hand-rolled
`MIGRATIONS` list and `PRAGMA user_version` of the earlier draft.

**Scope: `learning.db` only.** `lexicon.db` stays on `SCHEMA_VERSION` (§3.5).
It is rebuilt from scratch by every build and never upgraded in place, so
there is no chain of revisions to apply. Its only compatibility question is
exact equality with the running code. An `alembic_version` table would just
add bytes to a file that must change only when its content does.

**Models are the source of truth.** `learning.db` is accessed through SQLAlchemy
at runtime with kohle's infrastructure (§7.7). So, as in kohle's `env.py`,
`target_metadata = Base.metadata`, where `Base` is Harald's
`DeclarativeBase` in `learning/models.py`.
- **Revisions are drafted with `alembic revision --autogenerate`** and then
  reviewed by hand. Autogenerate misses some SQLite details (partial-index
  `WHERE` clauses, CHECK changes), and a revision ships to the only copy of
  the user's data.
- **A drift test** runs `alembic.command.check` against a database upgraded
  to head. It fails if the models and the revisions disagree.
  - It does not see CHECK constraints. In Alembic 1.20.1 their comparison is
    an opt-in plugin, `alembic.ext.checkconstraint_byname`, which `env.py`
    doesn't enable (checked 2026-11-01). So a second migration test reads
    the `card` table's SQL from `sqlite_master` after an upgrade and asserts
    that its `card_type` CHECK lists exactly `CARD_TYPES`. 0001's CHECK is a
    frozen copy of what `CARD_TYPES` generated, not generated itself.
- **Until about v0.9, restructuring edits revision `0001` in place** (D9, the
  user's policy, 2026-10-30). The app has never run on the phone, so no
  `learning.db` exists that a new revision would have to carry. Change 3 is
  the first use (D13): `CARD_TYPES` and 0001's literal CHECK lose `article`
  together, and the empty dev `learning.db` is deleted and recreated.
  - A file already at `0001` keeps its old CHECK silently, because Alembic
    sees nothing to do. Only dev files can be in that state.
  - From about v0.9, every schema change is a new revision with the
    data-preservation test below.

**Layout.** The script directory ships *inside* the package, because Harald
runs installed on a phone, not from a checkout.

```
src/harald/learning/models.py                Base(DeclarativeBase) and the §7.1 tables
src/harald/learning/migrate.py               HEAD = "0001"; fast-path check; programmatic upgrade
src/harald/learning/migrations/env.py        online only; target_metadata = Base.metadata;
                                         connection from config.attributes
src/harald/learning/migrations/script.py.mako   template for `alembic revision` (dev only)
src/harald/learning/migrations/versions/0001_initial.py
alembic.ini (repo root, dev only)        script_location = src/harald/learning/migrations
```

- **Revision ids** are sequential four-digit strings (`alembic revision
  --rev-id 0002 --autogenerate -m …`) in one linear history. A test asserts a
  single head.
- **`0001_initial.py`** is the reviewed autogenerate output for the §7.1
  models. Later revisions use `op.add_column` or `op.batch_alter_table`.
  `batch_alter_table` performs SQLite's copy-and-rename table rebuild, which
  is the main thing Alembic buys on SQLite: changing a CHECK or dropping a
  column needs it.
- **Runtime `Config`, built in code with no ini file.** `script_location` is
  the absolute path `Path(migrate.__file__).parent / "migrations"`, rather than
  the `harald.learning:migrations` resource form, whose code path Alembic's own
  source marks as untested.
- **Packaging.** `env.py` and `versions/*.py` are Python files and land in the
  wheel. `script.py.mako` is only needed by `alembic revision`, which runs
  from the source tree.

**Open-time sequence**, `open_learning_db(path) -> Result[LearningDb, LearningDbError]`
(`learning/db.py`):
1. **Build the engine.** Call `make_engine(path, pragmas=LEARNING_DB_PRAGMAS)`
   (§7.7) and `make_session_factory(engine)`. That imports SQLAlchemy and its
   ORM, which a TUI start pays for anyway, but not Alembic.
2. **Fast path.** On a plain engine connection, read `SELECT version_num FROM
   alembic_version`. A missing table counts as no revision
   (`sqlalchemy.exc.OperationalError`, caught by type).
   - If the revision equals `HEAD`, return `Ok(LearningDb(engine,
     session_factory))`. Alembic, and Mako with it, is not imported, which
     saves the part of the 278–296 ms `alembic.command` import (§0) that comes
     on top of SQLAlchemy.
   - A test keeps `HEAD` equal to Alembic's computed head, so the constant
     cannot drift.
3. **Check the revision.** Otherwise import Alembic lazily and load the script
   directory.
   - A revision this Harald doesn't know comes from a newer Harald, so return
     `Err(LearningDbTooNew(found, HEAD))` and touch nothing. Harald never
     downgrades at runtime.
   - A file with tables but no `alembic_version` returns
     `Err(NotALearningDb(path))`.
4. **Backup.** If the file holds a revision, write the pre-migration backup
   first: `VACUUM INTO 'learning.db.pre-<HEAD>.bak'` next to it, run through
   `engine.connect().execution_options(isolation_level="AUTOCOMMIT")` with
   `exec_driver_sql`, because VACUUM cannot run inside a transaction. If that
   fails, return `Err(MigrationFailed("backup", …))` without migrating. A
   brand-new file needs no backup.
5. **Upgrade.**
   - Use a separate migration engine, `make_engine(path)` plus SQLAlchemy's
     documented pysqlite recipe for transactional DDL: set the DBAPI
     connection's `isolation_level = None` on connect, and emit `BEGIN` on the
     engine's `begin` event.
   - Put the open connection into `config.attributes["connection"]` and call
     `command.upgrade(config, "head")`.
   - `env.py` configures `transactional_ddl=True` and
     `transaction_per_migration=True`, so each revision commits or rolls back
     whole. A failure in revision 3 leaves the database consistently at
     revision 2, with the backup beside it.
   - This step is a broad-catch seam (§14.2): any exception becomes
     `Err(MigrationFailed("upgrade", …))`.
   - The recipe lives only on the migration engine. The runtime engine keeps
     kohle's default pysqlite transaction handling, so that `DbTransaction`
     behaves exactly as in kohle.
6. **Return.** Dispose of the migration engine and return `Ok` with the
   runtime engine from step 1.

Further details:
- **Foreign keys.** The migration engine leaves `PRAGMA foreign_keys` off
  (SQLite's default), which `batch_alter_table` rebuilds require. The runtime
  engine's connect hook turns it on, as kohle's does.
- **No offline mode.** `env.py` refuses `alembic upgrade --sql`. Migrations
  only ever run against a real file, and SQLite batch migrations can't render
  offline without hand-kept table snapshots (`copy_from`) in every batch
  revision.
- **Dev CLI path.** `uv run alembic -x db=PATH upgrade head` (and `revision
  --autogenerate`) works on an explicitly named file. There is no default URL,
  so nothing is migrated by accident.

**Testing migrations** (all on the desktop, against temporary files):
- **Round trip.** Upgrade base → head, then check the result: `sqlite_master`
  holds the §7.1 objects and `alembic check` reports no drift. Downgrade to
  base and upgrade again. kohle has `test_migration_downgrade.py` because a
  broken downgrade went unnoticed there.
- **Data preservation, from `0002` on.** Build the database at the previous
  revision, insert representative rows, upgrade, and check that they survive
  in the expected shape.
- **Head.** `HEAD == ScriptDirectory.get_current_head()`, and there is exactly
  one head.
- **`open_learning_db`:**
  - a fresh path ends at head with no backup;
  - an older revision gets `learning.db.pre-<HEAD>.bak` and is upgraded;
  - an unknown revision returns `LearningDbTooNew` and leaves the file
    byte-identical;
  - a revision that raises (from a test-only script directory) returns
    `MigrationFailed` and leaves the database at the last good revision.
- **Unit tests** build the schema from `Base.metadata.create_all` on an
  in-memory engine, as kohle's `conftest.py` does. Only the migration tests
  drive Alembic.
- **Rehearsal on real data before releasing a revision.** Write a fresh
  copy with `harald-cli backup --to PATH` (§10), copy that file once more,
  and run `alembic -x db=<second copy> upgrade head` on the second copy,
  never on the backup or the live file. It runs from a checkout: on the
  phone, the Termux checkout with its venv active (not `uv run`, which syncs
  the dev tools back in); on the desktop, once the user has moved the copy
  there their own way.
- **On the phone.** Issue 009's checklist covers installing the stack on
  Termux and running one upgrade there (§15).

### 7.7 kohle's database infrastructure, and the future shared package

The user plans to converge Harald and kohle on one shared db-handling package.
So `learning.db` uses **kohle's infrastructure, with kohle's names and shapes**,
in mirrored module paths. Lifting it out later becomes a package rename, not a
rewrite. Mirrored paths:

| Harald module | kohle original | Contents |
|---|---|---|
| `harald/core/result.py` | `kohle/core/result.py` | `Result[T, E]`, unchanged API; `E` bound to `Exception` |
| `harald/core/option.py` | `kohle/core/option.py` | `Option[T]`, kohle's API, typed; a picklable `bool` flag instead of kohle's sentinel; `from_optional` added (§14.10) |
| `harald/db/connection.py` | `kohle/db/connection.py` | `make_engine(path, *, pragmas=None, read_only=False)`, `make_session_factory(engine)`, the PRAGMA connect hook; used for both databases |
| `harald/infrastructure/infra_errors.py` | same path | `InfrastructureError`, `UniqueViolation(constraint)`, `check_if_unique_constraint_failed(err, column)` |
| `harald/infrastructure/transaction_context.py` | same path | `DbTransactionContext(session)` with `run(op) -> Result[T, InfrastructureError]` (flush; `IntegrityError` → `UniqueViolation`; any other `Exception` → `InfrastructureError(str(e))`), plus kohle's audit state: `transaction_group`, `transaction_steps`, `record_transaction_step()` |
| `harald/infrastructure/uow.py` | same path | `DbTransaction(session).execute(use_case)`: on `Ok`, add the recorded `Operation` rows and commit; roll back on `Err` or exception (→ `Err(e)`); close the session in `finally`. `UnitOfWork[T, E]` with `_run` |
| `harald/infrastructure/crud.py` | same path | `crud_create` / `crud_update` / `crud_delete` / `crud_retrieve` (§7.8) |

**How Harald uses it** (kohle's pattern, Harald's domain modules):
- `learning/models.py`: `class Base(DeclarativeBase)` and mapped classes `Word`,
  `Phrase`, `Card`, `Review`, `Deck`, `DeckMember`, `FsrsParams`.
  - CHECK constraints and the two partial unique indexes go in
    `__table_args__` (`CheckConstraint`; `Index(..., unique=True,
    sqlite_where=...)`).
  - `Card.content` is `sqlalchemy.JSON`.
  - Types are `Integer`, `Text`, `Float`, `DateTime`, so the emitted DDL keeps
    §7.1's affinities.
- **Service functions** take a `DbTransactionContext`, do persistence through
  `ctx.run(op)`, and map infrastructure errors into Harald's families with
  `map_err`, as kohle's services do. For example `DeckNameTaken(name) if
  check_if_unique_constraint_failed(err, "deck.name") else StorageError(str(err))`.
- **Use cases are `UnitOfWork` subclasses with `execute(...)`, in
  `harald/use_cases/` (§11.2):**
  - `CreateWordCards`, `SavePhrase`, `EditCard`, `SetSuspended`,
    `DeleteCard` (`use_cases/cards.py`);
  - `NextCard`, `Grade`, `SessionSummary` (`use_cases/study.py`);
  - `CreateDeck`, `DeleteDeck`, `SetDeckMembership` (`use_cases/decks.py`).

  Front-ends construct one with a fresh session, as kohle's CLI does:
  `Grade(ldb.session()).execute(card_id, rating, now, …)`.
- **Code layout: kohle's layers on Harald's packages** (revised 2026-10-20,
  §11.2).
  - Use cases live in `harald/use_cases/`, as in kohle. The earlier
    revision kept them inside the domain modules; the user chose kohle's
    `use_cases/` layer instead (confirmed 2026-10-24).
  - Their services stay in `harald/learning/<area>.py`, next to the models
    and errors of the database they write, rather than in a separate
    `services/` folder. `lexicon/` and `build/` already play that role for
    their side, and keeping one tree per database keeps each database's
    code together.
  - Only the infrastructure has to match kohle for the lift.
- **Session settings are kohle's:** `autoflush=False`,
  `expire_on_commit=False`. `DbTransaction.execute` closes the session after
  each use case, so a use case is single-shot, and returned objects stay
  usable because they don't expire.
- **Deleted cards are hidden in one place**, replacing the earlier
  `live_card` view. `learning/db.py` registers SQLAlchemy's documented global-
  criteria recipe on the session factory: a `do_orm_execute` listener adds
  `with_loader_criteria(Card, Card.deleted_at.is_(None))` unless a query sets
  `execution_options(include_deleted=True)`. Only the history-keeping code
  opts out. An ORM query that forgets a filter cannot list deleted cards.
- **Timestamps follow kohle:** naive-UTC `DateTime` columns, which SQLAlchemy
  stores as fixed-width ISO text, so string order is time order. They are
  converted to aware UTC only at the fsrs boundary, because fsrs rejects naive
  datetimes.

**What Harald deliberately does differently**, each one a thing a future
shared package would have to resolve:
1. **An engine factory, not a module-global engine.**
   - kohle's `connection.py` builds `engine` at import time from a hardcoded
     `sqlite:///kohle.db`, plus a module-level `session_local` and `base`.
   - Harald has two databases and a configurable path, and building an engine
     at import time would also put SQLAlchemy on the lazy-import path of
     every command.
   - So: `make_engine(path, *, pragmas=None, read_only=False)` and
     `make_session_factory(engine)`. `read_only` builds the `mode=ro`
     `immutable` URI that `lexicon.db` uses.
     kohle would become `engine = make_engine(Path("kohle.db"),
     pragmas={"foreign_keys": "ON"})`.
   - **This is the main fix a shared package would need.**
2. **The connect hook takes a PRAGMA map** instead of hardcoding
   `foreign_keys=ON`. Harald's `learning.db` needs `foreign_keys=ON`,
   `journal_mode=WAL`, `synchronous=FULL` (a grade survives power loss) and
   `busy_timeout=5000`. kohle passes only `foreign_keys`.
3. **No declarative base in the infrastructure.** kohle's `connection.py`
   owns `base = declarative_base()` (the legacy API). Harald's `Base` lives
   in `learning/models.py`. A future shared package should not own an application's
   metadata.
4. **The audit trail is kohle's, retained (§7.8), with one usage
   difference.** Harald fills `Operation.state` and `Operation.field`, which
   kohle defines but never writes, with the old values of changed attributes,
   captured by a `before_flush` listener. That is what makes undo possible.
   The schema and the decorator API are kohle's. A future shared package
   would carry the audit (models as something each app declares on its own
   `Base`, the decorators, `record_transaction_step`), and kohle could adopt
   the snapshot hook.
5. **A programmatic Alembic runner** (`learning/migrate.py`: `HEAD` fast path,
   pre-migration backup, per-revision transactions). kohle runs `alembic
   upgrade` by hand. This is a shared-package candidate that kohle could
   adopt.

**Future package boundary. Informational, user-owned, not a Harald
deliverable.** The user has deferred the shared package and will assess
reusability themselves. No Harald issue builds it. This section and the
mirrored names only keep a later lift cheap.
- **Shared:**
  - `core/result.py` and `core/option.py`;
  - `db/connection.py` (the engine and session factories, the PRAGMA hook);
  - `infrastructure/{infra_errors, transaction_context, uow, crud}.py`,
    including the audit trail, with `Operation` / `OperationGroup` declared
    by each app on its own `Base`, and Harald's before-state snapshot hook;
  - the programmatic migration runner.
- **Stays in each application:**
  - its `Base` and models, its Alembic script directory, its domain errors,
    use cases and services;
  - kohle's `model_serde`;
  - Harald's `lexicon.db` access (its tables, mapped classes and
    queries, on the shared engine factory) and the build.
- **Naming and timing** of the package are the user's call. Nothing in
  Harald depends on it existing.

**`lexicon.db` uses the ORM too, in the same declarative style**, by the
user's decision: one data-access style, readable in review.
- `lexicon/models.py` has its own `Base`, as `learning/models.py` does,
  following kohle's conventions.
- One difference remains: it sits behind the `lexicon/` package interface,
  so callers get dataclasses and never a `Session` or a mapped class. A
  later Core or Rust swap therefore stays inside the package.

The details are in §4.4. The accepted startup cost and its budgets are in
§0 and §14.9.

### 7.8 Audit trail (kohle's, retained)

The user keeps kohle's audit trail in `learning.db`, for elegant rollbacks,
undos and deletes later. This reverses the earlier skip. It exists only in
`learning.db`: `lexicon.db` is rebuilt and read-only, so there is nothing
there to audit.

**What is taken from kohle unchanged:**
- **Models** in `learning/models.py`: `OperationGroup(id, created_at)` and
  `Operation(id, group_id, entity_type, entity_id, action, field, state)`,
  with kohle's exact columns.
- **`DbTransactionContext`**, now kohle's full version:
  `transaction_group`, `transaction_steps`, and `record_transaction_step()`,
  which creates the group lazily on the first recorded write, so a use case
  that only reads leaves no trace.
- **`DbTransaction.execute`**, which adds the steps before commit.
- **Decorators** `crud_create`, `crud_update`, `crud_delete` and
  `crud_retrieve` (`harald/infrastructure/crud.py`), mirroring kohle's
  `crud.py`.

**What Harald adds, so that undo is possible:**
- kohle's `Operation` already has nullable `field` and `state` columns, but
  kohle never writes them. Its rows record only *that* something happened
  (`entity_type`, `entity_id`, `action`). Undoing an update or a delete needs
  the prior values.
- So Harald fills the existing columns. **The schema is unchanged; only the
  usage differs from kohle.**
  - `state` = JSON of the **old values of exactly the attributes the write
    changed**: `{"deleted_at": null}`, or
    `{"gloss": "tape, ribbon", "labels": []}`.
  - `field` = the changed attribute names, sorted and comma-joined.
- **How the old values are captured** without changing the decorators' API:
  - A `before_flush` listener on `learning.db`'s session factory reads
    SQLAlchemy's attribute history for every dirty and deleted instance. It
    stores old values in `session.info["audit_before"][(table, id)]`.
  - It has to run at flush time because `DbTransactionContext.run` flushes
    and resets that history before a decorator could see it.
  - `crud_update` and `crud_delete` then pop that entry into
    `Operation.state` and `Operation.field`.
  - `crud_create` leaves both `NULL`. Undoing a create removes or
    soft-deletes the created row, which needs no prior state.
- **No after-state is stored.** It is either the current row (for the most
  recent change) or the next operation's before-state. That is enough to
  walk undo back, and a future redo can be built from both.
- **Serialising:** datetimes as ISO text, `JSON` columns as nested JSON.

**What is audited.** Every `learning.db` write, each use case as one
`OperationGroup`:
- `CreateWordCards`: the word upsert, each card, each deck membership;
- `SavePhrase`, and writing your own pair: the phrase, its card, its deck
  memberships;
- `EditCard`: card content, or the phrase row for phrase cards;
- `SetSuspended`;
- `DeleteCard`: `crud_delete`, which sets `deleted_at` (kohle's comment
  applies: "a soft delete is recorded as a delete");
- deck create, delete and membership changes;
- every `harald check` repair (§8.3): relink (word hint), accept (card
  content, plus FSRS fields when reset), keep (`link_state`, `check_ack`).

**What is not audited:**
- Alembic migrations, which are schema changes; the pre-migration backup
  covers them.
- Backups, which only read.
- There is no "backup restore" feature (backups are never read back), so
  there is nothing to audit there.
- A refused meaning answer and the first try of a retry, which write nothing
  (§7.14). The final grade is audited like any grade. Note edits come with
  issue 017's `EditCard`, which audits content already.

**Grades are audited too** (recommended, and adopted):
- `Grade` records one group with two operations:
  - `review` `create` (the new review row);
  - `card` `update`, with the old FSRS fields in `state`.
- **Cost, measured** (§0): a grade with its audit group took 8.2–8.5 ms
  median, against 7.5–8.0 ms without, so +0.2–0.9 ms. It is the same single
  fsync under `synchronous=FULL`, and well inside the 15 ms target.
- The review log already holds before and after, so the operation rows
  duplicate a little. The gain is that "undo the last action" walks one log
  (operation groups) for every kind of write, instead of two.

**Soft delete and the global criteria.**
- The deleted-card criteria (§7.7) hide deleted rows from normal queries.
- Audit readers (and a future undo) must load deleted rows, so they set
  `execution_options(include_deleted=True)`.
- Undoing a delete clears `deleted_at`. Undoing a create soft-deletes the
  row for cards, and deletes it for rows with no dependants, such as deck
  memberships.

**Enabled, but not delivered in v1:**
- undo the last action; undo a delete; revert a card edit;
- roll back a `check` repair, including a schedule reset;
- undo the last grade.

The spec excludes undo of the last grade for v1, and none of these is in
scope. The audit is designed to be **sufficient** for them: every write
leaves its entity, action and prior values in one group per user action.

A future grade-undo should **append** a compensating record rather than
delete the review row. The spec keeps the full review log for FSRS
optimisation.

**Alembic.** `operation_groups` and `operations` are part of `learning.db`'s
revision `0001` (§7.1). The schema is designed before anything ships, so no
separate migration is needed. Later schema changes to audited tables need no
audit-specific migration, because `state` is schemaless JSON. A future undo
must just tolerate snapshots that name columns which no longer exist.

**Benchmark.** `warm.grade` (§14.9) measures the audited grade. Its budget
stays as confirmed.

---

### 7.9 Deviations found while implementing 010 (2026-10-25)

Where the code departs from §7 and §12, and why. Reviewed by the user as
one batch.

- **Use cases take `Config`, not a session.** §7.7 and §11.2 make learning
  use cases `UnitOfWork(session)` subclasses opened by `cli`. The existing
  use cases take `Config` and open their database inside `execute`, and the
  new ones follow them: each call opens `learning.db` through
  `learning.db.transact` and disposes the engine afterwards (one engine per
  grade). `UnitOfWork` and `crud_delete` were not carried over, since
  nothing uses them yet.
- **Sense picking uses positions.** `PlanWordCards(config).execute(headword,
  entry_index, en_senses, de_senses)`: `entry_index` into
  `headword.entries` (`None` for a German-only word), `en_senses` as indexes
  into that entry's senses, `de_senses` as `(german_entry, sense)` pairs.
  The model dataclasses carry no sense ids, so §7.3's `en_sense_ids` and
  `de_sense_ids` cannot be used as written.
- **`PlanWordCards` returns `Result[CardPlan, LearningDbError]`**, because
  the dedupe reads `learning.db`. `Refusal` and `CardPlan.refusals` exist
  and stay empty until issues 011 and 012.
- **Scope trims.** `NextCard.execute(now)` has no `deck_id` or `session_id`
  (016, 015); there is no daily new-card cap; `CreateWordCards.execute(plan,
  now)` takes no `deck_ids`. `now` must be timezone-aware and is stored as
  naive UTC.
- **Schema additions.** `OperationGroup.created_at` has a
  `CURRENT_TIMESTAMP` server default so `learning/` never calls
  `datetime.now()`. `DeckMember` has a mapper-only composite primary key.
  `fsrs_params` is never read yet; every scope runs on defaults.
- **Migration backup.** `learning.db.pre-<HEAD>.bak` via `VACUUM INTO`,
  which refuses to overwrite, so a stale backup from a failed attempt is
  deleted first.
- **No startup check of `learning.db` in the TUI.** One would create or
  upgrade it for someone who only looks words up. Study and Add word call
  the use cases, which open and migrate it, and show a toast when it is too
  new; lookup keeps working. §12's "cli opens it first" is not followed.
- **Plan not stored by the TUI.** The layering test does not allow
  `harald.learning` in `tui/`, so `AddWordScreen` re-runs `PlanWordCards` at
  confirm and again at create, which also gives a fresh dedupe. "Has cards"
  marks cost one `PlanWordCards` call per sense when the screen opens; a use
  case returning the marks in one transaction would be cleaner.
- **Screens.** No deck step, no study-start scope screen, no due/new counts
  in the study header or on Home (the sub-title reads "N done"), no "Backup
  written" line on the summary (none is planned now: backups are explicit,
  §10). Only the three meaning card types have
  faces. Grade keys `1`-`4` are hidden from the footer because four more
  hints overflow 40 columns; the buttons carry the key labels. (Since
  2026-10-28 there are two, `1` Again and `2` Good, still hidden, §7.13.)
- **Still unverified, by hand in Termux:** whether 9-column grade buttons
  are comfortable for a thumb, the 300 ms guard on a real double tap, and
  the same tap and row-count checks as 009.

---

### 7.10 Deviations found while implementing 011 (2026-10-26; superseded 2026-11-01)

**Superseded by change 3** (D25, issue 023): the article card type is
removed, and the article is part of the typed answer (§5.1, §7.14). Issue
011 is retired. These notes stay as the record of what was built. Three
still hold for other cards: the single `advance` action on space, the
lapsed card's return through learn-ahead, and the tap-guard test's timing.

- **Article cards are deduped by type alone.** The hint is the word's first
  chosen gloss, which can differ between adds, so identity by content would
  create a second article card when another sense is added later. §7.5 repair
  (015+) should expect the hint to vary.
- **Hint source.** The first chosen English gloss, or the first chosen German
  definition when only German senses were picked.
- **`check_article(gender, chosen)`** lives in `learning/answers.py` and
  trusts the card's `gender` string; any gender listed for the word is
  accepted (Band, See, Leiter). It returns `ArticleCheck(correct, accepted)`.
- **Grading in one transaction.** `answer_article` checks and grades together
  (Good if correct, Again if wrong) and stores the chosen article as the
  review's `answer`; the `AnswerArticle` use case wraps it.
- **Space key.** Textual stops at the first binding for a key even when its
  `check_action` refuses, so the article feedback screen uses one `advance`
  action for space. As built in 011 it revealed a self-graded card and
  continued on feedback. Since 2026-10-28 (§7.13) a self-graded card
  reveals from Enter in its Answer field or from the Show answer button,
  and space on its front types into that field, so `advance` only
  continues, after any feedback. Its footer label was "Show", which
  became wrong once the hint appeared only during feedback; it is now
  "Next" (`space Next  enter Next  esc End`).
- **A lapsed card returns at once.** A wrong answer is Again and falls inside
  the 20-minute learn-ahead window, so the card comes straight back and the
  session does not end after one wrong answer. This is the 010 behaviour.
- **Refusals repeat.** "missing: gender" shows on every add of a word that
  has none, even when other cards for it exist.
- **Article and Next buttons** ignore taps for 300 ms after they appear
  (§12.5). The tap-guard pilot tests monkeypatch `_TAP_GUARD_S` where timing
  mattered; the 010 grade-button guard test uses the real 0.3 s and may flake
  under load.
- **Still unverified, by hand in Termux:** taps on der / die / das and Next,
  the 300 ms guard, and the article feedback layout with the keyboard hidden.

### 7.11 Deviations found while implementing 012 (2026-10-26)

- **Form labels in a refusal.** `Präsens`, `Präteritum`, `Partizip II` and
  `auxiliary`, so §7.3's "German labels" holds except for the auxiliary,
  which matches the §7.3 example (`missing: Präteritum, auxiliary`).
- **A German-edition-only verb is refused.** It has no English-edition entry,
  so no principal parts; the refusal names all four forms.
- **Perfekt is `<hat|ist> <participle>`.** A verb with two auxiliaries
  accepts either. `answer_matches` (`text.py`) is NFC, strip, collapse
  whitespace, digraph-fold both sides, then compare case-sensitively.
- **Grading in one transaction**, as for articles: Good if all three fields
  match, Again otherwise; the review's `answer` is stored as `a | b | c`.
  `answer_article` and `answer_stammformen` share `_answer_checked`.
- **Feedback layout.** Left-aligned text in the card Static, not per-Input
  cells as in the wireframe. A wrong field shows `WRONG` on its row with
  `-> expected` on the line below, at every width.
- **Footer hint.** Only the Enter hint shows during input; space and digits
  type into the focused Input. The "ae/oe/ue/ss accepted" hint is omitted to
  save rows at 40x12.
- **Holding Enter can skip the feedback.** The last field's Enter submits and
  the next Enter continues; the tap guard covers buttons only, and keys are
  not debounced.
- **Layering.** The TUI may not import `learning.answers`, so
  `use_cases/study.py` re-exports `StammformenCheck`.
- **Test gaps.** The "second sense later" dedupe test synthesises a second
  sense and the missing-forms tests build gappy entries with
  `dataclasses.replace`, because no fixture verb has either.
- **Still unverified, by hand in Termux:** typing in the three Inputs with the
  soft keyboard, and the feedback layout at 40x12.

### 7.12 Per-(tense, person) conjugation cards (issue 013; open question 5 resolved 2026-10-27)

The user asked for open question 5 to be answered on recommended defaults,
relayed by the main session on 2026-10-27:
- six persons, with formal Sie folded into 3rd plural;
- no imperative;
- the tenses the data supplies;
- split forms for separable verbs;
- 012's refusal behaviour.

This section checks those defaults against the data and settles them. Two
places where the data forced a refinement are marked **Deviation**. Part 2
(separable verbs on Stammformen) was resolved for 012 with a TRENNBAR badge
(§7.2). The user has since dropped that badge from both card types and fixed
the conjugation front (decision 6), which reverses the earlier resolution on
that point. **Issue 013 is unblocked.** Decision 7 still awaits the user's
confirmation (§16).

**What the data supplies.** These figures come from `lexicon.db` schema 7,
built from the 2026-10-03 dump and queried read-only on 2026-10-27.
- **Coverage.** There are 10,981 verb entries.
  - 10,420–10,454 of them have each of the 84 finite slots of §3.2 (14
    tenses × 6 persons).
  - 527 have no conjugation table, mostly idioms and misspelt headwords
    (`abschiessend`). 187 of those still have principal parts.
  - 29 have 3rd-person forms only. These are impersonal verbs, e.g.
    `nieseln` → `nieselt` / `nieseln`.
- **No Sie row anywhere** (§0). `formal` does occur, but as a register
  marker: 83,773 rows tagged `formal,rare` are Konjunktiv II simple forms
  (`riefe an`), spread over all persons.
- **Imperative:** `imp.2sg` and `imp.2pl` only.
- **Compound tenses come fully conjugated per person, auxiliary included:**
  `ind.perf.1sg` is `bin gelaufen` or `habe angerufen`. A verb with two
  auxiliaries has both forms in each slot (`habe gefahren`, `bin gefahren`;
  615 entries).
- **Several plain forms in one slot:** 3,822 entries have at least one
  finite slot like this (`liefest` / `liefst`).
- **Separable verbs** (3,748 entries):
  - simple tenses are split, with the prefix last (`rufe an`, `riefst an`,
    Konjunktiv I `rufest an`);
  - compound tenses carry the prefix inside the participle or infinitive
    (`habe angerufen`, `werde anrufen`, `hätte angerufen`).
- **Konjunktiv II simple forms** are plain for only 1,031 of 10,421
  entries. For the rest, every form is `formal,rare`. `Entry.conjugation`
  then holds the first of them (`_display_forms`, §4.1), exactly as lookup
  shows.
- **Reflexives.** Reflexive idioms carry the pronoun per person (`mache mich
  auf den Weg`). Plain reflexive verbs carry none (`freue`). Some idiom rows
  are wrong upstream (`habe sich Mühe gegeben`).

**Decisions**

1. **Persons: six cards per tense**, in lookup's order and with lookup's
   labels: `ich`, `du`, `er/sie/es`, `wir`, `ihr`, `sie/Sie` (slot suffixes
   `1sg` … `3pl`).
   - Formal Sie is not a person of its own. It takes the 3rd-plural form in
     every tense, and the data has no Sie slot, so a separate card would ask
     the same slot twice. `sie/Sie` is already the label in lookup's table.
   - `wir` and `sie/Sie` always share a form. `ich` and `er/sie/es` share one
     in Präteritum and in both Konjunktive. They still stay separate cards:
     - they are different slots;
     - the person → form mapping is what the card drills;
     - FSRS makes an easy, learned card cheap.

     Merging cards with identical answers would make each verb's card set
     depend on its forms (modal verbs merge more in Präsens).
2. **Imperative: not offered.**
   - In the data it has du and ihr only, so it is not a tense with six
     persons.
   - A Sie imperative (`rufen Sie an`) would have to be built by rule
     rather than copied from the data.
   - The spec's cards are per (tense, person).

   If the user wants it later, it is two cards (`imp.2sg`, `imp.2pl`) through
   the same mechanism.
3. **Tenses offered: all 14 finite tenses of lookup's full table**, in its
   order: Präsens, Präteritum, Perfekt, Plusquamperfekt, Futur I, Futur II,
   Konjunktiv I, Konj. I Perfekt, Konj. I Futur I, Konj. I Futur II,
   Konjunktiv II, Konj. II Plusq., Konj. II Futur I, Konj. II Futur II.
   - **None is pre-selected.** The spec makes these cards on request.
   - **This is "the tenses the data supplies".** The data has all 14 for 95%
     of verbs, so what can be drilled is exactly what `c All tenses` shows.
   - **The list is fixed, not filtered per verb.** A tense the data lacks
     can still be chosen; it is then refused with the gap named (decision 7),
     just as Stammformen is attempted and then refused.
   - **Not trimmed, though two facts are worth knowing.** The compound
     tenses after Perfekt mostly drill the auxiliary (`hatte`, `werde`,
     `würde`). Konjunktiv II simple forms are marked rare for 90% of verbs;
     the everyday form is Konj. II Futur I (`würde anrufen`). Trimming would
     mean judging which tenses matter, and the spec leaves that to the
     learner.
4. **Perfekt and the other compound tenses.** The answer is the data's whole
   form, auxiliary included (`bin gelaufen`, `habe angerufen`).
   - The front shows the tense name and the person but never the auxiliary.
     Choosing haben or sein is part of the answer, as on the Stammformen
     card.
   - A verb with two auxiliaries accepts either, because both forms are in
     the slot.
   - Unlike 012, nothing is constructed and `AUXILIARY_3SG` is not used: the
     table slots are already conjugated per person.
5. **Answers.** There is one typed field, holding the verb form without the
   pronoun.
   - Any form that `Entry.conjugation` lists for the slot is accepted, using
     `answer_matches` (§5). That covers two auxiliaries and alternative forms
     (`liefest` / `liefst`). A card accepts what lookup shows.
   - Forms are copied verbatim. Reflexive idioms therefore include their
     pronoun, and an upstream error stays on the card until it is edited
     (017) or flagged by `check` (021).
6. **Separable verbs.** The answer is the data's main-clause form:
   - split, with the prefix last, in the simple tenses (`rufe an`);
   - joined in the compound tenses (`habe angerufen`, `werde anrufen`).

   On the card (decided by the user on 2026-10-27):
   - **The front gives no sign that the verb is separable.** It is
     `infinitive - hint`, the tense name, and `ich [ ]`. There is no
     TRENNBAR badge and no "(answer with the split form)" line. Whether the
     verb splits is part of what the typed answer shows.
   - **The main-clause note** ("trennbar: the prefix an goes to the end in
     main clauses") appears only on a wrong answer, and only when one of the
     card's forms ends in ` <prefix>`. A right answer needs no lesson, and
     on up to 84 cards per verb the note would be noise. The compound
     tenses never show it, because the data joins the prefix there.
   - `separable_prefix` stays in the content. It drives that note and
     `check` (§8.1).
   - Subordinate-clause forms (`anrufe`) are not accepted. They are stored,
     but they are not part of `Entry.conjugation`.

   **Deviation** from the default as phrased ("prompt shows … `ich rufe …
   an`"): the front shows `ich [ ]`, because `rufe` is the answer, and
   prefix-last holds only in the simple tenses, because the data joins the
   prefix in compound ones.

   **Stammformen loses its badge in this slice too.** This reverses the
   resolution of open question 5 part 2 recorded for 012 ("split forms plus
   the TRENNBAR highlight", §7.2 and §16).
   - The code change is small. The `stammformen` branch of `_card_faces` in
     `tui/study.py` drops the badge line and the "(answer with the split
     forms)" line that comes with it, since that line would announce the
     split on its own. 012's pilot test then asserts that the badge is
     absent. The wireframes in §12.3, §12.4 and §12.8 are updated.
   - `separable_prefix` stays in Stammformen content. It still drives the
     feedback note and `check`. The note stays as shipped, on every
     Stammformen feedback of a separable verb: that card is asked once per
     verb, so the note is not the repeated noise it would be on conjugation
     cards.
   - No stored data changes, so there is no migration and no content
     rewrite.
   - Lookup keeps its badge (§6). An entry is a reference view, not a
     question.

   **Stammformen's answers are unchanged**, and the code matches 012's
   format, `ruft an / rief an / hat angerufen`:
   - `plan_word_cards` copies `pres3sg` and `preterite` from the principal
     parts. These are the head rows `ruft an` and `rief an`, falling back to
     the split `ind.pres.3sg` / `ind.pret.3sg`.
   - `check_stammformen` builds the Perfekt as `AUXILIARY_3SG[aux]` plus the
     participle, which gives `hat angerufen`.
7. **Missing forms are refused per (tense, person) card.** *Confirmed by the
   user on 2026-10-27.* A refusal never blocks the other cards
   (§7.3).
   - A plan has one `Refusal("conjugation", missing)`, with one entry per
     affected tense: `Präsens (ich, du, wir, ihr)`, or `Präteritum (all
     persons)` when the tense has no forms at all. Confirm then reads
     `Conjugation - missing: Präsens (ich, du, wir, ihr)`.
   - So `nieseln` with Präsens gives `er/sie/es` and `sie/Sie` cards and
     names the other four. A verb with no table, or a German-edition-only
     verb (no English entry, §7.11), has every chosen tense refused as
     "(all persons)".
   - Refusals repeat on every request, as 011 recorded for articles.

   **Deviation** from a strict reading of the spec's "refuses that card
   type": refusing every conjugation card over one gap would cost `nieseln`
   its only real forms for no gain. Each conjugation card needs exactly one
   form, so refusing per card is 012's rule applied at the size of one card.

**Card content and identity** (the `conjugation` row of §7.2)
- **Content** is `{infinitive, hint, separable_prefix, slot, forms}`, e.g.
  `{"infinitive": "anrufen", "hint": "to call, to phone",
  "separable_prefix": "an", "slot": "ind.pres.1sg", "forms": ["rufe an"]}`.
  `separable_prefix` is `""` when the verb isn't separable, as on
  Stammformen.
- **`slot` is stored; the tense and person labels are not.** The labels come
  from the shared vocabulary (below) when the card is shown. `slot` is what
  `check` compares with upstream.
- **`hint`** follows Stammformen's rule: the first chosen English gloss, or
  else the first chosen German definition.
  - If no sense is picked in this add, the hint is the chosen entry's first
    English gloss. That happens when conjugation cards are requested later
    for a verb whose senses already have cards.
  - The hint is needed for the same reason as on Stammformen. Homographs
    with separate entries conjugate differently (hängen: `hing` / `hängte`;
    schaffen; bewegen), and their fronts would otherwise be identical.
- **Dedupe identity is (`conjugation`, `slot`)**, not the content. The hint
  follows whichever sense was picked first, and forms change between builds
  (011's finding for articles). `_identity` in `learning/cards.py` gains
  this per-type key.
- **Scope** is `conjugation`, shared with Stammformen. It is already in
  `CARD_SCOPE` and in the `card_type` CHECK, so no migration is needed.

**Interfaces**
- **`lexicon/model.py` gains the read-side slot vocabulary**, moved out of
  `render.py`'s private copies:
  - `PERSONS`: pairs of slot suffix and label;
  - `TENSES`: pairs of stem and German name, in lookup order. `render.py`'s
    default set is its first three.
  - A slot is `f"{stem}.{suffix}"`.

  The vocabulary moves here because render, the planner and the TUI all
  need it, and `lexicon.model` is the one module all three may import (the
  layering test lists it for front-ends).
- **Planner.** The signatures become
  `plan_word_cards(headword, entry_index, en_senses, de_senses, tenses:
  Sequence[str] = ())` and `PlanWordCards.execute(…, tenses)`. `tenses` holds
  stems from `TENSES`. Conjugation cards don't depend on which senses are
  picked.
- **Checker:** `check_conjugation(content, given: str) -> FieldCheck`, in
  `learning/answers.py`. It reuses 012's `FieldCheck`, with the person as
  `label` and `expected` as the forms joined with `/`.
- **Answering:** `answer_conjugation` in `learning/study.py`, through
  `_answer_checked`. The grade is Good if the answer matches and Again
  otherwise, and the review's `answer` is the typed string. Since change 3
  the caller hands `_answer_checked` that rating (§7.14). Accepting the
  reflexive pronoun after the first word (D3) is built: a card whose entry
  has any `reflexive` sense carries `reflexive: true`, and the check also
  accepts each stored form with the person's pronoun after its first word.
  Existing cards lack the field and keep today's behaviour. These cards
  take no note (D35).
- **Use case:** `AnswerConjugation(config).execute(card_id, given, now,
  session_id, duration_ms) -> Result[FieldCheck, LearningDbError]`, in
  `use_cases/study.py`. That module re-exports `FieldCheck` for the TUI, as
  it does `StammformenCheck`.
- **`check`** (§8.1, issue 021): a conjugation card counts as changed unless
  its slot's forms and its `separable_prefix` equal upstream's.

**TUI**
- **Add word gets a tense step** for verbs, before Confirm.
  - It is a `SelectionList` of the 14 tenses, none ticked.
  - A tense is marked "(has cards)" when the entry has forms for it and a
    single `PlanWordCards` call with all 14 tenses plans no new card in it.
    One call, not 14: §7.9 already named the per-sense calls as the thing to
    clean up.
  - Confirm counts `n x Conjugation`. Its "Already have" figure includes the
    requested conjugation cards that dedupe dropped.
- **Study** reuses the Stammformen field rows, with a single row labelled
  with the person.
  - The heading is "Conjugation".
  - The front shows `infinitive - hint`, then the tense name above the
    field. There is no badge (decision 6).
  - Feedback works as in 012: `WRONG` on the row and `-> expected` below it.
    The main-clause note follows only under decision 6's condition.

```
=============== Add word ===============
Step 3 of 4: Conjugation tenses (6 cards
each)
space ticks a row, n goes on
 [ ] Präsens
 [ ] Präteritum
 [ ] Perfekt  (has cards)
 [ ] Plusquamperfekt
 [ ] Futur I
 …
+-----------------+ +------------------+
|     < Back      | |      Next >      |
+-----------------+ +------------------+
n Next  b Back  esc Cancel
```

```
========= Study - 7 due, 8 new =========

              Conjugation

      anrufen - to call, to phone

                Präsens
 ich        [ rufe an_              ]

 ae/oe/ue/ss are accepted for ä/ö/ü/ß

esc End
```

```
========= Study - 6 due, 8 new =========

              Conjugation

      anrufen - to call, to phone

                Präsens
 ich        rufe             WRONG
            -> rufe an

          WRONG - graded Again
      trennbar: the prefix an goes
       to the end in main clauses
+-------------------------------------+
|            Next  (enter)            |
+-------------------------------------+
enter Next  esc End
```

A Perfekt card for the same verb shows `Perfekt` and `ich [ … ]`, and
expects `habe angerufen`. Perfekt shows no separable note, even on a wrong
answer, because none of its forms ends in ` an`.

**Consequence worth a veto: sibling burying (issue 015).** The spec now
buries siblings per (word, card type) (D11, D40, revised 2026-11-01), the
change this paragraph once suggested. Card type is the `card_type` value,
not the FSRS scope (the user's decision, 2026-11-01). It frees the verb's
meaning and
Stammformen cards from the conjugation cards' slot, but not the conjugation
cards from each other, since they all have type `conjugation`. Once 015
lands, a verb still introduces one of them a day, so three tenses (18 cards)
take at least 18 days.

**By category.** Only what 013 changes; everything else in §14 stands.
- **State and data lifecycle.** `CreateWordCards`' single transaction (§7.3)
  covers conjugation cards too, so one request's cards land together or not
  at all. Refusals are plan data and are never stored. Each answer is one
  grade transaction (§7.4). Removal is 017's per-card delete; there is no
  per-tense bulk delete in v1. Dropping the Stammformen badge changes
  rendering only: stored cards keep their content.
- **Error propagation.** Refusals are values in `CardPlan`, not errors.
  Storage failures are `LearningDbError`: the TUI shows a toast and keeps the
  card on screen, as in 012. There is no new error type. The card carries
  its own forms, so nothing can be missing when an answer is checked.
- **Concurrency and ownership.** Nothing new. The TUI is single-threaded and
  is the only writer of `learning.db`.
- **Reuse.** 013 reuses, rather than rebuilds:
  - from 010–012: `answer_matches`, `FieldCheck`, `_answer_checked`,
    `CardPlan` / `Refusal`, `drop_live_duplicates`, `CARD_SCOPE`, the
    `card_type` CHECK, and the Stammformen field rows and feedback;
  - from lookup: its tense and person vocabulary, and `Entry.conjugation` as
    the accepted answers.

  What 013 factors out for the next piece of work is the shared vocabulary.
- **Extension points.** None new. The offered list is `TENSES`, which lookup
  shares. Adding the imperative would be a deliberate change in two places,
  not a hook.
- **Build vs. buy.** Nothing to buy. The forms are wiktextract's. Building
  Sie or imperative forms by rule was rejected (decisions 1 and 2).
- **Abstractions introduced.** None. The vocabulary moves rather than being
  added, and the per-type dedupe key is a branch in `_identity`.
- **Alternatives rejected:**
  - **A separate Sie card, or one built from the 3pl form plus "Sie".** It
    duplicates the 3pl slot exactly.
  - **Typing the pronoun as part of the answer.** The person is already on
    the front, and 012's rows take the form alone.
  - **Merging persons with identical answers** (`wir` with `sie/Sie`). Card
    sets would then vary by verb and tense, and the person → form mapping
    is what the cards drill.
  - **Imperative cards.** Decision 2.
  - **Offering only Präsens, Präteritum and Perfekt.** That narrows a choice
    the spec gives the learner.
  - **Offering only the tenses a verb has forms for.** A verb without a table
    would then offer nothing to refuse, which departs from 012, where the
    card type is attempted and its gap named.
  - **Pre-selecting the default three tenses.** The cards are made on request.
  - **A cloze front, `ich ___ an`, typing only the finite part.** Cloze cards
    are a spec non-goal, and the answer would no longer be the split form
    012 set.
  - **Building Perfekt from `AUXILIARY_3SG` and a person table.** The data
    already has per-person forms, and building our own would drift from what
    lookup shows.
  - **Refusing the whole card type, or a whole tense, over one missing form.**
    Decision 7.
  - **Copying the tense and person labels into the content.** They are
    Harald's own vocabulary, not upstream content, and `slot` already pins
    them.
  - **Accepting every variant form of a slot.** `Entry.conjugation` shows
    plain forms, or else only the first variant, so the card would accept
    forms that lookup never shows.
  - **A trennbar tick on each conjugation card**, set by the learner beside
    the typed form.
    - It is redundant: the typed form already shows whether the learner
      splits the verb.
    - It would be asked up to 84 times per verb.
    - It can contradict the typed answer (ticked, but `anrufe` typed),
      which leaves the grade ambiguous.
    - It would be graded against `separable_prefix`, a single flag read
      from the head template (§3.3), which is weaker evidence than the
      forms the card already checks.
  - **An English front on conjugation cards** (`to call`, Präsens, `ich`).
    A miss could then be a meaning lapse, and it would be graded in the
    conjugation FSRS scope, mixing meaning lapses into conjugation's
    scheduling.
  - **`an|rufen` on the back of `meaning_en_de` cards.** Declined by the
    user.

**Size and order.** One slice, comparable to 012. Split it into five
logical commits:
1. Drop the badge from the Stammformen front (decision 6). It changes a
   shipped card and stands apart from the new card type, so it gets its own
   commit and lands first: the `stammformen` branch of `_card_faces` in
   `tui/study.py`, and 012's pilot test asserting the badge absent and the
   note still shown. Lookup's badge and its smoke test are untouched.
2. Move the vocabulary to `lexicon/model.py`. No behaviour changes.
3. The planner, dedupe key, checker, `answer_conjugation` and
   `AnswerConjugation`, with unit and component tests. Fixtures: laufen,
   anrufen, and a synthesised gappy entry for refusals, as 012 did.
   Decision 7 should be confirmed before this commit lands.
4. The Add word tense step.
5. The Study face, with pilot tests at 40x30, 40x12 and 100x30. They cover
   a front with no badge, and the note shown only on a wrong answer to a
   split form.

013 depends only on 012 and can land before or after 015.

**Acceptance-criteria clarifications for issue 013.** The wording is the
user's to change:
- (done: line 3 of the issue now points at §7.12.)
- **AC 1:**
  - the persons are ich, du, er/sie/es, wir, ihr and sie/Sie, with formal
    Sie not separate;
  - the tenses offered are the 14 finite tenses of lookup's full table, and
    the imperative is not among them;
  - conjugation cards can be requested on a later add without picking a
    sense.
- **AC 2:** the answer is the verb form without the pronoun, as the data
  gives it:
  - split for separable verbs in the simple tenses (`rufe an`);
  - auxiliary included in the compound tenses (`habe angerufen`).

  Any form the slot lists is accepted.
- **AC 3:** refusal is per (tense, person). The chosen tense's other persons
  are still created, and the refusal names each affected tense with its
  missing persons.

The spec records the resolution: open question 5 is marked resolved and the
requirements carry the persons, tenses, separable forms and refusal rule.

### 7.13 Self-graded cards: a typed attempt, then Again or Good (2026-10-28)

Implemented in `tui/study.py` and its pilot tests. It changes the four
self-graded card types: `meaning_de_en`, `meaning_en_de`, `meaning_de_de` and
`phrase_en_de`. Article, Stammformen and conjugation cards are unchanged.
Since change 3 (§7.14) only `meaning_de_en` and `phrase_en_de` are
self-graded: English → German and German → German answers are checked, and
the article card is gone.

**Behaviour**
- **Front.** One Input labelled "Answer" sits under the front text and has
  focus. It is row 0 of the field rows that Stammformen and conjugation
  cards use, relabelled.
- **Reveal.** Enter in the field, or the Show answer button, reveals. Space
  no longer reveals: on the front it types into the field, like the digits.
- **A non-empty attempt** is trimmed, the field disappears, and
  `you: <attempt>` appears between the divider and the back. The screen
  then offers only `1 Again` and `2 Good`, as keys `1` and `2` or as
  buttons. They store FSRS ratings 1 and 3, with the attempt as the
  review's `answer`. Enter and space do nothing until a grade is given.
- **An empty attempt** is graded Again at once, through the same `Grade`
  call, with `answer = ''`. The screen shows "No answer - graded Again",
  `you: (no answer)` and the back. Enter, space or Next continues, as after
  a checked answer.
- **Hard and Easy are gone from self-graded cards.** (The meaning check can
  grade Hard by itself, §5.1.) The `Grade` use case and
  FSRS still accept all four ratings, the `rating` CHECK stays
  `BETWEEN 1 AND 4`, and earlier reviews keep the grades they were given.
  Nothing is migrated.
- **Nothing is checked.** The attempt is shown and stored but never
  compared with the card, so the spec's non-goal, no typed checking of
  German → English or phrase answers, holds.
- **The session summary is unchanged.** An empty attempt is an Again, so
  that card does not count as answered correctly (§7.4).

**Why**
- **Grading after seeing the answer is unreliable.** With the back in view,
  "I knew that" is easy to believe. Typing first makes the learner commit,
  and the reveal puts the attempt beside the answer.
- **Two grades the learner can give honestly.** Easy inflates intervals.
  Hard is not a judgement a learner makes reliably about themselves. With
  the attempt on screen, "did I have it?" is a question they can answer.
- **An empty attempt is a miss.** Revealing without committing is the path
  this change closes, so it costs a lapse rather than buying a free look.
- **Keys `1` and `2`** sit side by side and match the two buttons. The
  stored rating stays FSRS's own value (Good is 3), so the review log means
  what it meant before.

**Cost.** This reverses §12.5's rationale for self-graded cards, which was
to keep the soft keyboard down. Every self-graded card now raises it, and
phrase cards cost most, because their attempt is a sentence.
- With the keyboard up the phone is estimated at 18–22 rows, and the design
  floor is 12 (§12.8). The short layout becomes the usual study layout
  rather than an edge case, so issue 009's measurement of the real rows
  matters more.
- At 40×12 the empty attempt's back used to fall below the fold. Under
  `-short` the study card now drops its blank lines, and `assert_inside`
  fails when the body needs scrolling (13fc268). The measured row budget
  is in §12.8, "Keyboard up, portrait, 40×12".
- Textual cannot show or hide the Android keyboard. Whether it stays up
  across the grade and the check is up to Termux, and unverified (009).

**`review.answer` on a self-graded card** now holds:
- the attempt;
- `''` for an empty attempt;
- `NULL` for a review given before this change, when no attempt was asked
  for.

Checked cards store their answer as before (§7.10–§7.12).

**Code shape.** Only `tui/study.py` changes: no use case, model or
migration.
- `_GRADES` lists the two grade buttons, and `_RATING` maps keys `1` and
  `2` to ratings 1 and 3.
- `_grade(rating, feedback=None)` calls `Grade` with the attempt. Without
  `feedback` it moves to the next card; with it, it shows that feedback.
- The digit bindings, hidden from the footer, were `1`–`3`; `3` served
  article cards and goes with them (§7.14). `check_action` allows `1` and
  `2` on a revealed self-graded card that has no feedback yet.
- `_focus_fields` runs for every card type. It shows one row unless the
  card is Stammformen, and labels it with the person on a conjugation card,
  `Art. + noun` or `Word` on a checked meaning card (§7.14), and "Answer"
  otherwise.

**By category**
- **State and data lifecycle.** Unchanged in shape: each grade is one
  `Grade` transaction (§7.4). The attempt lives only in the screen until
  that grade commits.
  - A kill between the reveal and the grade loses the attempt with the
    grade. That is the card on screen, which the spec allows to be lost.
  - An empty attempt's grade commits before its feedback appears, so a kill
    during the feedback loses nothing.
- **Error propagation.** Unchanged. An `Err` from `Grade` shows a toast and
  keeps the card on screen. After a failed empty-attempt grade the front
  stays, and Enter tries again.
- **Concurrency and ownership.** Nothing new. The TUI is single-threaded,
  the screen owns the attempt, and the TUI is still the only writer of
  `learning.db`.
- **Reuse.** The field rows of 012 and 013; `Grade`'s `answer` parameter,
  which the TUI did not fill before; the feedback text and Next button of
  the checked cards; and the 300 ms tap guard (§12.5), which now also
  covers Next after an empty attempt. No new widget.
- **Extension points.** None new. A typed check of some self-graded types
  would replace the self-grade for those types, not plug into it. Change 3
  did exactly that for English → German and German → German (§7.14).
- **Build vs. buy.** Nothing to buy.
- **Abstractions introduced.** None. `_RATING` exists because keys 1 and 2
  are not FSRS's values 1 and 3. `_grade` exists because the grade keys and
  the empty attempt grade the same way. Both are private.
- **Alternatives rejected:**
  - **Machine-checking glosses and phrases.** Glosses have synonyms and
    phrases have free word order, so a string check would mark right
    answers wrong. It is also a spec non-goal.
  - **Keeping four grades.** Easy inflates intervals, and Hard is not a
    reliable self-judgement.
  - **Revealing an empty attempt without grading it**, as a peek. It would
    reopen the "I knew that" path.

**Not part of this change: typed checking of `meaning_en_de` and
`meaning_de_de`.** Both ask for a German word, so a check was conceivable
there, unlike glosses and phrases, but the spec's non-goal ruled it out. The
spec revision of 2026-11-01 allowed it, and it became change 3 (§5.1,
§7.14).

### 7.14 Checked meaning cards and sense notes (change 3, issues 023–027; 2026-11-01)

The spec revision of 2026-11-01 makes English → German and German → German
answers checked, puts the article into the typed noun and retires the
article card, and lets the learner add a note to a sense. The decisions and
their reasons are D6–D44 in the brief. The grading rules are §5.1; this
section is the code shape. It supersedes §7.10 and §7.13's "not part of this
change". The brief's alternatives are in §14.8.

**Code facts this rests on** (checked on `feature/023-typed-meaning-check`,
2026-11-01):
- `_answer_checked` hard-codes `Rating.Good if correct else Rating.Again`
  (`learning/study.py:139`). `grade_card` passes any rating through, and
  `review.rating` is CHECKed `BETWEEN 1 AND 4`.
- `session_summary` counts the first review per card in the session and
  `rating != 1` as correct.
- `plan_word_cards` builds one content dict per English sense
  (`content.py:111–117`) and copies it into both meaning cards; de_de
  content is `lemma, pos, gender, definition`; `gender` is
  `entry.gender if entry else ""`.
- `cards._key` keys meaning cards by their whole canonical content.
- The English → German front shows the gloss, the part of speech and the
  example's translation, not the labels; the German → German front shows
  only the definition.
- `harald` already refuses a missing or mismatched lexicon before Textual
  starts (`tui/main.py` runs `QueryLexiconInfo`).
- `next_card` has no burying and no cap yet (issue 015 is not built).
- The Show answer button is handled before the 300 ms tap guard in
  `on_button_pressed`, so it is not guarded.

**Interfaces**
- `lexicon/model.py`: `KnownWord(lemma: str, pos: str, inflected: bool)`.
  `inflected` is `key_headword.kind == 1`.
- `lexicon/lookup.py`: `known_words(lex, word) -> tuple[KnownWord, ...]`.
  It folds `word` the way lookup does (`fold(" ".join(word.split()))`) and
  runs one exact query (§4.4). The tuple is empty when the word is no German
  key. There are no fuzzy candidates and no ranking.
- `text.py`: `normalise_answer(s)`, lifted out of `answer_matches` (§5).
- `learning/answers.py`: `check_meaning(content, given, first_try, previous,
  known) -> MeaningCheck`, the rules of §5.1, where
  `MeaningCheck = NoArticleStored | TryAgain | MeaningGraded`:
  - `NoArticleStored()`: D19's refusal;
  - `TryAgain(pos, first_letter, length)`: D24's cue;
  - `MeaningGraded(rating, word, article, repeated_article, second_try,
    expected)`. `rating` is an `fsrs.Rating` (Again, Hard or Good). `word` is
    one of `right`, `slip`, `other_case_word`, `wrong`, `empty`. `article` is
    one of `right`, `wrong`, `missing`, `not_asked`. `expected` is the
    article or articles and the lemma, as the back shows them.

  `check_article` and `ArticleCheck` go. `ARTICLES` stays, for
  `check_meaning` and for `content.py`'s label parse.
- `learning/study.py`:
  - `_answer_checked`'s callback returns `tuple[T, Option[Rating], str]`
    instead of `tuple[T, bool, str]`. `Option.none()` writes nothing and
    returns `T`. The Stammformen and conjugation callers map their own bool,
    `Option.some(Rating.Good if checked.correct else Rating.Again)`, so the
    hard-coded line moves into them unchanged.
  - `answer_meaning(ctx, card_id, given, first_try, now, session_id,
    duration_ms, scheduler_for, known) -> Result[MeaningCheck,
    LearningDbError]` reads the card's previous answer, the `answer` of its
    latest review by `reviewed_at` then `id` (index `review_card`). It then
    calls `_answer_checked` with a callback that runs `check_meaning` and
    returns a rating for `MeaningGraded` only. The stored answer is `given`,
    or `f"{first_try} | {given}"` after a retry, the way Stammformen joins
    its fields.
  - `answer_article` goes.
- `use_cases/study.py`: `AnswerMeaning(config).execute(card_id, given,
  first_try, now, session_id, duration_ms) -> Result[MeaningCheck,
  LearningDbError | LexiconError]`.
  - It opens the lexicon per call with `open_lexicon`, as the lookup use
    cases do (§12.9), then runs one `transact` on `learning.db` with
    `known = lambda word: known_words(lex, word)`.
  - It re-exports the `MeaningCheck` types for the TUI, as it does
    `StammformenCheck`. `AnswerArticle` goes; `Grade` stays for German →
    English and phrase cards.
  - `learning/` imports only `lexicon.model` (for `KnownWord`), as
    `content.py` already does. It never sees a `Lexicon`.
- **The lexicon-present check before Study** (F10, issue 023):
  `StudyScreen.on_mount` runs `QueryLexiconInfo(config)` before the first
  `NextCard`. On `Err` it shows `Checking answers needs lexicon.db: <error>`
  and returns to Home. The startup preflight already refuses a missing or
  mismatched lexicon; this one catches a lexicon deleted while the TUI
  stayed open, or replaced with a new `SCHEMA_VERSION` by a rebuild run
  from a second Termux session.

**Issue 023 versus 024.** In 023, `check_meaning` has no `known` parameter
and implements rules 1–3 and the article (§5.1), so a capitalisation error
or a typo is Again. `AnswerMeaning` does not open the lexicon, and its error
type is `LearningDbError` alone; only the Study preflight needs the lexicon.
Issue 024 adds `known_words`, the `known` parameter, the lexicon open in
`AnswerMeaning`, and rules 4–8.

**Study screen** (`tui/study.py`)
- `_CHECKED_MEANING = ("meaning_en_de", "meaning_de_de")`. Together with
  `_TYPED` it makes the checked set that `check_action` and `_show` test.
  The meaning types don't join `_TYPED`: that path draws left-aligned field
  rows and no back, while the meaning faces are centred and end on the back.
- **Front.** `_card_faces` gives English → German `[labels] gloss`, the part
  of speech, the note (026) and the example's translation, and German →
  German the definition, the part of speech (D37) and the note. The field is
  labelled `Art. + noun` on a noun with a gender and `Word` on every other
  checked meaning card, proper nouns included, since their article is
  optional. The digraph row shows, as on `_TYPED` cards. A new
  `#check` button, `Check (enter)`, takes Show answer's place (D17); Enter
  in the field does the same.
- **After `AnswerMeaning`:**
  - `NoArticleStored`: the digraph row reads `No article stored - type the
    word alone`. At 39 cells it wraps to two rows at 40 columns. The field
    keeps its text and focus, and nothing is counted. On a retry the
    message takes the cue's place and the cue does not come back, while the
    retry stays open: `_first_try` is kept, so the next answer is still the
    second try (the code, checked 2026-11-07).
  - `TryAgain`: `_first_try` holds the first answer, the field is cleared
    and keeps focus, and the digraph row shows the cue, `Another noun. Try:
    H _ _ _`. When the underscores don't fit the row, it reads `Another
    noun. Try: A... (22 letters)`.
  - `MeaningGraded`: one feedback line, the divider, `you: <answer>` (the
    last try), and the back. Next, Enter or space continues, as after any
    checked answer. The back under `you:` is how "the correct spelling is
    shown".
- **Feedback lines**, each one row at 40 columns. The first that applies:

  | Outcome | Line |
  |---|---|
  | empty | `No answer - graded Again` |
  | wrong article twice running (D12) | `Wrong article twice - graded Again` |
  | right on the second try | `RIGHT on the second try - graded Hard` |
  | slip, and a wrong or missing article | `RIGHT, typo and article - graded Hard` |
  | wrong article / missing article | `RIGHT, wrong article - graded Hard` / `RIGHT, no article - graded Hard` |
  | slip | `RIGHT, typo - graded Good` |
  | right | `RIGHT - graded Good` |
  | capitalisation makes another word (D23) | `WRONG, capitalisation - graded Again` |
  | anything else | `WRONG - graded Again` |

- **Tap guard.** Every study button ignores presses for 300 ms after the
  state that shows it appears, `Show answer` and `Check (enter)` included.
  Today Show answer is exempt, so a double tap on Next can land on the next
  card's Show answer and grade an empty attempt Again. On a checked card the
  same tap would send an empty answer, and on a retry an empty second try.
  The guard's clock (`_grades_at`, renamed `_shown_at`) restarts on each new
  card, retry and feedback.
- **Keys.** The digit bindings shrink to `1` and `2`; `3` is unbound. The
  article buttons, `action_answer_article`, and the article branches of
  `check_action`, `_show`, `on_button_pressed` and `_card_faces` go, with
  their three `-narrow` tcss selectors. `#check` joins the `-narrow` `1fr`
  rule.
- **State.** `_first_try` lives on the screen only and `_next()` resets it.
  Esc during a retry ends the session with the card ungraded, as Esc after a
  self-graded reveal does. `duration_ms` runs from the front to the final
  answer, across the retry.

**Add word** (`tui/addword.py`, issue 026)
- `h`, a screen binding that `check_action` allows on the `en` and `de`
  steps only, opens `NoteScreen`. It is a `ModalScreen[str | None]` like
  `PickEntryScreen`: a bordered `Input(max_length=36)` titled `Note for this
  sense`, filled with the row's note, and below it `Shown before you answer,
  both sides` on both steps (D43). On every change the line becomes
  `Contains the word - Enter keeps it` when `fold(note)` contains
  `fold(lemma)` (D31; the only warning, D41). Enter dismisses with the text,
  and an empty text clears the note. Esc dismisses with `None`.
- On a row marked `(has cards)`, `h` is refused with the toast `This sense
  has cards - notes come with card editing` (D34). Otherwise the note goes
  into `_en_notes[i]` or `_de_notes[(e, i)]`, the row is ticked (D28), and
  the step's options are rebuilt with `  + note` after the label, the way
  `(has cards)` is added. An unticked row keeps its note in the dict, but
  only ticked senses pass theirs to the plan.
- **Footer.** From the code's bindings it reads `n Next  h Note  b Back  esc
  Cancel` (34 cells) on the picker steps. `SelectionList` binds space with
  `show=False`, so the `space Toggle` in the §12.8 frames is not in the real
  footer, and `b Back` shows on step 1 too. D28's fallback (dropping `esc
  Cancel`) should not be needed; the pilot confirms.
- `PlanWordCards.execute(..., en_notes, de_notes)` and `plan_word_cards(...,
  en_notes: Mapping[int, str] = {}, de_notes: Mapping[tuple[int, int], str]
  = {})`. A non-empty note goes into the English sense's dict before it is
  copied into `meaning_de_en` and `meaning_en_de`, and into the de_de dict.
  `_mark_existing` plans without notes.
- `cards._key` drops `note` before canonicalising, so a noted card still
  matches its sense's plan.

**Content** (`learning/content.py`)
- The article card and its `missing: gender` refusal go. The Stammformen
  hint is computed for verbs only.
- de_de content gains `labels`, and its `gender` comes from its own German
  entry's label (§7.2).
- de_de cards made before 025 no longer match a later plan of their sense,
  because the content gains keys. Only the dev `learning.db` could hold such
  cards (D9), and 023 recreates it (D13).

**The audit** (issue 027): what makes it possible, and no more.
- Nothing new is stored. A checked review is a `review` row of a
  `meaning_en_de` or `meaning_de_de` card. That holds because 023 recreates
  the dev `learning.db` and the phone has none (D9), so no self-graded review
  of these types exists.
- Each row carries what the audit lists: `reviewed_at`, `rating`, `answer`
  (both tries after a retry), and through `card_id` the card's content
  (lemma, gender, gloss or definition, note). Deleted cards keep their
  reviews (§7.5).
- The verdict can be recomputed with `check_meaning` and `known_words`
  against the lexicon the phone used, which tells slips, retries and other
  words apart. The previous answer for D12 comes from the same log, in
  order. A rebuild can change the guard, so the audit records the lexicon's
  sha256.
- `dev/audit/checked_answers.py`, beside `dev/bench/`: a stdlib `sqlite3`
  script that opens a copy written by `harald-cli backup --to PATH` (§10)
  with `mode=ro`, never the live file. It prints the reviews it covers, their
  count and date range, and whether the trigger (200 checked reviews, or 14
  days since the first) is met. It writes nothing to `learning.db`.
- Not auditable: a D19 refusal and a retry's first try write no row of their
  own. The first try survives inside the final answer; a refusal leaves
  nothing (§16).
- **It is interactive and stores nothing** (the user's decision,
  2026-11-01). It shows each failed checked answer, the typed answer (both
  tries after a retry) beside the expected article and lemma, and the user
  presses `y` if they were right; any other key means it failed rightly. An
  empty answer is counted but not asked, since nothing typed can have been
  right. It then prints the share of the checked reviews covered that were
  marked `y`, and, above 5%, that a way to claim a right answer should be
  reconsidered (spec). The marks live only for the run; the script stays
  read-only.

**Slices and commits** (D32; several logical commits per slice):
- 023: (1) remove the article card everywhere: types, 0001, scope, content,
  dedupe, checker, use case, TUI, tests and docs, and recreate the dev
  `learning.db`; (2) `_answer_checked` takes `Option[Rating]`, with no
  behaviour change; (3) `check_meaning` rules 1–3 with the article and its
  escalation, `answer_meaning` and `AnswerMeaning`, with unit and component
  tests; (4) the English → German face, labels on the front, the field
  labels, `Check (enter)`, the feedback, the tap guard and the Study
  preflight, with pilots at 40×30, 40×12 and 100×30.
- 024: (1) `known_words` and its plan test; (2) rules 4–8 and the retry in
  `check_meaning`, with fixture additions; (3) the retry state and cue in
  the TUI, with pilots.
- 025: German → German checked: the part of speech on the front, `labels`
  stored, the per-card gender, pilots.
- 026: content and dedupe; `h` and the note box; the faces; D42's
  measurement.
- 027: the interactive audit script.

**Fixtures.** The fixture lexicon holds Hund, Band, laufen, anrufen,
schnell, Berlin, Aufenthaltsgenehmigung (22 letters, so two edits) and the
German-only Fernweh. Issue 024 needs a case pair whose other-case form is a
lemma (essen/Essen or arm/Arm) and a noun to retry on (Katze, or Bar beside
Bär) in the fixture sources; cards can be synthesised in tests, lexicon rows
cannot.

**By category**: §14.1–§14.10 carry change 3's decisions under their
headings.

---

## 8. `harald check` (issue 021)

Open question 4 is resolved:
- **`check` is reachable from the CLI and from the TUI**, through a Check
  screen on Home key `k`. Nothing is shown automatically at startup, which is
  the spec rule.
- **Three repair actions per flagged card:** (a) relink to one candidate,
  (b) accept upstream changes, (c) keep the own copy and clear the flag.
- **Issue 021 is no longer blocked.**

### 8.1 Resolution and listing

Re-resolution is computed when `check` runs. Nothing runs at startup.

`resolve(word) -> Resolved(entry) | Disappeared | Ambiguous(candidates)`:
1. Candidates are the English-edition entries of headword `(lemma, pos)`. If
   there are none, the result is Disappeared.
2. If exactly one candidate's `discriminator` equals the word's, it is
   Resolved.
3. Otherwise take the candidates with that discriminator, or all candidates
   if none have it. Keep those whose senses contain every gloss of the
   word's live meaning cards verbatim. If exactly one remains, it is Resolved
   (the discriminator changed but the content identifies the entry).
   Otherwise the result is Ambiguous.

Per-card status against the resolved entry:

| Card type | Status rule |
|---|---|
| meaning (`de_en`, `en_de`) | changed unless the gloss is still present and, for nouns, the gender is equal |
| `meaning_de_de` | resolved by the German group `(lemma, pos)` instead; changed unless the definition is present and, for nouns, the gender equals that of the German entry whose senses hold it (from its label, §7.2); disappeared if the group is gone |
| Stammformen | changed unless the principal parts, auxiliaries and `separable_prefix` are equal |
| phrase | never checked (Tatoeba pairs are copies; there is nothing upstream to repair them from) |

The gender comparison on meaning cards comes with change 3. The article
card used to carry it; without it, an upstream gender correction would never
be listed, although it changes the checked answer (§5.1).

**Flag kinds.**
- **changed:** resolved, but the card's copy differs from upstream.
- **ambiguous:** two or more candidates.
- **disappeared:** no candidate under `(lemma, pos)`.

For disappeared cards, the candidate list for relinking is widened to the
same lemma under *other* parts of speech, because a re-tagged entry
(`noun` → `name`, say) is the common way an entry "disappears".

**Fingerprints and suppression.** Each status carries an upstream
fingerprint, the sha256 of canonical JSON:
- for **changed**: the upstream content of the card's type;
- for **ambiguous / disappeared**: the sorted candidate keys
  `(lemma, pos, discriminator)`, which is empty for disappeared.

A card is listed when its status is not OK **and** its stored `check_ack`
differs from the current fingerprint. So a dismissed problem stays quiet
until upstream changes again (§8.3 (c)). Cards always study from their own
copy, so a vanished or split entry changes nothing for study.

### 8.2 Hint key

`(lemma, pos, discriminator)` is captured on the `word` row **from issue 010
onwards**. The discriminator is gender plus plural for nouns (Band:
`n|Bänder`, `m|Bände`, `f|Bands`; See: `m|Seen`, `f|Seen`) and the past
participle for verbs (umfahren: `umgefahren` vs `umfahren`; übersetzen:
`übergesetzt` vs `übersetzt`).

### 8.3 Repair actions

Which actions each flag kind offers:

| Flag | (a) relink | (b) accept upstream | (c) keep own copy |
|---|---|---|---|
| changed | yes, if the headword has other candidates | **yes** | yes |
| ambiguous | **yes**, pick one candidate | only after (a), once there is one upstream | yes, marks it unlinked |
| disappeared | yes, if the same lemma exists under another pos; otherwise not offered | no, there is nothing upstream | **yes**, marks it unlinked |

Every repair runs as one use case through `DbTransaction.execute`, inside
one `OperationGroup`, so each is audited and undo-ready (§7.8). A repair can
apply to one card, or to all flagged cards of the word ("apply to all 3
cards of Leiter").

**(a) Relink.**
- **What changes:** the `word` row's hint (`lemma`, `pos`,
  `discriminator`) becomes the chosen candidate's. For a cross-pos relink of
  a disappeared word, `pos` changes too, and `meaning_de_de` cards then
  resolve against the German group of the new pos.
- **What doesn't:** the cards' own copies, FSRS state and review history.
  Relinking only says which upstream entry the copy belongs to.
- **Afterwards** the word is re-resolved immediately. If the copy differs
  from the new entry, it shows up as changed, with (b) and (c) offered.
- **Unlinked cards** (an earlier (c)) return to `linked` when relinked.

**(b) Accept upstream changes.**
- **Diff and confirmation:** always a per-field diff of copy against
  upstream (Check-detail wireframe, §12.8), and always an explicit
  confirmation. Upstream content is never taken over silently.
- **What changes:** the card's content fields are overwritten from upstream
  for its type:
  - meaning: `gloss`, `labels`, `example`, and `gender` for nouns;
  - `meaning_de_de`: `definition`, `labels`, and `gender` for nouns;
  - Stammformen: `pres3sg`, `preterite`, `participle`, `auxiliaries`,
    `separable_prefix`, `hint`.

  `note` is the learner's own and is never overwritten. A field the card
  lacks, such as `labels` on a German → German card made before issue 025,
  is added. That is this design's reading of issue 021's "keeps a card's
  `note` and labels" (P59): neither is lost. Whether labels should instead
  stay as the card has them is 021's design step to settle (F14, §16).

  `check_ack` is cleared, and `link_state` stays `linked`.
- **Scheduling: recommended defaults, overridable per repair.**
  - **Checked cards (Stammformen, conjugation, English → German, German →
    German) where the expected answer changed: reset to new by default.**
    The interval was earned against an answer that is now wrong, so keeping
    it schedules certain failures. For the two meaning types the expected
    answer is the lemma with its article, so only a gender change counts; a
    new gloss or definition keeps the schedule.
    - Reset means `fsrs_state`, `step`, `stability`, `difficulty` and
      `last_review` are cleared, and `due` becomes now.
    - The card then queues as new. It does not consume the daily new-card
      cap, because the cap counts cards whose first review is today, and
      this card's first review is in the past.
    - The confirmation offers `[r] keep schedule` as the override.
  - **Self-graded cards (German → English): keep the schedule by
    default.** A reworded gloss rarely changes what the learner recalls. The
    confirmation offers `[r] reset schedule` as the override.
  - **Review history is never touched.** The reset's before-state is in the
    audit (§7.8). A future FSRS optimiser can split a card's history at a
    reset from those audit timestamps.

**(c) Keep own copy, clear the flag.**
- **For changed:** store the current upstream fingerprint in
  `card.check_ack`. The card is listed again only when upstream changes
  again, so the fingerprint differs.
- **For ambiguous and disappeared:** set `card.link_state = 'unlinked'` and
  store the candidate-set fingerprint in `check_ack`.
  - An unlinked card is an explicit state, not a recurring flag. It is shown
    as a count on the Check screen ("Unlinked: 1"), never as a warning.
  - It is listed again only if its candidate set changes: an entry
    reappears, or a new split or merge happens. Then (a) is offered.
  - Its content is never compared, since there is no link to compare
    against.
- **FSRS state and history** are untouched.

**Schema.** `card.link_state` (`'linked'` | `'unlinked'`, default `'linked'`)
and `card.check_ack` (nullable text) are part of `learning.db`'s v1 schema
(§7.1). The design is known now, so no later migration is needed.

### 8.4 Interfaces

**TUI.** The Check screen is reachable from Home (`k`). It lists flagged
words, then cards; opening one shows its detail with `a` / `b` / `c`, as
buttons and keys (wireframes in §12.8). The unlinked count sits at the
bottom of the list.

**CLI**, portrait-friendly: every line fits 40 columns and nothing is
tabular.
- **`harald check`**
  - Lists flagged cards grouped by word, two or three lines each: the word
    and its hint, then `card <id>  <type>  <flag>`, then a one-line diff
    summary.
  - Exits 0 when nothing is flagged and 1 when something is, so a script can
    test it.
- **`harald check --interactive`**
  - Walks the flagged cards one at a time: the diff (stacked "yours" /
    "upstream" lines, not side by side), then a line-based prompt:
    `[a]relink [b]accept [c]keep [s]kip [q]uit`.
  - For (b) it asks for confirmation, with the scheduling default shown and
    `r` to flip it.
- **Non-interactive, for scripts:**
  - `harald check accept <card-id> [--reset | --keep-schedule]`
  - `harald check keep <card-id>`
  - `harald check relink <card-id> --to <lemma>|<pos>|<discriminator>`. A
    candidate is named by its hint key, since entry ids are not stable
    across builds.

  Each prints the resulting state and exits 0, or exits 1 with the reason
  (for example, "not flagged" or "no such candidate").

**Changes issue 021's acceptance criteria need** (listed for the user, not
edited):
1. `check` is reachable from the CLI and from the TUI (Home → Check), and
   still nothing is shown at startup.
2. Each flagged card offers the actions its flag allows (the table in §8.3):
   relink, accept upstream, keep own copy.
3. Accept shows a per-field diff and requires confirmation. By default,
   checked cards whose answer changed reset their schedule and self-graded
   cards keep theirs, both overridable. Review history is never modified.
4. Keep on an ambiguous or disappeared card makes it unlinked. Unlinked
   cards are re-listed only when their candidate set changes. Kept changed
   cards are re-listed only when upstream changes again.
5. Every repair is recorded in the audit trail as one operation group.
6. The CLI has a listing mode (exit 1 when anything is flagged), an
   interactive mode, and per-card subcommands. All output fits 40 columns.

---

## 9. `$EDITOR` template (issues 017, 020)

`edit_fields(fields: list[FieldSpec], values: dict, validate) -> Result[Option[dict[str, str]], EditorFailed]`
in `harald/editor.py` (§14.10). `Ok(Option.none())` means the user cancelled, which is an
outcome, not an error. `validate` is `Callable[[dict[str, str]], Result[T,
InvalidInput]]`, and an `InvalidInput` message becomes the `# ERROR:` line. Its two callers are phrase entry and card editing, and
whichever of issues 017 and 020 lands first creates it.

- **Template**: `# ` comment lines (instructions; an `# ERROR: …` line at the
  top on a reopen), then one `Label: value` line per field. Lines that are
  neither comments nor labels continue the previous field.
- **Phrase template**: `English:`, `German:`, `Note:`. The search query is
  included as a comment for reference. It is not put into a field, because
  the query's language is unknown.
- **Card template** (issue 017): a meaning card's fields include an optional
  `Note:`, with the phrase note's name and look (D33). An empty value removes
  the note, a card without one can gain one there (D34), and validation
  holds it to the 36-character cap (D30). Duplicate detection ignores it
  (§7.3).
- **Editor command**: `$VISUAL`, then `$EDITOR`, then `vi`, split with
  `shlex.split`, like git. The temp file is `<tmp>/harald/EDIT.txt`, where
  `<tmp>` is `$XDG_RUNTIME_DIR` if set, else `tempfile.gettempdir()` (which
  honours Termux's `$TMPDIR`). It is deleted afterwards.
- **Cancel** when the saved text is byte-identical to what was written
  ("unchanged"), or when every field is blank after removing comments
  ("empty").
- **Validation failure** (for phrases, English or German missing): rewrite
  the file with `# ERROR: German is missing.` at the top and the user's text
  kept, then reopen.
- **A missing editor binary** (`FileNotFoundError`, caught by type) or a
  non-zero exit returns `Err(EditorFailed(command, detail))`.
- **In the TUI**, the whole loop, reopens included, runs inside one
  `with app.suspend():`, so the TUI doesn't flash between reopens. The phrase
  and its card are then created in one transaction.

---

## 10. Backup (issue 022)

Open question 6 is resolved by the spec (2026-11-05). `harald-cli backup
--to PATH` writes a consistent copy of `learning.db` into the folder PATH,
and that is the only way a copy leaves the device. Harald never makes a copy
on its own and never reads one back. This section used to design automatic
copies after each session and on exit, into a configured `backup_dir`,
keeping `backup_keep`. They are gone, and §14.8 says why.

**Interfaces.**
- `learning/backup.py`: `back_up(source: Path, folder: Path, now: datetime)
  -> Result[Path, BackupError]`, returning the path of the copy.
- `use_cases/backup.py`: `BackUp(config).execute(folder, now) ->
  Result[Path, BackupError]`. It is a plain class, not a `UnitOfWork`,
  because `VACUUM INTO` cannot run inside a transaction. It takes `Config`
  and passes `config.learning_db`, as the existing use cases do (§7.9,
  §12.9).
- `cli.py`: `backup --to PATH`, with `required=True` and
  `type=click.Path(path_type=Path)` but no `exists=True` or
  `file_okay=False`. `back_up` stays the one place that judges the folder,
  with its own messages and exit codes, for the reason `--config` has no
  `exists=True` either (§11.1). On success it prints the copy's path.

**Steps of `back_up`.** Steps 1–3 refuse before anything is written.
1. `source` must be a file, or `Err(NoLearningDb(source))`. `back_up` never
   calls `open_learning_db`, which creates a missing file and migrates an
   old one before returning (§7.6). A backup copies the file as it is, at
   whatever revision it holds.
2. `folder` must exist, or `Err(BackupFolderMissing(folder))`, and must be
   a directory, or `Err(NotAFolder(folder))`. Harald never creates it,
   because a mistyped path would then get a copy that no sync app watches.
3. The copy is named `learning-<stamp>.db`, where the stamp is `now` in UTC
   as `YYYYMMDDTHHMMSSZ` (`learning-20261107T214012Z.db`). UTC keeps name
   order equal to time order across clock changes. If that name exists,
   return `Err(BackupExists(target))`. Only a second backup into the same
   folder in the same second gets there, and the existing copy is left as
   it is.
4. Delete leftovers of killed runs: files in `folder` matching
   `.learning-*.db.partial` or `.learning-*.db.partial-journal`, and
   nothing else. These are Harald's own names, the way prune deletes only
   the names the fetch writes (§3.8). Android can kill Termux at any moment
   (spec, Durability), and no `finally` survives that.
5. `VACUUM INTO '<folder>/.learning-<stamp>-<pid>.db.partial'`, run with
   `exec_driver_sql` on a connection from `make_engine(source,
   pragmas={"busy_timeout": "5000"})` set to
   `isolation_level="AUTOCOMMIT"`, the shape of the pre-migration backup
   (§7.6). The connection only reads, so `busy_timeout` is the one pragma
   it needs; the WAL mode is the file's own. The pid keeps two simultaneous
   runs from renaming each other's partial file (§14.3).
6. `os.fsync` the partial file, `os.replace` it onto `learning-<stamp>.db`,
   then `fsync` the folder. SQLite does not fsync a `VACUUM INTO` output
   (its documentation says so), so without the first fsync a power loss
   could leave the final name over missing pages. The partial sits in
   `folder`, so the rename never crosses a filesystem.
7. A `finally` deletes the partial file and its `-journal` if they are
   still there. If step 5 or 6 failed, `back_up` returns
   `Err(BackupFailed(target, detail))`. `sqlalchemy.exc.SQLAlchemyError` and
   `OSError` are caught by type: disk full, permission denied, a folder
   SQLite can't lock. `KeyboardInterrupt` is not caught: the `finally`
   cleans up, and click turns it into exit 130. This adds no broad-catch
   seam, so AGENTS.md's Override stays as it is.

**What it rests on**, checked on 2026-11-07 with SQLite 3.45, on a scratch
WAL database with a second connection holding a write transaction open:
- `VACUUM INTO` from another connection neither blocks nor waits on the
  open write transaction. The copy holds every committed row, including
  rows still only in the `-wal` file, and not the uncommitted one. So the
  backup runs while the TUI is open and grading, and a grade committed
  after the copy starts is in the next one.
- The copy is one file in rollback-journal mode, with no `-wal` to carry
  along. It keeps `alembic_version`, so it records its own revision.
- While it runs, SQLite keeps a `-journal` beside the output, named after
  it. Hence step 4's second pattern and step 7's second delete.
- `VACUUM INTO` refuses an output file that exists and isn't empty
  (`output file already exists`).

So a partial copy never carries the final name. Anything that watches PATH,
such as a sync or cloud app, can match `learning-*.db` and only ever see
complete copies.

**What it never does:**
- copy on its own: no copy after a session, on exit or on a schedule. A
  user who wants a schedule runs the command from one
  (`termux-job-scheduler`, cron);
- overwrite (step 3) or prune: every copy stays until the user deletes it;
- read a copy back: nothing in Harald opens one. The migration rehearsal
  (§7.6) and the audit (§7.14) are dev tools, run by hand on a copy;
- read a setting: there is no `backup_dir` or `backup_keep`, and the folder
  is named on every run.

**Errors** (`learning/errors.py`; a family of its own, §14.2):

| Error | When | Exit |
|---|---|---|
| `NoLearningDb(path)` | `learning_db` doesn't exist: nothing to back up | 2 |
| `BackupFolderMissing(folder)` | PATH doesn't exist | 2 |
| `NotAFolder(folder)` | PATH exists but isn't a directory | 2 |
| `BackupExists(target)` | the stamped name is taken | 2 |
| `BackupFailed(target, detail)` | the copy, an fsync or the rename failed; nothing carries the final name | 1 |

The first four are refusals and write nothing. `exit_code` matches
`BackupFailed` before the family (§14.2). `BackupError` is not a
`LearningDbError`: the CLI is its only caller and handles it as one family,
while a `LearningDbError` is what the TUI's write paths turn into a toast.

**CLI only, no TUI entry** (decided here; open to a veto, §16):
- the spec names the CLI command, and the TUI's goals are study, browsing,
  lookup and phrase search;
- with no `backup_dir`, a TUI entry would ask for the folder on every run:
  a path typed on the soft keyboard at 40 columns, where the shell offers
  tab completion. Remembering the last folder would bring back the setting
  the spec removed;
- the command runs beside the open TUI (above), so a second Termux session
  takes a backup without leaving study;
- a command fits the user's own automation (a Termux:Widget shortcut,
  `termux-job-scheduler`); a TUI entry does not.

If the user turns out never to leave the TUI, the shape is a Home key that
asks for a folder and calls the same `BackUp`.

**Restoring, by hand** (for issue 022's user docs; Harald has no restore):
1. Quit Harald: the TUI and any `harald-cli` command.
2. Move `learning.db` aside, together with `learning.db-wal` and
   `learning.db-shm` if they exist. A leftover `-wal` beside a restored file
   would be replayed into it and corrupt it (SQLite's "How To Corrupt An
   SQLite Database File", on mispairing a database and its journal).
3. Copy the backup to `learning_db`'s path, named `learning.db`.
4. The next start opens it as usual. A copy from an older Harald is
   migrated, with its pre-migration backup beside it (§7.6); a copy from a
   newer Harald is refused as `LearningDbTooNew`.

**Tests** (issue 022):
- component, on a fixture `learning.db`:
  - with a write transaction open on a second connection, the copy opens
    (stdlib `sqlite3`, `mode=ro`), holds the committed rows and not the
    uncommitted one, and is the only `learning-*.db` in the folder;
  - the same `now` twice gives `BackupExists`, and the first copy is
    byte-identical afterwards;
  - a missing folder, a file given as the folder and a missing
    `learning.db` are each refused, write nothing, and create no
    `learning.db`;
  - a source that isn't SQLite gives `BackupFailed` and leaves no
    `.partial` or `-journal`;
  - leftover `.learning-x.db.partial` and `.learning-x.db.partial-journal`
    files are deleted, and an unrelated `notes.txt` stays;
- smoke: `harald-cli backup --to DIR` exits 0 and prints the path; a
  missing DIR exits 2; no `--to` is a usage error (2);
- by hand in Termux: a backup into a folder under `~/storage/shared` while
  the TUI is open in another session. That checks SQLite's lock and fsync
  on Android shared storage. If it fails there, the fallback is `VACUUM
  INTO` a private partial beside `learning.db`, then a byte copy into
  PATH's `.partial` and the same rename (§14.8).

---

## 11. CLI (`harald/cli.py`, click)

**Two entry points (revised 2026-10-25, a finding from reviewing 009).** `harald-cli`
is the click CLI (`harald.cli:main`); `harald` is the TUI (`harald.tui.main:main`).
A bare `harald-cli` prints usage. Everywhere else in this document, `harald <command>`
for `lookup`, `phrase`, `build`, `prune`, `info`, `check`, `backup` means `harald-cli <command>`.

| Command | Purpose | Notes |
|---|---|---|
| `harald` | TUI | its own entry point, not a subcommand of `harald-cli` |
| `harald-cli lookup [--en] [--conj] WORD…` | one-shot lookup | words are joined with spaces (`ruft an`); exit 1 on no match |
| `harald-cli phrase TEXT…` | phrase search | required from the CLI by issue 018 |
| `harald-cli build [--fetch] [--force]` | builds `lexicon.db` where Harald runs (§3.5, §3.8) | prints sources, coverage, the unmapped count, task timings and db size; exit 1 on any `BuildError` |
| `harald-cli check [--interactive]`; `harald check accept\|keep\|relink <card-id> …` | §8.4 | lists flagged cards (exit 1 if any); interactive line prompts; per-card scripted repairs; 40-column output |
| `harald-cli prune [--yes]` | deletes the downloaded sources (§3.8) | lists the files and sizes and asks unless `--yes`; refuses unless `lexicon.db` opens (exit 2), and while a build runs (exit 1) |
| `harald-cli backup --to PATH` | writes a consistent copy of `learning.db` into the folder PATH (§10) | prints the copy's path; a refusal exits 2, a failed copy 1; CLI only, no TUI entry |
| `harald-cli info` | versions, paths, sources with date, licence and attribution, coverage | the spec's "Harald displays the sources…" |

- Global options: `--config PATH`, or the `HARALD_CONFIG` environment
  variable (click's `envvar=`; an empty value counts as unset, as before).
- Exit codes:
  - 0 for success;
  - 1 when the operation failed;
  - 2 for a refusal (config error, missing lexicon, schema mismatch, newer
    `learning.db`) and for a usage error;
  - 130 on Ctrl-C.

  Refusals and failures come from one `exit_code(err)` match on the error's
  class (§14.2). §11.1 says how click is made to keep these codes.
- **Imports are lazy per subcommand.**
  - `lookup` and `phrase` import `click`, `sqlalchemy` (Core and ORM),
    `harald.use_cases.lexicon`, `harald.lexicon` (`models`,
    `lookup`/`phrases`) and `rich`, and nothing else heavy: not `textual`,
    `fsrs`, `alembic`, `harald.learning` or `harald.build`. `lookup` never
    opens `learning.db`, so it never reaches the migration path.
  - The TUI imports `sqlalchemy.orm` and both model sets, but `alembic` only
    when it migrates.
- **Trimming the ORM's cold cost: measured, and little is left to win**
  (§0):
  - importing `sqlalchemy.orm` is about 70% of the ORM's extra cold cost;
  - defining and configuring the mapped classes is about 13%;
  - compiling the first statements is about 12%.

  None of that can be cached across processes. So the trimming worth doing is
  hygiene:
  - keep `harald.learning.models` out of `lookup`. It is a separate registry, so
    its mappers are never configured there;
  - declare relationships `lazy="raise"` with explicit loaders, which costs
    nothing at startup and prevents N+1 queries;
  - install with compiled bytecode (`uv tool install --compile-bytecode`), so
    the phone's first run doesn't compile SQLAlchemy's modules.
- **Import-hygiene test** (deterministic, not timed): run `harald lookup` in
  a subprocess and assert that `textual`, `alembic`, `fsrs`, `harald.learning` and
  `harald.build` are absent from `sys.modules`. The timings themselves belong
  to the benchmark harness (§14.9).

### 11.1 click (revised 2026-10-20, confirmed by the user 2026-10-24)

The CLI uses click, as kohle does, by the user's decision. The earlier
revision chose argparse to keep click's import off the one-shot `lookup`
(§14.8).
- Measured (§0), that import costs about 10 ms on top of what `lookup`
  already loads (`rich`, `sqlalchemy.orm`), which is inside run-to-run
  noise.
- click is a pure-Python wheel, so the phone rule (§2) holds.

**Shape of `cli.py`:**
- **`cli` is a `click.group()`** with the `--config` option:
  `type=click.Path(dir_okay=False, path_type=Path)`,
  `envvar="HARALD_CONFIG"`, and no `exists=True`. Its callback only stores
  the path in `ctx.obj`.
  - *Why not load the config in the callback:* click runs the group
    callback before the subcommand parses its arguments. A broken config
    would then break `harald lookup --help`. kohle defers opening its
    ledger for the same reason (its `_LedgerCommand`).
  - *Why no `exists=True`:* `load_config` stays the one place that judges
    the file, with its own message and exit code 2.
- **Each command is a `@cli.command()` function** taking `@click.pass_obj`.
  - It loads the config, opens the handles it needs (`open_lexicon`; later
    `open_learning_db`), calls one use case (§11.2), renders, and **returns
    an `int` exit code**.
  - Failures go through the existing `_fail(err) -> int`, which prints
    `str(err)` to stderr and returns `_exit_code(err)`.
  - Commands never call `ctx.exit()` or `sys.exit()`. click's own source
    warns that mixing `return 1` with `ctx.exit(1)` makes non-standalone
    results ambiguous.
- **Options are as now:** `build --fetch --force`, `prune --yes`, and
  `lookup --conj WORD…` (`nargs=-1, required=True`), with `lookup --en`
  since 008. Later come `phrase TEXT…`, `backup --to PATH`, and `check` as a
  nested `click.group` with `accept`,
  `keep` and `relink` (§8.4). Nested groups are one of the things click
  makes simpler than argparse's nested subparsers.
- **Imports stay lazy inside each command function**, as now. At the top,
  `cli.py` imports only `click`, `harald.config`, `harald.core.result` and
  the error modules.
- **`main(argv: Sequence[str] | None = None) -> int` stays the entry
  point.** `[project.scripts] harald = "harald.cli:main"` and `__main__.py`
  are unchanged.
  - It calls `cli.main(args=argv, prog_name="harald",
    standalone_mode=False)` and returns its result: the command's `int`, or
    0 for `--help`.
  - It catches `click.ClickException`, which covers usage errors including
    a missing subcommand. It calls `e.show()` and returns `e.exit_code`,
    which is 2, as argparse gave.
  - It catches `click.Abort` and returns 130. click converts
    `KeyboardInterrupt` into `Abort` before it reaches `main`, so this is
    now where Ctrl-C's 130 comes from. Cleanup still runs first, in the
    build's `finally` blocks (§3.5).
  - `EOFError` becomes `Abort` too. The only v1 command that reads stdin is
    `check --interactive`, and it treats EOF as quit itself (issue 021).
- **The TUI entry point (issue 009, revised 2026-10-25).** `harald` is a
  separate console script, `harald.tui.main:main`, with its own small click
  command taking only `--config`/`HARALD_CONFIG`.
  - It loads the config, checks the lexicon through `QueryLexiconInfo`,
    prints any refusal (exit 2), and only then imports `harald.tui.app` and
    runs `HaraldApp`. Textual is therefore never imported by `harald-cli`, or
    by a refused start.
  - The first cut of 009 made a bare `harald` start the TUI from inside the
    click group (`invoke_without_command=True`, plus a `tui` subcommand). That
    was reversed: one binary doing two jobs hid the CLI's usage text and tied
    the CLI's import cost to Textual.
  - `python -m harald` runs the CLI; `python -m harald.tui` runs the TUI.
- **Output.** Plain lines go through `click.echo` (with `err=True` for
  stderr). Renderables go through a Rich `Console()` created in the
  command, as now, so Rich still sizes them from `COLUMNS` and the terminal.

```python
@cli.command()
@click.option("--conj", is_flag=True, help="show every tense")
@click.argument("words", nargs=-1, required=True, metavar="WORD...")
@click.pass_obj
def lookup(config_path: Path | None, conj: bool, words: tuple[str, ...]) -> int:
    from harald.render import render_lookup
    from harald.use_cases.lexicon import LookUpGerman

    opened = _open_lexicon(config_path)  # load_config, then open_lexicon
    if opened.is_err:
        return _fail(opened.unwrap_err())
    query = " ".join(words)
    result = LookUpGerman(opened.unwrap()).execute(query)
    if not result.shown:
        click.echo(f"No match for {query!r}", err=True)
        return _EXIT_FAILED
    _print(render_lookup(result, conj))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    try:
        code: int = cli.main(args=argv, prog_name="harald", standalone_mode=False)
        return code
    except click.ClickException as e:
        e.show()
        return e.exit_code
    except click.Abort:  # click's form of KeyboardInterrupt
        return _EXIT_INTERRUPTED
```

### 11.2 Use cases: what front-ends call (revised 2026-10-20, confirmed by the user 2026-10-24)

The user chose kohle's layering: front-ends call use cases, never the
lower-level modules. kohle's AGENTS.md states it as `app` → `use_cases` →
`services` → `infrastructure` / `domain`. Use cases validate and compose.
Services own persistence and are the only layer that touches a `Session`.
On Harald's packages that becomes:

| Layer | kohle | Harald | Touches |
|---|---|---|---|
| Front-ends | `app/cli`, `app/tui` | `cli.py`, `tui/` | input, output and exit codes; opens the handles (config, `Lexicon`, `LearningDb`) |
| Use cases | `use_cases/` | `use_cases/` (new) | nothing directly: they call services and decide |
| Services | `services/` | `lexicon/` (`lexicon.db` reads), `learning/` (`*_service(ctx, …)`, from 010), `build/` (the importer) | sessions, connections, files, the process pool |
| Below | `infrastructure/`, `domain/`, `core/`, `db/` | `infrastructure/` (from 010), `core/`, `db/`, `text.py`, each package's model and error modules | – |

`render.py` sits beside the front-ends, which pass it what use cases return.

**Rules:**
- **What front-ends import.** From `harald`, only:
  - `harald.use_cases.*`, `harald.render`, `harald.config` and
    `harald.core.result`;
  - the open functions and handle types: `harald.lexicon.db`, and later
    `harald.learning.db`;
  - the error modules, for `exit_code`;
  - `harald.lexicon.model`, for types only;
  - `harald.editor`, from issue 017.

  A static test holds this (§11.3).
- **Every use case has one call shape: `X(handles).execute(values)`.** This
  is the user's decision (2026-10-24). It is kohle's `UnitOfWork` call
  shape, `AddUnit(make_session()).execute(identifier, name, kind)`, used
  for every use case a front-end calls, transactional or not.
  - **The constructor takes the handles.** That is a fresh session from
    `LearningDb` for a `UnitOfWork` subclass, as kohle's CLI does; a
    `Lexicon` for the lexicon use cases; and the `Config` for
    `BuildLexicon`, the one use case that needs most of it.
  - **`execute` takes the values:** the query, the picked senses, the card
    id and rating, the flags. `now` is always an `execute` argument
    (§7.4).
  - Use cases never call `load_config`, read the environment, or open a
    database the front-end could have opened.
  - One exception follows kohle's `init_ledger`, which opens its own engine
    because deciding which file to open is its job: `BuildLexicon` opens
    the lexicon it has just published.
  - Front-ends construct a use case for each action, as kohle's CLI does,
    and don't keep it.
- **Two kinds of class.**
  - A use case that runs a `learning.db` transaction is a `UnitOfWork`
    subclass (§7.7). Its `execute` builds the closure and calls
    `self._run`, exactly as kohle's do.
  - Any other use case is a plain class whose `__init__` stores its handles,
    plus an `execute`. `lexicon.db` is read-only and immutable, so there is
    no transaction to scope, and `harald.lexicon` already opens and closes
    its own short sessions (§4.4). The build keeps its own boundaries
    (§3.5).
  - There is no base class or `Protocol` for the plain ones. Nothing calls
    use cases generically, so the shared shape is a convention. `UnitOfWork`
    exists only because it carries the transaction.
  - **This departs from kohle in one place.** kohle writes its
    non-transactional use cases as functions (`init_ledger`,
    `call_price_plugins`). Harald uses classes there too, so a front-end
    reads one shape everywhere.
- **Names are verb phrases**, as kohle's are: `LookUpGerman`,
  `BuildLexicon`, `CreateWordCards`, `Grade`.
  - The info read is `QueryLexiconInfo`, not `LexiconInfo`, because
    `LexiconInfo` is already the dataclass it returns (`lexicon/model.py`).
  - `Query…` is kohle's prefix for reads of that kind (`QueryPositions`,
    `QueryJournalByPeriod`).
- **One module per area, and no shared import.**
  - The CLI imports a use-case class lazily, inside the command that needs
    it (`from harald.use_cases.lexicon import LookUpGerman`). So a module's
    imports are what its commands pay for at startup.
  - So `lexicon.db` read use cases never share a module with `learning.db`
    or build ones, and `use_cases/__init__.py` stays empty, with no
    re-exports.
  - Otherwise `lookup` would import `harald.build` or `harald.learning` and
    fail the import-hygiene test (§11).
- **Use cases return what their services return:** dataclasses from
  `lexicon/model.py`, kohle-style mapped objects from `learning/`, and
  `Result` only where something can fail (§14.2). Rendering stays in the
  front-ends.
- **Use cases that only forward are still written.** `LookUpGerman` and
  `QueryLexiconInfo` add almost nothing today. They exist for three reasons:
  - the rule is that front-ends call use cases, which is the user's choice
    and kohle's practice (kohle's `ListUnits` and `ListOperations` only
    forward too);
  - the TUI (009) is a second caller that must get the same result;
  - when issues 006–008 make lookup richer, the change lands below them.

**Commands, screens and their use cases.** Use cases for features not yet
built get indicative names; the issue that builds each one fixes the name.

| Entry point | Use case | Module | Calls |
|---|---|---|---|
| `harald lookup [--conj] WORD…`; TUI Lookup (009) | `LookUpGerman(lex).execute(query) -> LookupResult` | `use_cases/lexicon.py` | `lexicon.lookup.lookup_de` |
| `harald info`; TUI Info | `QueryLexiconInfo(lex).execute() -> LexiconInfo` | `use_cases/lexicon.py` | `lexicon.info.load_info(lex, SCHEMA_VERSION)` |
| `harald build [--fetch] [--force]` | `BuildLexicon(config).execute(fetch, force) -> Result[BuildDone, BuildError \| LexiconError]` | `use_cases/build.py` | `build.run.build`, then `open_lexicon` and `QueryLexiconInfo` |
| `harald lookup --en` (008); TUI EN mode | `LookUpEnglish(lex).execute(query)` | `use_cases/lexicon.py` | `lexicon.lookup.lookup_en` |
| TUI Entry for an "Also" result (009) | `LoadHeadword(lex).execute(lemma, pos)` | `use_cases/lexicon.py` | `lexicon.lookup.load_headword` |
| `harald phrase TEXT…` (018); TUI Phrases | `FindPhrases(lex).execute(text)` | `use_cases/lexicon.py` | `lexicon.phrases.search_phrases` |
| TUI Add word, phrase saving, Cards (010–020) | `PlanWordCards(lex)` (§7.3); `CreateWordCards`, `SavePhrase`, `EditCard`, `SetSuspended`, `DeleteCard`, each `X(ldb.session())` | `use_cases/cards.py` | `learning.cards` services |
| TUI Study (010, 015) | `NextCard`, `Grade`, `SessionSummary`, each `X(ldb.session())` | `use_cases/study.py` | `learning.study` services |
| TUI Decks (016) | `CreateDeck`, `DeleteDeck`, `SetDeckMembership`, each `X(ldb.session())` | `use_cases/decks.py` | `learning.decks` services |
| `harald check …` (021); TUI Check | one class for the listing and one for each of the three repairs (§8.3), each `X(ldb.session())` | `use_cases/check.py` | `learning.check`, card services |
| `harald prune [--yes]` (change, b0eabbf) | `PruneSources(config)`: `plan()`, then `execute()` (§3.8) | `use_cases/prune.py` | `QueryLexiconInfo`, then `build.prune` |
| `harald backup --to PATH` (022), CLI only | `BackUp(config).execute(folder, now) -> Result[Path, BackupError]`, a plain class: `VACUUM INTO` runs outside a transaction (§10) | `use_cases/backup.py` | `learning.backup.back_up` |

The refactor slice builds only the first three rows (§11.3). The other rows
say where each later issue puts its use cases. Their signatures are the
ones designed in §7–§10.

**`BuildLexicon`.** The CLI used to run the build, then open the lexicon
and print its info. That composition moves into the use case.
- On success its `execute` returns `BuildDone(report: BuildReport, info:
  LexiconInfo)`.
- If the build returns `Err`, nothing is opened.
- **The build itself stays in `harald.build.run.build`, unchanged:**
  - it is the importer's sequence that carries the rebuild guarantees
    (§3.5);
  - the 004a and 004b tests drive it as one unit;
  - it is a broad-catch seam named in AGENTS.md's Override.
- Opening the lexicon afterwards is a read after the publish, not part of
  it (§14.1).

### 11.3 Landing it: a refactor slice before issue 006

- **This goes through the `change` door, not a spec issue.** Nothing a
  user can see changes except help text and the wording of usage errors.
- It lands after 005 and before 006. Issues 006–008 then extend lookup
  below a use case instead of inside `cli.py`.

**Order, each step green on its own:**
1. Add `click>=8.3,<9` to `[project] dependencies` and refresh `uv.lock`.
2. **Add `Option`** (§14.10, confirmed by the user 2026-10-24):
   - `harald/core/option.py`, with `tests/unit/test_option.py` and
     `tests/unit/test_result.py`;
   - convert `Jobs._reap` in `build/graph.py` from `BuildError | None` to
     `Result[None, BuildError]`;
   - add `enable_error_code = ["truthy-bool"]` to `[tool.mypy]`, which
     today's code already passes.

   Nothing else converts. Every other `T | None` in today's code falls
   under a keep rule of §14.10.
3. Add `harald/use_cases/` with its tests (below): an empty `__init__.py`,
   `lexicon.py` (`LookUpGerman`, `QueryLexiconInfo`) and `build.py`
   (`BuildLexicon`, `BuildDone`). `cli.py` is untouched, so every existing
   test still passes.
4. Rewrite `cli.py` on click (§11.1), calling only the use cases. The smoke
   tests are the regression net and must pass **unmodified**. Add the new
   CLI tests and the layering test.

**What the first build after the slice does.** The fingerprint covers every
`.py` file of the package (§3.5 step 5), so the first `harald build` after
this slice misses the fast path. It runs the graph for a few minutes, finds
the bytes identical, and leaves the published file untouched. That is
expected, not a regression.

**Tests:**
- **Unchanged, and the contract for the switch:** the subprocess smoke
  tests in `tests/smoke/test_lookup_flow.py` and `test_conjugation_flow.py`.
  They check exit codes 0, 1 and 2, the stderr messages they match on, and
  output within 40 columns. The import-hygiene test also stays as it is: it
  calls `main([...])` in-process, and that signature is kept.
- **Unchanged, at the service layer:**
  - `tests/component/test_build.py`, `test_fetch.py` and
    `test_lexicon_queries.py` keep calling `build`, `fetch_all` and
    `lookup_de` directly. Services keep their own tests, as in kohle, where
    `test_*_services.py` sits beside `test_*_use_cases.py`.
  - The `built` fixture keeps calling `harald.build.run.build`.
  - `test_only_the_importer_reads_source_files` now also scans
    `use_cases/`, which must not mention `gzip` or `jsonl`.
- **New, for the use cases** (named like the existing
  `test_card_use_cases.py`):
  - `tests/component/test_build_use_cases.py`:
    - `BuildLexicon(config).execute(fetch=False, force=False)` returns the
      report and the info: sources in name order and the three coverage
      figures;
    - with the source file missing, it returns `SourceMissing` and opens
      nothing.
  - `tests/component/test_lexicon_use_cases.py`:
    - `LookUpGerman(lex).execute("Hund")` finds Hund;
    - `QueryLexiconInfo(lex).execute()` reports `SCHEMA_VERSION`;
    - the per-source date rule of §3.6, which no test pins today. Edit the
      `source_file` rows of a built lexicon before opening it. A source
      with dates `2026-10-01`, `2026-10-17` and `unknown` shows
      `2026-10-17`; one with only `unknown` shows `unknown`.
- **New, for the CLI** (in `tests/smoke/`):
  - `harald lookup --help` exits 0 with a config file that doesn't parse;
  - `HARALD_CONFIG` is honoured when `--config` is absent;
  - an unknown subcommand exits 2, and a bare `harald-cli` prints usage rather than starting the TUI;
  - Ctrl-C exits 130. Test it in-process: monkeypatch `execute` on
    `harald.use_cases.build.BuildLexicon` to raise `KeyboardInterrupt`,
    then call `main(["--config", …, "build"])`. This guards the `Abort` →
    130 mapping, which click would otherwise turn into exit 1.
- **New, for `Option` and `Result`:** `tests/unit/test_option.py` and
  `tests/unit/test_result.py`, as listed in §14.10. The existing build
  tests cover `_reap`'s conversion.
- **New, for the layering:** `tests/unit/test_layering.py`.
  - It parses `src/harald/cli.py` with `ast`, plus every file under
    `src/harald/tui/` once that exists.
  - It collects every `import harald…` and `from harald… import`, including
    the lazy ones inside functions.
  - It asserts each one is in the front-end allow-list of §11.2.
  - kohle holds a comparable rule the same way: a test forbids
    `journal.py` from touching prices.

---

## 12. TUI (`harald/tui/`)

A single `HaraldApp` with a screen stack. `cli` opens `Lexicon` and
`LearningDb` first, prints any refusal, and only then starts the app.
Screens call use cases (§11.2) with the handles the app owns. They never
call `harald.lexicon` or `harald.learning` directly.

| Screen | Keys / content |
|---|---|
| Home | `l` lookup, `e` English → German, `p` phrases, `s` study, `c` cards, `d` decks, `k` check, `i` info, `q` quit |
| Lookup | one screen, DE/EN modes toggled by `^t`; Input; search runs **on Enter**, not on every keystroke; result list; Enter opens Entry |
| Entry | scrollable `render_headword`; `c` full conjugation; `a` add word (Pick-entry modal first when the headword has several English entries) |
| Add word | three-step wizard: 1 English-sense `SelectionList`, 2 German-sense `SelectionList`, 3 automatic-card status (created / refused with missing forms), decks, Create; `h` adds a note to a sense (§7.14) |
| Study | pick "all due" or a deck; self-graded: type an attempt in the Answer field, then Enter or the Show button reveals it beside the answer, and `1` Again / `2` Good or buttons grade; an empty attempt is graded Again (§7.13); English → German and German → German: type the word (a noun with its article), then Enter or `Check (enter)` checks it, with one retry on another word of the same part of speech (§7.14); Stammformen: three compact Inputs and Enter; feedback, then Enter, space or Next; Esc ends; summary screen |
| Phrases | Input, results; Enter saves the pair after confirmation; `^n` writes your own pair in `$EDITOR` |
| Cards | table of live cards; `/` filter; `e` edit (`$EDITOR`), `s` suspend toggle, `x` delete (confirm), `d` decks |
| Decks | list, create, delete |
| Info | `render_info` |
| Check | flagged words, then cards; detail with diff; `a` relink, `b` accept (confirm, `r` flips the schedule default), `c` keep (§8) |

The layout targets 80×24, with a supported floor of 80×12 (keyboard up). No
screen needs more than one column of widgets. §12.1–12.7 give the
conventions, the navigation map, wireframes for every screen, the
reduced-height rules, and the touch decision.

### 12.1 Screen conventions: header, body, footer, keys

- **Three bands.** Row 1 is the header, the last row is the footer, and the
  body is everything between (22 rows at 80×24).
- **Header.** Textual's built-in `Header` (one row, `tall=False`, icon
  blanked) shows `<screen> - <context>`, set through `Screen.title` /
  `sub_title`. The context is the lookup mode, the headword (`Band - noun`),
  the remaining study counts (`12 due, 8 new left`) or a count (`341 live`).
- **Footer.** `Footer(compact=True)` lists the bindings active in the current
  state, primary action first and `esc` last: at most about six at 80
  columns, three or four at 40, with `?` opening the full list (§12.8). Keys appear the way Textual prints them (`enter`, `esc`,
  `^t`). The footer changes with state. On a self-graded card it shows only
  `esc End` until feedback: the grade buttons name their keys, and on the
  front Enter belongs to the Answer field (§7.9, §7.13). Feedback adds
  `enter Next` and `space Next`. Bindings already
  shown elsewhere on the screen (the Home menu letters, the grade keys) are
  `show=False`.
- **Footer keys are tappable.** Textual's `FooterKey.on_mouse_down` simulates
  the key, so every footer hint is also a touch target. This is checked in
  the Textual 8.2.8 source.
- **Command palette off** (`ENABLE_COMMAND_PALETTE = False`). It duplicates
  the menu and footer. On a phone, its header icon is a stray tap target that
  opens a full-screen search. Turning it off also frees `ctrl+p`.
- **Global keys.** `esc` goes back one level (pops the screen, closes a modal,
  cancels the Add-word wizard, or ends a study session early with its
  summary). `ctrl+q` quits from anywhere (Textual's default). `q` also quits
  on Home.
- **Focus rule for keys.** Screens with a text `Input` bind their actions only
  to non-printing keys: `enter`, `esc`, `tab`, arrows, `ctrl+t`, `ctrl+n`.
  Letter keys are used only where no Input has focus. The reason: an Input
  consumes printable keys, so a letter binding would either never fire or,
  if made a priority binding, swallow letters the user types. The Ctrl keys
  were chosen to avoid the Input's own editing keys (`ctrl+a/e/d/w/u/k/x/c/v`),
  the app's (`ctrl+q`, `ctrl+c`), and `ctrl+s`/`ctrl+z` (flow control and
  process suspend in terminals). On the phone, Ctrl comes from Termux's
  extra-keys row, or the user taps the footer hint.
- **Body.** One column, never side-by-side panes. At 80 columns a list beside
  a preview leaves neither readable.
  - Content views (Entry, Study) wrap text and never truncate it.
  - The Cards table truncates long fronts with `...`.
  - Sense pickers wrap, because the user has to read a definition to choose
    it.
  - `Input`s are always `compact` (one row).
  - `Button`s are three-row bordered at normal height and compact in the
    short layout (§12.4).
- **Results of an action** are reported with `notify()` toasts, for example
  "6 cards created. Stammformen refused - missing: Präteritum."

### 12.2 Navigation map

```
Home
 +- l ---> Lookup (DE) --enter--> Entry --a--> [Pick entry]* --> Add word
 +- e ---> Lookup (EN)            |                                1 EN senses
 |          ^t toggles DE/EN      +- c: full conjugation           | n (b: back)
 |          EN: enter on a German word --> Entry                   2 DE defs
 |                                                                 | n (b: back)
 |                                                                 3 Confirm
 |                                                                 |c create
 |                                                                 v Entry
 +- p ---> Phrases --enter on pair--> [Save phrase] --> Phrases
 |           +- ^n --> $EDITOR (app suspended) --> Phrases
 +- s ---> Study start --enter--> card <-> feedback ... --> Summary
 |                                (esc ends early)            | enter --> Home
 +- c ---> Cards  --e--> $EDITOR (suspended)   --d--> [Deck membership]
 |                --x--> [Confirm delete]       --/--> filter Input
 +- d ---> Decks  --n--> [New deck]   --x--> [Confirm delete]
 +- k ---> Check  --enter--> detail: a relink / b accept / c keep
 +- i ---> Info

 [..] modal over the current screen     * only when the headword has more
                                          than one English-edition entry
 n / b: next / back step (letter keys, not Ctrl).  esc: back one level
 everywhere (closes a modal, cancels the whole Add-word wizard, ends a study
 session early with its summary).  ctrl+q: quit.
```

### 12.3 Wireframes at 80×24

Every frame below is exactly 80 columns by 24 rows: the wide layout for desktop and SSH (portrait frames are in §12.8). A script generated and
checked them; no line exceeds 80 cells. Row 1 is the header, row 24 the
footer. Content is illustrative: real Band and laufen data where §0 checked
it, and `<…>` placeholders where it didn't. The checkboxes, buttons and list
cursor `>` stand in for Textual's own glyphs. Study figures are made up.

```
         1         2         3         4         5         6         7         8
12345678901234567890123456789012345678901234567890123456789012345678901234567890
```

**Home.** An `OptionList` menu. Its letters are bindings, and tapping or
Enter on an item opens it.

```
==================================== Harald ====================================

  Due now 12      New left today 8 of 20      Cards 341      Phrases 27
  Lexicon: schema 4, Wiktionary 2026-10-03, Tatoeba 2026-10-17

  > l   Look up a German word
    e   English -> German
    p   Phrases
    s   Study
    c   Cards
    d   Decks
    k   Check after a rebuild
    i   Info










enter Open   q Quit   ? Keys
```

**Lookup, German mode.**
- One screen with two modes, toggled by `^t`; Home's `l` and `e` open it in
  either mode.
- Enter in the Input runs the search (§14.3: on Enter, not per keystroke)
  and moves focus to the first result. Enter or a tap on a result opens
  Entry.
- `tab` or `↑` from the first row returns to the Input.
- The third column says how each result matched: an inflected form
  (`form: lief`) or a fuzzy distance (`~1`).

```
=============================== Lookup - Deutsch ===============================
 DE > lief_
 ------------------------------------------------------------------------------
 > laufen                verb      form: lief
   Lauf                  noun      ~1
   Brief                 noun      ~1
   lieb                  adj       ~1
   Lied                  noun      ~1
   Liefer-               prefix    ~2
   ...













enter Open   ^t DE/EN   tab List/Input   esc Back
```

**Lookup, English → German mode.**
- English words and sense groups are disabled rows (not selectable). The
  German words are the selectable rows.
- Enter on one runs `lookup_de` on it. If it resolves to exactly one
  distance-0 headword, Entry opens directly. Otherwise the screen switches to
  German mode with that query.

```
========================== Lookup - English -> German ==========================
 EN > use_
 ------------------------------------------------------------------------------
   use (verb)
     employ, apply
 >     benutzen
       verwenden
       gebrauchen
       nutzen
     to exhaust the supply of, to consume
       verbrauchen
     to exploit
       ausnutzen
       zum Vorwand nehmen        (use as a pretext)
   use (noun)
     act of using
       die Benutzung
       die Anwendung
       der Gebrauch
   ...



enter Open word   ^t DE/EN   tab List/Input   esc Back
```

**Entry, noun with several entries.** A `VerticalScroll` of
`render_headword`; swipe or PgUp/PgDn scrolls. The German examples block
follows the German definitions further down.

```
================================= Band - noun ==================================
 das Band   pl. Bänder   [bant]
   1. tape, ribbon
   2. A ligament
   3. band or tie holding items together
   4. belt (conveyor belt, fan belt, etc.)
   5. band of the spectrum
   6. [figuratively] intimate bond to a person
   7. [figuratively] dependence, social bond
   8. [poetic] shackle
 der Band   pl. Bände
   1. volume, a single book, chiefly when part of a larger set
      <German example> - <English translation>
   2. volume of a multi-volume publication
 die Band   pl. Bands
   1. modern music band
 German definitions (de.wiktionary)
   das Band
     [1] dasjenige, was verbindet oder verknüpft
     [2] zumeist aus einem bestimmten Gewebe/Stoff bestehendes längeres,
         schmales, streifenartiges Stück, ...                   (scrolls)


a Add word   esc Back
```

**Entry, verb.** The default conjugation table (§6). `c` toggles the full set
of tables.

```
================================ laufen - verb =================================
 laufen   [ˈlaʊfən]   läuft / lief / ist gelaufen
   1. [transitive, intransitive] to walk; to jog; to run (to move on foot;
      either at a normal or an increased speed)
      Wir können mit dem Bus fahren oder laufen. - We could take the bus or
      walk.
   2. [intransitive] (of a fluid) to flow; to leak; to run
   ...                                                        (scrolls)
 Indikativ
              Präsens            Präteritum         Perfekt
   ich        laufe              lief               bin gelaufen
   du         läufst             liefst             bist gelaufen
   er/sie/es  läuft              lief               ist gelaufen
   wir        laufen             liefen             sind gelaufen
   ihr        lauft              lieft              seid gelaufen
   sie/Sie    laufen             liefen             sind gelaufen
 Imperativ: lauf(e)! / lauft!






a Add word   c Full conjugation   esc Back
```

**Pick entry**: a modal over Entry, shown by `a` only when the headword has
more than one English-edition entry. Each row shows the discriminator and the
first gloss, so homographs can be told apart.
German-edition-only headwords go straight to wizard step 2.

```
            +------------------ Add which entry? ------------------+
            | > das Band   pl. Bänder   tape, ribbon                |
            |   der Band   pl. Bände    volume, a single book, ...  |
            |   die Band   pl. Bands    modern music band           |
            +-----------------------------------------------------+
```

**Add word, a three-step wizard** (why a wizard: §12.6).
- Nothing is written until Create, which runs one transaction (§7.3). Back
  and Cancel are therefore free.
- A step with nothing to pick is skipped.
- The buttons docked at the bottom of the body mirror the keys.
- `h` on an English or German sense row opens the note box, and the row then
  reads `+ note` (§7.14; frames in §12.8).
- Every picker step carries a second header line, `space ticks a row, n goes
  on`, because nothing else in the body says a row must be ticked. When
  Confirm is reached with no sense and no tense picked, it adds `Nothing was
  ticked: b goes back, space ticks a row` under "nothing new". The test is
  on the picks, not the forms found, so a ticked tense whose forms are all
  missing shows the refusal and not this line.

Step 1, English senses:

```
======================= Add word - das Band (pl. Bänder) =======================
 Step 1 of 3: English senses (each gives a de->en and an en->de card)
 space ticks a row, n goes on
 ------------------------------------------------------------------------------
 [X] 1. tape, ribbon
 [ ] 2. A ligament
 [X] 3. band or tie holding items together
 [ ] 4. belt (conveyor belt, fan belt, etc.)
 [ ] 5. band of the spectrum
 [ ] 6. [figuratively] intimate bond to a person
 [ ] 7. [figuratively] dependence, social bond
 [ ] 8. [poetic] shackle





 2 selected
+-------------------------------------+ +-------------------------------------+
|                Cancel               | |                Next >               |
+-------------------------------------+ +-------------------------------------+


space Toggle   n Next   esc Cancel
```

Step 2, German definitions, grouped by German-edition entry. Headings
(senses without a `sense_index`) are disabled rows.

```
======================= Add word - das Band (pl. Bänder) =======================
 Step 2 of 3: German definitions (each gives a de->de card)
 space ticks a row, n goes on
 ------------------------------------------------------------------------------
     das Band
 [ ] [1] dasjenige, was verbindet oder verknüpft
 [X] [2] zumeist aus einem bestimmten Gewebe/Stoff bestehendes längeres,
         schmales, streifenartiges Stück, das verwendet wird als Schmuck/...
         Plural »Bänder«:                                (heading, not pickable)
 [ ] [3] [colloquial, figurative] intime Freundin
     ...
     der Band
 [ ] [1] (zumeist größeres) gebundenes Buch
 [ ] [2] einzelnes Buch, das Teil einer Buchreihe oder eines größeren
         Werks (Gesamtausgabe) ... ist
     die Band
 [ ] [1] Gruppe von Musikern (besonders im Bereich des Jazz und der Rockmusik)
 1 selected
+-------------------------------------+ +-------------------------------------+
|                < Back               | |                Next >               |
+-------------------------------------+ +-------------------------------------+


space Toggle   n Next   b Back   esc Cancel
```

Step 3: automatic cards, refusals, decks, and the total.

```
======================= Add word - das Band (pl. Bänder) =======================
 Step 3 of 3: Confirm
 ------------------------------------------------------------------------------
 Cards to create
   2 x German -> English, 2 x English -> German   senses 1, 3
   1 x German -> German                           [2] (das Band)
 Refused
   none            (e.g. for a verb: Stammformen - missing: Präteritum, aux)
 Decks
 [ ] Haushalt
 [X] Lesen: Kafka
 [ ] Serie: Dark





+-------------------------------------+ +-------------------------------------+
|                < Back               | |            Create 5 cards           |
+-------------------------------------+ +-------------------------------------+



space Toggle   c Create   b Back   esc Cancel
```

**Study start.** Choose the scope. Enter starts the session.

```
==================================== Study =====================================

  Due now 12      New left today 8 of 20

  > All cards                 12 due     8 new
    Haushalt                   3 due     0 new
    Lesen: Kafka               5 due     4 new
    Serie: Dark                4 due     4 new















enter Start   esc Back
```

**Study, self-graded front (German → English).**
- The learner types an attempt in the Answer field before the reveal
  (§7.13). The field is row 0 of the rows Stammformen and conjugation cards
  use, so it sits right under the front.
- Enter in the field, or Show answer, reveals. An empty field is graded
  Again at once (the last frame of this group).
- The answer button and, after the reveal, the grade buttons sit in the same
  bottom zone, so a thumb never moves (§12.5).
- The example line is the copied sense example (§7.2).

```
========================== Study - 12 due, 8 new left ==========================

                               German -> English


                                    das Band
                                      noun

                        Die Frau trug ein Band im Haar.
        Answer      [ ribbon_                           ]









+-----------------------------------------------------------------------------+
|                                 Show answer                                 |
+-----------------------------------------------------------------------------+

esc End
```

**Study, self-graded after the reveal.** `you:` shows the attempt above the
back. Only Again and Good are offered (§7.13), and the grade keys are named
on the buttons, not in the footer (§7.9). Grading stores at once (§7.4)
and moves to the next card. There is no undo (spec).

```
========================== Study - 12 due, 8 new left ==========================

                               German -> English


                                    das Band
                                      noun

                        Die Frau trug ein Band im Haar.
                    ----------------------------------------
                                  you: ribbon
                                  tape, ribbon
                      The woman wore a ribbon in her hair.






+-------------------------------------+ +-------------------------------------+
|               1 Again               | |                2 Good               |
+-------------------------------------+ +-------------------------------------+

esc End
```

**English → German, checked** (§5.1, §7.14). The front is the top block,
down to the example's translation. Band has a gender, so the field reads
`Art. + noun`; Enter or `Check (enter)` checks, and the digraph row shows as
on Stammformen cards.

```
========================== Study - 11 due, 8 new left ==========================

                               English -> German


                                  tape, ribbon
                                      noun

                      The woman wore a ribbon in her hair.
        Art. + noun [ der Band_                         ]
                      ae/oe/ue/ss are accepted for ä/ö/ü/ß









+-----------------------------------------------------------------------------+
|                                Check (enter)                                |
+-----------------------------------------------------------------------------+
esc End
```

**English → German, after the check.** One verdict line, then `you:` and the
back, which shows the right spelling. The article was wrong, so the word
passes with Hard. Next, Enter or space continues.

```
========================== Study - 10 due, 8 new left ==========================

                               English -> German


                                  tape, ribbon
                                      noun

                      The woman wore a ribbon in her hair.

                       RIGHT, wrong article - graded Hard
                    ----------------------------------------
                                 you: der Band
                                    das Band
                        Die Frau trug ein Band im Haar.





+-----------------------------------------------------------------------------+
|                                Next  (enter)                                |
+-----------------------------------------------------------------------------+
space Next   enter Next   esc End
```

**English → German, retry.** The first answer, `das Seil`, was another
noun, so nothing was graded yet: the field is cleared and the digraph row
gives the first letter and the length. A right answer now is graded Hard.

```
========================== Study - 11 due, 8 new left ==========================

                               English -> German


                                  tape, ribbon
                                      noun

                      The woman wore a ribbon in her hair.
        Art. + noun [ _                                 ]
                           Another noun. Try: B _ _ _









+-----------------------------------------------------------------------------+
|                                Check (enter)                                |
+-----------------------------------------------------------------------------+
esc End
```

**German → German, after the check.** The part of speech sits under the
definition (D37). `Bnad` is not a German word and one swap from `Band`, so it
is a slip.

```
========================== Study - 9 due, 8 new left ===========================

                                German -> German


   zumeist aus einem bestimmten Gewebe/Stoff bestehendes längeres, schmales,
 streifenartiges Stück, das verwendet wird als Schmuck/Zierde, zur Verstärkung,
                   zum Zusammenhalten und dergleichen Zwecke
                                      noun

                           RIGHT, typo - graded Good
                    ----------------------------------------
                                 you: das Bnad
                                    das Band






+-----------------------------------------------------------------------------+
|                                Next  (enter)                                |
+-----------------------------------------------------------------------------+
space Next   enter Next   esc End
```

**Phrase card, revealed.** The attempt adds an article that the saved
German leaves out. Whether that counts is the learner's call (§7.13). The
note is one dim row in parentheses, the look word notes share (D33).

```
========================== Study - 9 due, 8 new left ===========================

                           Phrase: English -> German


                            History repeats itself.
                        (said about recurring patterns)

                    ----------------------------------------
                      you: Die Geschichte wiederholt sich.
                          Geschichte wiederholt sich.








+-------------------------------------+ +-------------------------------------+
|               1 Again               | |                2 Good               |
+-------------------------------------+ +-------------------------------------+

esc End
```

**Self-graded, empty attempt.** Enter on an empty Answer field grades the
card Again in one step and shows the back. Enter, space or Next continues,
as after a checked answer.

```
========================== Study - 11 due, 8 new left ==========================

                               German -> English


                                    das Band
                                      noun

                        Die Frau trug ein Band im Haar.

                            No answer - graded Again
                    ----------------------------------------
                                you: (no answer)
                                  tape, ribbon
                      The woman wore a ribbon in her hair.




+-----------------------------------------------------------------------------+
|                                Next  (enter)                                |
+-----------------------------------------------------------------------------+

space Next   enter Next   esc End
```

**Stammformen card.**
- Three compact Inputs. Enter moves to the next field, and Enter on the last
  field checks.
- The hint gloss tells homograph verbs apart (umfahren: `fährt um` vs
  `umfährt`), so `stammformen` gains `hint` (§7.2).
- A separable verb shows no badge on the front (§7.12, decision 6).
  `separable_prefix` drives only the feedback's main-clause note (§7.2).

```
========================== Study - 7 due, 8 new left ===========================

                                  Stammformen

                         anrufen  -  to call, to phone

        er/sie/es   [ ruft an                           ]
        Präteritum  [ rief an                           ]
        Perfekt     [ hat angerufen_                    ]

        ae/oe/ue/ss are accepted for ä/ö/ü/ß












esc End
```

**Stammformen feedback**, shown in place on the same rows (§12.4).

```
========================== Study - 6 due, 8 new left ===========================

                                  Stammformen

                         anrufen  -  to call, to phone

        er/sie/es   ruft an                    ok
        Präteritum  rief                       WRONG  rief an
        Perfekt     hat angerufen              ok

  WRONG - graded Again.   trennbar: the prefix goes to the end in main clauses








+-----------------------------------------------------------------------------+
|                                Next  (enter)                                |
+-----------------------------------------------------------------------------+

space Next   enter Next   esc End
```

**Session summary.** Computed from the review log (§7.4). It has no backup
line, since Harald never writes a backup on its own (§10).

```
=============================== Session finished ===============================



                               15 cards reviewed
                             12 answered correctly













+-----------------------------------------------------------------------------+
|                                Home  (enter)                                |
+-----------------------------------------------------------------------------+

enter Home
```

**Phrases.**
- Enter in the Input searches. Enter or a tap on a pair opens the Save modal.
- `^n` opens the `$EDITOR` template (§9) with the query as a comment. The
  app is suspended meanwhile, and Phrases returns afterwards with a toast.

```
=================================== Phrases ====================================
 > repeats itself_
 ------------------------------------------------------------------------------
 > Geschichte wiederholt sich.
     History repeats itself.
   <German sentence>
     <English sentence>
   <German sentence>
     <English sentence>
   ...











 No good match?  ^n writes your own pair in $EDITOR

enter Search / Save   ^n Write own   tab List/Input   esc Back
```

**Save phrase**: a modal over Phrases. The deck row appears only if decks
exist.

```
      +----------------------- Save phrase card -----------------------+
      | Geschichte wiederholt sich.                                    |
      | History repeats itself.                                        |
      | Decks:  [ ] Haushalt   [ ] Lesen: Kafka   [ ] Serie: Dark       |
      |                                   [ Cancel ]   [ Save ]        |
      +----------------------------------------------------------------+
```

**Cards.**
- A `DataTable` of live cards (deleted ones are filtered out by the
  session's global criteria, §7.7), sorted by due date.
- `/` focuses a filter Input docked at the top, matching front text, type
  and deck name. `esc` leaves the filter.
- `e` edits in `$EDITOR` (§9), `s` toggles suspend, `x` opens a confirm modal
  before the soft delete, and `d` opens a modal `SelectionList` of decks for
  the card's word or phrase.

```
=============================== Cards - 341 live ===============================
 Filter: (/ to filter)
 Type      Front                               Due           State
 ------------------------------------------------------------------------------
 > de->en  das Band                            2026-10-21
   en->de  tape, ribbon                        2026-10-19
   de->de  zumeist aus einem bestimmten Gew... today
   stamm.  laufen                              new
   phrase  History repeats itself.             2026-11-02    suspended
   ...













/ Filter   e Edit   s Suspend   x Delete   d Decks   esc Back
```

**Decks.** `n` opens a one-row modal Input (Enter creates, `esc` cancels).
`x` deletes after confirmation; cards are untouched.

```
==================================== Decks =====================================

  > Haushalt                   12 items     30 cards
    Lesen: Kafka                8 items     21 cards
    Serie: Dark                 6 items     15 cards


















n New   x Delete   esc Back
```

**Info.** `render_info`, scrollable.

```
===================================== Info =====================================
 Harald 0.5.0     lexicon schema 4     learning.db revision 0001
 Paths
   lexicon     ~/.local/share/harald/lexicon.db
   learning    ~/.local/share/harald/learning.db
 Sources
   Tatoeba           2026-10-17   CC BY 2.0 FR
     Tatoeba contributors (tatoeba.org)
   Wiktionary (de)   2026-10-03   CC BY-SA 4.0
     Wiktionary contributors, extracted by wiktextract (kaikki.org)
   Wiktionary (en)   2026-10-03   CC BY-SA 4.0
     Wiktionary contributors, extracted by wiktextract (kaikki.org)
 Coverage (informational; figures illustrative)
   verbs with complete Stammformen     nn.n %
   nouns with a gender                 nn.n %
   senses with a translated example    nn.n %







esc Back
```

### 12.4 Reduced height (about 80×12, on-screen keyboard up)

**Mechanism.** `HaraldApp.VERTICAL_BREAKPOINTS = [(0, "-short"), (16, "-normal")]`.
Textual 8 puts the class on the Screen according to terminal height. Under
`Screen.-short`:
- the `Header` is hidden;
- the `Footer` stays, because it carries the key hints and is tappable;
- `Button`s turn compact (one row, no border);
- the study prompt loses its vertical centring and starts at the top;
- the Add-word step line takes over the header's job of naming where you
  are.

The implementer may apply the compact style in TCSS or by toggling each
button's `compact` reactive. Either is acceptable, as long as the 80×12 tests
below pass.

**Supported floor: 80×12 for wide terminals, 40×12 in portrait (§12.8).**
Every screen keeps its essential controls visible and usable at 80×12. The 80×24 frames are the designed layout, and anything
between 16 and 23 rows is the normal layout with scrolling bodies. Below 12
rows nothing is designed. Lookup and Stammformen degrade last, because their
Inputs are docked to the top.

| Screen | Must work at 80×12? | How |
|---|---|---|
| **Lookup** | yes. Typing a word *is* the keyboard-up case | Input docked at the top (1 row), divider, results list takes the rest (about 8 rows) and scrolls |
| **Stammformen** | yes. The answer is typed | Title, infinitive and hint merge onto one row; three compact Inputs, 3 rows. Feedback replaces the input cells **in place**, adding no rows. Bordered three-row Inputs would need 9 rows, which is why Inputs are compact everywhere |
| **Add word** | yes. It opens straight from a lookup, often with the keyboard still up | The wizard gives each step's single list the whole body. The step line carries compact `Back`/`Next` buttons on the top row. Step 3's summary collapses to two lines, and the deck list scrolls |
| **Phrases** | yes. Typing | As Lookup. Each result takes 2 rows, so about 4 are visible |
| **Study** | yes. Every card now takes typed input: an attempt on self-graded cards (§7.13) and the word on checked ones (§7.14), so the keyboard is up for all of them | Prompt from the top, blank lines dropped, the field right under it; one compact button row above the footer (Show answer or Check, then the grade buttons or Next). The body keeps 10 of 12 rows (§12.8, 40×12) |
| **Cards filter**, **New deck** modal | yes | Filter Input docked at the top, table scrolls; the modal is 3 rows plus a button row |
| Entry, Info, Home, Study start, Summary, Decks | scrolling is enough | no special rules |

Lookup at 80×12:

```
 DE > lief_
 ------------------------------------------------------------------------------
 > laufen                verb      form: lief
   Lauf                  noun      ~1
   Brief                 noun      ~1
   lieb                  adj       ~1
   Lied                  noun      ~1
   ...



enter Open   ^t DE/EN   tab List/Input   esc Back
```

Stammformen at 80×12:

```
 Stammformen   anrufen - to call, to phone

        er/sie/es   [ ruft an                           ]
        Präteritum  [ rief an                           ]
        Perfekt     [ hat angerufen_                    ]






esc End
```

Add word step 1 at 80×12:

```
 1/3 English senses   2 selected                    [ Cancel ]  [ Next > ]
 [X] 1. tape, ribbon
 [ ] 2. A ligament
 [X] 3. band or tie holding items together
 [ ] 4. belt (conveyor belt, fan belt, etc.)
 [ ] 5. band of the spectrum
 [ ] 6. [figuratively] intimate bond to a person
 [ ] 7. [figuratively] dependence, social bond          (list scrolls)



space Toggle   n Next   esc Cancel
```

Add word step 3 at 80×12:

```
 3/3 Confirm                               [ < Back ]  [ Create 5 cards ]
 Create: 2 de->en, 2 en->de (senses 1, 3); 1 de->de (das Band)
 Refused: none
 Decks:
 [ ] Haushalt
 [X] Lesen: Kafka
 [ ] Serie: Dark                                        (list scrolls)




space Toggle   c Create   b Back   esc Cancel
```

Study, revealed, at 80×12:

```
 German -> English                 das Band  (noun)
 Die Frau trug ein Band im Haar.
 ----------------------------------------
 you: ribbon
 tape, ribbon
 The woman wore a ribbon in her hair.




[               1 Again               ] [                2 Good               ]
esc End
```

The first row merges heading, word and part of speech, which is the
designed short layout. The code doesn't merge them yet: it keeps them on
separate centred rows at every height, which costs three rows (§12.8,
40×12; §16).

English → German after the check at 80×12, as the code renders it: the
rows stay separate and the blank lines are dropped (§12.8).

```
                               English -> German
                                  tape, ribbon
                                      noun
                      The woman wore a ribbon in her hair.
                       RIGHT, wrong article - graded Hard
                    ----------------------------------------
                                 you: der Band
                                    das Band
                        Die Frau trug ein Band im Haar.

[                                Next  (enter)                                ]
space Next   enter Next   esc End
```

**Test hook.** Use `App.run_test(size=(80, 24))` and `run_test(size=(80, 12))`.
For each screen and study state, assert that the key widgets (the focused
Input, the highlighted list row, every Button, the Footer) have non-empty
regions lying fully inside the screen region. Whether to add snapshot tests is
the tdd step's call.

### 12.5 Touch and mouse fallback for grading: decided yes

**Decision.** Study shows tappable buttons, sized for thumbs at 40 columns
in portrait (§12.8):
- **Show answer** before the reveal, then **1 Again / 2 Good** (four grades
  until 2026-10-28, §7.13);
- **Check (enter)** on English → German and German → German fronts, in Show
  answer's place, and again on the retry (D17, §7.14). The der / die / das
  buttons went with the article card;
- **Next** on feedback, **Home** on the summary.

Elsewhere, buttons appear only in the Add-word wizard (Back/Next/Create) and
in modals (Save/Cancel/Delete). The rest relies on widgets that are already
tappable (`OptionList`, `SelectionList` and `DataTable` rows), on the tappable
footer keys, and on swipe-to-scroll. Keys stay primary everywhere. A button
calls the same action method as its key (`action_reveal`, `action_grade(n)`,
and the meaning check that Enter in the field runs), so there is exactly one
code path.

**Rationale:**
1. Studying is the most frequent thing done on the phone, in spare moments,
   often one-handed. Self-graded cards need only "reveal" and "grade", never
   text.
2. With the soft keyboard hidden, Termux still shows its extra-keys row
   (Esc, Tab, Ctrl, Alt, arrows, PgUp/PgDn) but **not digits or space**.
   Without buttons, every self-graded card would force the keyboard up and
   shrink the screen to about 12 rows for the whole session.
3. Footer hints are already tappable, but they are one row high and 6–9 cells
   wide, too small for a thumb to hit reliably. A three-row button a quarter
   of the screen wide is not.
4. The cost is a handful of widgets and some CSS.

**Reversed for self-graded cards on 2026-10-28 (§7.13).** Points 1 and 2
assumed self-graded cards never need text, so the keyboard could stay down
for a whole session. Those cards now take a typed attempt, because grading
after seeing the answer is unreliable ("I knew that"), so each of them
raises the keyboard, phrase cards most. Points 1 and 2 held for article
cards until change 3 removed them, so no study card leaves the keyboard down
now. The buttons stay: they are still bigger targets than a footer hint or a
soft-keyboard digit (point 3), and the guard below still applies.

**Not added:**
- Stammformen buttons: the answer must be typed, so the keyboard is up
  anyway and Enter is on every soft keyboard. D17 gave `Check (enter)` to
  the checked meaning fronts only, where Show answer stood before; giving
  Stammformen and conjugation the same button was offered and not decided.
- Lookup and Phrases buttons: typing again.
- Cards action buttons: footer taps are enough for infrequent actions.

**Accidental taps.** A grade is final (no undo, spec), and "Show answer"
spans the zone where the grade buttons then appear, so a double tap on Show
could land on a grade. Every study button therefore **ignores presses for
300 ms after it appears**: the grade buttons; Next, which an empty attempt
brings up in the same place (§7.13); and since change 3 Show answer and
Check (enter) as well. A double tap on Next lands on the next card's front,
where an empty answer is graded Again, and on a retry Check comes back with
the field just cleared (§7.14). Before change 3 Show answer was exempt. Keys
are not debounced.

**Dependency to verify.** Termux must deliver taps as mouse clicks and swipes
as wheel events while Textual's mouse tracking is on (Textual's default).
That is expected, not verified, so it is added to issue 009's phone checks
(§15). If it fails, the keys remain fully sufficient and the buttons become
inert rather than harmful.

### 12.6 Layout decisions and rationale

| Decision | Rationale | Rejected |
|---|---|---|
| Built-in `Header` / `Footer(compact=True)`, palette off | No custom chrome to maintain. The compact footer fits about six hints in 80 columns, and the palette is redundant with a stray tap target | custom status bars; keeping the palette |
| One column on every screen | 80 columns can't hold a list and a readable preview side by side | split list and preview for Lookup and Cards |
| One Lookup screen with DE/EN modes (`^t`) | Same Input, list and Entry flow. Home keeps two entries for discoverability | separate screens; a mode prefix typed into the Input |
| Two steps in Lookup (Enter searches, Enter opens) | Results are always fuzzily ranked and ties are common (essen/Essen), so the list should be seen; the second Enter or tap is cheap. Confirmed by the user (§12.7) | auto-opening the top hit |
| Add word as a **three-step wizard** | Two scrollable `SelectionList`s plus a deck list in one scroll container means nested scrolling, focus jumps and scroll-into-view bugs. At 12 rows no list would get more than about 4 rows. The spec already keeps the two pickers separate because the editions number senses differently, and a step per edition makes that explicit. Nothing is written before Create, so Back/Cancel cost nothing | one scrolling form; tabs per picker |
| Compact one-row `Input`s everywhere | Three-row bordered Inputs make Stammformen 9 rows of fields, which can't work keyboard-up. Using the same style everywhere avoids two looks | bordered Inputs at normal height only |
| Short layout below 16 rows: no header, compact buttons, footer kept | The footer carries the key hints and the tap targets; the header's context moves into each screen's first line | hiding the footer; a separate "mobile mode" setting |
| Stammformen feedback in place | Fits 80×12 with no extra rows, and each field's verdict sits next to what was typed | a separate feedback block |
| Cards filter behind `/` | Keeps the table focused so letter actions work (focus rule, §12.1) | an always-focused filter Input |
| Grade buttons with a 300 ms guard | §12.5 | keys only |
| A typed attempt before the reveal on self-graded cards; Again and Good only | Grading after seeing the answer is unreliable, so the learner commits first. Easy inflates intervals, and Hard is not a reliable self-judgement (§7.13) | reveal, then four self-grades (the 010 design); machine-checked meanings and phrases |
| Stammformen fronts show a hint | Homograph verbs would otherwise show identical fronts with different answers (umfahren). `stammformen` gains `hint` (§7.2). The article card, which had one too, is gone | relying on the lemma alone |
| Checked meaning fronts: `Check (enter)` and the field label `Art. + noun` or `Word` (D17) | The learner must know before typing that Enter checks and that a noun takes its article. The button and the label replace ones already there, so no row is added | a "checked" heading (read last); a footer hint (overflows 40 columns) |
| After a check: one verdict line, the divider, `you:` and the back | The back under `you:` shows the right spelling. The Hund card fits 40×12 with a note in exactly 10 rows | a separate `article: der (you: die)` line, a row more |
| The retry cue and D19's message in the digraph row | The row exists and is free once the digraphs have been read; nothing moves | a toast, which can vanish before it is read |
| The note: one dim row in parentheses under the part of speech, above the example, on the front of English → German, German → English and German → German (D27, D30, D36) | 36 characters plus the parentheses fill the 38-cell body at 40 columns, so it never wraps. The front stays on screen, so the note shows on both sides. Phrase notes take the same look (D33) | a `note:` prefix (6 cells off the cap); the note on the back only for German → English (P52, declined) |
| German → English after the reveal at 40×12: about a row of scrolling is accepted, and the front's example is dropped under `-short` only if issue 026's measurement shows worse (D42) | Which number "about a row" means, the note's own row or the screen's total overflow, is read off measured rows (P64; §12.8) | deciding it now |

### 12.7 Layout questions: answered by the user

1. **Orientation: portrait.** The phone runs the TUI at about 40 columns.
   Every phone-facing screen has a narrow layout (§12.8). Desktop and SSH
   keep 80 or more.
2. **Lookup: two steps** (Enter searches, Enter opens). Kept as designed.
3. **Interval previews on the grade buttons: off**, as designed.
4. **The keyboard-up floor** is measured in issue 009, in portrait with the
   keyboard up (designed for 40×12, §12.8).

### 12.8 Portrait layout (the phone): 40 columns

**Decision (the user's): the phone runs the TUI in portrait.**
- **The target is 40 columns.** Portrait at a readable font gives about
  40–45 columns. Every layout must work from 40 up.
- **Desktop and SSH keep 80 or more**, with the wide layouts of §12.3.
- **Two layouts, picked by width:** narrow below 60 columns, wide from 60
  up. That is the same 60-column switch as `render.py` (§6). It is set
  through `HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (60, "-wide")]` on
  `HaraldApp`, next to the existing vertical `-short` breakpoint.

**Height.** A portrait phone is tall. At 40 columns there are usually about
35–40 rows, and an estimated 18–22 with the keyboard up. The frames below
use 40×24 and 40×12 on purpose, as margin. Issue 009 measures the real rows
in portrait with the keyboard up (§12.7 q4).

**Every phone-facing screen goes narrow.**

| Screen | Narrow? | Changes from the wide layout |
|---|---|---|
| Study (all card types, feedback, summary) | **yes, the priority** | same single column; two grade buttons of about 19 columns each (thumb width, below; four of 9 until 2026-10-28); Stammformen labels and the `Answer`, `Art. + noun` and `Word` labels sit left of compact Inputs (`er/sie/es  [ … ]`) |
| Lookup (DE / EN) | yes | result rows shortened to lemma, pos and match (`form: band`, `~1`, `proper noun`); English → German words indented under their sense |
| Entry | yes | glosses wrap; tenses stack one per block (§6); TRENNBAR badge under the headword |
| Add word wizard | yes | already one list per step; definitions wrap under the checkbox; Back/Next buttons 19 columns each |
| Phrases + Save modal | yes | each pair wraps over two to four lines; the modal's deck list stacks |
| Cards | yes | three columns (type, front, due), with the state shown as a marker; front truncated with `...` |
| Decks | yes | name and counts on one line |
| Info | yes | paths wrap under their label |
| Check (new) | yes | flagged words over two lines; the detail diff stacks "yours" and "upstream" when a side-by-side pair won't fit (§8.4) |
| Home | yes | menu one item per line, plus the new `k` Check entry |

**Footer at 40 columns.** It shows three or four primary hints. `?` opens
Textual's `HelpPanel` (`action_show_help_panel`, present in Textual 8) with
every binding of the screen, so nothing becomes undiscoverable.

**Touch buttons at thumb width.** At 40 columns:
- the grade buttons are 9 columns each, with a one-column gap. That is
  about a quarter of the screen width each, roughly 15–17 mm on a typical
  phone, and three rows tall. The width was chosen for four buttons
  (`1 Again`, `2 Hard`, `3 Good`, `4 Easy`). Since 2026-10-28 there are
  two, `1 Again` and `2 Good` (§7.13), and `harald.tcss` gives them `1fr`,
  about 19 columns each;
- Show answer, Check (enter) and Next span the full width.

They stay in the same bottom zone, and keep the 300 ms guard (§12.5). With
the keyboard up (`-short`) they collapse to one row.

**Portrait wireframes, 40×24.** Generated and checked like §12.3: every line
is at most 40 columns.

Home:

```
================ Harald ================

 Due 12   New 8 of 20   Cards 341
 Lexicon: schema 4, 2026-10-03

 > l  Look up German
   e  English -> German
   p  Phrases
   s  Study
   c  Cards
   d  Decks
   k  Check after a rebuild
   i  Info










enter Open  q Quit  ? Keys
```

Lookup, German. Proper nouns rank after common words (§4.1):

```
=========== Lookup - Deutsch ===========
 DE > band_
 --------------------------------------
 > Band         noun  3 entries
   binden       verb  form: band
   Bande        noun  ~1
   Bank         noun  ~1
   bang         adj   ~1
   Band         name  proper noun
   ...













enter Open  ^t DE/EN  esc Back
```

Lookup, English → German:

```
========== Lookup - EN -> DE ===========
 EN > use_
 --------------------------------------
   use (verb)
    employ, apply
 >    benutzen
      verwenden
      gebrauchen
      nutzen
    to exhaust the supply of, to
    consume
      verbrauchen
    to exploit
      ausnutzen
      zum Vorwand nehmen
        (use as a pretext)
   use (noun)
    act of using
      die Benutzung
   ...



enter Open  ^t DE/EN  esc Back
```

Entry, noun:

```
============= Band - noun ==============
 das Band  pl. Bänder  [bant]
  1. tape, ribbon
  2. A ligament
  3. band or tie holding items
     together
  4. belt (conveyor belt, fan belt,
     etc.)
  5. band of the spectrum
  6. [figuratively] intimate bond to
     a person
  ...
 der Band  pl. Bände
  1. volume, a single book, chiefly
     when part of a larger set
  2. volume of a multi-volume
     publication
 die Band  pl. Bands
  1. modern music band
 German definitions (de.wiktionary)
  das Band            (scrolls)


a Add  esc Back  ? Keys
```

Entry, separable verb, with tenses stacked:

```
============ anrufen - verb ============
 anrufen  [ˈanˌʁuːfn̩]
 TRENNBAR  an|rufen
 ruft an / rief an / hat angerufen
  1. [transitive] to call, to phone
     Ruf mich morgen an. - Call me
     tomorrow.
 Präsens
  ich        rufe an
  du         rufst an
  er/sie/es  ruft an
  wir        rufen an
  ihr        ruft an
  sie/Sie    rufen an
 Präteritum
  ich        rief an
  du         riefst an
  er/sie/es  rief an
  ...                 (scrolls)




a Add  c All tenses  esc Back
```

Pick entry (modal):

```
 +--------- Add which entry? --------+
 | > das Band  pl. Bänder            |
 |     tape, ribbon                  |
 |   der Band  pl. Bände             |
 |     volume, a single book         |
 |   die Band  pl. Bands             |
 |     modern music band             |
 +-----------------------------------+
```

Add word, steps 1–3:

```
======= Add - das Band (Bänder) ========
 1/3 English senses
 (each: de->en and en->de card)
 --------------------------------------
 [X] 1. tape, ribbon
 [ ] 2. A ligament
 [X] 3. band or tie holding items
        together
 [ ] 4. belt (conveyor belt, fan
        belt, etc.)
 [ ] 5. band of the spectrum
 [ ] 6. [figuratively] intimate
        bond to a person
 [ ] 7. [figuratively] dependence,
        social bond
 [ ] 8. [poetic] shackle

 2 selected
+-----------------+ +-----------------+
|      Cancel     | |      Next >     |
+-----------------+ +-----------------+


space Toggle  n Next  esc Cancel
```

```
======= Add - das Band (Bänder) ========
 2/3 German definitions
 (each: a de->de card)
 --------------------------------------
     das Band
 [ ] [1] dasjenige, was verbindet
         oder verknüpft
 [X] [2] zumeist aus einem
         bestimmten Gewebe/Stoff
         bestehendes längeres,
         schmales Stück, ...
         Plural »Bänder«:
         (heading, not pickable)
     der Band
 [ ] [1] (zumeist größeres)
         gebundenes Buch
     ...
 1 selected
+-----------------+ +-----------------+
|      < Back     | |      Next >     |
+-----------------+ +-----------------+


space Toggle  n Next  b Back
```

```
======= Add - das Band (Bänder) ========
 3/3 Confirm
 --------------------------------------
 Cards to create
  2 de->en + 2 en->de (senses 1, 3)
  1 de->de  [2] (das Band)
 Refused
  none
  (a verb could show: Stammformen -
  missing: Präteritum, auxiliary)
 Decks
 [ ] Haushalt
 [X] Lesen: Kafka
 [ ] Serie: Dark




+-----------------+ +-----------------+
|      < Back     | |     Create 5    |
+-----------------+ +-----------------+


space Toggle  c Create  b Back
```

Add word with a note (issue 026). `h` on the highlighted row opens the note
box; Enter stores the note, ticks the row and marks it `+ note`, and a row
that has cards refuses `h`. The footer is what the code's bindings give
(§7.14). The box is drawn at 40×12, keyboard up, without the dimmed picker
behind it:

```
======= Add - das Band (Bänder) ========
 1/3 English senses
 (each: de->en and en->de card)
 --------------------------------------
 [X] 1. tape, ribbon  + note
 [ ] 2. A ligament
 [X] 3. band or tie holding items
        together
 [ ] 4. belt (conveyor belt, fan
        belt, etc.)
 [ ] 5. band of the spectrum
 [ ] 6. [figuratively] intimate
        bond to a person  (has cards)
 [ ] 7. [figuratively] dependence,
        social bond
 [ ] 8. [poetic] shackle

 2 selected


+-----------------+ +-----------------+
|      Cancel     | |      Next >     |
+-----------------+ +-----------------+
n Next  h Note  b Back  esc Cancel
```

```
+- Note for this sense ---------------+
| [the ribbon, not the music group_  ]|
+-------------------------------------+
  Shown before you answer, both sides







esc Cancel
```

When the note contains the word, the line under the box changes (D31, D43).
Enter still keeps the note:

```
+- Note for this sense ---------------+
| [a Band, as in Haarband_           ]|
+-------------------------------------+
  Contains the word - Enter keeps it







esc Cancel
```

Study start:

```
================ Study =================

 Due now 12   New left 8 of 20

 > All cards        12 due   8 new
   Haushalt          3 due   0 new
   Lesen: Kafka      5 due   4 new
   Serie: Dark       4 due   4 new















enter Start  esc Back
```

Study, self-graded front and revealed. The Answer field takes the attempt
(§7.13):

```
======== Study - 12 due, 8 new =========

           German -> English


                das Band
                  noun

    Die Frau trug ein Band im Haar.
 Answer     [ ribbon_               ]










+-------------------------------------+
|             Show answer             |
+-------------------------------------+
esc End
```

```
======== Study - 12 due, 8 new =========

           German -> English


                das Band
                  noun

    Die Frau trug ein Band im Haar.
        ------------------------
              you: ribbon
              tape, ribbon
       The woman wore a ribbon in
               her hair.






+-------+ +-------+
|1 Again| | 2 Good|
+-------+ +-------+
esc End
```

German → English front with a note (issue 026). The note sits under the
part of speech and above the example, as on English → German, and stays on
screen after the reveal (D36):

```
======== Study - 12 due, 8 new =========

           German -> English


                das Band
                  noun
   (the ribbon, not the music group)

    Die Frau trug ein Band im Haar.
 Answer      [ ribbon_                ]









+-------------------------------------+
|             Show answer             |
+-------------------------------------+
esc End
```

English → German, checked (§7.14): the front with a note (issue 026), after
the check, and the retry:

```
======== Study - 11 due, 8 new =========

           English -> German

              tape, ribbon
                  noun
   (the ribbon, not the music group)

  The woman wore a ribbon in her hair.
 Art. + noun [ das Band_              ]
  ae/oe/ue/ss are accepted for ä/ö/ü/ß









+-------------------------------------+
|            Check (enter)            |
+-------------------------------------+
esc End
```

```
======== Study - 10 due, 8 new =========

           English -> German

              tape, ribbon
                  noun
   (the ribbon, not the music group)

  The woman wore a ribbon in her hair.

    RIGHT, no article - graded Hard
        ------------------------
               you: Band
                das Band
    Die Frau trug ein Band im Haar.





+-------------------------------------+
|            Next  (enter)            |
+-------------------------------------+
space Next  enter Next  esc End
```

```
======== Study - 11 due, 8 new =========

           English -> German

              tape, ribbon
                  noun
   (the ribbon, not the music group)

  The woman wore a ribbon in her hair.
 Art. + noun [ _                      ]
       Another noun. Try: B _ _ _









+-------------------------------------+
|            Check (enter)            |
+-------------------------------------+
esc End
```

The refusal (D19). `Leute` is plural-only and stored with gender `""`, so the
field reads `Word` and an article is refused without a grade. The message is
39 cells, so it wraps at 40 columns:

```
======== Study - 11 due, 8 new =========

           English -> German

                 people
                  noun

 Word        [ die Leute_             ]
   No article stored - type the word
                 alone










+-------------------------------------+
|            Check (enter)            |
+-------------------------------------+
esc End
```

German → German, after the check. The part of speech sits under the
definition (D37):

```
========= Study - 9 due, 8 new =========

            German -> German

      zumeist aus einem bestimmten
   Gewebe/Stoff bestehendes längeres,
  schmales, streifenartiges Stück, das
 verwendet wird als Schmuck/Zierde, zur
  Verstärkung, zum Zusammenhalten und
           dergleichen Zwecke
                  noun

       RIGHT, typo - graded Good
        ------------------------
             you: das Bnad
                das Band




+-------------------------------------+
|            Next  (enter)            |
+-------------------------------------+
space Next  enter Next  esc End
```

Phrase card, revealed:

```
========= Study - 9 due, 8 new =========

       Phrase: English -> German


        History repeats itself.
       (about recurring patterns)

        ------------------------
  you: Die Geschichte wiederholt sich.
      Geschichte wiederholt sich.









+-------+ +-------+
|1 Again| | 2 Good|
+-------+ +-------+
esc End
```

Self-graded, empty attempt:

```
======== Study - 11 due, 8 new =========

           German -> English


                das Band
                  noun

    Die Frau trug ein Band im Haar.

        No answer - graded Again
        ------------------------
            you: (no answer)
              tape, ribbon
       The woman wore a ribbon in
               her hair.




+-------------------------------------+
|            Next  (enter)            |
+-------------------------------------+
space Next  enter Next  esc End
```

Stammformen card for a separable verb, and feedback. The front carries no
separable badge (§7.12, decision 6); the card's `separable_prefix` drives the
feedback's main-clause note (§7.2):

```
========= Study - 7 due, 8 new =========

              Stammformen

      anrufen - to call, to phone

 er/sie/es  [ ruft an               ]
 Präteritum [ rief an               ]
 Perfekt    [ hat angerufen_        ]

 ae/oe/ue/ss are accepted for ä/ö/ü/ß












esc End
```

```
========= Study - 6 due, 8 new =========

              Stammformen

      anrufen - to call, to phone

 er/sie/es  ruft an          ok
 Präteritum rief             WRONG
            -> rief an
 Perfekt    hat angerufen    ok

          WRONG - graded Again
      trennbar: the prefix an goes
       to the end in main clauses

+-------------------------------------+
|            Next  (enter)            |
+-------------------------------------+





space Next  enter Next  esc End
```

Session summary:

```
=========== Session finished ===========



           15 cards reviewed
         12 answered correctly














+-------------------------------------+
|            Home  (enter)            |
+-------------------------------------+
enter Home
```

Phrases, and the Save modal:

```
=============== Phrases ================
 > repeats itself_
 --------------------------------------
 > Geschichte wiederholt sich.
     History repeats itself.
   <German sentence, wrapped
    over two lines when long>
     <English sentence>
   <German sentence>
     <English sentence>
   ...







 No good match? ^n writes your
 own pair in $EDITOR



enter Search/Save  ^n Own  esc Back
```

```
 +-------- Save phrase card ---------+
 | Geschichte wiederholt sich.       |
 | History repeats itself.           |
 | Decks: [ ] Haushalt               |
 |        [ ] Lesen: Kafka           |
 |        [ ] Serie: Dark            |
 | [ Cancel ]            [ Save ]    |
 +-----------------------------------+
```

Cards:

```
=========== Cards - 341 live ===========
 Filter: (/ to filter)
 Type   Front                Due
 --------------------------------------
 > de>en  das Band           10-21
   en>de  tape, ribbon       10-19
   de>de  zumeist aus ein... today
   art.   Band (Bänder)      today
   stamm  anrufen            new
   phrase History repeat...  susp.
   ...












e Edit  s Susp.  x Del  ? Keys
```

Decks:

```
================ Decks =================

 > Haushalt        12 items  30 cards
   Lesen: Kafka     8 items  21 cards
   Serie: Dark      6 items  15 cards


















n New  x Delete  esc Back
```

Info:

```
================= Info =================
 Harald 0.5.0
 lexicon schema 4
 learning.db revision 0001
 Paths
  lexicon  ~/.local/share/harald/
           lexicon.db
  learning ~/.local/share/harald/
           learning.db
 Sources
  Tatoeba          2026-10-17
    CC BY 2.0 FR
  Wiktionary (de)  2026-10-03
    CC BY-SA 4.0
  Wiktionary (en)  2026-10-03
    CC BY-SA 4.0
 Coverage, attribution  (scrolls)






esc Back
```

Check, the list (§8):

```
======= Check - 4 words flagged ========
 Lexicon built 2026-11-02, schema 4
 --------------------------------------
 > das Band  (n|Bänder)
     2 cards  changed
   fragen
     1 card   changed: Präteritum
   Leiter  (m|Leiter)
     3 cards  ambiguous: 2 entries
   Kiefer  (f|Kiefern)
     2 cards  disappeared

 Unlinked (kept, not re-flagged): 1










enter Open  esc Back  ? Keys
```

Check detail, changed. Accept shows the diff and resets the schedule by
default because the answer changed:

```
============ Check - fragen ============
 Stammformen  CHANGED

 Your copy        Upstream now
 fragt            fragt
*frug            *fragte
 hat gefragt      hat gefragt


 Accepting changes the answer:
 schedule resets to new  [r] keep
 Review history is kept.






+----------+ +----------+ +----------+
| a Relink | | b Accept | |  c Keep  |
+----------+ +----------+ +----------+


a/b/c Repair  esc Back  ? Keys
```

Check detail, ambiguous (relink):

```
====== Check - Leiter (m|Leiter) =======
 3 cards  AMBIGUOUS
 Your hint matches 2 entries now:

 > der Leiter  pl. Leiter
     leader, head (of a group)
   der Leiter  pl. Leiter
     conductor (of electricity)

 Relink: pick the entry; your cards
 keep their own copy. Then check
 again for changes.






+----------+ +----------+ +----------+
| a Relink | |   b -    | |  c Keep  |
+----------+ +----------+ +----------+


enter/a Relink  c Keep  esc Back
```

**Keyboard up, portrait, 40×12.** The `-short` rules of §12.4 apply: no
header, compact buttons.

Lookup:

```
 DE > band_
 --------------------------------------
 > Band         noun  3 entries
   binden       verb  form: band
   Bande        noun  ~1
   Bank         noun  ~1
   bang         adj   ~1
   ...



enter Open  ^t DE/EN  esc Back
```

Stammformen (separable):

```
 anrufen - to call
 er/sie/es  [ ruft an               ]
 Präteritum [ rief an               ]
 Perfekt    [ hat angerufen_        ]







esc End
```

Add word, steps 1 and 3:

```
 1/3 EN senses  2 sel. [Cancel][Next>]
 [X] 1. tape, ribbon
 [ ] 2. A ligament
 [X] 3. band or tie holding items
        together
 [ ] 4. belt (conveyor belt, fan
        belt, etc.)       (scrolls)




space Toggle  n Next  esc Cancel
```

```
 3/3 Confirm     [< Back][Create 5]
 2 de>en, 2 en>de; 1 de>de
 Refused: none
 Decks:
 [ ] Haushalt
 [X] Lesen: Kafka
 [ ] Serie: Dark          (scrolls)




space Toggle  c Create  b Back
```

Study, self-graded: front, revealed, and an empty attempt. These three are
renders of the card that the 40×12 pilot test studies (the Hund fixture),
measured on 2026-11-01, not illustrations, because here the row count is the
point. The front is a session's first card, which keeps its blank lines
(below):

```
           German -> English

                der Hund
                  noun

            Der Hund bellt.
 Answer      [ dog_                   ]



[             Show answer             ]
esc End
```

```
           German -> English
                der Hund
                  noun
            Der Hund bellt.
          --------------------
                you: dog
         dog (Canis familiaris)
             The dog barks.


[     1 Again     ] [      2 Good     ]
esc End
```

```
           German -> English
                der Hund
                  noun
            Der Hund bellt.
        No answer - graded Again
          --------------------
            you: (no answer)
         dog (Canis familiaris)
             The dog barks.

[            Next  (enter)            ]
space Next  enter Next  esc End
```

- **Row budget**, measured on 2026-11-01 with a headless pilot at 40×12 and
  40×30. Below 16 rows the header is hidden and the buttons are one row, so
  the body gets `rows − 2`: 10 rows at 40×12.
  - Under `-short` the card drops its blank lines (13fc268). The exception
    is a session's first card: its front is drawn before the screen has the
    `-short` class, so it keeps two blank lines until the next redraw (§16).
  - Hund, German → English: the first front takes 7 rows with the field (5
    on a later card), the revealed card 8, the empty attempt 9. Band's
    translation wraps to two lines, one row more.
- **What the tests show.** `test_study_reveal_grade_and_summary` runs the
  whole flow at 40×12 and checks each state's controls. `assert_inside`
  checks the 40-column width and, since 13fc268, that `#body` needs no
  scrolling (`max_scroll_y == 0`), so a pilot fails when a state overflows
  its size. The D42 measurement below reads `max_scroll_y` instead of
  asserting it.
- **From 16 rows** the header returns and the buttons grow to three rows,
  so the body gets `rows − 5`. At 16 and 17 rows that is 11 and 12, less
  than the 12 and 13 at 14 and 15. A render at 40×16 cuts off the empty
  attempt's last line; one at 40×15 fits it.
- **On the phone** the keyboard-up height is estimated at 18–22 rows, a
  body of 13–17, which fits all three states of this card. Issue 009 has
  still to measure it, and that matters more now that every self-graded
  card raises the keyboard.
- **The designed short layout** puts heading, word and part of speech on
  one row (`de->en      das Band (noun)`, as in §12.4's 80×12 frame). The
  code never merged them. Dropping the blank lines (13fc268) made the empty
  attempt fit without it; the merge stays the lever if issue 026's
  measurement asks for rows (D42).

English → German, checked, at 40×12 (§7.14): the front, after the check,
and the retry. They are drawn from the measured layout above, not rendered,
because the face isn't built yet. After the check the card takes 9 of the 10
rows; a note makes it 10:

```
           English -> German
         dog (Canis familiaris)
                  noun
             The dog barks.
 Art. + noun [ der Hund_              ]
  ae/oe/ue/ss are accepted for ä/ö/ü/ß




[            Check (enter)            ]
esc End
```

```
           English -> German
         dog (Canis familiaris)
                  noun
             The dog barks.
   RIGHT, wrong article - graded Hard
          --------------------
             you: die Hund
                der Hund
            Der Hund bellt.

[            Next  (enter)            ]
space Next  enter Next  esc End
```

```
           English -> German
         dog (Canis familiaris)
                  noun
             The dog barks.
 Art. + noun [ _                      ]
       Another noun. Try: H _ _ _




[            Check (enter)            ]
esc End
```

German → English after the reveal at 40×12, with a note (D42, P64). With the
fixture's one-row example the card takes 9 of the 10 rows:

```
           German -> English
                der Hund
                  noun
      (the animal, not the slang)
            Der Hund bellt.
          --------------------
                you: dog
         dog (Canis familiaris)
             The dog barks.

[     1 Again     ] [      2 Good     ]
esc End
```

By the same arithmetic a three-row example takes 13 rows with a note and 12
without, an overflow of 3 and 2. The note always adds exactly one row; the
total overflow comes mostly from the example, note or not. That is an
inference from the measured rows, not a render.

**The measurement** (issue 026; D42 decides by it, P64 is read off it).
`test_note_on_german_english_after_reveal_at_40x12` studies one German →
English card four times: with and without a note, at the fixture's short
example and at a three-row example written into the content, the way 012's
tests synthesise gappy entries. For each it reveals and records
`#body.max_scroll_y`, the overflow in rows, and the four numbers go into
issue 026. It asserts only that the note adds one row (with minus without
is 1 at each example length), so it stays green under either reading:
- if "about a row" means what the note adds, that is always 1, and the
  example stays;
- if it means the total overflow, a three-row example is worse than about a
  row, and the front's example is dropped under `-short` once revealed.

If the drop is adopted, it is one condition in `_show` (German → English,
`-short`, revealed: leave the example out of the front) with its own pilot
test; the back keeps the translation. Fronts are measured on a session's
second card, or after the first-card quirk is fixed, so that its two blank
lines don't count.

**Tests and benchmarks.**
- **The §12.4 test hook runs at four sizes:** 40×24, 40×12, 80×24 and 80×12.
  The key widgets must have non-empty regions inside the screen, and no
  `Static` content may overflow its width.
- **`cold.tui_start`** in the harness (§14.9) runs headless at 40×24, the
  phone's real shape. The desktop run also records 80×24.
- **The pilots as built** run at `SIZES`, which is 40×30, 40×12 and 100×30,
  rather than the four sizes above; issues 023–026 name the same three. The
  portrait frames here stay at 40×24, to compare with the rest of §12.8.

**Spec and doc wording that must change** (user-owned; this design doesn't
edit them). All done by 2026-11-04: the spec, AGENTS.md and the issues say
40 columns now. Kept as the record:
- **Spec line 36**, "Everything, TUI included, works at 80 columns minimum.
  That includes conjugation displays." → "works at 40 columns minimum
  (portrait phone); desktop and SSH use 80 or more. That includes
  conjugation displays."
- **Spec line 137**, "All lookup output, CLI and TUI, fits within 80
  columns." → "All lookup output, CLI and TUI, fits the terminal width down
  to 40 columns."
- **Spec line 257**, "Textual's startup time and rendering at 80 columns in
  Termux." → "… rendering at 40 columns (portrait) in Termux."
- **AGENTS.md line 8**, "Target terminals: 80 columns minimum, including
  phone SSH clients" → "Target terminals: 40 columns minimum (phone,
  portrait); 80 or more on desktop and SSH."
- **Issue 001 line 11, issue 002 line 10, issue 009 line 9** say "80
  columns". Change them to "down to 40 columns", and in 009, "in portrait".

---

### 12.9 Deviations found while implementing 009 (2026-10-25)

Where the code departs from the design above, and why. Reviewed by the user
as one batch.

- **Use cases take `Config`, not handles.** §11.2 has `cli` open `Lexicon`
  first and pass it in. The existing use cases (`LookUpGerman(config)`) open
  the lexicon inside `execute`, and the TUI follows them. The cost is one
  lexicon open per search and per "Also" row. The preflight in §12's intro is
  `QueryLexiconInfo(config)` rather than an opened handle.
- **`load_headword` is new.** `lexicon.lookup.load_headword(lex, lemma, pos)
  -> Option[Headword]`, with the use case `LoadHeadword(config)`; the
  eager-load options are shared with `lookup_de` as `_FULL_LOAD`. It serves
  the "Also" rows.
- **No match column.** The §12.3 and §12.8 lookup wireframes show `~1` and
  `3 entries` per result. `LookupResult` carries neither the fuzzy distance
  nor the entry count, so rows read `lemma  pos  [form: X]`. Adding the marker
  is a model change, deferred.
- **Tab order.** `tab` is not rebound, so Textual's default focus order
  applies; "tab or up from the first row returns to the Input" is not
  implemented.
- **Home** lists lookup (`l`), info (`i`) and quit (`q`) only. The due/new/
  cards line and the other entries arrive with `learning.db`.
- **Titles.** The app sets title `Lookup`, sub-title `Deutsch`, rather than
  the wireframes' single `Lookup - Deutsch` string.
- **Header** is hidden under the `-short` breakpoint (fewer than 16 rows);
  the footer is always compact. Breakpoints: width 60 for `-narrow`/`-wide`,
  height 16 for `-short`/`-normal`.
- **`tests/unit/test_layering.py`** allows `harald.tui` as a front-end.
- **Still unverified, by hand in Termux:** `$EDITOR` suspend and resume (no
  screen calls an editor and `harald.editor` does not exist yet), startup
  time, the row count with the keyboard up (§12.7 q4), and taps and swipes
  as clicks and scroll. Results go in `dev/issues/009-…md`.

---

## 13. Config (`harald/config.py`)

`$XDG_CONFIG_HOME/harald/config.toml` (default `~/.config/...`), read with
`tomllib`. Unknown keys are an error, to catch typos. Paths are expanded with
`~`.

| Key | Default | Used by |
|---|---|---|
| `lexicon` | `$XDG_DATA_HOME/harald/lexicon.db` | `build` writes it; lookup, the TUI, `info`, `check` and `prune` read it |
| `learning_db` | `$XDG_DATA_HOME/harald/learning.db` | the TUI and `check` write it; `backup` reads it |
| `sources_dir` | `$XDG_DATA_HOME/harald/sources` | `build --fetch` writes it, `build` reads it, `prune` empties it (§3.8) |
| `staging_dir` | `$XDG_CACHE_HOME/harald/staging` | `build`, on the same filesystem as `lexicon`; its lock also excludes `prune` |
| `build_min_entries` | 50000 | `build` |
| `build_workers` | `os.cpu_count() - 1`, minimum 1; `0` runs every job inline (§3.7) | `build` |
| `new_cards_per_day` | 20 (confirmed) | study |
| `day_starts_at` | 4 | study |

Every key applies on whichever device runs Harald; the last column used to
name a machine. There is no backup key: the folder is named on every
`backup --to PATH` (§10).

**Phone storage.** The defaults all sit in Termux's private home, which
gives SQLite reliable locking and fsync and keeps `staging_dir` and
`lexicon` on one filesystem (§3.5 step 3). Other Android apps can't see that
home. So the one path likely to be in shared storage (`~/storage/shared/...`,
after `termux-setup-storage`) is a backup's PATH, when a sync or cloud app
is meant to pick the copy up. Issue 022's Termux check covers a backup there
(§10).

---

## 14. Decisions by category

### 14.1 State and data lifecycle

| Unit | Boundary | Why |
|---|---|---|
| Build | Staging file plus per-worker shard files, then one `os.replace`. All or nothing; the old file survives any failure, including a failed or killed worker | Spec: interrupted builds leave the previous file intact; a partial file is never published |
| No-op rebuild | Fingerprint fast path, then byte compare | Spec: identical inputs leave the file untouched (same mtime and hash) |
| Fetch, per file | `.part` file, then replace data, then replace sidecar | The previous download survives a failed fetch. A crash between the two replaces leaves a sha mismatch, which the build detects and turns into `unknown` |
| Grade | One transaction: card update plus review insert | Spec: a kill loses at most the card on screen |
| Checked meaning answer (§7.14) | One transaction: read the card and its previous answer, check, then at most one review plus the card update. A refusal or a retry's first try writes nothing; the first try lives on the screen and is joined into the final answer (`first \| second`) | Spec: a kill loses at most the card on screen, and a retry is the card on screen. One row per answer keeps FSRS, the summary and a future optimiser honest |
| Change 3's schema edit | `CARD_TYPES` and 0001's CHECK edited together; the dev `learning.db` deleted and recreated | D9, D13: no phone data exists, and dev data is disposable |
| Add word | One transaction: word upsert, cards, deck memberships | Half a word's cards would leave orphan siblings and break dedupe |
| Save or write a phrase | One transaction: phrase plus card | Same reasoning |
| Edit, suspend, delete | One statement each | Nothing to compose |
| Backup (`backup --to PATH`) | `VACUUM INTO` a `.partial` in PATH, fsync, rename to `learning-<stamp>.db`, fsync PATH; the partial is deleted on failure. Never overwrites, never prunes | A consistent snapshot; only complete copies carry the final name, so whatever watches PATH sees whole files only (§10) |
| Prune | One file at a time, under the build lock; the first failure stops it and says how many were deleted | Each file goes whole, a rerun finishes the rest, and a build never reads a half-pruned folder (§3.8) |
| learning.db migration | Pre-migration backup (`VACUUM INTO`), then Alembic with one transaction per revision | The user's only copy of their data. A failed revision leaves the database at the last good revision, with the backup beside it |
| Build command (`BuildLexicon`, §11.2) | The build's own boundary (first row), then a read-only open for the info report | The report is not part of the publish. If reading it failed, the new file would stay published and the `Err` would say why it couldn't be read |

The use-case layer and click add no state of their own: no file, table or
transaction boundary.

**Auditable and replayable.** The review log is append-only, and every row
carries `state_before`, `state_after`, the scope and the timing. It holds
everything `fsrs.Scheduler.reschedule_card` or a future optimiser needs.
Every `learning.db` write, grades and `check` repairs included, also leaves
one `OperationGroup` with its operations' old values (§7.8). That is enough
to undo it later, although v1 delivers no undo (spec), so no row is ever
updated or deleted.

The meaning check adds no verdict column. A checked review's verdict can be
recomputed from its `answer`, the card's content and the lexicon, and D12's
escalation from the previous review in the same log. So replaying
`check_meaning` over the log in order reproduces each grade, given the same
lexicon, and the audit records which lexicon it used (§7.14).

**Reversible.** Suspend is reversible. Delete is a soft delete, but v1 offers
no undelete (not requested). Card edits overwrite content without keeping
history, since the review log is what must be kept.

`lexicon.db` is disposable and rebuilt from sources. `learning.db` is the only
irreplaceable state. Its only copies off the device are the backups the user
writes (§10).

### 14.2 Error propagation

The user has chosen a monadic `Result` model, the one kohle uses. It replaces
the per-function union return types an earlier draft of this design had.

**`Result[T, E]` lives in `harald/core/result.py`** (confirmed by the user),
the same path as kohle's `kohle/core/result.py`, so it can lift into the shared package (§7.7).
It has kohle's shape:
- a frozen dataclass built with `Result.ok(value)` / `Result.err(error)`;
- `is_ok` / `is_err`;
- `unwrap()` / `unwrap_err()`, which raise `RuntimeError` when misused. That
  is a bug, never control flow;
- `map`, `map_err`, `and_then`, `unwrap_or`.

One difference: `E` is a `TypeVar` bound to `Exception`. kohle's `is_ok`
means "no error stored", so an `Err(None)` would read as `Ok`. Bounding `E`
makes that unrepresentable to mypy.

**Error types are `Exception` subclasses used as values, never raised.** Each
carries the fields its message needs, and its `__str__` is the user-facing
message, as with kohle's domain errors. There is one `errors.py` per package,
with a family base class only where some caller handles the whole family:

| Module | Family | Members |
|---|---|---|
| `harald/config.py` | `ConfigError(path, detail)` | – |
| `lexicon/errors.py` | `LexiconError` | `LexiconMissing(path)`, `SchemaMismatch(found, expected, harald_version)`, `NotALexicon(path, detail)` |
| `infrastructure/infra_errors.py` (kohle's) | `InfrastructureError` | `UniqueViolation(constraint)`; plus `check_if_unique_constraint_failed(err, column)` |
| `learning/errors.py` | `LearningDbError` | `LearningDbTooNew(found, head)`, `NotALearningDb(path)`, `MigrationFailed(stage, detail)`, `StorageError(detail)`, `DeckNameTaken(name)` |
| `build/errors.py` | `BuildError` | `BuildLocked(lock)`, `SourceMissing(file)`, `SourceUnreadable(file, detail)`, `StagingNotSameFilesystem(staging, target)`, `FetchFailed(file, detail)`, `TaskFailed(task, detail)`, `TooFewEntries(found, minimum)`, `BuildFailed(stage, detail)`, `PruneFailed(file, detail, deleted)` |
| `harald/editor.py` | – | `EditorFailed(command, detail)`, `InvalidInput(message)` |
| `learning/errors.py` | `BackupError`, a family of its own: the CLI maps it to exit codes as one (§10) | `NoLearningDb(path)`, `BackupFolderMissing(folder)`, `NotAFolder(folder)`, `BackupExists(target)`, `BackupFailed(target, detail)` |

**Every operation with a real failure mode returns a `Result`:**

| Function | Returns |
|---|---|
| `load_config` | `Result[Config, ConfigError]` |
| `open_lexicon` | `Result[Lexicon, LexiconError]` |
| `open_learning_db` | `Result[LearningDb, LearningDbError]` (§7.6) |
| `fetch_all` | `Result[FetchReport, FetchFailed]` |
| `build` | `Result[BuildReport, BuildError]` |
| `BuildLexicon.execute` (use case, §11.2) | `Result[BuildDone, BuildError \| LexiconError]` |
| each build job, inside its worker (§3.7) | `Result[JobOutput, TaskFailed]` |
| every `learning.db` use case (`CreateWordCards`, `SavePhrase`, `Grade`, `NextCard`, `SessionSummary`, `EditCard`, `SetSuspended`, `DeleteCard`, deck use cases) | `Result[…, LearningDbError]` through `UnitOfWork._run` → `DbTransaction.execute` (§7.7) |
| `AnswerMeaning` (§7.14) | `Result[MeaningCheck, LearningDbError \| LexiconError]`: the lexicon open, then the `learning.db` transaction |
| `DbTransactionContext.run(op)`, inside services | `Result[T, InfrastructureError]`, mapped to `LearningDbError` by the service with `map_err` |
| `edit_fields` | `Result[Option[dict[str, str]], EditorFailed]`. `Option.none()` means the user cancelled, an outcome rather than an error (§14.10) |
| validators passed to `edit_fields` | `Result[T, InvalidInput]` |
| `back_up`, and `BackUp.execute` (§10) | `Result[Path, BackupError]` |
| `prune_sources`; `PruneSources.plan` and `.execute` (§3.8) | `Result[int, BuildError]`; `Result[list[Prunable], LexiconError]` and `Result[int, BuildError \| LexiconError]` |

**Functions and use cases with no failure mode return plain values:**
- `lookup_de`, `lookup_en`, `search_phrases`, `load_headword`,
  `known_words`;
- `execute` on the lexicon use cases (`LookUpGerman`, `QueryLexiconInfo`,
  and later `LookUpEnglish`, `LoadHeadword` and `FindPhrases`), which
  return what their services return;
- `render_*`, `answer_matches`, `check_*`;
- `PlanWordCards.execute`, whose refusals are data inside `CardPlan`;
- the importer's per-record mapping, where bad lines are counted and
  unmapped tag sets recorded (data quality is data).

Wrapping an infallible function in `Result` is exactly the unnecessary
abstraction the global rule forbids.

**Where arbitrary failure becomes `Err`.** These six seams are the only
broad catches. Each catches `Exception`, never `BaseException`, because each
holds partial state that must be rolled back or deleted before reporting:

| Seam | Partial state it protects |
|---|---|
| `infrastructure/uow.py` `DbTransaction.execute`, kohle's: commit on `Ok`; roll back on `Err` or on any exception (→ `Err(e)`); close the session | half a grade; half a word's cards |
| `infrastructure/transaction_context.py` `DbTransactionContext.run`, kohle's: `IntegrityError` → `UniqueViolation`, any other exception → `InfrastructureError` | a flush that failed mid-use-case; the use case gets an `Err` and `execute` rolls back |
| `learning/migrate.py`, the upgrade step | a half-applied revision (also rolled back by its own transaction) |
| `build/fetch.py`, the per-file download | a `.part` file; the previous copy must survive |
| `build/graph.py` `run_job`, inside each worker | the job's shard file. It also turns any worker exception into `Err(TaskFailed(task, detail))`, a picklable value, instead of relying on an exception crossing the process boundary |
| `build/run.py` `build`, the orchestrator | staging and shard files, plus the worker processes. Also converts `BrokenProcessPool` (a worker killed by the OOM killer, say) into `Err` |

Everywhere else, exceptions are caught by explicit type where they are
expected, or not caught at all:
- `sqlalchemy.exc.DatabaseError` in `open_lexicon`;
- `tomllib.TOMLDecodeError` and `OSError` in `load_config`;
- `FileNotFoundError` for the editor binary;
- `sqlalchemy.exc.SQLAlchemyError` and `OSError` in `back_up`, and
  `OSError` per file in `prune_sources`;
- `json.JSONDecodeError` per importer line;
- `sqlalchemy.exc.IntegrityError`, inside `DbTransactionContext.run`, which
  becomes `UniqueViolation` and then, in the service, `DeckNameTaken`.

Harald's code never catches `KeyboardInterrupt`. Cleanup runs in
`finally`. click then turns the interrupt into `Abort`, and `cli.main`
maps that to exit 130 (§11.1).

This reverses one earlier decision: runtime failures in `learning.db` writes are
no longer left to crash. They pass through `DbTransaction.execute`, come back
as an `Err`, and the TUI shows them while the session continues.

**AGENTS.md Overrides entry** for the user to add (this design doesn't edit
AGENTS.md):

> Broad exception catching at failure seams:
> `harald.infrastructure.uow.DbTransaction.execute` and
> `harald.infrastructure.transaction_context.DbTransactionContext.run` (the
> same two functions as kohle's Override), the upgrade step in
> `harald.learning.migrate`, the per-file download in
> `harald.build.fetch`, `harald.build.graph.run_job` and
> `harald.build.run.build` catch `Exception` rather than explicit types. This
> replaces the python-developer rule to catch explicit types. These are the
> seams where arbitrary failure is converted into an `Err` and partial state
> is rolled back or deleted: an open transaction, a half-applied migration, a
> `.part` download, staging and shard files, worker processes. An
> unanticipated exception escaping there would leave exactly the partial
> state the design exists to prevent. Ruff reports these as `BLE001`; they are
> deliberate. `BaseException` is never caught. Anywhere else, catch explicit
> types.

**How results compose, and where representation changes:**
- **Services map infrastructure errors** into Harald's families, as kohle's
  do: `ctx.run(op).map_err(lambda err: DeckNameTaken(name) if
  check_if_unique_constraint_failed(err, "deck.name") else
  StorageError(str(err)))`.
- **Within a layer**, short pipelines use `and_then` and `map`, for example
  `load_config(path).and_then(lambda c: open_lexicon(c.lexicon))`.
  Flows of three or more steps use early returns
  (`if r.is_err: return Result.err(r.unwrap_err())`), which read better than
  nested lambdas.
- **No `?`-style helper.** kohle's `resultify`/`q` raise an internal `Panic`
  exception to get early returns, which brings exceptions back as control
  flow to save one line per step.
- **At a seam**, `map_err` converts a lower-level failure into the caller's
  family when the caller's message must differ. Examples: `migrate.py` maps
  whatever Alembic raised, caught at the seam, into
  `MigrationFailed("upgrade", …)`; the orchestrator wraps a `TaskFailed` in
  `BuildFailed(stage=task, …)` so the message names the stage.
- **The meaning check's seams** (§7.14). `AnswerMeaning` returns a
  `LexiconError` when the lexicon won't open, before anything is read, and a
  `LearningDbError` from the transaction: a union, as `BuildLexicon`
  returns one. `learning/` never sees a `LexiconError`, because it gets the
  `known` callable. A query failing on an opened lexicon is not expected
  (the file is immutable and version-checked) and gets no handling of its
  own; if it happens, it surfaces through `DbTransaction.execute`'s seam as
  an `Err`, and nothing is written. The refusal and the retry are
  `MeaningCheck` values, not errors.
- **Use cases pass their services' errors through unchanged.**
  - They add no error family and no broad catch. The six seams stay six,
    and AGENTS.md's Override is unchanged.
  - A use case that composes two services returns the union of their
    families, as `BuildLexicon` does with `BuildError | LexiconError`.
    `exit_code` already matches on each class.
- **Absence is not failure.** A value that may be missing is an
  `Option[T]` at a public return. It sits inside a `Result` when the call
  can also fail, as in `Result[Option[StudyCard], LearningDbError]`.
  Success-or-failure with no value is `Result[None, E]`, never `Option[E]`
  (§14.10).
- **Source format to Harald records** happens only in `build/`.
- **SQL rows to model dataclasses** happens in `lexicon/` and `learning/`.
  Front-ends never see SQL, a `Session` or a `Row`. `lexicon/` returns
  dataclasses; `learning/` services, and the `learning.db` use cases that
  pass their results on (§11.2), return kohle-style mapped objects, which
  stay usable after the session closes (`expire_on_commit=False`).
- **`Result` to messages and exit codes** happens in `cli.py`, and
  click's usage errors and `Abort` are mapped in its `main` (§11.1).
  **`Result` to notifications** happens in `tui/`.

**How the CLI and TUI consume results.** Front-ends check `is_err`, and match
on the error's class only where cases are handled differently. `str(err)` is
always the message.

```python
res = open_lexicon(cfg.lexicon)
if res.is_err:
    return fail(res.unwrap_err())  # str(err) to stderr; returns exit_code(err)
dic = res.unwrap()


def exit_code(err: Exception) -> int:
    match err:
        case BackupFailed():
            return 1  # a copy was attempted (§10)
        case ConfigError() | LexiconError() | LearningDbTooNew() | NotALearningDb() | BackupError():
            return 2  # refusal
        case _:
            return 1  # the operation failed
```

- **TUI writes.** A handler such as `grade` calls `self.notify(str(err),
  severity="error")` on `Err` and keeps the card on screen, since the grade
  was rolled back. On `Ok` it advances.
- **Specific reactions.** Screens match on an error class only where the
  reaction differs: `DeckNameTaken` keeps the New-deck modal open with the
  message.
- **Study and the lexicon.** An `Err` from Study's preflight shows the
  message and returns to Home (§7.14). An `Err` from `AnswerMeaning` during
  the session shows a toast and leaves the card, the typed text and any
  retry as they were.
- **Startup errors never reach Textual.** `cli` opens config, lexicon and
  `learning.db` first.

### 14.3 Concurrency and ownership

- **Build** (on the device that runs Harald, the phone included): one main
  process plus a `ProcessPoolExecutor` of
  `build_workers` processes, using the forkserver start method (§3.7).
  - The main process owns the staging file's only write connection, the
    scheduler, and the reader threads (decompress and block scan per gzip
    source), which share nothing but bounded queues.
  - Each worker owns its shard file exclusively. The writer attaches a shard
    only after every job writing to it in that phase has finished, and
    detaches it after merging.
  - `flock` on `staging_dir/.lock` excludes a concurrent build, and a
    concurrent `prune` (§3.8).
  - Determinism rests on the id rules and `VACUUM INTO` (§3.5), not on a
    single thread.
- **TUI**: single-threaded, with **no worker threads in v1**. Textual's event
  loop calls synchronous functions. `learning.db` writes take milliseconds.
  Lookups run on Enter and measured 0.2–15 ms for candidate generation plus
  at most 52 ms of rerank on the desktop; the ORM adds about 4–5 ms once
  its statements are cached (§0). Engines are used, and sessions created,
  only on Textual's thread, and pysqlite keeps its default
  `check_same_thread`. If issue 009's measurements show lookups stalling the
  UI, the fix is a Textual `@work(thread=True, exclusive=True)` worker that
  opens **its own** session from the shared session factory, never a shared
  session.
- **Ownership**:
  - `HaraldApp` owns, for its lifetime, the one `Lexicon` (a read-only
    engine and a session factory; each `lexicon/` call opens and closes
    its own short session) and the one `LearningDb` (an engine and a session
    factory).
    Screens borrow them through `self.app`. Each use case gets a fresh
    `Session`, which `DbTransaction.execute` closes, as in kohle. No session
    outlives an action.
  - fsrs `Scheduler` objects are per process and immutable after
    construction.
  - Model dataclasses are frozen.
  - No module-level mutable state.
  - Use cases are objects built for one action.
    - A `UnitOfWork` lives for one `execute` and owns its session (kohle's
      single-shot shape).
    - A plain use case holds only the handles its constructor was given.
      Those handles belong to the front-end that opened them.
    - No front-end keeps a use case between actions, so nothing mutable
      outlives a call.
    - click's `Context` lives for one invocation.
- **Change 3** (§7.14) adds no thread. The study screen owns the retry's
  first answer, and Add word owns the notes until Create. The lexicon is
  opened per check and per Study start, like the lookups (§12.9), so no
  session is shared, and a lexicon a rebuild replaced between two answers is
  simply the one the next check opens.
- **Across processes on one device** (Termux sessions side by side):
  - `harald backup --to PATH` alongside the TUI: a separate reader. WAL
    gives it a snapshot while the TUI writes, checked with a write
    transaction open (§10), and `busy_timeout` covers WAL recovery. A grade
    committed during the copy lands in the next backup.
  - A second TUI: WAL plus `busy_timeout` serialise the writes. Two TUIs
    studying at once is not prevented, and SQLite keeps it safe; it just
    isn't a supported workflow.
  - `harald build` alongside the TUI: it writes only staging and shard
    files and publishes by rename, so open readers keep the old inode, and
    the TUI's next lexicon open reads the new file (§3.5).
  - `harald prune` and `harald build` exclude each other through the build
    lock. Prune touches only `sources_dir`, which nothing else has open.
  - Two backups into one folder at once are not guarded beyond the pid in
    the partial name. Within one second, the later rename can replace the
    earlier copy, a snapshot of the same moment. One run's leftover cleanup
    may delete the other's partial, which then fails at its rename and
    publishes nothing.
  - `harald lookup` in another shell only opens `lexicon.db` immutable.
- **Across devices: nothing.** Each device that runs Harald owns its own
  `lexicon.db`, whose only writer is its build, and its own `learning.db`,
  whose only writer is Harald. Nothing syncs between devices, and the spec
  rules out studying on more than one. A backup is a copy the user carries
  off themselves.

### 14.4 Reuse

The project is fresh. Only the uv scaffold exists (`pyproject.toml`,
`.python-version`, and `main.py`, which is deleted). So reuse means using what
already exists outside the project instead of rebuilding it, and factoring
shared pieces once inside it.

**Used instead of rebuilt:**
- wiktextract output, instead of a parser (spec);
- `fsrs`, instead of scheduling maths;
- Textual and Rich, instead of a UI layer;
- SQLite FTS5 and its porter tokenizer, instead of a search engine;
- `VACUUM INTO`, instead of a backup routine;
- stdlib `urllib`, `tomllib` and `fcntl`;
- click for the CLI (§11.1).

**Factored once, used twice or more:**
- `fold()`: build keys, lookup, phrase tokens;
- `fuzzy_deletes()` and `osa_within()`: German and English keys, build and
  runtime;
- `de_lemma_tokens(text, lemma_of)`: Tatoeba indexing at build time and
  queries at runtime. One function, so they cannot drift apart; only the
  key → lemma lookup is passed in, because the build reads through `sqlite3`
  and the runtime through the ORM;
- the `form_index` data, reused for phrase lemmatisation (the brief's
  suggestion), instead of adding a stemmer;
- `render.*`: CLI and TUI;
- `edit_fields()`: phrase entry and card editing;
- `answer_matches()`: Stammformen now, per-(tense, person) cards later;
- the deleted-card global criteria: every listing.

**Taken from kohle (the user's other Python project):**
- `Result[T, E]` with the same API, at the same path (`harald/core/result.py`);
- `Option[T]` with the same API, at the same path (`harald/core/option.py`),
  typed and with a picklable representation (§14.10);
- kohle's whole database infrastructure for `learning.db`, with the same names
  and shapes in mirrored modules: the PRAGMA connect hook and sessionmaker
  settings (as a factory), `DbTransactionContext.run`, `DbTransaction.execute`
  / `UnitOfWork`, `InfrastructureError` / `UniqueViolation`, declarative
  models feeding Alembic's `target_metadata`, the audit trail
  (`Operation` / `OperationGroup`, `crud_*`, `record_transaction_step`), and
  the same broad-catch Override. What's shared and what diverges is in §7.7;
- Alembic for the user's database, and a migration round-trip test modelled
  on kohle's `test_migration_downgrade.py`. Two deliberate differences: the
  script directory ships inside the package, because Harald runs installed on
  a phone rather than from a checkout; and Harald migrates programmatically at
  startup instead of by a manual `alembic upgrade`.
- its layering, front-ends → `use_cases/` → services (§11.2), and its CLI
  library, click. kohle's idioms come with it: `click.group`, `pass_obj`,
  and opening the database in the command rather than the group callback.
  One difference: Harald's commands return exit codes instead of raising
  `ClickException`, because they need 2 and 130 (§14.8).

**Reusable by the next comparable work:**
- The read → parse job → shard → merge pattern in `build/` (§3.7). A new
  source is one reader, one parse job and one merge node.
- The content dataclass, checker and `CARD_SCOPE` entry pattern. That is how
  issue 013's conjugation card slots in.
- One use-case module per area (§11.2). A new command is a click function
  plus a use case in its area's module, and the TUI screen for the same
  action calls the same use case.

**Backup and prune reuse** rather than rebuild:
- prune uses the fetch's own names (`SOURCE_FILES`, `sidecar_path`,
  `part_path`), the build's `build_lock`, and `QueryLexiconInfo` as its
  test that the lexicon works (§3.8);
- backup uses `make_engine`, the pre-migration backup's `VACUUM INTO` on an
  AUTOCOMMIT connection (§7.6), the partial-then-rename publish of the
  build and the fetch (§3.5, §3.6), and the build's cleanup of its own
  leftovers, limited to Harald's own names as prune's deletes are (§10);
- the two `VACUUM INTO` calls, pre-migration and backup, are not factored
  into a helper. They share one statement on an AUTOCOMMIT connection,
  while what surrounds it differs: a fixed name with a stale file deleted
  first, against a pid-named partial, an fsync and a rename that never
  overwrites. A third caller would justify lifting it.

**Change 3 reuses** rather than rebuilds (§7.14): `fold`, `answer_matches`'
normalisation (as `normalise_answer`), `osa_within` with its early exit, the
`search_key` / `key_headword` index, `ARTICLES`, `_answer_checked`,
`grade_card`, `Option`, the field rows, the digraph row (for the cue and the
refusal), the feedback-then-Next path, the 300 ms guard, `PickEntryScreen`'s
modal pattern for the note box, `_show`'s `(has cards)` suffix for
`+ note`, `QueryLexiconInfo` as the Study preflight, and §4.3's
caller-supplied lookup (`lemma_of`) as the shape of `known`. It factors out
`known_words` and `normalise_answer`, which the audit script reuses, and
the `MeaningCheck` values, which the TUI and the audit both read.

### 14.5 Extension points

| Point | Contract | Intended client |
|---|---|---|
| `lexicon.db` schema + `SCHEMA_VERSION` (+ `fold`, `fuzzy_deletes`, `de_lemma_tokens` as specified here) | plain tables plus standard FTS5; the version must match exactly | the Rust rewrite, which will read the same file |
| `learning.db` schema + Alembic revisions (`HEAD` constant) | forward-only at runtime; each revision has a tested `downgrade()` | later Harald versions; the Rust rewrite (reads `alembic_version`); open question 1's export, if accepted |
| `fsrs_params` table + `CARD_SCOPE` | an absent row means defaults | the FSRS optimiser (a non-goal for v1) |
| `card_type` + content dataclass + checker | add a type: a dataclass, a checker, a scope entry, a study widget (CHECK already lists `conjugation`) | issue 013 |
| `build/` graph nodes | a parse job writes stage tables keyed by `(stream, seq, local_id)`; a merge node assigns final ids by rule | a future source |
| `harald.use_cases` (§11.2) | front-ends call only these. Their signatures and returned dataclasses stay put when a service changes underneath them (a Core fallback, §14.9, or a Rust hot path) | the CLI, the TUI (009), new commands |

**Deliberately none**: no plugin system, no Scheduler interface, no Renderer
interface, no repository or ORM layer. The global "no unnecessary
abstractions" rule applies, and the spec explicitly rejects the first three.

**Change 3 adds none.** The grading rules are rows of one function, and the
next rule is another row, not a plug-in. If the audit finds more than 5%
failed wrongly (D26), a way to claim a right answer is reconsidered; the
brief's Round 5 holds the design to start from (one grade, written when the
learner leaves the feedback screen). Nothing is prepared for it now.

**Backup and prune add none.** A backup is a `learning.db` file, so its only
contract is that file's schema row above; open question 1's export, if
accepted, would be a command of its own. Prune's contract is the fetch's
file names.

### 14.6 Build vs. buy

| Component | Decision | Evaluated | Why |
|---|---|---|---|
| Wiktionary data | **buy**: kaikki wiktextract dumps | own Wikitext parser | spec; parsing was only ever the price of the data |
| Scheduling | **buy**: `fsrs` 6.3 | – | spec; pure Python |
| TUI | **buy**: Textual 8 | – | spec; `suspend()` exists |
| CLI parsing | **buy**: click 8.3 (revised 2026-10-20; was stdlib argparse) | argparse, typer | the user's choice, matching kohle (confirmed 2026-10-24). Measured (§0): about 10 ms on top of what `lookup` already imports, inside noise; a pure-Python wheel. It gives declared options with help, `envvar=` for `HARALD_CONFIG`, and nested groups for `check accept\|keep\|relink` (§8.4). typer is a layer over click that adds annotation introspection at startup and nothing Harald needs |
| Rendering | **buy**: Rich (already a Textual dependency) | hand-formatted print | one width-adaptive rendering for both front-ends, from 40 columns up, with Rich doing the wrapping |
| Fuzzy candidates | **build**: prefix-7 symmetric-delete table | FTS5 trigram, trigram table, full delete-1, rapidfuzz in memory | measured (§0): trigram 45–1,553 ms; full delete-1 313 MB; in memory 790 ms load. Prefix-7: 130 MB, ≤15 ms, and catches tail typos |
| Fuzzy distance | **build**: ~30-line banded OSA | rapidfuzz | rapidfuzz has no Termux-installable wheel, so it would need a C++ build on the phone; pure-Python OSA measured at ≤52 ms worst case |
| Slip distance in the meaning check | **reuse**: `osa_within` | rapidfuzz | as above; and it is the edit model lookup already uses, transpositions included |
| Known-word guard | **reuse**: the lexicon's `search_key`, one exact query | pyspellchecker (pure Python, frequency word lists); hunspell, through pyhunspell (compiled) or spylls (pure Python) | a second word list would disagree with the lexicon the cards come from, on forms, proper nouns and capitalisation. pyhunspell has no Termux wheel, and spylls would still need a German dictionary shipped to the phone. The lexicon already holds 1.2M German keys, lemmas and forms |
| Note entry | **buy**: Textual `ModalScreen` with `Input(max_length=36)` | an inline row in the `SelectionList`; the `$EDITOR` template | the modal leaves the list alone and raises the keyboard for the note only (D28); `$EDITOR` is the edit path of issue 017 |
| Audit | **build**: a stdlib `sqlite3` script in `dev/audit/` | Datasette; a notebook | read-only and one-off, run by hand on a backup copy; no new dependency |
| Phrase search | **buy**: SQLite FTS5 (porter for English) | Whoosh, tantivy-py | FTS5 is present on both machines (Termux libsqlite has `--enable-fts5`); no dependency; whoosh is unmaintained; tantivy is compiled |
| German phrase normalisation | **build**: lemmatise via the form index | snowballstemmer (pure), PyStemmer (C) | stemming can't relate `lief` to `laufen`; the form index already exists |
| Downloads | **buy**: stdlib urllib | requests, httpx | GET with conditional headers and streaming is all it needs |
| Config and paths | **build**: XDG, about 10 lines, with tomllib | platformdirs | platformdirs detects Android under Termux and returns app-private paths instead of `~/.local/share` |
| Atomic writes | **build**: `os.replace` + fsync | atomicwrites | a few lines; the library is archived |
| Editor loop | **build** | `click.edit` | needs a validation-reopen loop, cancel on byte-identical text, and to run inside `App.suspend()`. `click.edit` also runs the editor through a shell and reports failure as a `ClickException`, which is CLI vocabulary inside the TUI (§0). "Would pull in click" no longer applies after §11.1 |
| Migrations (`learning.db`) | **buy**: Alembic | a hand-rolled script list with `PRAGMA user_version` (this design's earlier draft); yoyo | the user's choice, matching kohle. `batch_alter_table` performs SQLite's table rebuild for CHECK and column changes, and downgrades are testable. Installs as pure Python on Termux with SQLAlchemy ≥ 2.1 (§0) |
| `learning.db` access | **buy**: SQLAlchemy 2.1 ORM, through kohle's infrastructure (§7.7) | stdlib `sqlite3` with hand-written SQL (this design's earlier draft) | the user's decision: Harald and kohle will converge on one shared db package, so `learning.db` must use kohle's stack now. Costs +241 ms on TUI start (desktop) |
| `lexicon.db` access | **buy**: SQLAlchemy ORM with declarative read-only models (same style as `learning.db`), Core as the measured fallback | stdlib `sqlite3` (this design's previous revision); SQLAlchemy Core only | the user's decision: one data-access style, readable in review. The startup cost (cold lookup-shaped flow 205 ms with `sqlite3` against 827 ms with the ORM, slower machine state) is accepted under the §14.9 budgets |
| Audit trail | **buy**: kohle's (`Operation` / `OperationGroup`, `crud_*`), with Harald filling `state` / `field` through a `before_flush` hook | a custom undo log; SQLAlchemy-Continuum (versioned tables) | the user wants kohle's mechanism for later rollbacks and undo. Continuum would add shadow tables and a dependency for one feature v1 doesn't deliver |
| Benchmarking | **build**: `dev/bench/bench.py` with committed budgets and baselines | pytest-benchmark, asv | needs cold-process wall times, phone runs without a test runner, machine-state normalisation, and budget gates per metric. A ~200-line script against committed JSON does that; asv's web reports and pytest-benchmark's in-process focus don't fit cold-start measurement |
| Error model and `Option` | **build**: `harald/core/result.py` and `harald/core/option.py` (2026-10-24), each a small port of kohle's | `result` (rustedpy; last release June 2024), `returns` (dry-python; maintained, with `Maybe`, but a family of containers plus a mypy plugin) | the user's choice of kohle's model; the same API across the user's projects; no extra dependency on the phone. `option.py` differs from kohle's only in typing and its picklable representation (§14.10) |
| Parallel build | **buy**: stdlib `concurrent.futures.ProcessPoolExecutor` (forkserver) plus SQLite `ATTACH` | `multiprocessing.Pool.imap`; joblib, Dask, Ray | needs a bounded in-flight window, offset-based ordering and cancellation on the first failure, and the stdlib executor offers `cancel_futures`. `Pool.imap` consumes its input eagerly, which means unbounded memory on a 25 GB stream. The others are heavy dependencies for one build command, and would have to install on Termux too |
| JSON speed | stdlib `json` | orjson | measured: the English parse is 29 s inline and 16 s with workers, while the critical path is reading the gzip stream (45 s). A faster parser would not shorten the build |
| Backup | **build**: SQLite's `VACUUM INTO`, an fsync and a rename (§10) | copying the file (`shutil.copy`); SQLite's online backup API (`sqlite3.Connection.backup`); Litestream | a file copy misses committed pages still in the `-wal` and can tear while the TUI writes. The backup API needs a target connection with the same partial-then-rename around it, and copies free pages too; `VACUUM INTO` is one statement, already used for the pre-migration backup, and gives one compact file. Litestream replicates continuously, an automatic copy the spec rules out, and is a Go binary |
| Prune | **build**: about 50 lines in `build/prune.py` | `rm` by hand | the command knows the exact names the fetch writes, refuses without a working lexicon, and takes the build lock |

### 14.7 Abstractions introduced, each with its forcing problem

1. **`lexicon/schema.py` as the shared contract.** The importer and runtime
   must agree on DDL and interpretation, and the spec demands a version
   refusal.
2. **`build/records.py` dataclasses.** "The importer is the only module that
   knows where the data came from": parse jobs translate formats into records,
   so the merge nodes, the publish logic and the determinism rules stay
   format-free. Mapping can be unit-tested without a database or a pool.
3. **The `headword` table.** German definitions must be grouped once per
   (word, pos) across entries, and results are presented that way.
4. **Per-type content dataclasses in a JSON column.** Each card must carry its
   own type-specific copy. Typed columns would be mostly NULL, and the
   dataclass fields double as the edit template.
5. **`Result[T, E]` (`harald/core/result.py`) with `Exception` subclasses as error
   values.** The user's chosen error model, shared with kohle. Distinct
   failures need distinct messages (the schema mismatch must name both
   versions), and `map_err`/`and_then` compose them across layers without
   raising. Kept to kohle's API with no additions, and no `resultify`/`q`
   helper. kohle's `Option` type was first rejected here as duplicating
   `T | None`. It is now ported too (item 22; confirmed by the user
   2026-10-24).
6. **`render.py`.** CLI and TUI output must match and fit any width from 40 columns up (§6). A
   Renderer abstraction is banned, so a shared concrete rendering into
   Textual's native type is what's left.
7. **`edit_fields()`.** Two callers (issues 020 and 017) with the same needs:
   a validation-reopen loop, cancel when unchanged, TUI suspend.
8. **The deleted-card global criteria** (a `do_orm_execute` listener with
   `with_loader_criteria`). "Removed from every listing" must hold everywhere,
   so the filter lives in one place, and an ORM query that forgets it still
   can't list deleted cards.
9. **Alembic for `learning.db`** (`learning/migrate.py`, `learning/migrations/`). `learning.db`
   holds irreplaceable data that future versions must evolve in place, and
   SQLite schema changes such as a new CHECK need a table rebuild, which
   `batch_alter_table` does. `HEAD` is a constant so that a normal start
   needn't import Alembic at all.
10. **`search_key` / `key_headword` / `fuzzy_delete`.** Typo-tolerant lookup
    on a phone in milliseconds.
11. **`CARD_SCOPE`.** The spec wants scope splits to be a one-line change.
12. **kohle's `UnitOfWork` / `DbTransaction` / `DbTransactionContext`**
    (`harald/infrastructure/`). Forcing problems: every multi-statement write
    must roll back whole; arbitrary failure must come back as an `Err`
    (§14.2); and the user is converging Harald and kohle on one shared db
    package. Taking kohle's exact shapes now makes that a lift, not a
    rewrite. Use cases are `UnitOfWork` subclasses because that is kohle's
    shape.
13. **The build task graph (`build/graph.py`) with per-worker shards and
    offset-based ids.** Forcing problems:
    - the user requires parallel population;
    - SQLite allows one writer per file;
    - the output must stay byte-identical whatever the worker count and
      completion order;
    - returning rows to the single writer hit a measured ceiling.

    It is a fixed list of nodes and dependencies in code, not a general
    workflow engine.
14. **Declarative models for `learning.db`** (`learning/models.py`). Alembic's
    `target_metadata` and autogenerate need them, and they are kohle's shape.
15. **`make_engine(path, *, pragmas=None, read_only=False)` / `make_session_factory(engine)`.** kohle
    builds a module-global engine with a hardcoded URL. Harald has two
    databases, a configurable path, and a lazy-import rule. A future shared
    package would have to settle this divergence (§7.7, informational).
16. **Declarative read-only models for `lexicon.db` (`lexicon/models.py`),
    private behind `lexicon/`.** Forcing problems:
    - the user wants one ORM style for both databases;
    - the build and the runtime need a single schema definition (the build
      runs `create_all`, and its stage tables derive from the same models);
    - a later Core or Rust swap must stay local, so callers get dataclasses,
      not sessions.
17. **The benchmark harness with budgets and baselines** (`dev/bench/`). The
    user made accepting the ORM's startup cost conditional on regular
    measurement with explicit fallback thresholds, and the observed 2×
    machine-state drift means comparisons have to be normalised rather than
    eyeballed.

18. **The audit trail's before-state snapshots** (a `before_flush`
    listener filling `Operation.state` / `field`). Forcing problem: the user
    wants elegant undo and rollback later, and kohle's rows record only that
    something happened. The hook fills kohle's existing columns without
    changing its decorator API.
19. **Width-adaptive renderables** (`__rich_console__` choosing narrow or
    wide by `max_width`). Forcing problem: the phone is portrait at 40
    columns while desktop and SSH stay 80 or more, and the CLI and TUI must
    keep sharing one rendering.
20. **The `unlinked` link state and `check_ack` fingerprints** (§8.3).
    Forcing problem: "keep own copy" must silence a flag until upstream
    changes again, without re-flagging on every rebuild.

21. **The use-case layer (`harald/use_cases/`, §11.2).** Forcing
    problems:
    - the user wants front-ends to call use cases, never the lower-level
      modules, as in kohle;
    - the CLI and the TUI (009) must get the same composition;
    - the composition that lived in `cli.py` (build, then open and report;
      passing `SCHEMA_VERSION` to `load_info`) belongs below a front-end.

    Every use case is a class with kohle's call shape,
    `X(handles).execute(values)`: a `UnitOfWork` subclass for a
    `learning.db` transaction, a plain class otherwise. That is the user's
    decision (2026-10-24), so that front-ends read one shape. There is no
    base class, protocol or registry of its own. `BuildDone` exists because
    `BuildLexicon` returns two things.

22. **`Option[T]` (`harald/core/option.py`, §14.10).** Forcing problems:
    - the user wants absence stated in return types rather than implied by
      `T | None`, composed like `Result`, and turned into a `Result` with
      `ok_or`;
    - the planned `NextCard` and `edit_fields` returns, where none is an
      outcome rather than an error.

    It is kohle's API, typed, with a picklable representation and one
    addition that has callers (`from_optional`). Confirmed by the user
    2026-10-24.

23. **`KnownWord` and `known_words`** (§7.14). Forcing problem: the slip
    guard, the case rule and the retry need each matching word's lemma,
    part of speech and kind, and `learning/` may not touch the lexicon's
    session. One frozen dataclass and one query function; no wrapper class.
24. **The `MeaningCheck` values** (`NoArticleStored`, `TryAgain`,
    `MeaningGraded`). Forcing problem: an answer ends in one of three
    states the screen draws differently, and only one of them writes a
    review. One record with optional fields would let a refusal carry a
    rating.
25. **`Option[Rating]` in `_answer_checked`'s callback.** Forcing problem: a
    meaning answer can end without a grade, and the card read and grade
    write must stay in one place for all checked types.
26. **`normalise_answer`**, lifted out of `answer_matches`. Forcing
    problem: the case rule and the slip distance compare in exactly the form
    `answer_matches` compares in.

27. **`BackupError`** (§10). Forcing problem: four refusals exit 2 and a
    failed copy exits 1, each with a message naming its path, and the CLI
    handles the family in one `exit_code` arm. Backup and prune add nothing
    else: no scheduler, no retention policy, no path setting. `Prunable` is
    a plain record of a path and its size, for the listing.

Nothing else: no service classes, no use-case base class or interface
beyond kohle's `UnitOfWork`, no repository interfaces, no event bus, and no
dependency-injection container.

### 14.8 Alternatives rejected

| Alternative | Why rejected |
|---|---|
| One `item`/note table for words and phrases | The brief already rejected a unified note model. Word and phrase snapshots share no columns, so one table would be mostly NULLs under kind-dependent CHECKs. Two tables plus an exactly-one FK pair, as the brief proposed |
| Storing `lexicon.db` row ids on cards | Ids change on every rebuild (kaikki has no stable ids). Re-resolvable hints instead |
| Persisted link status, refreshed at startup | The spec puts nothing at startup, and a stored status goes stale. Computed in `check` |
| `etymology_number` as the discriminator | Measured: two of Band's three entries share `etymology_number` 1 |
| Building in place | An interrupted build would leave a partial file at the published path (spec) |
| Fingerprint or build time inside `lexicon.db` | Would change bytes without changing content: the byte-for-byte criterion fails, and the sha256 no longer names the content (§3.5) |
| Relying on byte determinism alone, without the fast path | Kept as the safety net. Without the fast path, every no-op costs minutes of rebuild |
| WAL for `lexicon.db` | Readers would need `-shm`/`-wal`. Rollback mode plus `immutable=1` is lock-free |
| Copy fallback when staging is on another filesystem | Not atomic. A clear error instead |
| Trigram fuzzy (FTS5 or a table), in-memory rapidfuzz, full delete-1 | Measured too slow or too big (§0) |
| rapidfuzz as a dependency | No Termux wheel. A compiled build on the phone for a rerank that pure Python handles |
| Snowball stemming for German phrase search | Misses strong verbs. The form index already lemmatises |
| Full Tatoeba exports (sentences.tar.bz2 + links.tar.bz2, 370 MB) | The per-language files carry the same pairs in 40 MB |
| Indirect Tatoeba translations through a third language | Lower quality. Direct `deu-eng` links give 585k pairs |
| Using German-edition gender or forms as a fallback | Forms: the spec scopes the German edition to definitions and examples, and one grammar source keeps refusals predictable. Gender was reversed for German → German cards (D20, widened by the user on 2026-11-01): each takes its own German entry's gender |
| One gender per word for all its cards: the chosen English entry's (the code), or the German entry's only when no English sense is picked (D20 as first worded) | A German sense from a German entry of another gender (Band: das, der, die) would expect the English entry's article for its own definition. Per card, from the entry its sense came from (2026-11-01) |
| Requiring, or refusing, an article on proper nouns | Names are used with an article and without (`die Schweiz`, `Deutschland`), so neither rule fits all of them. The article is optional and never changes the grade (2026-11-01) |
| Recognising only `der`, `die` and `das` as articles | `ein Hund` or `den Hund` would be graded as a wrong word, a lapse, for what is an article error. All twelve forms are recognised, and any but the right definite article is a wrong article (2026-11-01) |
| Burying per FSRS scope | A noun's three meaning cards would bury each other, one a day, which D11 set out to avoid (2026-11-01: per `card_type` value) |
| Storing the audit's marks, in `learning.db` or a file (issue 027) | The audit is a one-off judgement; an interactive run that prints the share needs no storage and keeps the script read-only (2026-11-01) |
| Stored "buried" flags | Computed from the review log: nothing to clean up, survives kills |
| In-memory session counters for the summary | `session_id` in the review log makes the summary exact and durable |
| Hard delete keeping orphan review rows | Breaks foreign keys. Soft delete keeps history intact (spec) |
| A Hard/Easy choice by the learner after a correct checked answer | On checked cards the app chooses the rating: Good, or Hard only from the article or the second try (§5.1). A learner's own Hard is not a reliable self-judgement (§7.13). Its first reason, the single-keypress article card, went with that card |
| Machine-checking glosses and phrase answers | Glosses have synonyms and phrases free word order, so a string check would mark right answers wrong. It is also a spec non-goal. Self-graded cards take a typed attempt that is shown, not checked (§7.13) |
| Four self-grades (Again, Hard, Good, Easy) on the study screen | Easy inflates intervals, and Hard is not a reliable self-judgement. Again and Good only since 2026-10-28 (§7.13) |
| Revealing an empty attempt without grading it | It reopens the "I knew that" path the typed attempt closes. An empty attempt is Again (§7.13) |
| Case-insensitive typed checking | Stammformen and conjugation answers are exact, except for umlaut transliteration (spec). Meaning answers treat a capitalisation-only error as a slip, unless the other case is another word (§5.1, D23); that is narrower than case-insensitive |
| Inline TUI inputs for card editing | Long German definitions in a one-line Input at 80 columns are unusable on a phone. The `$EDITOR` template is reused |
| Search as you type in the TUI | Would force worker threads and cross-thread connections. Search on Enter is enough until issue 009 shows otherwise |
| Textual worker threads in v1 | Measured lookup cost doesn't need them (§14.3) |
| argparse (previous revision) | Reversed by the user (confirmed 2026-10-24) for click, kohle's CLI library. The startup cost that justified argparse measured about 10 ms on top of `lookup`'s imports, inside noise (§0) |
| typer | A layer over click that adds annotation introspection at startup. Nothing in it is needed |
| click's standalone mode | It turns Ctrl-C into "Aborted!" and exit 1. Non-standalone mode, with `main` mapping `Abort` to 130, keeps §11's exit codes |
| Raising `click.ClickException(str(err))`, as kohle does | Always exit 1. Harald needs 2 for refusals, and a subclass per exit code would duplicate `exit_code` |
| Loading the config in the click group callback | click runs it before a subcommand parses its arguments, so a broken config would break `harald <command> --help`. kohle's `_LedgerCommand` exists for the same reason |
| kohle's `_LedgerCommand`, with handles injected through `obj` | Harald's CLI tests run the real command in a subprocess against a fixture-built lexicon, and use cases are tested without click. The injection seam would have no caller |
| A `harald/services/` package, as in kohle | `lexicon/`, `build/` and `learning/` already are the service layer, each with its database's models and errors. A `services/` tree would split each database's code across two trees and blur `lexicon/`'s package boundary (§4.4) |
| Use cases inside the domain modules (previous revision, §7.7) | Reversed by the user (confirmed 2026-10-24): one `use_cases/` layer to read, as in kohle |
| Plain functions for non-transactional use cases (kohle's `init_ledger` shape; this design's 2026-10-20 draft) | Rejected by the user on 2026-10-24. Every use case is a class with `execute()`, so front-ends read one call shape |
| A base class or `Protocol` for the plain use-case classes | Nothing calls use cases generically, so it would have no caller. `UnitOfWork` exists because it carries the transaction |
| `UnitOfWork` for `lexicon.db` reads | `lexicon.db` is read-only and immutable, with nothing to commit or roll back. `DbTransaction` would commit and add audit rows that belong to `learning.db`, and `lexicon/` hides its sessions by design (§4.4) |
| Moving `build.run.build` into `use_cases/build.py` | It is the sequence that carries the rebuild guarantees, tested as one unit by 004a and 004b, and a broad-catch seam named in AGENTS.md. Splitting it across layers gains nothing and would need an AGENTS.md change |
| A forwarding `BuildLexicon`, with the CLI opening the lexicon and printing the info itself | It leaves the composition in the front-end, which the use-case layer exists to remove |
| One `use_cases` module, or re-exports from `use_cases/__init__.py` | `lookup` would import `harald.build` (and, from 010, `harald.learning`), breaking the import-hygiene rule (§11) |
| Front-ends calling `harald.lexicon` directly where a use case would only forward | The user's rule is that front-ends call use cases. One place to look is worth more than saving a small class |
| platformdirs | Android detection under Termux gives surprising paths |
| Scheduler abstraction, Renderer abstraction, SM-2, per-deck FSRS | Spec non-goals (the old design's choices) |
| Hand-written two-layer Wikitext parser; seed CSV of irregular verbs | Spec non-goals (the old design's choices) |
| Download resume (HTTP Range) | Not required. Restarting a failed fetch is acceptable for a deliberate step (about 200 s on the phone) |
| A hand-rolled migration list with `PRAGMA user_version` (earlier draft) | Replaced by Alembic at the user's request (§7.6) |
| Plain `sqlite3` for `learning.db`, SQLAlchemy only as Alembic's engine (earlier draft) | Reversed by the user: Harald and kohle will share a db package, so `learning.db` uses kohle's SQLAlchemy infrastructure (§7.7). The import cost it was avoiding (+241 ms at TUI start on the desktop) is accepted |
| Stdlib `sqlite3` for `lexicon.db` reads (previous revision) | Rejected by the user in favour of one ORM data-access style. The cost is accepted under budgets, with a per-path Core fallback (§14.9) |
| Core `Table`s with read-only classes mapped onto them for `lexicon.db` (previous revision) | Dropped by the user for one declarative style across both databases. The build imports the ORM to run `create_all`, which costs nothing in a build of minutes. The cost: a Core fallback can no longer drop the `sqlalchemy.orm` import from the one-shot path (§14.9) |
| Stage tables declared as separate DDL in the build | That would be a second copy of every column list. Derived from the models instead (§3.5) |
| Mapping the FTS5 virtual tables as ORM classes | `MATCH`, `rank` and `bm25()` have no ORM expression, `create_all` can't emit `CREATE VIRTUAL TABLE`, and the queries only need rowids. `text()` through the session instead |
| Default lazy relationship loading | It invites N+1 queries in render loops. `lazy="raise"` with explicit `selectinload` makes every load visible |
| One long-lived `Session` for `lexicon.db` in the TUI | The identity map would grow across lookups. A short session per call, converted to dataclasses before closing, instead |
| Comparing benchmark runs in raw milliseconds | The desktop's bare-Python baseline drifted 21 → 51 ms between sessions. Cold metrics are normalised by `cold.python` |
| Skipping kohle's audit trail (previous revision) | Reversed by the user, who wants it for later rollbacks, undo and deletes. Measured cost: +0.2–0.9 ms per grade (§0) |
| Grades outside the audit (review log only) | Undo would have to walk two logs. Audited grades cost +0.2–0.9 ms (§7.8) |
| Storing the after-state in `Operation` | Derivable from the current row or the next operation's before-state |
| Skipping proper nouns (previous revision) | Reversed by the user: Deutschland, Berlin, Rhein and Müller must be findable. Measured cost is small (+11.6 MB, +4.6% fuzzy rows; 0.38% of single-edit typos spell a name exactly), and ranking and labels keep them out of the way |
| Excluding proper nouns from fuzzy candidates | Measurement showed no real precision cost (above), so the extra rule isn't worth it |
| Landscape on the phone (the earlier assumption) | The user chose portrait. Narrow layouts at 40 columns instead (§12.8) |
| Paging tenses at 40 columns | Stacked tense blocks scroll naturally and need no extra keys (§6) |
| Re-linking automatically when an unlinked entry reappears | Upstream changes are never applied silently. The card is re-listed with relink offered (§8.3) |
| Resetting the schedule on every accepted change | Rewording a self-graded card rarely changes what is recalled. Reset is the default only for checked cards whose answer changed (§8.3) |
| kohle's module-global engine with a hardcoded URL | Harald has two databases, a configurable path, and a lazy-import rule. An engine factory instead (§7.7) |
| The `live_card` SQL view | With ORM access, SQLAlchemy's global criteria put the filter on every query, without mapping a view as well |
| SQLAlchemy for the build's writes | Bulk `executemany`, ATTACH merges and `VACUUM INTO`, where §3.7 measured the single writer as the bottleneck. The schema still comes from `Base.metadata.create_all` (§3.5) |
| An explicit `BEGIN IMMEDIATE` per write (earlier draft) | kohle's default pysqlite transaction handling, so `DbTransaction` behaves the same in both projects. With a single writer, an IMMEDIATE lock has nothing to guard against |
| Alembic for `lexicon.db` | Rebuilt from scratch every time and never upgraded in place. An `alembic_version` table would add bytes to a file that must change only with its content. `SCHEMA_VERSION` equality is the whole check |
| `harald.learning:migrations` resource-form script location | Alembic's own source marks that code path untested. An absolute path from `__file__` instead |
| Offline (`--sql`) migrations | Migrations only run against real files, and SQLite batch revisions would need hand-kept `copy_from` table snapshots to render offline |
| Per-function union return types (earlier draft) | Replaced by `Result[T, E]` at the user's request (§14.2) |
| kohle's `resultify`/`q` helper | `q` raises an internal `Panic` to imitate `?`, which brings exceptions back as control flow |
| Leaving out kohle's `Option` (previous revision: "`T \| None` does what `Option` does") | Reversed by the user (confirmed 2026-10-24): it states absence in the type, composes, and converts to a `Result` (§14.10) |
| kohle's `object()` sentinel inside `Option` | It loses its identity in a pickle round trip, so an unpickled `none()` reads as Some (measured, §0). A `bool` flag is used instead |
| `Option` everywhere, fields and parameters included | Fields mirror nullable columns and JSON `null`, so absence keeps one representation. `Mapped[Option[T]]` would need a `TypeDecorator`, and an `Option` parameter makes every caller wrap (§14.10, rule 4) |
| `Option` in hot loops and kernels | It adds about 0.5 µs per Some (§0): about 20% of `_table_slot` and 1–10% of `osa_within`. The kernels are Rust candidates whose FFI maps to `T \| None` anyway |
| `Option[BuildError]` for `Jobs._reap` | Success-or-failure is `Result[None, BuildError]`. An `Option` would put failure in the Some arm |
| Wrapping `EntryRecord \| FormOfRecord \| None` in `Option` | The caller dispatches on all three arms. `Option[A \| B]` adds an unwrap before the same dispatch |
| `Result.ok_option()` and `Option.to_optional()` | No caller. `ok_option` would drop an error, which the error model never does |
| A `__bool__` on `Option` | One meaning `is_some` would silently change `if x:` for a former `T \| None` holding `0` or `""`. One that raises would catch the mistake only at runtime. mypy's `truthy-bool` catches it statically instead |
| Letting runtime `learning.db` failures crash | Superseded by `DbTransaction.execute`, which rolls back and returns an `Err` |
| A single-process sequential importer (earlier draft) | Replaced by the task graph at the user's request. Measured components put it at about 2.5× faster (§3.7) |
| Returning parsed rows to the writer for every task | Measured ceiling: the English parse plateaued at 16 s for any worker count above 2, and the fuzzy index took 8 s against 4 s with shards |
| Python line iteration for the prefilter | 72 s, against 45 s for a block scan with a decompression thread (measured) |
| Splitting the gzip stream across processes; `pigz -dc` | A single-member gzip stream can't be split. zlib in a thread is already near its 33 s floor |
| Threads instead of processes for parsing | `json.loads` holds the GIL |
| The `fork` start method | Reader threads are already running when the pool starts. Forking a threaded process can deadlock |
| Moving the block scan into its own process | Deferred. It would copy 2 GB of chunks across one more process boundary. Revisit only if issue 004b's timings show main-process GIL contention on the critical path |
| An "I was right" override after a checked Again (the brief's Round 5) | D18: no self-judgement anywhere in the check. Slips (D22), case slips (D23) and the retry (D24) cover what it was for. It comes back for consideration only if the audit finds more than 5% failed wrongly (D26) |
| Writing an override as a second review row, or by updating the first (Round 5, options a and b) | A second row makes FSRS apply a lapse and then a Hard, and the summary count the miss. An update breaks the append-only log (§7.8) and is an undo of the last grade in all but name |
| Deferring the write until the learner leaves the feedback screen (Round 5, option c) | It existed for the override. With none, the grade is final as soon as the verdict is |
| Keeping the article card, with the article optional in the typed answer (option B, Rounds 1–2) | D25. A noun takes one new-card slot fewer, and `der Hund` is learned as one unit, the way nouns are spoken. The cost, gender without a schedule of its own, is met by D12's escalation |
| An opt-in article card (V5), one off by default (V1), no English → German card for nouns (V3), or the article code kept with nothing creating it (C) (Round 3) | V5 asks at Add word about a weakness that only shows in study; V1 leaves nouns without a gender drill; V3 removes noun production, the point of the check; C leaves dead code |
| A strict article (a wrong article is Again), or a soft one with no escalation | Strict lapses a known meaning on every article slip. Soft never brings a persistent wrong article back to a short interval. D12: Hard, then Again when it repeats |
| Migration `0002` for the CHECK, or `article` left in the CHECK (Round 4) | D9 and D13: there is nothing on the phone to migrate, and leaving it would keep a dead value in the schema until v0.9 |
| Accepting an article typed on a no-gender card, or grading it Again (Round 6) | Accepting hides the data gap D16 wants shown; Again punishes the learner for the lexicon's hole. D19 refuses without a grade |
| Marking plural-only nouns in the importer so that `die Leute` counts (P39) | A build change and a rebuild for a handful of nouns. D21 and D38: they are typed without `die` |
| No near-miss matching (Round 1), or near misses without the known-word guard | Without slips, every phone typo lapses a card. Without the guard, Bar/Bär, Miete/Mitte and legen/liegen would pass. D22 |
| Capitalisation always Again (D14), or always Hard (Round 1) | Always Again fails `hund`, a keyboard slip; Hard raises difficulty on a slip. D23: a slip, unless the other case is another word |
| Accepting a synonym, or storing it on the card as another right answer (Rounds 1 and 6) | The card exists to make the learner produce the word they chose. Storing `schauen` would mean never practising `gucken`, and it changes content from a study action. D24's retry with a cue instead |
| Mapping glosses to `en_translation` to accept synonyms (Round 1, option c) | Cards hold a German entry's sense gloss, while `en_translation` is keyed by English headwords from the other edition. The mapping is fuzzy, and `bank` would accept Ufer |
| A standing first-letter hint, or a cloze of the example sentence (Round 6) | A standing hint turns every first attempt into cued recall. A cloze would have to blank inflected and split forms, a missed one shows the answer, and cloze cards are a spec non-goal. The cue is shown on the retry only |
| Easy for a fast answer, or any duration rule (Round 1) | `duration_ms` mixes reading, soft-keyboard typing and interruptions, and fsrs 6.3.2 only logs it. Easy is the rating that inflates intervals most |
| A shadow mode before the checker grades, or a period of self-grading first (P7; Round 5) | Showing the verdict anchors the self-grade; storing it adds nothing the answer can't recompute; waiting spends the first weeks, when stabilities are set, on the mode judged unreliable. D26: grade from the first review, audit after 200 reviews or two weeks |
| Fuzzy candidates (`fuzzy_delete`) for the guard | The guard asks about one exact key; candidates would only be filtered out again |
| A "checked" heading, or a footer hint, as the check cue (Round 5) | The heading is read last and says what the button says; the footer overflows 40 columns. D17: the button and the field label |
| Recording refusals, as a row or a counter | A review row needs a rating (CHECK 1–4), and a counter is new schema for a figure nobody has asked to keep. Refusals stay unrecorded (§16) |
| The note only through issue 017's editor (Round 7) | The user decided otherwise (D27): at Add word the learner sees the near-synonyms and knows which card needs a note |
| A note step for every word, a note field per card on Confirm, or a note pre-filled from the gloss or example (Round 7) | A step costs every word a keypress, Confirm becomes a crowded form at 40×12, and a pre-fill repeats what the front shows |
| The note on the back only, for German → English (P52) | Declined (D36). The leak on that front is accepted, and one rendering on the front keeps the note in view through every state |
| A warning when a note overlaps the English gloss (P60) | Declined (D41). On German → English a useful note states the meaning by design, so it would fire on nearly every note. D31's lemma warning is the only one |
| Refusing a note that contains the word (Round 7) | The note is the learner's own; D31 warns and keeps it |
| Writing a note into existing cards from Add word (Round 8) | That is a content edit, issue 017's, with its own use case and audit. D34 refuses `h` on rows that have cards |
| `Check (enter)` as a relabelled Show answer button | A separate `#check` keeps `on_button_pressed` routing by id, and gives the guard and the `-narrow` rule a name of their own |
| Syncthing, send-only: a desktop build carried to the phone, and the phone's backups carried back (the design until 2026-11-04) | A Pixel 9 builds in about 11 minutes, so each device builds its own lexicon, and a backup goes wherever `backup --to PATH` puts it. The channel put a second machine into every rebuild and would overwrite a phone-built lexicon. With it went staging outside the synced folder, the ignore rule for partial backups, and `lexicon.db` in shared storage |
| A desktop-only build, kept off the phone's code paths (until 2026-11-04) | Measured: the phone runs the same forkserver pool and finishes in about 460 s (§0, §3.8). `harald.build` still stays off the runtime paths |
| Automatic backups after each session and on TUI exit, into a `backup_dir`, keeping `backup_keep = 10` (confirmed in October, withdrawn by the spec on 2026-11-05) | The spec: Harald never makes a copy on its own. The folder is named on each run, and a user who wants a schedule runs the command from one (§10) |
| Pruning old backups | Harald never deletes a user's copy, and with no automatic copies nothing piles up on its own |
| A backup entry in the TUI | No configured folder to prefill, a path typed on a soft keyboard at 40 columns, and the command already runs beside the open TUI. Remembering the last folder would bring back the setting the spec removed (§10) |
| Creating PATH when it doesn't exist | A typo would get a copy that no sync app watches, while the user believes it is safe. Refused, naming the path |
| Backing up through `open_learning_db` | It creates a missing file and migrates an old one, with its own pre-migration copy, before anything is copied. A backup copies the file as it is |
| A hard link (`os.link`) to publish with no chance of overwriting | Android shared storage, where a sync app's folder usually is, has no hard links. An exists check and a per-second UTC stamp instead; only two simultaneous runs can race (§14.3) |
| `VACUUM INTO` a private file, then a byte copy into PATH | A second write for a failure not yet seen. It is the fallback if the Termux check finds that SQLite can't lock or sync its output in shared storage (§10) |
| Local time in the backup's name | Names would sort out of time order at the autumn clock change. UTC, marked `Z` |

### 14.9 Performance: benchmark harness, budgets, and the Core fallback

The user accepted the ORM's startup cost on one condition: regular
benchmarking against explicit budgets, so that any path that becomes
abysmal falls back to Core. This section is that contract.

**Harness layout** (`dev/bench/`). The script, the query set, the budgets
and the two baselines are committed. `results/` is gitignored, and
`.gitignore` gains `dev/bench/results/`:

```
dev/bench/bench.py              uv run python dev/bench/bench.py --machine desktop|phone --label slice-010
                                  [--lexicon PATH] [--learning-db PATH] [--compare dev/bench/baseline-desktop.json]
dev/bench/queries.toml          the fixed query set (below)
dev/bench/budgets.toml          target and abysmal per metric, per machine (the table below)
dev/bench/baseline-desktop.json accepted reference run on the desktop
dev/bench/baseline-phone.json   accepted reference run on the phone (first written by issue 009)
dev/bench/results/              gitignored: one JSON per run, <date>-<machine>-<label>.json, plus <…>-importtime.txt
```

**Inputs.**
- `--lexicon`: a real built `lexicon.db`, the published file on either
  machine. Without it, the harness
  builds the fixture lexicon.
- `--learning-db`: copied to a temporary file before anything runs, so the real
  `learning.db` is never written. Without it, the harness generates a fixture
  with 2,000 cards and their reviews.

**The fixed query set** (`queries.toml`):
- German lookups: `Hund` (exact), `lief` (inflected), `schnel` (fuzzy),
  `verschlimbessern` (worst-case compound), `ueberzetsen` (two edits);
- English: `use`;
- phrases: `repeats itself`, `and the pattern then repeats itself`,
  `make use of`;
- headwords to load: Band, laufen, anrufen.

The set is fixed so runs stay comparable. Changing it means writing a new
baseline.

**Metrics.** Each records the median and p90.
- Cold metrics run as fresh processes (`subprocess`, N = 9).
- Warm metrics run in-process after one warm-up run (N = 200, or N = 50 for
  the 3,000-row reads).

| Metric | What it measures |
|---|---|
| `cold.python` | `python -I -c pass`. The machine-state reference: §0 saw it drift from 21 ms to 51 ms between sessions on the same desktop |
| `cold.lookup` | wall time of `harald lookup laufen` and of `harald lookup verschlimbessern`, stdout discarded |
| `cold.tui_start` | wall time to the first rendered Home screen. `HARALD_BENCH_EXIT_ON_READY=1 harald` runs the app headless at 40×24 (the phone's portrait shape; the desktop run also records 80×24) and exits from `call_after_refresh` in the Home screen's `on_mount` |
| `warm.fuzzy_candidates` | the candidate query alone, per query in the set; the worst query is reported |
| `warm.phrase_search` | `search_phrases` end to end, all tiers, per query |
| `warm.headword_load` | `load_headword` (ORM entity load plus conversion), Band-sized |
| `warm.grade` | the `Grade` use case, including its audit group (§7.8), on the temporary `learning.db` copy (WAL, `synchronous=FULL`) |
| `warm.read_3000_columns` | a 3,000-row column select through the session (the shape of the worst fuzzy candidate set) |
| `warm.read_3000_entities` | 3,000 ORM entities (the Cards-screen shape once the deck has grown) |
| `warm.lookup_e2e` | `lookup_de` including rerank. Informational: it catches algorithmic regressions |
| `warm.answer_meaning` | the `AnswerMeaning` use case end to end: the lexicon open, the known-word query and the audited grade, on the temporary `learning.db` copy. From issue 024 |

**Each result file also records** the Harald version, git commit, Python
version, SQLAlchemy version and whether its C extensions are active, the
SQLite version, the machine label, and the first 12 characters of the
lexicon's sha256.

**Budgets.**
- *Target* is what the design expects. *Abysmal* is the point where a path
  falls back to Core.
- The desktop rows come from §0's measurements with room for the observed
  2× machine-state swing.
- The phone rows are the desktop rows × about 4.
- **The user confirmed these budgets as proposed, with no further tuning**,
  since a Rust port is planned. Issue 009 records the phone baseline against
  them.
- Abysmal sits where an action starts to feel broken: about 100 ms for a
  keypress response on the desktop and 300 ms on the phone. For the one-shot
  command, it's the point where it is no longer clearly faster than starting
  the TUI.

| Metric | Desktop target | Desktop abysmal | Phone target | Phone abysmal |
|---|---|---|---|---|
| `cold.lookup` | ≤ 0.6 s | > 1.5 s | ≤ 2 s | > 4 s |
| `cold.tui_start` | ≤ 1.2 s | > 3 s | ≤ 3 s | > 6 s |
| `warm.fuzzy_candidates` (worst query) | ≤ 5 ms | > 25 ms | ≤ 20 ms | > 100 ms |
| `warm.phrase_search` (per query) | ≤ 15 ms | > 75 ms | ≤ 60 ms | > 300 ms |
| `warm.headword_load` | ≤ 10 ms | > 50 ms | ≤ 40 ms | > 200 ms |
| `warm.grade` | ≤ 15 ms | > 100 ms | ≤ 50 ms | > 300 ms |
| `warm.read_3000_columns` | ≤ 15 ms | > 60 ms | ≤ 60 ms | > 250 ms |
| `warm.read_3000_entities` | ≤ 50 ms | > 200 ms | ≤ 200 ms | > 800 ms |
| `warm.answer_meaning` (proposed) | ≤ 25 ms | > 100 ms | ≤ 100 ms | > 300 ms |

The `warm.answer_meaning` row is proposed by change 3, not part of the
budgets the user confirmed. Its abysmal values follow the keypress rule
below; its target is `warm.grade`'s plus a per-call lexicon open, which has
not been measured.

For reference, measured on the desktop (§0): the cold lookup-shaped flow
took 0.83 s in the slower machine state (an estimated ~0.35 s in the faster
one); grade, 6.4 ms, and 8.2–8.5 ms with its audit group in another session;
3,000 rows, 11 ms as columns and 37 ms as entities.

**Comparing runs.** `--compare BASELINE` prints, per metric, the value, the
baseline, their ratio and the budget status.
- **Budget breach:** the metric's median exceeds its abysmal budget. The
  command exits non-zero, so a release step can gate on it.
- **Regression:** the metric is more than 1.5× its baseline. Cold metrics are
  first divided by the `cold.python` ratio between the two runs, so a slow
  machine day doesn't read as a regression. A regression is reported for
  investigation and does not fail the run.

**When to run it:**
- at every slice boundary that touches a measured path (the issues are
  listed in §15);
- before every release;
- whenever a dependency changes (SQLAlchemy, Textual, Python, Termux's
  Python or SQLite);
- on the phone after issue 009, then at least before each release.

A run's numbers survive only if they are promoted to a baseline. A new
baseline is written only deliberately (`--write-baseline`), with the
reason in the commit message.

**The fallback rule, per path.**
- **Trigger:** a path's metric exceeds its abysmal budget on the machine it
  is budgeted for in two runs on different days (a guard against noise), or
  the user calls it unusable.
- **Action:** swap that path to Core, inside its package only. Public
  signatures and result dataclasses don't change.
  - **Candidates, keys and phrase ids:** `session.execute(stmt)` becomes
    `connection.execute(stmt)` on the same `select()`/`text()`, with
    identical SQL (§4.4). This saves session overhead only.
  - **Headword load, English → German, German block:** ORM entity loads
    become column selects assembled into the same dataclasses. Measured: 33
    rows took 1.3 ms as entities against 236 µs with Core.
  - **Cards listing** (`warm.read_3000_entities`): a column select into the
    listing dataclass.
  - **`warm.grade`:** this is fsync-bound (6.4 ms). If it breaches, look at
    WAL and fsync first; the ORM is not the suspect.
  - **`cold.lookup`:** even with every lookup path on Core (selects over
    `Model.__table__.c`), the declarative models still import
    `sqlalchemy.orm` and define their classes. The fallback saves only
    `configure_mappers` (about 23 ms) and the ORM's part of compiling and
    hydrating results. §0's breakdown puts that at roughly 10% of the ORM's
    extra cold cost. **If `cold.lookup` breaches, the remaining options are a
    Core-only table module for the one-shot path, or stdlib `sqlite3` for
    it. Each brings back something the user has rejected (the
    tables/models split, or the access-style split), so both are the
    user's call, not automatic steps.**
- **What stays either way:**
  - `lexicon/models.py`, which still defines the schema for the build, its
    stage tables and the drift check;
  - the engine and session factories;
  - the mapped classes for paths that are within budget;
  - all of `learning.db`'s kohle infrastructure, which is the shared-package
    path.

**`python -X importtime` guidance.**
- Record the import tree of a cold lookup:
  `python -X importtime -c "from harald.cli import main; main(['lookup', 'laufen'])" 2> dev/bench/results/<…>-importtime.txt`.
  Then sort by the cumulative column: `sort -t'|' -k2 -n -r … | head -40`.
- What to look for:
  - `textual`, `alembic`, `fsrs`, `harald.learning` or `harald.build` showing up
    under a lookup;
  - `alembic` under a normal TUI start;
  - a new heavy import arriving with a dependency bump.
- The same import set is also checked deterministically, not by timing, in
  the import-hygiene test of §11.
- **Install with compiled bytecode** (`uv tool install --compile-bytecode`).
  Otherwise the phone's first run compiles every SQLAlchemy and Textual
  module. The harness discards its first cold run, so it measures warm
  bytecode.

**First measurements on the real lexicon (2026-10-25, desktop, WSL2).** The
benchmark harness (`dev/bench/`) does not exist yet; these are single
`time` runs, not medians.
- *Build* (`harald-cli build --fetch`, downloads included): **7 m 14 s**
  wall. `lexicon.db` is **468.2 MB**, schema 7, 102,897 entries, 0 bad lines.
  Stages: `en.read+parse` 128 s, `de.read+parse` 40 s, `lexicon.merge` 17 s,
  `keys.merge` 19 s, `fuzzy` 21 s, `fuzzy.merge` 20 s, `finalize` 7 s.
  The English-translation load added by 008 is within the 468 MB.
- *Coverage*: verbs with complete Stammformen 96.8 % (10631/10981); nouns
  with a gender 98.9 % (58964/59610); senses with a translated example
  13.2 % (15461/117302).
- *Cold CLI*: `lookup Hund` took **5.4 s** (`verschlimbessern` 9.3 s) on the
  real lexicon, against 0.19 s for `--help`-class commands. Cause: the
  fuzzy candidate query joined `search_key` to `fuzzy_delete`, and with no
  `sqlite_stat1` SQLite chose the `(lang, key)` index, scanning all 1.19M
  German keys and probing `fuzzy_delete` (9.3M rows) for each. Fixed in
  `lookup._candidate_keys` by making the `lang` filter unusable as an index
  key (`lang || '' = ?`), so the five or so `fuzzy_delete` rows drive the
  join: the same 21 rows in under a millisecond, and a cold `lookup` of
  about 1.1 s. A component test asserts the plan starts with a
  `fuzzy_delete` search. The plan depends on the planner's statistics, so a
  future `ANALYZE` in the build would make the workaround unnecessary.
- *What remains of the 1.1 s* is process start: about 0.7 s of it is
  importing SQLAlchemy, the cost §4.4 accepted. The lookup itself takes
  0.13 s in-process.
- *Ranking*: `lookup schnel` shows *Schnee* first and *schnell* only under
  "Also". Both are one edit away, so the tie is decided by richness. Whether
  that is wanted is open.

### 14.10 `Option[T]`, and where `T | None` stays (confirmed by the user 2026-10-24)

The user added kohle's `Option` to the refactor slice (§11.3). The reasons:
- `T | None` is everywhere;
- an `Option` return states that absence is an expected outcome;
- it composes like `Result` (`map`, `and_then`, `or_else`);
- it converts into a `Result` with `ok_or`.

This reverses the earlier rejection (§14.7 item 5, §14.8).

**Shape** (`harald/core/option.py`, beside `core/result.py`):
- **kohle's API, with the same names and behaviour:** `some`, `none`,
  `is_some`, `is_none`, `unwrap`, `expect`, `unwrap_or`, `unwrap_or_else`,
  `map`, `map_or`, `map_or_else`, `and_then`, `or_else`, `filter`,
  `inspect`, `flatten`, `zip`, `ok_or`. It is kept identical for the same
  reason as `Result`: a later lift into the shared package (§7.7) stays a
  rename.
- **Representation: a frozen, slotted dataclass with `_value: T | None` and
  `_is_some: bool`**, not kohle's `object()` sentinel.
  - *Why:* measured (§0), the sentinel loses its identity when pickled, so
    an unpickled `none()` reads as Some. That breaks the moment an `Option`
    crosses the build's process boundary, where job results travel pickled
    (§3.7).
  - `Option.some(None)` stays representable, as in kohle.
- **`none()` returns one module-level instance.** Measured 0.07–0.3 µs,
  against 0.77 µs for a fresh allocation.
- **Typed throughout**, in `result.py`'s PEP 695 style.
  - `ok_or[E: Exception](self, err: E) -> Result[T, E]` replaces kohle's
    untyped `ok_or`.
  - It imports `Result` at module top. `result.py` imports nothing from
    `option.py`, so there is no cycle.
  - The internals carry the same `# type: ignore` on the storage field that
    `result.py` does. A prototype passes `mypy --strict` (§0).
- **One addition, because it has callers:** `Option.from_optional(value: T
  | None) -> Option[T]`. It is the conversion at the boundary (rule 3
  below), for an ORM `session.scalar(...)` or a `dict.get`.
- **Not added, for want of a caller:**
  - `Result.ok_option()` (Result → Option). It would drop the error, and
    the error model never drops one (§14.2);
  - `to_optional()`. It arrives with the first use case that has to put an
    `Option` into a record field.
- **No `__bool__`.** An `Option` is always truthy, like a `Result`, so an
  `if opt:` left over from `T | None` code is always true. mypy's optional
  `truthy-bool` error code catches that statically. It is enabled in the
  slice, and today's `src` and `tests` pass it unchanged (§0).

**The convention:**
1. **`Option` is required** for a value that may be absent in the return
   type of:
   - every use case's `execute` (§11.2);
   - any public function or method of `lexicon/`, `learning/`, `build/` or
     `editor.py` that code outside its own module calls.

   Where the call can also fail, the `Option` sits inside the `Result`:
   `Result[Option[T], E]`.
2. **Never `Option` for success-or-failure.** An operation that succeeds
   with no value, or fails, returns `Result[None, E]`. An `Option[E]` would
   put failure in the Some arm.
3. **Convert at the return.** A service that returns an `Option` builds it
   with `Option.from_optional(...)` from the `T | None` its query or lookup
   gave. A use case for which absence is an error turns it into one with
   `.ok_or(err)`.
4. **`T | None` stays in five places:**
   - **Data records:** dataclass fields (`lexicon/model.py`,
     `build/records.py`, `learning/content.py`) and SQLAlchemy
     `Mapped[T | None]` columns.
     - They mirror nullable columns and JSON `null`, so absence has one
       representation across `lexicon.db`, `learning.db`'s content JSON and
       the dataclasses.
     - SQLAlchemy derives nullability from the annotation, and an `Option`
       column would need a `TypeDecorator` for no gain.
   - **Parameters with a `None` default** (`load_config(path=None)`,
     `deck_id | None`). That is a calling convention, and an `Option`
     parameter would make every caller wrap.
   - **Private helpers** (a leading underscore, or nested). Their caller is
     in the same module, and it converts if it returns publicly.
   - **Hot paths:** functions called per line, per record, per form row,
     per token or per fuzzy candidate in the build or lookup loops, and the
     kernels the Rust rewrite will take over (`osa_within`, `lemma_of`).
     - Measured (§0): an `Option.some` costs about 0.5 µs more than
       returning the value.
     - The Rust FFI maps `Option<T>` to `T | None` anyway.
   - **A union where `None` is one arm of a dispatch**
     (`EntryRecord | FormOfRecord | None`).
     - The caller matches on all three arms (`case None:`), and
       `Option[A | B]` would make it unwrap and then dispatch.
     - If such a union ever leaves its module, `None` becomes a named
       outcome type, not an `Option`.

**Hot-path cost**, from §0's measurements:

| Site | Calls | Its own cost | `Option` would add |
|---|---|---|---|
| `parse_line` | once per kept line (459,333 English lines) | about 100 µs on the fixture, 280 µs on average on real lines | 0.2–0.5%: negligible, but kept under the dispatch and importer-internal rules |
| `_table_slot` | once per verb form row (millions) | 2.6 µs | about 20% of the function; 1–2% of the English parse's 128 s of CPU |
| `osa_within` | once per fuzzy candidate, up to 3,311 per query | 5–60 µs | 1–10% per call: about 2 ms on the worst desktop query, 6–10 ms on the phone (3–5×) |

**Audit of today's code and the designed signatures:**

| Site | Today | Decision | Reason |
|---|---|---|---|
| `lexicon/fuzzy.py` `osa_within` | `int \| None` | keep | hot kernel and a Rust candidate (rule 4) |
| `build/wiktextract_en.py` `parse_line` | `EntryRecord \| FormOfRecord \| None` | keep | `None` is one arm of a dispatch; per line; importer-internal (rule 4) |
| `_form_of`, `_separable_prefix`, `_plural` (same module) | `T \| None` | keep | private. The last two fill `EntryRecord` fields that mirror nullable columns |
| `build/forms.py` `_head_slot`, `_table_slot` | `str \| None` | keep | private, and called per form row (rule 4) |
| `build/graph.py` `Jobs._reap` | `BuildError \| None` | **convert to `Result[None, BuildError]` in the slice** | success or failure, not presence (rule 2). It is the per-function union style §14.2 replaced, and it runs once per finished job, so the cost is nil. Its caller becomes `if (r := self._reap(...)).is_err: return Result.err(r.unwrap_err())` |
| `lexicon/lookup.py` `first()`, nested in `_principal_parts` | `str \| None` | keep | nested helper that fills `PrincipalParts` fields |
| fields: `lexicon/model.py` (`PrincipalParts.*`, `Entry.plural`, `separable_prefix`, `principal_parts`, `Headword.via_form`), `build/records.py` (`plural`, `separable_prefix`), `build/run.py` `Timing.job_seconds` | `T \| None` | keep | data records (rule 4) |
| mapped columns: `lexicon/models.py` `Entry.plural`, `separable_prefix`, `BuildStat.denominator`; the `learning.db` models (§7.1) | `Mapped[T \| None]` | keep | data records (rule 4) |
| state: `graph._shard`, `Jobs._pool` | `T \| None` | keep | private mutable state set by an initializer, not a return |
| `core/result.py` `_ok`, `_err` | `T \| None` | keep | `Result`'s own storage |
| parameters: `load_config(path)`, `cli.main(argv)`, the click commands' `config_path` | `T \| None = None` | keep | parameters (rule 4) |
| planned: `NextCard.execute` (§7.4) | `Result[StudyCard \| None, …]` | **convert:** `Result[Option[StudyCard], LearningDbError]` | a use-case return. `none` means the session is over |
| planned: `edit_fields` (§9) | `Result[dict[str, str] \| None, EditorFailed]` | **convert:** `Result[Option[dict[str, str]], EditorFailed]` | a public return. `none` means the user cancelled |
| planned: the `lemma_of` callback (§4.3) | `str \| None` | keep | called per token over 585k sentences in the build, and a callback across the build/runtime seam (rule 4) |
| planned: `PlanWordCards`' `entry \| None`, `NextCard`'s `deck_id \| None` | parameters | keep | parameters (rule 4) |
| planned: `learning.db` lookups by card id (§7.5, and §8.4's per-card commands) | – | the service returns `Option[Card]`; the use case calls `.ok_or(...)` with a not-found error that issue 017 or 021 names | `ok_or`'s first caller |

So in today's code only `_reap` changes, and it becomes a `Result`.
**`Option` itself has no caller in today's code**, because every current
`T | None` falls under a keep rule. Its first callers are `NextCard` (issue
010), `edit_fields` (017 or 020) and the lookups by card id (017, 021). It
lands in the slice anyway, at the user's request, so those issues start
from it.

**Tests** (in the slice, §11.3):
- `tests/unit/test_option.py`:
  - every method on Some and on `none`: `map`, `and_then`, `filter` and the
    rest apply on Some and pass `none` through;
  - `unwrap` and `expect` raise `RuntimeError` on `none`;
  - `some(None)` is Some;
  - `from_optional` of a value and of `None`;
  - `ok_or` gives `Ok` and `Err`;
  - `none()` is a single instance;
  - a pickle round trip of `none()` and `some(0)`.
- `tests/unit/test_result.py`. Harald has no unit tests for `Result` yet,
  so there is nothing to mirror. They are added in the same shape (`ok` and
  `err`, misuse of `unwrap`/`unwrap_err` raising `RuntimeError`, `map`,
  `map_err`, `and_then`, `unwrap_or`), so the two core types are tested
  alike.
- **`_reap`:** the existing build tests already cover both arms
  (`test_failing_task_publishes_nothing_and_cleans_up` at 0 and 3 workers,
  and the worker-count invariance tests). No new test.
- **`truthy-bool`** runs in the normal mypy pass over `src` and `tests`.
- **Later issues:** 010 and 017/020 assert `Option.none()` for "no card
  left" and for "cancelled" in their own tests.
- **Change 3** (§7.14): `_answer_checked`'s callback returns
  `Option[Rating]`, because "no grade" is an expected outcome.
  `known_words` returns a tuple, empty when the word is unknown, like the
  lookup results. `check_meaning` takes `first_try: str | None` and
  `previous: str | None`, a parameter with a `None` default and a nullable
  column (rule 4).

---

## 15. Issue order and where each one's decisions live

Dependencies follow the issue files. The user split issue 004 into 004a (the
single-process deterministic, atomic, versioned build; criteria unchanged)
and 004b (the parallel task graph, with the four criteria in its row).
- **004a and 004b come early,** because every later build slice must keep
  their guarantees.
- **004b lands right after 004a, before 002.** Every later build slice (002,
  003, 007, 008, 018) then adds its nodes to the parallel graph under the
  worker-count invariance tests from the start. Because 001's parse already
  runs as an inline job, 004b could also slip after 002 or 009 without
  rework, if the user prefers.
- **009 still comes before anything builds on the TUI** (010 onwards), since
  the spec's early risks must be retired first.
- **A refactor slice lands after 005 and before 006** (added 2026-10-20):
  click, the use-case layer (§11.1–§11.3) and `Option` (§14.10). 005 landed before 006,
  reversing the table's order. 006 comes next, and it extends lookup below
  the new use case.
- **Change 3 (023–027) follows 013 and 014, before studying starts on the
  phone** (D32), in the order 023, 024, 025, 026, then 027 once 200 checked
  reviews or two weeks have passed. **011 is retired**: superseded by 023
  (D25), kept as the record of what was built. 015 is independent of change
  3 and can land before or after it.

| # | Issue | Design sections it implements | Notes |
|---|---|---|---|
| 1 | 001 noun lookup | §2 layout, §3.1 (headword/entry/sense), §3.3 entry rules, §3.5 open + version, §3.7 job shape, §4.1 exact, §4.4 `lexicon/models.py` + engine factory, §6 width-adaptive renderables + width-parametrised tests (40/60/80/100), §11 import-hygiene test, §13, §14.2 `Result`, §14.9 harness | **bench step: sets up `dev/bench/` and writes the first desktop baseline** (`cold.lookup`, `warm.headword_load`). source placed by hand; fixtures from §0 records. The English parse is written as a chunk job writing a shard, then merged, running inline (`build_workers = 0`), so issue 004b adds the pool without reshaping |
| 2 | 004a deterministic, atomic, versioned build (single process) | §3.5 steps 1–11: lock, fingerprint fast path, staging, byte compare, single-rename publish, version check; §3.7 jobs run inline (`build_workers = 0`) | criteria unchanged; the 004a tests in §3.5 (`--force` twice; Ctrl-C leaves the old file; schema mismatch refused) |
| 3 | 004b parallel task graph | §3.7 graph executor, process pool (forkserver), per-worker shards, offset ids, ATTACH merges, cancellation; §3.5 determinism rules | depends on 001 and 004a. Criteria: output byte-identical for any `build_workers`; a failing task cancels the rest and nothing is published; no shard or staging file survives a failure or Ctrl-C; the build prints per-node timings |
| 4 | 002 conjugation + inflected lookup | §3.2, §3.3 forms + unmapped + separable prefix, §3.7 `verb_form_stage`/`key_stage`, §4.1 kind 1, §6 conjugation (stacked tense blocks at 40 columns, TRENNBAR badge) | |
| 5 | 009 TUI + Termux risks | §12 skeleton, §12.8 portrait layout, §14.3 | **verify on the phone and record in the issue**: (a) suspend/resume with `$EDITOR`; (b) startup time; plus three this design adds: (c) `sqlite3` FTS5 available in Termux Python; (d) lookup time with the phone-built `lexicon.db` in Termux's home, opened `immutable`; (e) installing Harald's pure-Python dependencies on Termux; (f) taps and swipes reach Textual as mouse clicks and scrolling (§12.5); (g) in **portrait**: rows available with the soft keyboard up (designed for 40×12, §12.8), and every screen rendering at the phone's real width; (h) installing the migration stack on Termux: alembic, SQLAlchemy ≥ 2.1 (pure wheel), Mako, and MarkupSafe (compiles its speedups if clang is present, else plain Python), plus one `alembic upgrade` of a scratch file; (i) run `dev/bench/bench.py --machine phone` and write `baseline-phone.json`. This records the phone baseline against the confirmed budgets and replaces the assumed 3–5× factor (§14.9) with measurements, including `cold.lookup` (ORM; no `textual`) and `cold.tui_start` (no `alembic`), checked with `python -X importtime`; (j) the timed `harald-cli build --fetch`, done on 2026-11-03 (about 200 s of fetch and 460 s of build on a Pixel 9), with peak free space, peak memory and throttling still to record (§3.8) |
| 6 | 003 fuzzy lookup | §3.3 keys, §3.7 `fuzzy` jobs + `fuzzy.merge`, §4.1 fuzzy, §4.4 candidate query, `fuzzy.py` | bench step: `warm.fuzzy_candidates`, `warm.read_3000_columns`, `warm.lookup_e2e`. measured 3.47M rows, 60 MB for the English keys, so the size lever (drop adjective-declension forms from `fuzzy_delete`) is unlikely to be needed |
| 7 | 006 full English entry | §3.3 IPA, labels, examples; §4.1 display | bench step: re-run `warm.headword_load` (examples make the entity load heavier) |
| 8 | 005 fetch, dates, attribution, coverage | §3.4, §3.6, `harald info` | fetch runs before the graph (§3.5 step 4); coverage counters come back from the parse jobs |
| 8a | refactor: click CLI, use cases and `Option` | §11.1, §11.2, §11.3, §14.10 | through the `change` door, not a spec issue; lands before 006. Bench step: `cold.lookup`, once the harness exists (§16). Until then the hand measurement in §0 stands in |
| 9 | 007 German-edition block | §3.3 German edition, §3.7 `de.read`/`de.parse`, §4.1 blocks, §4.4 German block load | Band is the fixture. Bench step: re-run `warm.headword_load` |
| 10 | 008 English → German | §3.3 English → German, §3.7 `en_translation_stage`, §4.2, §4.4 | fuzzy for English confirmed (formerly open question 7). Bench step: `use` in `warm.lookup_e2e` |
| 11 | 010 add word + meaning cards + study | §7.1 whole schema as models, §7.2, §7.3, §7.4, §7.6 Alembic `0001` + `migrate.py`, §7.7 kohle's infrastructure (`harald/core`, `harald/db`, `harald/infrastructure`), §7.8 audit trail, §8.2 hint capture plus `link_state`/`check_ack` columns, §14.2 `Result` in the TUI | the first slice to touch `learning.db`. Bench step: `warm.grade`, `warm.read_3000_entities`, `cold.tui_start` with `learning.db` |
| 12 | 011 article cards (**retired**) | §7.10 | built, then superseded by 023 on 2026-11-01 (D25): the article is part of the typed answer |
| 13 | 012 Stammformen | §5 `answer_matches`, §7.2 (`separable_prefix`, TRENNBAR badge), §12.8 | separable verbs: split forms plus the highlight (open question 5 part 2, resolved). The user dropped the badge on 2026-10-27; the 013 slice removes it (§7.12, decision 6) |
| 14 | 015 new cap + sibling burying | §7.4 | cap 20 confirmed; burying per (word, card type) (D11, D40) |
| 15 | 014 German → German cards | §7.3 German picker | checked by 025 (D17–D24) |
| 16 | 016 decks | §7.1, §7.5 | |
| 17 | 017 edit, suspend, delete | §7.5, §9 | creates `editor.py` if 020 hasn't |
| 18 | 018 Tatoeba search | §3.3 Tatoeba, §3.7 `tatoeba.parse` / `tatoeba.lemmas` / `tatoeba.merge`, §4.3, §4.4 FTS5 through `text()` | bench step: `warm.phrase_search` |
| 19 | 019 save phrase card | §7.2, §7.3 transaction | |
| 20 | 020 write phrase in `$EDITOR` | §9 | |
| 21 | 022 backup | §10, §14.2 `BackupError`, §14.3 | the explicit `harald-cli backup --to PATH` only (spec, 2026-11-05): no trigger, no retention, no setting, CLI only. Termux check: a backup into `~/storage/shared/...` while the TUI is open |
| – | change: `harald-cli prune` | §3.8, §14.1 | done in b0eabbf through the `change` door, before the build moved to where Harald runs (7eef594) |
| 22 | 021 `harald check` | §8 entire, §7.8 audited repairs, §12.8 Check screen, §11 CLI | depends on 004a and 010. Acceptance-criteria changes are listed in §8.4 |
| – | 013 per-(tense, person) cards | §7.12, §7.2; §12.3, §12.4, §12.8 for the Stammformen front without its badge | **unblocked 2026-10-27**: open question 5 part 1 is resolved in §7.12. One slice after 012, before or after 015, in five commits; the first drops the Stammformen badge. Decision 7 (per-card refusal) confirmed by the user 2026-10-27 |
| 3.1 | 023 check English → German answers | §5.1 rules 1–3 and the article, §7.1 and §7.6 (0001 in place), §7.2, §7.3, §7.4, §7.14, §8.1 gender, §12 checked frames, §12.5 tap guard | depends on 010, 013 and 014; removes the article card and recreates the dev `learning.db`; the Study preflight (F10); records the share of English senses with labels (F4). Four commits (§7.14) |
| 3.2 | 024 slips and the retry | §4.4 known-word query, §5.1 rules 4–8, §7.14 retry | records the guard's hit rate (F4). Bench step: `warm.answer_meaning` (§14.9), once the harness exists |
| 3.3 | 025 check German → German answers | §5.1, §7.2 `labels` and the per-card gender, §7.14 | records how many German definitions contain their lemma (F4) |
| 3.4 | 026 notes on senses | §7.2, §7.3, §7.14 Add word, §9 card template, §12.6, §12.8 note frames and the D42 measurement | records the measured overflow in the issue (P64); adds its Termux checks to 009 |
| 3.5 | 027 audit of checked answers | §7.14 audit, §14.1 | after 200 checked reviews or two weeks; interactive, read-only, stores nothing |
| – | 040 pick a usage first | `spec-revision-reflexive-transitive-picks.md` §3, §4 | after 039 |
| – | 041 pair picks per usage | same design, §3, §5 | after 040 |
| – | 042 changing usage drops picks | same design, §6 | after 040 |

---

## 16. Open items needing the user's decision

**Blocked:** nothing.
- Open question 5 part 1 (persons, Sie, imperative) used to block issue
  013. It was answered on 2026-10-27, on the defaults the user gave. The
  decisions, the data behind them and two deviations are in §7.12.
- Part 2: separable verbs use the split forms. The TRENNBAR highlight that
  012 shipped on the Stammformen front is dropped from Stammformen and
  conjugation cards alike, on the user's decision of 2026-10-27 (§7.12,
  decision 6). That reverses the earlier resolution on this point.

**Still open:**
- **The Core fallback's limit**, a consequence of your ORM decisions. Moving
  lookup paths to Core still imports the ORM through the declarative models,
  so it recovers only about 10% of the extra cold-start cost. If
  `cold.lookup` ever breaches its budget, the options are a Core-only table
  module for that path, or stdlib `sqlite3` for it. Each undoes one of your
  decisions, so that call stays yours.
- ~~**The spec wording for your 2026-11-01 decisions needs a revision.**~~
  **Done** in the spec revision of 2026-11-04 (631f301). The design and
  issues 023, 025 and 027 follow them:
  1. each card's gender comes from the entry its own sense came from,
     replacing "A noun's gender comes from the chosen English-edition entry
     or, when only German-edition senses are chosen, from the German entry"
     (§7.2);
  2. on proper nouns the article is optional and never changes the grade
     (§5.1);
  3. "card type" in the burying bullet is the `card_type` value, not the
     FSRS scope (§7.4);
  4. the recognised article words are der, die, das, ein, eine, einen,
     einem, einer, eines, den, dem and des, in any case; only the stored
     gender's article (or one of the word's other genders) is right, and
     any other is a wrong article (§5.1).
- **D42's "about a row" (P64)** is settled by issue 026's measurement, not
  here. §12.8 designs the four-way test and predicts, by inference, that the
  note adds one row and that a three-row example overflows by three with a
  note. Which number the reading takes is read off the recorded rows.
- **Readings change 3 took, now settled** against the code
  (`learning/answers.py`, `learning/study.py`, `tui/study.py`; checked
  2026-11-07). Code and design agree on each, so each is decided; flipping
  one is still a one-line change:
  - "the previous answer also had a wrong article" includes a missing one:
    `_had_wrong_article` tests for `wrong` or `missing`. The spec's "also
    had a wrong article" is read with the sentence before it, "a wrong or
    missing article";
  - a leading `sich` is accepted on verbs only (`_parse`, `pos == "verb"`),
    as the spec says, narrowing D2's "any lemma". It is kept when the lemma
    itself starts with `sich`;
  - `Word` labels every checked meaning card that isn't a noun with a
    gender: verbs, adjectives, proper nouns and no-gender nouns
    (`_field_label`; D16 names the no-gender noun);
  - rule 4's other-case test sees lemma rows only (`not k.inflected`), so
    `fliege` for `Fliege` passes as a slip;
  - a form of the card's own lemma is not "another word" (rule 6 skips the
    `known` rows whose lemma matches), so `Hunde` for `Hund` is Again by
    rule 7, with no retry;
  - a D19 refusal, like a retry's first try, writes nothing
    (`_answer_checked` returns before `grade_card` when there is no
    rating), so the audit can't count refusals, although the brief's Round
    10 expected it to (§14.8).
- **One gap the code check found: `sich` is matched case-sensitively.**
  `_parse` drops `sich` only when it is typed exactly `sich`, while articles
  are matched in any case because an autocapitalising keyboard types
  `Der Hund` (§5.1). So `Sich beeilen` for `beeilen` is Again (no known
  key, and 5 edits), while `Beeilen` alone passes as a case slip and
  `Der Hund` passes (run against `check_meaning`). Recommendation: casefold
  `sich` as the articles are, a one-line change in `_parse` through the
  `change` door. Whether Termux's keyboard autocapitalises at all is one of
  issue 009's checks; the decision is yours either way.
- **Spec points change 3 does not cover:** none left. Your decisions of
  2026-11-01 closed the four that were listed (gender per card, articles on
  proper nouns, "card type" in burying, the recognised article words);
  their spec wording landed on 2026-11-04 (above).
- **Measurements the brief names** (F4, F5): the share of English senses
  with labels (issue 023), the guard's hit rate on single-edit typos (024),
  German definitions containing their own lemma (025), and the Termux
  checks in 009: autocorrect and autocapitalisation, the keyboard through
  check, retry and Next, taps on `Check (enter)` and `h Note`, and the note
  box with the keyboard up.
- ~~**Typed checking of `meaning_en_de` and `meaning_de_de` answers**~~
  **Resolved 2026-11-01** by the spec revision (change 3; §5.1, §7.14). It
  was raised with §7.13 on 2026-10-28. What stays from the findings below:
  D2 (a leading `sich`, now on verbs only), D3 (the conjugation check's
  reflexive pronoun: decided, built by a separate `change`) and D4 (the
  suspect auxiliaries are accepted). The findings, as recorded before the
  revision:
  - (checked 2026-10-30 against the real `lexicon.db`: simple reflexive verbs
    are stored with a bare lemma. `freuen` and `beeilen` are in the lexicon,
    and `sich freuen` and `sich beeilen` match nothing. Reflexivity is a
    `[reflexive]` label on the sense. Of 10,981 verb entries, 1,060 have a
    reflexive sense and 342 have only reflexive senses. The 49 verb headwords
    that do start with `sich` are idioms (`sich auf den Weg machen`), and
    their conjugation forms carry the pronoun (`werde mich auf den Weg
    machen`). For an English → German check this means:
    - the stored answer is the bare lemma, so `beeilen` would be marked right
      and `sich beeilen`, which a learner of a reflexive-only verb would
      likely type, would be marked wrong unless the checker accepts a leading
      `sich`;
    - the only record of whether a sense is reflexive is the free-text label,
      so a checker that accepts the bare lemma with an optional `sich` needs
      no new data;)
  - (checked 2026-10-30, two rough edges in the conjugation cards of
    reflexive verbs:
    - the stored forms of simple reflexive verbs have no reflexive pronoun
      (`freue`, `beeile`), so a learner who types `freue mich` is marked
      wrong, while the card says to type the form without the pronoun;
    - the data has a suspect auxiliary for some of them. `beeilen` has
      `bin beeilt` in the Perfekt, and `verschulden` looks similar. Of the 342
      reflexive-only verbs, six have `bin`: `ausgehen`, `verkriechen`,
      `hinknien` and `festlaufen` look right for `sein` and `beeilen` and
      `verschulden` look wrong, which is a reading, not a check against a
      dictionary. A card expects what the data says, so a learner who types
      the correct `habe` form is marked wrong for a wrong entry. Whether to
      correct this in the build is answered below;)
  - (decided 2026-10-30: the conjugation check accepts the reflexive
    pronoun. `check_conjugation` compares the typed text with the stored
    forms of the slot; it will also accept each stored form with the pronoun
    for that person put after the first word: 1sg `mich`, 2sg `dich`, 3sg
    `sich`, 1pl `uns`, 2pl `euch`, 3pl `sich`. That covers `freue mich`,
    `habe mich gefreut`, `werde mich freuen` and `rufe mich an`. It only
    widens what is accepted, so no answer that is right today turns wrong.
    It needs the card to know that the verb is reflexive, or `koche mich`
    would be accepted for `kochen`. That is a new field in the conjugation
    card's content, set when the card is made from the sense labels (any
    reflexive sense counts, so a verb like `freuen`, with reflexive and
    other senses, accepts both forms). Existing cards lack the field and
    read as not reflexive, so they keep today's behaviour. It does not touch
    the suspect auxiliaries in the data. Built 2026-11-07 by
    `change/reflexive-conjugation`;)
  - (decided 2026-10-30: the suspect auxiliaries in the data, `bin beeilt`
    and the like, are accepted as they are, since about two entries of 342
    reflexive-only verbs are affected;)
  - (decided 2026-10-30, for the typed meaning check if the spec allows it:
    accept the lemma with an optional leading `sich`, so `beeilen` and
    `sich beeilen` are both right. It needs no new data, because the lemma
    is stored bare. It does not need the reflexive field above, and it
    would accept `sich kochen` for `kochen`, which is wrong German and
    harmless in a recall check;)
  - (done in 7bbf142: the `meaning_de_de` face was the wrong way round,
    showing the word on the front and the definition on the back; it now
    shows the definition and asks for the word, as §7.2 says;)
  - the attempts stored since §7.13 would let a checker be tried against
    real answers before it grades anything. (Not used: D26 grades from the
    first review, and no self-graded English → German or German → German
    review exists, D9.)
- **Small follow-ups to §7.13**, code changes for the `change` door:
  - (done in 13fc268: at 40×12 the empty attempt pushed the back below the
    fold. Dropping the blank lines under `-short` fitted it, so heading,
    word and part of speech stay on separate rows, unlike the frames, and
    `assert_inside` now catches a body that needs scrolling;)
  - (done with §7.13: the two grade buttons take `1fr`, and the space
    binding reads "Next");
  - (new, measured 2026-11-01: a session's first card renders its front with
    its blank lines at 40×12, because `_show()` runs before the screen has
    `-short`; every later redraw drops them. It costs two rows on the first
    front. A fix for 023's face work or the `change` door;)
  - (new: Show answer is exempt from the 300 ms tap guard, so a double tap
    on Next can grade the next card's empty attempt Again. 023 extends the
    guard to every study button, §12.5.)

**Spec and doc wording that must change** (user-owned):
- ~~**80 columns → portrait 40**~~ and ~~**old database names**~~: done in
  the spec, AGENTS.md and the issues. Generic "the dictionary" wording is
  left in spec lines 9, 16 and 31; "Dictionary mode" (line 40) names a mode
  and can stay.
- **Mobile first and the explicit backup** are in the spec (2026-11-04 and
  2026-11-05). Three issues still describe the desktop-and-sync setup:
  - 004a, criterion 1: drop the clause about the sync channel having
    nothing to resend;
  - 009, the timed-build item: the build ran with `--fetch` on 2026-11-03
    (about 200 s and 460 s on a Pixel 9), building on the phone is
    supported, and what is left to record is peak free space, peak memory
    and throttling (§3.8);
  - 022: the title and criteria become the explicit `backup --to PATH` of
    §10, with its Termux check and the restore steps for the user docs.
- **The spec's Goals list `lookup`, `build` and `check` as the plain CLI
  commands.** `prune` and `backup --to PATH` are named only in its Technical
  Approach; adding them to the Goals list is spec wording for you.
- **Proper nouns:** the spec is silent on them, so nothing needs to change,
  apart from the optional article on names decided on 2026-11-01, which
  the spec carries since 2026-11-04.
- **Issue 021's acceptance criteria** need the six changes listed in §8.4.
  Its "keeps a card's `note` and labels" is read in §8.3 as "loses
  neither".
- **Issue 013:** done. Line 3 points at §7.12 and the acceptance criteria
  carry the clarifications. The spec now marks open question 5 resolved.

**Notes, informational:**
- **`Option` has no caller in today's code** (§14.10). Every current
  `T | None` is a data-record field, a parameter, a private helper or a hot
  kernel. Its first callers are `NextCard` (010), `edit_fields` (017/020)
  and the lookups by card id. In the slice, the one conversion is
  `Jobs._reap`, and it becomes a `Result`.
- **The bench harness isn't in the repository.** §15 gives issue 001 the
  job of creating `dev/bench/` and the first desktop baseline, and gives
  later slices bench steps. But `dev/bench/` does not exist, so none of
  those steps has run. The click cost in §0 was measured by hand instead.
- **The first build after the refactor slice reruns the graph** and
  publishes nothing (§11.3), because the fingerprint covers every `.py`
  file.
- **The bench steps change issue scope** (§15). Issue 001 gains the harness
  and the first baseline. Issue 009's checklist item (i) becomes "write
  `baseline-phone.json`". Issues 003, 006, 007, 008, 010 and 018 re-run
  their metrics.
- **Issue 001's shape.** The English parse is a chunk job writing a shard
  from day one, run inline, so issue 004b only adds the pool.
- **The SQLAlchemy pin** is `>=2.1`, newer than kohle's 2.0.46, because 2.0
  pulls greenlet (compiled) on the phone's aarch64.
- **The build speedup is an estimate.** About 2.5× end to end, from
  measured components (§3.7); issue 004b measures the real figure.
- **One behaviour change.** A failing `learning.db` write shows an error and
  keeps the session going, instead of crashing the TUI.
- **Self-graded cards take a typed attempt and offer only Again and Good**
  (§7.13, 2026-10-28). That reverses §12.5's keyboard-down rationale for
  them and drops Hard and Easy from the study screen.

**Gaps found while designing, decided here but worth a veto:**
- **Separable-verb conjugation fronts** (§7.12, decision 6). The front
  shows `ich [ ]`, not `ich rufe … an`, which would give away the answer.
  Prefix-last applies to the simple tenses only, because the data joins the
  prefix in compound ones.
- **All 14 finite tenses are offered, none pre-selected** (§7.12,
  decision 3).
- **Sibling burying slows conjugation cards** to one a day per verb once
  015 lands (§7.12). Burying per (word, card type) doesn't change that,
  because they all share the type `conjugation`.
- **Where `T | None` stays** (§14.10, rule 4). Data-record fields, mapped
  columns, parameters with a `None` default, private helpers and hot paths
  keep `T | None`, and `Option` is required only at public and use-case
  returns. Making fields `Option` as well would mean converting at every
  SQLAlchemy, JSON and rendering boundary.
- **"Answered correctly"** in the summary means a card whose first grade in
  the session was not Again. "Reviewed" counts distinct cards.
- **Context on German → English cards.** Each meaning card copies the
  sense's first translated example as context, so several cards of one word
  don't show identical fronts.
- **Homograph hints.** Stammformen and conjugation cards copy a hint gloss,
  so the two umfahren verbs don't share identical fronts (§7.2, §12.6). The
  article card did the same for Band n/m/f until it was retired; the
  English → German front tells Band's entries apart by their gloss.
- **Gender comes back into `check`** (§8.1). With the article card gone,
  meaning cards of nouns are flagged when the gender changes upstream,
  because it changes their checked answer, and accepting it resets their
  schedule by default.
- **Touch buttons in Study**, with a 300 ms guard against double taps (§12.5,
  §12.8).
- **Extra CLI commands.** The design adds `phrase` and `info`, and the
  `check` subcommands of §8.4. `prune` (§3.8, built) and `backup --to PATH`
  (§10) are in the spec's Technical Approach but not in its Goals' CLI list
  (above).
- **Backup** (§10): CLI only, with no TUI entry; a missing PATH is refused,
  not created; names are stamped in UTC; leftover partials of killed runs
  are deleted from PATH, matching Harald's own names only.
- **The Tatoeba licence** is displayed as CC BY 2.0 FR, the precise form of
  the spec's "CC-BY".
- **Where files live on the phone** (§13). Everything Harald owns stays in
  Termux's private home; only a backup's PATH may sit in shared storage,
  for another app to pick up.
- **Check scheduling defaults** (§8.3). Accepting upstream changes resets
  the schedule of checked cards whose answer changed and keeps it for
  self-graded cards, overridable per repair.
- **Grades are audited** (§7.8), measured at +0.2–0.9 ms per grade, so that
  a future undo walks one log.

**Confirmed by the user** (no longer open):
- kohle's `Option`, ported to `harald/core/option.py` with the convention
  of §14.10, in the refactor slice (2026-10-24). This reverses its earlier
  rejection in §14.7 item 5 and §14.8;
- click for the CLI and the `use_cases/` package (§11.1–§11.3), confirmed
  2026-10-24. They reverse §14.6's argparse decision and §7.7's
  domain-module layout for use cases;
- every use case is a class with `execute()`, in kohle's `UnitOfWork` call
  shape (§11.2), 2026-10-24;
- one date per source in `harald info` is the newest trusted date among
  its files (§3.6), 2026-10-24;
- **AGENTS.md states the layering: resolved 2026-10-24.** The main session
  makes the edit at the user's request. Suggested sentence for its Context
  section: "Code is layered front-ends (`cli.py`, `tui/`) → `use_cases/` →
  `lexicon/`, `learning/`, `build/` → `infrastructure/`, `db/`, `core/`.
  Front-ends call only use cases; only the per-database packages touch a
  session, a connection or a file." The Overrides entry for the six
  broad-catch seams (§14.2) is already in AGENTS.md and needs no change,
  because no seam moved;
- portrait TUI at 40 columns (§12.8);
- two-step Lookup; no interval previews;
- the 12-row floor, to be measured in issue 009 in portrait with the
  keyboard up;
- the audit trail retained (§7.8);
- proper nouns imported (§3.3);
- `check` in CLI and TUI with three repair actions (§8);
- separable verbs split. The highlight confirmed for 012 was withdrawn on
  2026-10-27: no badge on Stammformen or conjugation cards, no trennbar
  tick, no `an|rufen` on the meaning card, and the conjugation front is
  `infinitive - hint`, tense, `ich [ ]` (§7.12, decision 6). Lookup keeps
  its badge;
- ~~backups after each session and on exit, plus `harald backup`, keeping
  10~~: withdrawn by the spec on 2026-11-05 for the explicit `harald-cli
  backup --to PATH` only (§10);
- a daily cap of 20; fuzzy matching for German and English → German but
  not phrases (D10, D39);
- sibling burying per (word, card type) (D11, D40);
- correct → Good, wrong → Again, for Stammformen and conjugation cards.
  **Amended for checked meaning cards on 2026-10-30 (D8):** the meaning
  check grades Again, Hard or Good (§5.1), with Hard only from the article
  and the second try;
- typed checking of English → German and German → German answers, the
  article in the noun's answer with the article card retired, and a note
  per sense: the spec revision of 2026-11-01 (D6–D44, change 3);
- on 2026-11-01, after the design step: gender per card from its own
  sense's entry; an optional article on proper nouns; "card type" in
  burying as the `card_type` value; the twelve recognised article words,
  any but the right definite article being a wrong article; and an
  interactive audit that stores nothing (§5.1, §7.2, §7.4, §7.14);
- the 04:00 day boundary;
- a missing `lexicon.db` refused at startup;
- the budgets; the `Result` path; the shared package as user-owned and
  informational; the 004a/004b split;
- issue 010's Alembic criterion.

## Issue 007 notes (2026-10-25)

As implemented in af41b34; the open items need a decision before they stop being open.

- **Schema version 6.** 007 added the German-edition tables (`de_*`), so an existing `lexicon.db` is rebuilt.
- **`de_example` ids use an offset rule:** each chunk's example count gives `example_off`, ids are `example_off + local_id`, independent of shard order (tested with 1-byte chunks and 2 workers).
- **German edition is optional:** a build without `de-extract.jsonl.gz` succeeds with no German blocks and no `de.read+parse` timing. Open: should a missing file be an error instead?
- **Editions parse serially.** Phase 1 says English and German parse at once, but `Jobs.run` drives one stream at a time. Output is identical; only the build is slower. Open: add an interleaving mechanism or amend phase 1.
- **German-only words** are searchable and render a bare title line (lemma, pos) above the German blocks.
- **Richness** counts English senses plus German senses that have an index; heading senses do not count.
- **Label rule assumes English-vocabulary gender tags** (`masculine`, `feminine`, `neuter`) and reuses the English `LABELS` for sense labels. Unverified against a real `de-extract` dump; check on the first full build. Only `pos == "noun"` gets an article.
- **German-edition form-of entries are skipped** and add no index forms. Open: should they?
- **Open from issue 006:** English `example` ids still come from shard attach order, which follows worker pids, so output may not be byte-identical across worker counts on real data. The fix mirrors `de_example`: an `example_off`.
- **`dev/bench/` does not exist**, so the `warm.headword_load` re-run was not done.
- **Convention (AGENTS.md):** absent values return `core.option.Option`; use cases open the lexicon themselves and return `Result`.
