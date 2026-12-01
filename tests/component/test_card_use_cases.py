import json
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from fsrs import Rating

from harald.core.option import Option
from harald.core.result import Result
from harald.learning.answers import ARTICLES
from harald.learning.content import CardPlan, plan_word_cards
from harald.learning.errors import LearningDbError
from harald.learning.study import SummaryCounts
from harald.lexicon.errors import LexiconError
from harald.lexicon.model import Headword, PrincipalParts
from harald.use_cases.cards import CreateWordCards, PlanWordCards
from harald.use_cases.lexicon import LoadHeadword
from harald.use_cases.study import (
    AnswerConjugation,
    AnswerMeaning,
    MeaningCheck,
    MeaningGraded,
    NextCard,
    NoArticleStored,
    SessionSummary,
    TryAgain,
)
from tests.conftest import Workspace

NOW = datetime(2026, 10, 26, 9, 0, tzinfo=UTC)


def _headword(ws: Workspace, lemma: str, pos: str = "noun") -> Headword:
    return LoadHeadword(ws.config).execute(lemma, pos).unwrap().unwrap()


def _rows(ws: Workspace, sql: str) -> list[tuple[object, ...]]:
    with sqlite3.connect(ws.config.learning_db) as db:
        return db.execute(sql).fetchall()


def test_each_english_sense_gives_a_de_en_and_an_en_de_card(built: Workspace) -> None:
    hund = _headword(built, "Hund")

    plan = PlanWordCards(built.config).execute(hund, 0, [0, 1], []).unwrap()

    assert [c.card_type for c in plan.cards] == [
        "meaning_de_en",
        "meaning_en_de",
        "meaning_de_en",
        "meaning_en_de",
    ]
    assert plan.word_hint.lemma == "Hund"
    assert plan.word_hint.discriminator == "m|Hunde"


def test_german_edition_senses_give_de_de_cards(built: Workspace) -> None:
    band = _headword(built, "Band")

    plan = PlanWordCards(built.config).execute(band, None, [], [(0, 0), (0, 1), (0, 2)]).unwrap()

    # (0, 1) is a heading line and cannot be picked
    assert [c.card_type for c in plan.cards] == ["meaning_de_de", "meaning_de_de"]
    assert plan.cards[0].content["definition"] == "dasjenige, was verbindet oder verknüpft"
    assert plan.word_hint.discriminator == ""


def test_german_only_headword_can_be_added(built: Workspace) -> None:
    fernweh = _headword(built, "Fernweh")

    plan = PlanWordCards(built.config).execute(fernweh, None, [], [(0, 0)]).unwrap()
    ids = CreateWordCards(built.config).execute(plan, NOW).unwrap()

    assert len(ids) == 1
    assert _rows(built, "SELECT lemma, pos, discriminator FROM word") == [("Fernweh", "noun", "")]


