from collections.abc import Sequence

import numpy as np
from open_vocabulary_classification import ClassificationResult, ClassScores, ImageTiling, OpenVocabularyClassifier
from PIL import Image

from ....data_types import Float64Array, ImageSize
from ....media import KeyedPicture
from ....prompting import LabeledPrompt
from ....results import ClassifierLogits, FrameResult, LabelMode, LogitLayout, RecognitionTask
from ..recognizer import Recognizer
from .prompt_builder import ClassifierPromptBuilder
from .query_layout import ClassifierQueryLayout
from .recognition_model import ClassificationModel
from .scorer import ClassificationScorer


class ClassificationRecognizer(Recognizer[ClassificationModel]):
    """Loaded ``open_vocabulary_classification`` classifier."""

    def __init__(self, model: ClassificationModel) -> None:
        """
        Load the classifier.

        Parameters
        ----------
        model : ClassificationModel
            Settings to load.
        """
        super().__init__(model, ClassificationModel)
        self._classifier: OpenVocabularyClassifier = model.settings.build()
        self._prompts: ClassifierPromptBuilder = ClassifierPromptBuilder()
        self._native_label_mode: LabelMode = ClassificationModel.native_label_mode_of(model.backend)
        self._logit_layout: LogitLayout | None = None

    def _apply_model(self) -> None:
        self._classifier.settings = self._model.settings

    def _classify(self, images: list[Image.Image], query_layout: ClassifierQueryLayout) -> list[ClassificationResult]:
        # With several grids, the whole picture and the tiles of every grid are views of one picture, and each class
        # keeps its highest logit over all of them, so an object counts in whichever grid it fills a tile of.
        grid_sizes: tuple[int, ...] = self._model.tiling_grid_sizes
        if not grid_sizes:
            return self._classifier.classify_images(images, query_layout.prompt)
        views: Float64Array = np.concatenate(
            [
                self._classifier.embed_images(images, ImageTiling(grid_size=size, is_full_image_included=index == 0))
                for index, size in enumerate(grid_sizes)
            ],
            axis=1,
        )
        return self._classifier.classify_embeddings(views, query_layout.prompt)

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """
        Score the classes of the prompt on every picture, keeping the logit of every text vector.

        Parameters
        ----------
        pictures : Sequence[KeyedPicture]
            At least one RGB picture.
        prompt : LabeledPrompt
            Classes with their phrases and reference images.

        Returns
        -------
        list[FrameResult]
            One classification per picture, in input order.
        """
        images: list[Image.Image] = [picture.image for picture in pictures]
        query_layout: ClassifierQueryLayout = self._prompts.build(prompt)
        results: list[ClassificationResult] = self._classify(images, query_layout)
        logit_layout: LogitLayout = query_layout.logit_layout_of(
            results[0].layout, prompt, self._classifier.logit_scale, self._classifier.logit_bias
        )
        # Every batch of a run compares with the same text vectors, so its results share one layout.
        if self._logit_layout is not None and self._logit_layout == logit_layout:
            logit_layout = self._logit_layout
        self._logit_layout = logit_layout
        return [
            FrameResult(
                task=RecognitionTask.CLASSIFICATION,
                image_size=ImageSize(width=image.width, height=image.height),
                class_scores=ClassificationScorer.labeled_scores(
                    logit_layout,
                    ClassScores(
                        class_logits=result.class_logits,
                        matched_entry_ids=result.matched_entry_ids,
                        scores=result.scores,
                    ),
                ),
                native_label_mode=self._native_label_mode,
                embedding_logits=ClassifierLogits(layout=logit_layout, values=result.embedding_logits),
                score_aggregation=self._model.aggregation,
            )
            for image, result in zip(images, results, strict=True)
        ]
