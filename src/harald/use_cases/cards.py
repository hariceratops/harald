from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime

from harald.config import Config
from harald.core.result import Result
from harald.infrastructure.transaction_context import DbTransactionContext
from harald.learning.cards import create_word_cards, drop_live_duplicates, held_conjugation_tenses
from harald.learning.content import CardPlan, plan_word_cards, word_hint
from harald.learning.db import transact
from harald.learning.errors import LearningDbError
from harald.lexicon.model import Headword


class PlanWordCards:
    def __init__(self, config: Config) -> None:
        self._config = config

    def execute(
        self,
        headword: Headword,
        entry_index: int | None,
        en_senses: Sequence[int],
        de_senses: Sequence[tuple[int, int]],
        tenses: Sequence[str] = (),
        en_notes: Mapping[int, str] | None = None,
        de_notes: Mapping[tuple[int, int], str] | None = None,
    ) -> Result[CardPlan, LearningDbError]:
        def planned(ctx: DbTransactionContext) -> Result[CardPlan, LearningDbError]:
            held = held_conjugation_tenses(ctx, word_hint(headword, entry_index))
            if held.is_err:
                return Result.err(held.unwrap_err())
            plan = plan_word_cards(
                headword,
                entry_index,
                en_senses,
                de_senses,
                tenses,
                en_notes,
                de_notes,
                held.unwrap(),
            )
            return drop_live_duplicates(ctx, plan.word_hint, plan.cards).map(
                lambda cards: replace(plan, cards=cards, held_tenses=held.unwrap())
            )

        return transact(self._config.learning_db, planned)


class CreateWordCards:
    def __init__(self, config: Config) -> None:
        self._config = config

    def execute(self, plan: CardPlan, now: datetime) -> Result[list[int], LearningDbError]:
        return transact(self._config.learning_db, lambda ctx: create_word_cards(ctx, plan, now))
