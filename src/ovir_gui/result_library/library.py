from collections.abc import Iterable
from dataclasses import replace
from functools import partial

from open_vocabulary_classification import AggregationTiming, PromptAggregation, ScoreActivation

from ..inference import ClassificationModel, ClassificationScorer, ModelProfile
from ..media import FrameKey, MediaStamp
from ..prompting import PromptSignature
from ..results import FrameResult, RecognitionTask
from .catalog import ResultCatalog
from .stored import StoredResult


class ResultLibrary:
    """
    One ``ResultCatalog`` per model profile, in the order the profiles were added.

    Results of every model and option set are kept side by side, so switching back to a model shows its results
    without recognizing again, and two models can be compared. Every classification is scored with the aggregation
    steps on similarities of the library from the logits of the text vectors it keeps, so changing those steps needs
    no recognition.
    """

    def __init__(self) -> None:
        """Start an empty library with the default prompt aggregation."""
        self._catalogs: dict[ModelProfile, ResultCatalog] = {}
        self._aggregation: PromptAggregation = PromptAggregation()
        self._scorers: dict[ScoreActivation, ClassificationScorer] = {}

    @property
    def aggregation(self) -> PromptAggregation:
        """
        Aggregation whose steps on similarities the classifications are scored with.

        Returns
        -------
        PromptAggregation
            Aggregation last applied, the library default at first.
        """
        return self._aggregation

    def apply_aggregation(self, aggregation: PromptAggregation) -> None:
        """
        Score the stored classifications again with the steps on similarities of an aggregation.

        Those recorded later are scored with them too. Classifications stored without embedding logits keep their
        scores; steps on text vectors are not read.

        Parameters
        ----------
        aggregation : PromptAggregation
            How the prompts and templates of every class become its score.
        """
        self._aggregation = aggregation
        self._scorers.clear()
        for profile, catalog in self._catalogs.items():
            if profile.task is RecognitionTask.CLASSIFICATION:
                catalog.rescore(partial(self._scored, profile))

    def __contains__(self, profile: object) -> bool:
        return profile in self._catalogs

    @property
    def profiles(self) -> tuple[ModelProfile, ...]:
        """
        Stored profiles.

        Returns
        -------
        tuple[ModelProfile, ...]
            Profiles in the order they were added.
        """
        return tuple(self._catalogs)

    def profile_of_key(self, key: str) -> ModelProfile:
        """
        Look up a profile by its key.

        Parameters
        ----------
        key : str
            ``ModelProfile.key``.

        Returns
        -------
        ModelProfile
            The stored profile.

        Raises
        ------
        KeyError
            If no stored profile has the key.
        """
        for profile in self._catalogs:
            if profile.key == key:
                return profile
        raise KeyError(f"no stored results for profile {key}")

    def add(self, profile: ModelProfile) -> ResultCatalog:
        """
        Make room for the results of a profile.

        Equal profiles may differ in what their model reads, e.g. when the results were stored by an earlier version of
        the application; the profile added last describes the catalog from then on, in its place in the order.

        Parameters
        ----------
        profile : ModelProfile
            Model and options.

        Returns
        -------
        ResultCatalog
            Catalog of the profile, existing or new.
        """
        if profile not in self._catalogs:
            self._catalogs[profile] = ResultCatalog()
        elif not any(stored.is_reading_same_queries(profile) for stored in self._catalogs if stored == profile):
            self._catalogs = {
                profile if stored == profile else stored: catalog for stored, catalog in self._catalogs.items()
            }
        return self._catalogs[profile]

    def catalog_of(self, profile: ModelProfile) -> ResultCatalog:
        """
        Results of one profile.

        Parameters
        ----------
        profile : ModelProfile
            Stored profile.

        Returns
        -------
        ResultCatalog
            Its catalog.

        Raises
        ------
        KeyError
            If the profile is not stored.
        """
        if profile not in self._catalogs:
            raise KeyError(f"no stored results for {profile.label}")
        return self._catalogs[profile]

    def record(
        self,
        profile: ModelProfile,
        frame_key: FrameKey,
        result: FrameResult,
        signature: PromptSignature,
        media_stamp: MediaStamp,
        inference_seconds: float | None = None,
    ) -> None:
        """
        Store one result, adding the profile when new.

        Parameters
        ----------
        profile : ModelProfile
            Model and options it was recognized with.
        frame_key : FrameKey
            Recognized picture.
        result : FrameResult
            What the model recognized.
        signature : PromptSignature
            What the classes queried, narrowed to the query kinds of the model.
        media_stamp : MediaStamp
            Stamp the media file had when the picture was read.
        inference_seconds : float | None, optional
            Time the model spent on the picture; ``None`` when it was not measured.
        """
        self.add(profile).record(frame_key, self._scored(profile, result), signature, media_stamp, inference_seconds)

    def rename_class(self, task: RecognitionTask, name: str, new_name: str) -> None:
        """
        Let the rejections of a renamed class be found again once its pictures are recognized under the new name.

        Parameters
        ----------
        task : RecognitionTask
            Task the class belongs to.
        name : str
            Name before.
        new_name : str
            Name from now on.
        """
        for profile, catalog in self._catalogs.items():
            if profile.task is task:
                catalog.renames.add(name, new_name)

    def restore(self, profile: ModelProfile, pictures: Iterable[tuple[FrameKey, StoredResult]]) -> None:
        """
        Store results read from the saved ones, scored with the current aggregation.

        A picture recognized again meanwhile keeps its newer result, which takes over the rejections of the saved one.

        Parameters
        ----------
        profile : ModelProfile
            Stored profile they belong to.
        pictures : Iterable[tuple[FrameKey, StoredResult]]
            Recognized pictures with their results and rejections.

        Raises
        ------
        KeyError
            If the profile is not stored.
        """
        catalog: ResultCatalog = self.catalog_of(profile)
        for frame_key, stored in pictures:
            result: FrameResult = self._scored(profile, stored.result)
            catalog.restore_earlier(frame_key, stored if result is stored.result else replace(stored, result=result))

    def remove(self, profile: ModelProfile) -> None:
        """
        Forget the results of one profile.

        Parameters
        ----------
        profile : ModelProfile
            Profile to forget; nothing happens if it is not stored.
        """
        self._catalogs.pop(profile, None)

    def clear(self) -> None:
        """Forget every result."""
        self._catalogs.clear()

    def _scored(self, profile: ModelProfile, result: FrameResult) -> FrameResult:
        if result.embedding_logits is None or (
            result.score_aggregation is not None
            and result.score_aggregation.steps_at(AggregationTiming.SIMILARITY)
            == self._aggregation.steps_at(AggregationTiming.SIMILARITY)
        ):
            return result
        activation: ScoreActivation = ClassificationModel.score_activation_of(profile.backend)
        scorer: ClassificationScorer = self._scorers.setdefault(
            activation, ClassificationScorer(self._aggregation, activation)
        )
        return scorer.rescored(result)
