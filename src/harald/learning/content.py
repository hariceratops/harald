from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from harald.lexicon.model import PERSONS, TENSES, Entry, GermanEntry, Headword

_GENDER_OF_ARTICLE = {"der": "m", "die": "f", "das": "n"}


@dataclass(frozen=True)
class WordHint:
    lemma: str
    pos: str
    discriminator: str


@dataclass(frozen=True)
class NewCard:
    card_type: str
    content: dict[str, Any]


@dataclass(frozen=True)
class Refusal:
    card_type: str
    missing: tuple[str, ...]


@dataclass(frozen=True)
class CardPlan:
    word_hint: WordHint
    cards: tuple[NewCard, ...]
    refusals: tuple[Refusal, ...] = ()
    held_tenses: tuple[str, ...] = ()


def _discriminator(pos: str, entry: Entry) -> str:
    if pos == "noun":
        return f"{entry.gender}|{entry.plural or ''}"
    if pos == "verb" and entry.principal_parts and entry.principal_parts.part2:
        return entry.principal_parts.part2
    return ""


def _german_entry_gender(entry: GermanEntry) -> str:
    article, _, lemma = entry.label.partition(" ")
    genders = {_GENDER_OF_ARTICLE.get(a) for a in article.split("/")}
    if not lemma or None in genders:
        return ""
    return "".join(g for g in "mfn" if g in genders)


def _first_translated_example(entry: Entry, sense_index: int) -> dict[str, str] | None:
    for ex in entry.senses[sense_index].examples:
        if ex.translation and not ex.quotation:
            return {"text": ex.text, "translation": ex.translation}
    return None


def word_hint(headword: Headword, entry_index: int | None) -> WordHint:
    entry = headword.entries[entry_index] if entry_index is not None else None
    return WordHint(
        headword.lemma, headword.pos, _discriminator(headword.pos, entry) if entry else ""
    )


def conjugation_tenses(content: dict[str, Any]) -> tuple[str, ...]:
    """The tense stems of a conjugation card, in the order of `TENSES`."""
    stems = {slot.rsplit(".", 1)[0] for slot in content["slots"]}
    return tuple(stem for stem, _ in TENSES if stem in stems)


def _conjugation_card(
    headword: Headword,
    entry: Entry | None,
    en_senses: Sequence[int],
    de_senses: Sequence[tuple[int, int]],
    tenses: Collection[str],
) -> tuple[list[NewCard], list[Refusal]]:
    forms = entry.conjugation if entry else {}
    if entry is not None and en_senses:
        hint = entry.senses[en_senses[0]].gloss
    elif de_senses:
        hint = headword.german[de_senses[0][0]].senses[de_senses[0][1]].gloss
    else:
        hint = entry.senses[0].gloss if entry is not None and entry.senses else ""
    slots: dict[str, list[str]] = {}
    missing: list[str] = []
    for stem, name in TENSES:
        if stem not in tenses:
            continue
        gaps = []
        for suffix, label in PERSONS:
            slot = f"{stem}.{suffix}"
            if not forms.get(slot):
                gaps.append(label)
                continue
            slots[slot] = list(forms[slot])
        if gaps:
            what = "all persons" if len(gaps) == len(PERSONS) else ", ".join(gaps)
            missing.append(f"{name} ({what})")
    refusals = [Refusal("conjugation", tuple(missing))] if missing else []
    if not slots:
        return [], refusals
    content: dict[str, Any] = {
        "infinitive": headword.lemma,
        "hint": hint,
        "separable_prefix": (entry.separable_prefix if entry else "") or "",
        "slots": slots,
    }
    # Any reflexive sense counts: `freuen` accepts both `freue` and `freue mich`.
    if entry is not None and any("reflexive" in s.labels for s in entry.senses):
        content["reflexive"] = True
    return [NewCard("conjugation", content)], refusals


def plan_word_cards(
    headword: Headword,
    entry_index: int | None,
    en_senses: Sequence[int],
    de_senses: Sequence[tuple[int, int]],
    tenses: Sequence[str] = (),
    en_notes: Mapping[int, str] | None = None,
    de_notes: Mapping[tuple[int, int], str] | None = None,
    held_tenses: Collection[str] = (),
) -> CardPlan:
    """Picks are positions: `en_senses` into the chosen entry's senses, `de_senses` as
    (German entry, sense) into `headword.german`. `tenses` are stems from `TENSES`; their
    conjugation card does not depend on the senses picked. Notes are keyed like the picks and
    only reach senses that are being planned; an empty note is no note. `held_tenses` are those of
    the verb's live conjugation card: ticking more tenses plans a card that covers both."""
    en_notes = en_notes or {}
    de_notes = de_notes or {}
    entry = headword.entries[entry_index] if entry_index is not None else None
    gender = entry.gender if entry else ""
    hint = word_hint(headword, entry_index)
    cards: list[NewCard] = []

    if entry is not None:
        for i in en_senses:
            sense = entry.senses[i]
            content: dict[str, Any] = {
                "lemma": headword.lemma,
                "pos": headword.pos,
                "gender": gender,
                "gloss": sense.gloss,
                "labels": list(sense.labels),
            }
            example = _first_translated_example(entry, i)
            if example:
                content["example"] = example
            if en_notes.get(i):
                content["note"] = en_notes[i]
            cards.append(NewCard("meaning_de_en", content))
            cards.append(NewCard("meaning_en_de", dict(content)))

    for de_entry, i in de_senses:
        sense_de = headword.german[de_entry].senses[i]
        if sense_de.index is None:
            continue
        de_content: dict[str, Any] = {
            "lemma": headword.lemma,
            "pos": headword.pos,
            "gender": _german_entry_gender(headword.german[de_entry]),
            "definition": sense_de.gloss,
            "labels": list(sense_de.labels),
        }
        if de_notes.get((de_entry, i)):
            de_content["note"] = de_notes[(de_entry, i)]
        cards.append(NewCard("meaning_de_de", de_content))

    refusals: list[Refusal] = []
    if headword.pos == "verb" and (en_senses or de_senses):
        first = (
            entry.senses[en_senses[0]].gloss
            if entry is not None and en_senses
            else headword.german[de_senses[0][0]].senses[de_senses[0][1]].gloss
        )
        parts = entry.principal_parts if entry else None
        missing = tuple(
            label
            for label, form in (
                ("Präsens", parts and parts.pres3sg),
                ("Präteritum", parts and parts.pret),
                ("Partizip II", parts and parts.part2),
                ("auxiliary", parts and parts.auxiliaries),
            )
            if not form
        )
        if entry is None or parts is None or missing:
            refusals.append(Refusal("stammformen", missing))
        else:
            cards.append(
                NewCard(
                    "stammformen",
                    {
                        "infinitive": headword.lemma,
                        "hint": first,
                        "pres3sg": parts.pres3sg,
                        "preterite": parts.pret,
                        "participle": parts.part2,
                        "auxiliaries": list(parts.auxiliaries),
                        "separable_prefix": entry.separable_prefix or "",
                    },
                )
            )
    if headword.pos == "verb" and tenses:
        extra, extra_refusals = _conjugation_card(
            headword, entry, en_senses, de_senses, {*tenses, *held_tenses}
        )
        cards.extend(extra)
        refusals.extend(extra_refusals)
    return CardPlan(hint, tuple(cards), tuple(refusals))