def test_cards_store_their_own_copy_and_no_lexicon_ids(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    plan = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()

    CreateWordCards(built.config).execute(plan, NOW).unwrap()

    card = next(c for c in plan.cards if c.card_type == "meaning_de_en")
    assert card.content["gloss"] == "dog (Canis familiaris)"
    assert card.content["gender"] == "m"
    assert card.content["example"]["translation"] == "The dog barks."
    stored = _rows(built, "SELECT card_type, content FROM card ORDER BY id")
    assert [t for t, _ in stored] == ["meaning_de_en", "meaning_en_de"]
    assert all('"gloss": "dog (Canis familiaris)"' in str(c) for _, c in stored)
    columns = [r[1] for r in _rows(built, "PRAGMA table_info(card)")]
    assert not any("lexicon" in c or "sense" in c for c in columns)


def test_creating_cards_is_one_audited_transaction(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    plan = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()

    ids = CreateWordCards(built.config).execute(plan, NOW).unwrap()

    assert len(ids) == 2
    assert _rows(built, "SELECT COUNT(*) FROM operation_groups") == [(1,)]
    assert _rows(built, "SELECT entity_type, action FROM operations ORDER BY id") == [
        ("word", "create"),
        ("card", "create"),
        ("card", "create"),
    ]
    assert _rows(built, "SELECT COUNT(*) FROM card WHERE last_review IS NULL") == [(2,)]


def test_already_live_cards_are_dropped_from_a_new_plan(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    first = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()
    CreateWordCards(built.config).execute(first, NOW).unwrap()

    again = PlanWordCards(built.config).execute(hund, 0, [0, 1], []).unwrap()

    assert [c.card_type for c in again.cards] == ["meaning_de_en", "meaning_en_de"]
    assert {c.content["gloss"] for c in again.cards} == {"hound (any dog used for hunting)"}


def test_second_add_reuses_the_word_row(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    for sense in (0, 1):
        plan = PlanWordCards(built.config).execute(hund, 0, [sense], []).unwrap()
        CreateWordCards(built.config).execute(plan, NOW).unwrap()

    assert _rows(built, "SELECT COUNT(*) FROM word") == [(1,)]
    assert _rows(built, "SELECT COUNT(*) FROM card") == [(4,)]


def test_homographs_get_separate_word_rows(built: Workspace) -> None:
    band = _headword(built, "Band")
    for entry in (0, 1):
        plan = PlanWordCards(built.config).execute(band, entry, [0], []).unwrap()
        CreateWordCards(built.config).execute(plan, NOW).unwrap()

    assert _rows(built, "SELECT discriminator FROM word ORDER BY id") == [
        ("n|Bänder",),
        ("m|Bände",),
    ]


def test_deleted_cards_are_not_dedupe_targets_nor_studied(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    plan = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()
    CreateWordCards(built.config).execute(plan, NOW).unwrap()
    with sqlite3.connect(built.config.learning_db) as db:
        db.execute("UPDATE card SET deleted_at = '2026-10-26 08:00:00'")

    again = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()
    nxt = NextCard(built.config).execute(NOW)

    assert len(again.cards) == 2
    assert nxt.unwrap() == Option.none()


def test_a_noun_with_no_sense_picked_gets_no_cards(built: Workspace) -> None:
    hund = _headword(built, "Hund")

    plan = PlanWordCards(built.config).execute(hund, 0, [], []).unwrap()

    assert plan.cards == ()
    assert plan.refusals == ()


def test_a_verb_gets_one_stammformen_card_with_its_copied_content(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")

    plan = PlanWordCards(built.config).execute(anrufen, 0, [0], []).unwrap()

    stamm = [c for c in plan.cards if c.card_type == "stammformen"]
    assert [c.content for c in stamm] == [
        {
            "infinitive": "anrufen",
            "hint": "to call; to phone",
            "pres3sg": "ruft an",
            "preterite": "rief an",
            "participle": "angerufen",
            "auxiliaries": ["haben"],
            "separable_prefix": "an",
        }
    ]
    assert plan.refusals == ()


def test_a_second_sense_added_later_does_not_add_a_second_stammformen_card(
    built: Workspace,
) -> None:
    laufen = _headword(built, "laufen", "verb")
    entry = laufen.entries[0]
    two = replace(
        laufen,
        entries=(
            replace(entry, senses=(*entry.senses, replace(entry.senses[0], gloss="to race"))),
        ),
    )
    for sense in (0, 1):
        plan = PlanWordCards(built.config).execute(two, 0, [sense], []).unwrap()
        CreateWordCards(built.config).execute(plan, NOW).unwrap()

    assert _rows(built, "SELECT COUNT(*) FROM card WHERE card_type = 'stammformen'") == [(1,)]


def test_a_verb_with_missing_forms_refuses_stammformen_and_names_them(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    entry = anrufen.entries[0]
    gaps = replace(entry, principal_parts=PrincipalParts("ruft an", None, "angerufen", ()))
    gappy = replace(anrufen, entries=(gaps,))

    plan = PlanWordCards(built.config).execute(gappy, 0, [0], []).unwrap()

    assert [c.card_type for c in plan.cards] == ["meaning_de_en", "meaning_en_de"]
    assert [(r.card_type, r.missing) for r in plan.refusals] == [
        ("stammformen", ("Präteritum", "auxiliary"))
    ]
    assert len(CreateWordCards(built.config).execute(plan, NOW).unwrap()) == 2


def test_a_verb_with_no_principal_parts_names_every_form(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    bare = replace(anrufen, entries=(replace(anrufen.entries[0], principal_parts=None),))

    plan = PlanWordCards(built.config).execute(bare, 0, [0], []).unwrap()

    assert [r.missing for r in plan.refusals] == [
        ("Präsens", "Präteritum", "Partizip II", "auxiliary")
    ]


def _conjugation(plan: CardPlan) -> dict[str, Any]:
    cards = [c for c in plan.cards if c.card_type == "conjugation"]
    assert len(cards) <= 1
    return cards[0].content if cards else {}


def _slots(*stems: str) -> list[str]:
    return [f"{stem}.{p}" for stem in stems for p in ("1sg", "2sg", "3sg", "1pl", "2pl", "3pl")]


def test_the_chosen_tenses_give_one_card_with_a_field_per_person(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")

    plan = (
        PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.perf", "ind.pres"]).unwrap()
    )

    assert [c.card_type for c in plan.cards] == ["conjugation"]
    content = _conjugation(plan)
    assert {k: v for k, v in content.items() if k != "slots"} == {
        "infinitive": "anrufen",
        "hint": "to call; to phone",
        "separable_prefix": "an",
    }
    # the tense list's order, not the order the rows were ticked
    assert list(content["slots"]) == _slots("ind.pres", "ind.perf")
    assert content["slots"]["ind.pres.1sg"] == ["rufe an"]
    assert content["slots"]["ind.perf.1sg"] == ["habe angerufen"]
    assert plan.refusals == ()
    assert len(CreateWordCards(built.config).execute(plan, NOW).unwrap()) == 1


def test_a_conjugation_card_does_not_need_a_sense(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")

    plan = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.pret"]).unwrap()

    assert [c.card_type for c in plan.cards] == ["conjugation"]
    assert plan.cards[0].content["hint"] == "to call; to phone"
    assert plan.refusals == ()


def test_a_verb_with_a_reflexive_sense_marks_its_conjugation_card_reflexive(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    entry = anrufen.entries[0]
    senses = (replace(entry.senses[0], labels=("reflexive",)), *entry.senses[1:])
    sich_anrufen = replace(anrufen, entries=(replace(entry, senses=senses),))

    plain = PlanWordCards(built.config).execute(anrufen, 0, [0], [], ["ind.pres"]).unwrap()
    plan = PlanWordCards(built.config).execute(sich_anrufen, 0, [0], [], ["ind.pres"]).unwrap()

    assert "reflexive" not in _conjugation(plain)
    assert _conjugation(plan)["reflexive"] is True


def test_a_third_person_only_verb_gets_a_card_of_those_fields_and_names_the_rest(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    forms = {
        s: f
        for s, f in anrufen.entries[0].conjugation.items()
        if s.endswith((".3sg", ".3pl")) and s.startswith("ind.pres")
    }
    nieseln = replace(anrufen, entries=(replace(anrufen.entries[0], conjugation=forms),))

    plan = (
        PlanWordCards(built.config).execute(nieseln, 0, [0], [], ["ind.pres", "ind.pret"]).unwrap()
    )

    assert list(_conjugation(plan)["slots"]) == ["ind.pres.3sg", "ind.pres.3pl"]
    assert [(r.card_type, r.missing) for r in plan.refusals] == [
        ("conjugation", ("Präsens (ich, du, wir, ihr)", "Präteritum (all persons)"))
    ]
    assert len(CreateWordCards(built.config).execute(plan, NOW).unwrap()) == 4


def test_a_verb_without_a_table_refuses_the_card_and_names_every_chosen_tense(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    bare = replace(anrufen, entries=(replace(anrufen.entries[0], conjugation={}),))

    plan = PlanWordCards(built.config).execute(bare, 0, [0], [], ["ind.pres", "ind.pret"]).unwrap()

    assert _conjugation(plan) == {}
    assert [r.missing for r in plan.refusals] == [
        ("Präsens (all persons)", "Präteritum (all persons)")
    ]


def test_a_german_only_verb_refuses_its_tenses(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    german_only = replace(anrufen, entries=())

    plan = PlanWordCards(built.config).execute(german_only, None, [], [], ["ind.perf"]).unwrap()

    assert [r.missing for r in plan.refusals] == [("Perfekt (all persons)",)]


def test_a_two_auxiliary_perfekt_slot_keeps_both_forms(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    forms = {**anrufen.entries[0].conjugation, "ind.perf.1sg": ("habe gefahren", "bin gefahren")}
    fahren = replace(anrufen, entries=(replace(anrufen.entries[0], conjugation=forms),))

    plan = PlanWordCards(built.config).execute(fahren, 0, [0], [], ["ind.perf"]).unwrap()

    assert _conjugation(plan)["slots"]["ind.perf.1sg"] == ["habe gefahren", "bin gefahren"]


def test_a_conjugation_card_for_the_same_tenses_is_not_added_whatever_its_forms_or_hint(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    first = PlanWordCards(built.config).execute(anrufen, 0, [0], [], ["ind.pres"]).unwrap()
    CreateWordCards(built.config).execute(first, NOW).unwrap()
    entry = anrufen.entries[0]
    changed = replace(
        anrufen,
        entries=(
            replace(
                entry,
                senses=(replace(entry.senses[0], gloss="to ring"),),
                conjugation={**entry.conjugation, "ind.pres.1sg": ("rufe telefonisch an",)},
            ),
        ),
    )

    for tenses in (["ind.pres"], []):
        again = PlanWordCards(built.config).execute(changed, 0, [], [], tenses).unwrap()
        assert again.cards == ()


def test_the_plan_holds_the_tenses_of_the_live_conjugation_card(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    before = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.perf", "ind.pres"])
    assert before.unwrap().held_tenses == ()
    CreateWordCards(built.config).execute(before.unwrap(), NOW).unwrap()

    held = PlanWordCards(built.config).execute(anrufen, 0, [], [], []).unwrap()
    other = PlanWordCards(built.config).execute(_headword(built, "laufen", "verb"), 0, [], [], [])

    assert held.held_tenses == ("ind.pres", "ind.perf")
    assert other.unwrap().held_tenses == ()

    with sqlite3.connect(built.config.learning_db) as db:
        db.execute("UPDATE card SET deleted_at = '2026-10-26 09:00:00'")
    gone = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.pres"]).unwrap()
    assert gone.held_tenses == ()
    assert [c.card_type for c in gone.cards] == ["conjugation"]


def _live_conjugation(ws: Workspace) -> list[tuple[object, ...]]:
    return _rows(
        ws, "SELECT id, content FROM card WHERE card_type = 'conjugation' AND deleted_at IS NULL"
    )


def _anrufen_card_with_reviews(ws: Workspace) -> int:
    anrufen = _headword(ws, "anrufen", "verb")
    plan = PlanWordCards(ws.config).execute(anrufen, 0, [], [], ["ind.pres", "ind.perf"])
    [card_id] = CreateWordCards(ws.config).execute(plan.unwrap(), NOW).unwrap()
    slots = plan.unwrap().cards[0].content["slots"]
    given = {slot: forms[0] for slot, forms in slots.items()}
    answer = AnswerConjugation(ws.config, enable_fuzzing=False)
    answer.execute(card_id, given, NOW, "s1").unwrap()
    answer.execute(card_id, given, NOW + timedelta(days=1), "s2").unwrap()
    return card_id


def test_ticking_another_tense_replaces_the_card_with_one_holding_all_and_keeps_reviews(
    built: Workspace,
) -> None:
    old_id = _anrufen_card_with_reviews(built)
    anrufen = _headword(built, "anrufen", "verb")
    reviews = _rows(built, "SELECT * FROM review ORDER BY id")
    assert len(reviews) == 2

    plan = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.pret"]).unwrap()
    assert plan.held_tenses == ("ind.pres", "ind.perf")
    assert list(_conjugation(plan)["slots"]) == _slots("ind.pres", "ind.pret", "ind.perf")
    [new_id] = CreateWordCards(built.config).execute(plan, NOW + timedelta(days=2)).unwrap()

    [(live_id, content)] = _live_conjugation(built)
    assert live_id == new_id != old_id
    assert list(json.loads(str(content))["slots"]) == _slots("ind.pres", "ind.pret", "ind.perf")
    [(last,)] = _rows(built, f"SELECT last_review FROM card WHERE id = {new_id}")
    assert last is None
    [(deleted,)] = _rows(built, f"SELECT deleted_at FROM card WHERE id = {old_id}")
    assert deleted is not None
    assert _rows(built, "SELECT * FROM review ORDER BY id") == reviews
    held = PlanWordCards(built.config).execute(anrufen, 0, [], [], []).unwrap()
    assert held.held_tenses == ("ind.pres", "ind.pret", "ind.perf")


def test_the_replacement_is_audited_in_the_group_of_the_new_card(built: Workspace) -> None:
    old_id = _anrufen_card_with_reviews(built)
    anrufen = _headword(built, "anrufen", "verb")
    plan = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.pret"]).unwrap()

    [new_id] = CreateWordCards(built.config).execute(plan, NOW).unwrap()

    [(group_delete,)] = _rows(
        built,
        "SELECT group_id FROM operations WHERE entity_type = 'card' "
        f"AND action = 'update' AND entity_id = {old_id} AND field = 'deleted_at'",
    )
    [(group_create,)] = _rows(
        built,
        "SELECT group_id FROM operations WHERE entity_type = 'card' "
        f"AND action = 'create' AND entity_id = {new_id}",
    )
    assert group_delete == group_create


def test_ticking_only_held_or_formless_tenses_leaves_the_card_alone(built: Workspace) -> None:
    old_id = _anrufen_card_with_reviews(built)
    anrufen = _headword(built, "anrufen", "verb")
    entry = anrufen.entries[0]
    bare = replace(
        anrufen,
        entries=(
            replace(
                entry,
                conjugation={k: v for k, v in entry.conjugation.items() if "pret" not in k},
            ),
        ),
    )

    for headword, tenses in (
        (anrufen, ["ind.pres"]),
        (anrufen, ["ind.pres", "ind.perf"]),
        (bare, ["ind.pret"]),
    ):
        plan = PlanWordCards(built.config).execute(headword, 0, [], [], tenses).unwrap()
        assert plan.cards == ()
        assert CreateWordCards(built.config).execute(plan, NOW).unwrap() == []

    assert [row[0] for row in _live_conjugation(built)] == [old_id]


def test_the_plan_covers_the_held_tenses_in_list_order_and_nothing_when_none_ticked(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")

    plan = plan_word_cards(anrufen, 0, [], [], ["ind.pret"], held_tenses=("ind.perf",))
    assert list(_conjugation(plan)["slots"]) == _slots("ind.pret", "ind.perf")

    plan = plan_word_cards(anrufen, 0, [0], [], [], held_tenses=("ind.perf",))
    assert [c for c in plan.cards if c.card_type == "conjugation"] == []


def test_answering_a_conjugation_card_writes_one_review_graded_by_the_check(
    built: Workspace,
) -> None:
    anrufen = _headword(built, "anrufen", "verb")
    plan = PlanWordCards(built.config).execute(anrufen, 0, [], [], ["ind.pres", "ind.perf"])
    [card_id] = CreateWordCards(built.config).execute(plan.unwrap(), NOW).unwrap()
    slots = plan.unwrap().cards[0].content["slots"]
    given = {slot: forms[0] for slot, forms in slots.items()}
    assert (given["ind.pres.1sg"], given["ind.perf.1sg"]) == ("rufe an", "habe angerufen")
    given |= {"ind.pres.2sg": "rufst", "ind.perf.2sg": ""}
    answer = AnswerConjugation(built.config, enable_fuzzing=False)

    check = answer.execute(card_id, given, NOW, "s1").unwrap()

    assert check.rating == Rating.Hard
    assert len(check.fields) == 12
    assert [s for s, f in check.fields.items() if not f.correct] == [
        "ind.pres.2sg",
        "ind.perf.2sg",
    ]
    assert check.fields["ind.pres.2sg"].expected == "rufst an"
    [(rating, stored)] = _rows(built, "SELECT rating, answer FROM review")
    assert rating == 2
    assert json.loads(str(stored)) == given
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(1, 1)


def _add(
    ws: Workspace,
    lemma: str,
    pos: str,
    entry: int | None,
    en: list[int],
    de: list[tuple[int, int]],
    card_type: str,
) -> int:
    plan = PlanWordCards(ws.config).execute(_headword(ws, lemma, pos), entry, en, de).unwrap()
    CreateWordCards(ws.config).execute(plan, NOW).unwrap()
    rows = _rows(
        ws, f"SELECT id FROM card WHERE card_type = '{card_type}' ORDER BY id DESC LIMIT 1"
    )
    return int(str(rows[0][0]))


def _meaning(
    ws: Workspace, card_id: int, given: str, at: datetime = NOW, first_try: str | None = None
) -> Result[MeaningCheck, LearningDbError | LexiconError]:
    return AnswerMeaning(ws.config, enable_fuzzing=False).execute(
        card_id, given, first_try, at, "s1", 1500
    )


def test_a_right_typed_meaning_is_graded_good(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "der Hund").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.word, checked.article) == (Rating.Good, "right", "right")
    assert _rows(built, "SELECT rating, answer, duration_ms FROM review") == [(3, "der Hund", 1500)]


def test_a_wrong_article_is_graded_hard_into_the_review_row(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "die Hund").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.article, checked.expected) == (Rating.Hard, "wrong", "der Hund")
    assert _rows(built, "SELECT rating, answer FROM review") == [(2, "die Hund")]
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(1, 1)


def test_a_wrong_word_is_graded_again_and_counts_as_missed(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "der Hnd").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert checked.rating == Rating.Again
    assert _rows(built, "SELECT rating, answer FROM review") == [(1, "der Hnd")]
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(1, 0)


def test_an_empty_answer_is_graded_again(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    _meaning(built, card, "").unwrap()

    assert _rows(built, "SELECT rating, answer FROM review") == [(1, "")]


def test_a_wrong_article_twice_running_escalates_to_again(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")
    later = NOW + timedelta(days=1)

    first = _meaning(built, card, "Hund").unwrap()
    second = _meaning(built, card, "die Hund", later).unwrap()
    third = _meaning(built, card, "der Hund", later + timedelta(days=1)).unwrap()

    assert [c.rating for c in (first, second, third) if isinstance(c, MeaningGraded)] == [
        Rating.Hard,
        Rating.Again,
        Rating.Good,
    ]
    assert _rows(built, "SELECT rating FROM review ORDER BY id") == [(2,), (1,), (3,)]


def test_a_wrong_word_between_resets_the_escalation(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    _meaning(built, card, "Hund").unwrap()
    _meaning(built, card, "Xyz", NOW + timedelta(days=1)).unwrap()
    third = _meaning(built, card, "Hund", NOW + timedelta(days=2)).unwrap()

    assert isinstance(third, MeaningGraded)
    assert third.rating == Rating.Hard


def _clear_gender(ws: Workspace) -> None:
    with sqlite3.connect(ws.config.learning_db) as db:
        db.execute("UPDATE card SET content = json_set(content, '$.gender', '')")


def test_a_noun_without_gender_typed_with_an_article_is_refused_and_writes_nothing(
    built: Workspace,
) -> None:
    card = _add(built, "Fernweh", "noun", None, [], [(0, 0)], "meaning_de_de")
    _clear_gender(built)
    before = _rows(built, "SELECT due, fsrs_state, last_review FROM card")

    checked = _meaning(built, card, "das Fernweh").unwrap()

    assert checked == NoArticleStored()
    assert _rows(built, "SELECT COUNT(*) FROM review") == [(0,)]
    assert _rows(built, "SELECT due, fsrs_state, last_review FROM card") == before
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(0, 0)


def test_a_noun_without_gender_typed_alone_is_good(built: Workspace) -> None:
    card = _add(built, "Fernweh", "noun", None, [], [(0, 0)], "meaning_de_de")
    _clear_gender(built)

    checked = _meaning(built, card, "Fernweh").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.article) == (Rating.Good, "not_asked")


def test_a_proper_noun_ignores_the_article(built: Workspace) -> None:
    card = _add(built, "Berlin", "name", 0, [0], [], "meaning_en_de")

    with_article = _meaning(built, card, "der Berlin").unwrap()
    alone = _meaning(built, card, "Berlin", NOW + timedelta(days=1)).unwrap()

    assert [c.rating for c in (with_article, alone) if isinstance(c, MeaningGraded)] == [
        Rating.Good,
        Rating.Good,
    ]


def test_a_homograph_accepts_the_gender_of_its_own_entry(built: Workspace) -> None:
    band = _add(built, "Band", "noun", 0, [0], [], "meaning_en_de")
    entry_gender = str(
        _rows(built, f"SELECT json_extract(content, '$.gender') FROM card WHERE id = {band}")[0][0]
    )

    checked = _meaning(built, band, f"{ARTICLES[entry_gender]} Band").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert checked.rating == Rating.Good


def test_a_retry_stores_both_tries_and_is_capped_at_hard(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "der Hund", first_try="Katze").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert checked.rating == Rating.Hard
    assert _rows(built, "SELECT rating, answer FROM review") == [(2, "Katze | der Hund")]


def test_answering_an_unknown_card_is_an_error(built: Workspace) -> None:
    assert _meaning(built, 999, "Hund").is_err


def _reviews(ws: Workspace) -> list[tuple[object, ...]]:
    return _rows(ws, "SELECT rating, answer FROM review ORDER BY id")


def test_a_typo_is_forgiven_graded_good_and_the_spelling_is_shown(built: Workspace) -> None:
    card = _add(built, "Katze", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "die Katse").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.word, checked.rating, checked.expected) == ("slip", Rating.Good, "die Katze")
    assert _reviews(built) == [(3, "die Katse")]


def test_a_typo_that_is_a_known_form_is_not_forgiven(built: Workspace) -> None:
    card = _add(built, "Katze", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "die Katzen").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.word, checked.rating) == ("wrong", Rating.Again)


def test_capitalisation_that_makes_another_lemma_is_again(built: Workspace) -> None:
    card = _add(built, "Essen", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "das essen").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.word, checked.rating) == ("other_case_word", Rating.Again)


def test_capitalisation_alone_is_forgiven_when_the_other_case_is_no_lemma(
    built: Workspace,
) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "der hund").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.word, checked.rating) == ("slip", Rating.Good)


def test_another_noun_offers_a_retry_and_writes_nothing(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "die Katze").unwrap()

    assert checked == TryAgain("noun", "H", 4)
    assert _reviews(built) == []
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(0, 0)


def test_a_right_second_try_is_hard_and_stores_both_tries(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    assert isinstance(_meaning(built, card, "Katze").unwrap(), TryAgain)
    checked = _meaning(built, card, "der Hund", first_try="Katze").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.second_try) == (Rating.Hard, True)
    assert _reviews(built) == [(2, "Katze | der Hund")]
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(1, 1)


def test_a_wrong_second_try_is_again_and_counts_as_missed(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "Katze", first_try="Katze").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert checked.rating == Rating.Again
    assert _reviews(built) == [(1, "Katze | Katze")]
    assert SessionSummary(built.config).execute("s1").unwrap() == SummaryCounts(1, 0)


def test_a_form_of_the_cards_own_word_is_again_with_no_retry(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    checked = _meaning(built, card, "Hunde").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.word, checked.rating) == ("wrong", Rating.Again)


def test_a_folded_key_shared_with_a_noun_offers_a_retry(built: Workspace) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")

    # keys are case-folded, so essen reaches the noun Essen as well as the verb
    assert _meaning(built, card, "essen").unwrap() == TryAgain("noun", "H", 4)


def test_answering_a_checked_card_without_a_lexicon_is_an_error_and_writes_nothing(
    built: Workspace,
) -> None:
    card = _add(built, "Hund", "noun", 0, [0], [], "meaning_en_de")
    built.config.lexicon.unlink()

    answered = _meaning(built, card, "der Hund")

    assert answered.is_err
    assert isinstance(answered.unwrap_err(), LexiconError)
    assert _reviews(built) == []


def _de_de_contents(
    ws: Workspace, en: list[int], de: list[tuple[int, int]]
) -> list[dict[str, object]]:
    plan = PlanWordCards(ws.config).execute(_headword(ws, "Band"), 0, en, de).unwrap()
    return [c.content for c in plan.cards if c.card_type == "meaning_de_de"]


def test_a_german_definition_takes_its_own_entrys_gender_beside_english_senses(
    built: Workspace,
) -> None:
    # Band's English entry 0 is das Band; the German entries are das, das, der and die Band
    contents = _de_de_contents(built, [0], [(0, 0), (2, 0), (3, 0)])

    assert [c["gender"] for c in contents] == ["n", "m", "f"]


def test_a_german_definition_stores_its_senses_labels(built: Workspace) -> None:
    contents = _de_de_contents(built, [], [(0, 0), (0, 2), (1, 0)])

    assert [c["labels"] for c in contents] == [[], ["colloquial"], ["poetic"]]


def test_a_german_only_headword_takes_the_german_entrys_gender(built: Workspace) -> None:
    plan = PlanWordCards(built.config).execute(_headword(built, "Fernweh"), None, [], [(0, 0)])

    assert plan.unwrap().cards[0].content["gender"] == "n"


def test_a_checked_de_de_card_expects_the_article_of_its_own_entry(built: Workspace) -> None:
    card = _add(built, "Band", "noun", 0, [0], [(2, 0)], "meaning_de_de")

    checked = _meaning(built, card, "der Band").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.expected) == (Rating.Good, "der Band")
    assert _reviews(built) == [(3, "der Band")]


def test_a_de_de_card_is_graded_hard_for_the_wrong_article(built: Workspace) -> None:
    card = _add(built, "Band", "noun", 0, [0], [(2, 0)], "meaning_de_de")

    checked = _meaning(built, card, "das Band").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert (checked.rating, checked.article) == (Rating.Hard, "wrong")


def test_a_de_de_card_retries_on_another_noun_and_stores_both_tries(built: Workspace) -> None:
    card = _add(built, "Band", "noun", 0, [], [(2, 0)], "meaning_de_de")

    first = _meaning(built, card, "der Hund").unwrap()
    second = _meaning(built, card, "der Band", first_try="der Hund").unwrap()

    assert first == TryAgain("noun", "B", 4)
    assert isinstance(second, MeaningGraded)
    assert second.rating == Rating.Hard
    assert _reviews(built) == [(2, "der Hund | der Band")]


def test_a_de_de_card_made_before_labels_were_stored_still_checks(built: Workspace) -> None:
    card = _add(built, "Fernweh", "noun", None, [], [(0, 0)], "meaning_de_de")
    with sqlite3.connect(built.config.learning_db) as db:
        db.execute("UPDATE card SET content = json_remove(content, '$.labels')")

    checked = _meaning(built, card, "das Fernweh").unwrap()

    assert isinstance(checked, MeaningGraded)
    assert checked.rating == Rating.Good


def test_both_cards_of_an_english_sense_carry_its_note(built: Workspace) -> None:
    hund = _headword(built, "Hund")

    plan = (
        PlanWordCards(built.config).execute(hund, 0, [0, 1], [], en_notes={1: "dog-ish"}).unwrap()
    )

    assert ["note" in c.content for c in plan.cards] == [False, False, True, True]
    assert [c.content.get("note") for c in plan.cards[2:]] == ["dog-ish", "dog-ish"]


def test_a_german_sense_note_goes_on_its_de_de_card(built: Workspace) -> None:
    band = _headword(built, "Band")

    plan = (
        PlanWordCards(built.config)
        .execute(band, None, [], [(0, 0), (0, 2)], de_notes={(0, 2): "tape"})
        .unwrap()
    )

    assert [c.content.get("note") for c in plan.cards] == [None, "tape"]
    assert "note" not in plan.cards[0].content


def test_no_note_leaves_content_without_a_note_key(built: Workspace) -> None:
    hund = _headword(built, "Hund")

    plan = PlanWordCards(built.config).execute(hund, 0, [0], [], en_notes={1: "elsewhere"}).unwrap()

    assert all("note" not in c.content for c in plan.cards)


def test_an_empty_note_adds_no_note_key(built: Workspace) -> None:
    hund = _headword(built, "Hund")

    plan = PlanWordCards(built.config).execute(hund, 0, [0], [], en_notes={0: ""}).unwrap()

    assert all("note" not in c.content for c in plan.cards)


def test_the_same_sense_with_another_note_is_not_a_new_card(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    first = PlanWordCards(built.config).execute(hund, 0, [0], [], en_notes={0: "one"}).unwrap()
    CreateWordCards(built.config).execute(first, NOW).unwrap()

    again = PlanWordCards(built.config).execute(hund, 0, [0], [], en_notes={0: "two"}).unwrap()

    assert again.cards == ()


def test_dedupe_matches_a_noted_card_with_and_without_a_note(built: Workspace) -> None:
    hund = _headword(built, "Hund")
    noted = PlanWordCards(built.config).execute(hund, 0, [0], [], en_notes={0: "one"}).unwrap()
    CreateWordCards(built.config).execute(noted, NOW).unwrap()
    plain = PlanWordCards(built.config).execute(hund, 0, [1], []).unwrap()
    CreateWordCards(built.config).execute(plain, NOW).unwrap()

    bare = PlanWordCards(built.config).execute(hund, 0, [0], []).unwrap()
    renoted = PlanWordCards(built.config).execute(hund, 0, [1], [], en_notes={1: "x"}).unwrap()

    assert bare.cards == ()
    assert renoted.cards == ()


def test_stammformen_and_conjugation_cards_take_no_note(built: Workspace) -> None:
    anrufen = _headword(built, "anrufen", "verb")

    plan = (
        PlanWordCards(built.config)
        .execute(anrufen, 0, [0], [], ["ind.pres"], en_notes={0: "ring"})
        .unwrap()
    )

    by_type = {c.card_type: c for c in plan.cards}
    assert by_type["meaning_de_en"].content["note"] == "ring"
    assert "note" not in by_type["stammformen"].content
    assert "note" not in by_type["conjugation"].content
