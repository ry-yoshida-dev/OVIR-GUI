from dataclasses import replace

from open_vocabulary_classification import (
    ClassScores,
    EntryLabel,
    LogitAggregation,
    PromptAggregation,
    ScoreActivation,
)

from ....results import ClassifierLogits, ClassScore, EmbeddingLabel, FrameResult, LogitLayout


class ClassificationScorer:
    """
    Class scores of a classifier from the logits of the text vectors of every class.

    The aggregation steps on similarities reduce the logits of every class to its candidates, the activation runs over
    every candidate and a class takes its best candidate, as the classifier scores them. Steps on text vectors are not
    read: they made the vectors the logits belong to. The logits are kept with the result, so stored results are scored
    again whenever the steps on similarities change.
    """

    def __init__(self, aggregation: PromptAggregation, activation: ScoreActivation) -> None:
        """
        Keep how logits become scores.

        Parameters
        ----------
        aggregation : PromptAggregation
            Aggregation whose steps on similarities reduce the logits.
        activation : ScoreActivation
            Activation of the classifier turning logits into scores.
        """
        self._aggregation: PromptAggregation = aggregation
        self._activation: ScoreActivation = activation
        self._prepared: dict[LogitLayout, LogitAggregation] = {}

    def class_scores(self, logits: ClassifierLogits) -> tuple[ClassScore, ...]:
        """
        Score of every class of one picture.

        Parameters
        ----------
        logits : ClassifierLogits
            Logit of every text vector of the picture.

        Returns
        -------
        tuple[ClassScore, ...]
            Scores in class order.
        """
        aggregation: LogitAggregation | None = self._prepared.get(logits.layout)
        if aggregation is None:
            aggregation = LogitAggregation(
                tuple(
                    EntryLabel(embedding.class_index, embedding.prompt_index, embedding.template)
                    for embedding in logits.layout.embeddings
                ),
                self._aggregation,
            )
            self._prepared[logits.layout] = aggregation
        return self.labeled_scores(logits.layout, ClassScores.of(aggregation, logits.values, self._activation))

    @staticmethod
    def labeled_scores(layout: LogitLayout, scores: ClassScores) -> tuple[ClassScore, ...]:
        """
        Scores computed by the library with the prompt and template each class matched.

        Parameters
        ----------
        layout : LogitLayout
            Text vectors the scores were computed from.
        scores : ClassScores
            Score, logit and matched vector of every class.

        Returns
        -------
        tuple[ClassScore, ...]
            Scores in class order.
        """
        class_scores: list[ClassScore] = []
        embedding_indices: list[int] = [int(index) for index in scores.matched_entry_ids]
        for class_name, score, logit, embedding_index in zip(
            layout.class_names,
            scores.scores.tolist(),
            scores.class_logits.tolist(),
            embedding_indices,
            strict=True,
        ):
            matched: EmbeddingLabel = layout.embeddings[embedding_index]
            class_scores.append(
                ClassScore(
                    class_name=class_name,
                    score=score,
                    logit=logit,
                    matched_prompt=layout.prompt_label_of(matched),
                    similarity=layout.similarity_of(logit),
                    matched_template=matched.template,
                )
            )
        return tuple(class_scores)

    def rescored(self, result: FrameResult) -> FrameResult:
        """
        Score a result again with the steps on similarities of this scorer.

        Parameters
        ----------
        result : FrameResult
            Stored result of a classifier.

        Returns
        -------
        FrameResult
            Copy with the class scores computed again; ``result`` itself when it holds no embedding logits.
        """
        if result.embedding_logits is None:
            return result
        return replace(
            result,
            class_scores=self.class_scores(result.embedding_logits),
            score_aggregation=self._aggregation,
        )
