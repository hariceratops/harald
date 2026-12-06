import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from harald.core.result import Result
from harald.infrastructure.crud import crud_create, crud_update
from harald.infrastructure.infra_errors import InfrastructureError
from harald.infrastructure.transaction_context import DbTransactionContext
from harald.learning.content import CardPlan, NewCard, WordHint, conjugation_tenses
from harald.learning.errors import LearningDbError, StorageError
from harald.learning.models import Card, Word
from harald.learning.scheduling import new_fsrs_state, to_naive


def _storage(err: InfrastructureError) -> LearningDbError:
    return StorageError(str(err))


def _canonical(content: object) -> str:
    return json.dumps(content, sort_keys=True, ensure_ascii=False)


# forms change between builds and the hint follows the first sense picked
_ONCE_PER_WORD = ("stammformen",)


def _key(card_type: str, content: dict[str, Any]) -> tuple[str, str]:
    if card_type == "conjugation":
        # a later plan covers the live card's tenses, so equal sets mean nothing is new
        return (card_type, ",".join(conjugation_tenses(content)))
    if card_type in _ONCE_PER_WORD:
        return (card_type, "")
    # a note is the learner's own and never makes a sense a different card
    return (card_type, _canonical({k: v for k, v in content.items() if k != "note"}))


def _identity(card: NewCard) -> tuple[str, str]:
    return _key(card.card_type, card.content)


def drop_live_duplicates(
    ctx: DbTransactionContext, hint: WordHint, cards: tuple[NewCard, ...]
) -> Result[tuple[NewCard, ...], LearningDbError]:
    def live(session: Session) -> set[tuple[str, str]]:
        rows = session.execute(
            select(Card.card_type, Card.content)
            .join(Word, Card.word_id == Word.id)
            .where(
                Word.lemma == hint.lemma,
                Word.pos == hint.pos,
                Word.discriminator == hint.discriminator,
            )
        ).all()
        # the hint follows whichever sense was picked first, so these cards are "the same"
        # whatever their content: one per word
        return {_key(t, c) for t, c in rows}

    found = ctx.run(live).map_err(_storage)
    if found.is_err:
        return Result.err(found.unwrap_err())
    existing = found.unwrap()
    return Result.ok(tuple(c for c in cards if _identity(c) not in existing))


def held_conjugation_tenses(
    ctx: DbTransactionContext, hint: WordHint
) -> Result[tuple[str, ...], LearningDbError]:
    """The tenses of the word's live conjugation card; none when it has no such card."""
    query = (
        select(Card.content)
        .join(Word, Card.word_id == Word.id)
        .where(
            Word.lemma == hint.lemma,
            Word.pos == hint.pos,
            Word.discriminator == hint.discriminator,
            Card.card_type == "conjugation",
        )
    )
    return (
        ctx.run(lambda s: s.scalar(query))
        .map(lambda content: conjugation_tenses(content) if content is not None else ())
        .map_err(_storage)
    )


def _find_word(ctx: DbTransactionContext, hint: WordHint) -> Result[Word | None, LearningDbError]:
    return ctx.run(
        lambda s: s.scalar(
            select(Word).where(
                Word.lemma == hint.lemma,
                Word.pos == hint.pos,
                Word.discriminator == hint.discriminator,
            )
        )
    ).map_err(_storage)


@crud_create
def _add_word(
    ctx: DbTransactionContext, hint: WordHint, now: datetime
) -> Result[Word, LearningDbError]:
    word = Word(
        lemma=hint.lemma, pos=hint.pos, discriminator=hint.discriminator, created_at=to_naive(now)
    )
    return ctx.run(lambda s: s.add(word)).map(lambda _: word).map_err(_storage)


@crud_create
def _add_card(
    ctx: DbTransactionContext, word_id: int, card: NewCard, now: datetime
) -> Result[Card, LearningDbError]:
    fresh = new_fsrs_state(now)
    row = Card(
        word_id=word_id,
        card_type=card.card_type,
        content=card.content,
        created_at=to_naive(now),
        fsrs_state=fresh.state.value,
        fsrs_step=fresh.step,
        stability=fresh.stability,
        difficulty=fresh.difficulty,
        due=to_naive(fresh.due),
        last_review=None,
    )
    return ctx.run(lambda s: s.add(row)).map(lambda _: row).map_err(_storage)


@crud_update
def delete_card(
    ctx: DbTransactionContext, card: Card, now: datetime
) -> Result[Card, LearningDbError]:
    return (
        ctx.run(lambda _: setattr(card, "deleted_at", to_naive(now)))
        .map(lambda _: card)
        .map_err(_storage)
    )


def _replace_conjugation_card(
    ctx: DbTransactionContext, word_id: int, now: datetime
) -> Result[None, LearningDbError]:
    found = ctx.run(
        lambda s: list(
            s.scalars(select(Card).where(Card.word_id == word_id, Card.card_type == "conjugation"))
        )
    ).map_err(_storage)
    if found.is_err:
        return Result.err(found.unwrap_err())
    for old in found.unwrap():
        deleted = delete_card(ctx, old, now)
        if deleted.is_err:
            return Result.err(deleted.unwrap_err())
    return Result.ok(None)


def create_word_cards(
    ctx: DbTransactionContext, plan: CardPlan, now: datetime
) -> Result[list[int], LearningDbError]:
    found = _find_word(ctx, plan.word_hint)
    if found.is_err:
        return Result.err(found.unwrap_err())
    word = found.unwrap()
    if word is None:
        added = _add_word(ctx, plan.word_hint, now)
        if added.is_err:
            return Result.err(added.unwrap_err())
        word = added.unwrap()
    if any(c.card_type == "conjugation" for c in plan.cards):
        replaced = _replace_conjugation_card(ctx, word.id, now)
        if replaced.is_err:
            return Result.err(replaced.unwrap_err())
    ids: list[int] = []
    for card in plan.cards:
        made = _add_card(ctx, word.id, card, now)
        if made.is_err:
            return Result.err(made.unwrap_err())
        ids.append(made.unwrap().id)
    return Result.ok(ids)
