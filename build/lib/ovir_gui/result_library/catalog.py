import bisect
from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path

from ..media import FrameKey, MediaStamp
from ..prompting import PromptChange, PromptSignature
from ..results import FrameResult
from .class_renames import ClassRenames
from .stored import StoredResult


class ResultCatalog:
    """
    Latest result of every recognized image and video frame of one model profile.

    Recording a picture again replaces its previous result, rejecting again what the user rejected in it. Rejections of
    a class that was removed are remembered until the class returns, e.g. by undoing its removal, or the application
    quits. The recognized frames of each video are kept sorted; a frame that was not recognized shows no result.
    """

    def __init__(self) -> None:
        """Start an empty catalog."""
        self._results: dict[FrameKey, StoredResult] = {}
        self._frame_indices: dict[Path, list[int]] = {}
        self._revisions: dict[Path, int] = {}
        self._revision: int = 0
        self._changed_at: dict[FrameKey, int] = {}
        self._removed_at: dict[Path, int] = {}
        self._sorted_seconds: list[float] = []
        self._renames: ClassRenames = ClassRenames()
        # Earlier results rejecting findings of classes the stored result was recognized without.
        self._withheld_rejections: dict[FrameKey, tuple[StoredResult, ...]] = {}

    def __len__(self) -> int:
        return len(self._results)

    def __contains__(self, frame_key: object) -> bool:
        return frame_key in self._results

    @property
    def frame_keys(self) -> tuple[FrameKey, ...]:
        """
        Recognized pictures.

        Returns
        -------
        tuple[FrameKey, ...]
            Keys in recording order.
        """
        return tuple(self._results)

    def snapshot(self) -> "ResultCatalog":
        """
        Copy the catalog as it is now, to be read on another thread while results go on arriving.

        Returns
        -------
        ResultCatalog
            Catalog sharing the stored results, which never change, and nothing else.
        """
        copied: ResultCatalog = ResultCatalog()
        copied._results = dict(self._results)
        copied._frame_indices = {path: list(indices) for path, indices in self._frame_indices.items()}
        copied._revisions = dict(self._revisions)
        copied._revision = self._revision
        copied._changed_at = dict(self._changed_at)
        copied._removed_at = dict(self._removed_at)
        copied._sorted_seconds = list(self._sorted_seconds)
        return copied

    def record(
        self,
        frame_key: FrameKey,
        result: FrameResult,
        signature: PromptSignature,
        media_stamp: MediaStamp,
        inference_seconds: float | None = None,
    ) -> None:
        """
        Store the result of one picture, replacing an earlier one and taking over the rejections of its findings.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized image or video frame.
        result : FrameResult
            What the model recognized.
        signature : PromptSignature
            What the classes queried, narrowed to the query kinds of the model.
        media_stamp : MediaStamp
            Stamp the media file had when the picture was read.
        inference_seconds : float | None, optional
            Time the model spent on the picture; ``None`` when it was not measured.
        """
        stored: StoredResult = StoredResult(
            result=result, signature=signature, media_stamp=media_stamp, inference_seconds=inference_seconds
        )
        replaced: StoredResult | None = self._results.get(frame_key)
        earlier_results: tuple[StoredResult, ...] = (
            *self._withheld_rejections.pop(frame_key, ()),
            *(() if replaced is None else (replaced,)),
        )
        withheld: list[StoredResult] = []
        for earlier in earlier_results:
            stored = stored.with_rejections_of(earlier, self._renames)
            remaining: StoredResult | None = earlier.withheld_from(stored, self._renames)
            if remaining is not None:
                withheld.append(remaining)
        if withheld:
            self._withheld_rejections[frame_key] = tuple(withheld)
        self.restore(frame_key, stored)

    def withhold_rejections_of(self, frame_key: FrameKey, reviewed: StoredResult) -> None:
        """
        Remember only the rejections of one review for the classes its picture is recognized without now.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture; nothing happens if it is not stored.
        reviewed : StoredResult
            Earlier result of the picture with every rejection the user wants.
        """
        _ = self._withheld_rejections.pop(frame_key, None)
        stored: StoredResult | None = self._results.get(frame_key)
        withheld: StoredResult | None = None if stored is None else reviewed.withheld_from(stored, self._renames)
        if withheld is not None:
            self._withheld_rejections[frame_key] = (withheld,)

    @property
    def renames(self) -> ClassRenames:
        """
        Classes renamed while the catalog was in use, under whose new names rejected findings are found again.

        Returns
        -------
        ClassRenames
            The renames themselves, to which later ones are added.
        """
        return self._renames

    def restore_earlier(self, frame_key: FrameKey, earlier: StoredResult) -> None:
        """
        Store a result read only after the picture may have been recognized again, which then takes over its rejections.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized image or video frame.
        earlier : StoredResult
            Result older than the stored one, if there is one.
        """
        stored: StoredResult | None = self._results.get(frame_key)
        if stored is None:
            self.restore(frame_key, earlier)
            return
        joined: StoredResult = stored.with_rejections_of(earlier, self._renames)
        if joined is not stored:
            self.restore(frame_key, joined)

    def restore(self, frame_key: FrameKey, stored: StoredResult) -> None:
        """
        Store a result with its rejections, e.g. one read from the saved results.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized image or video frame.
        stored : StoredResult
            Result, signature, stamp and rejections.
        """
        if frame_key not in self._results and frame_key.frame_index is not None:
            bisect.insort(self._frame_indices.setdefault(frame_key.path, []), frame_key.frame_index)
        self._mark_changed(frame_key)
        self._forget_seconds(self._results.get(frame_key))
        self._results[frame_key] = stored
        if stored.inference_seconds is not None:
            bisect.insort(self._sorted_seconds, stored.inference_seconds)

    @property
    def median_inference_seconds(self) -> float | None:
        """
        Typical time the model spent on a picture, which the slow first pictures after loading do not distort.

        Returns
        -------
        float | None
            Median over the stored pictures whose time was recorded; ``None`` when there is none.
        """
        count: int = len(self._sorted_seconds)
        if count == 0:
            return None
        return (self._sorted_seconds[(count - 1) // 2] + self._sorted_seconds[count // 2]) / 2

    def revision_of(self, path: Path) -> int:
        """
        Count the changes to the results of one media file, so that what was computed from them can be kept.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        int
            Count growing with every recorded, reviewed, scored or removed result of the file.
        """
        return self._revisions.get(path, 0)

    def frames_changed_since(self, path: Path, revision: int) -> list[int] | None:
        """
        Find the frames of a video whose result changed after a revision.

        Parameters
        ----------
        path : Path
            Video file.
        revision : int
            Earlier ``revision_of`` the video.

        Returns
        -------
        list[int] | None
            Frame indices in ascending order; ``None`` when a result was removed since or the revision is not an
            earlier one.
        """
        if self._removed_at.get(path, 0) > revision or revision > self.revision_of(path):
            return None
        return [
            frame_index
            for frame_index in self._frame_indices.get(path, ())
            if self._changed_at[FrameKey(path, frame_index)] > revision
        ]

    @property
    def revision(self) -> int:
        """
        Count the changes to every result, so that what was computed from the catalog can be kept.

        Returns
        -------
        int
            Count growing with every recorded, reviewed, scored or removed result.
        """
        return self._revision

    def media_revisions(self) -> dict[Path, int]:
        """
        Count the changes to the results of every media file that ever had one.

        Returns
        -------
        dict[Path, int]
            ``revision_of`` of every such file, including those whose results were all removed; a copy.
        """
        return dict(self._revisions)

    def stored_in(self, path: Path) -> tuple[StoredResult, ...]:
        """
        Find the stored results of one media file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        tuple[StoredResult, ...]
            The result of the image, or those of the recognized frames of the video in frame order.
        """
        return tuple(self._results[frame_key] for frame_key in self.keys_of(path))

    def stored_of(self, frame_key: FrameKey) -> StoredResult | None:
        """
        Find the stored result of one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Picture to look up.

        Returns
        -------
        StoredResult | None
            ``None`` if it has not been recognized.
        """
        return self._results.get(frame_key)

    def result_of(self, frame_key: FrameKey) -> FrameResult | None:
        """
        Find the result of one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Picture to look up.

        Returns
        -------
        FrameResult | None
            ``None`` if it has not been recognized.
        """
        stored: StoredResult | None = self._results.get(frame_key)
        return None if stored is None else stored.result

    def frame_indices_of(self, path: Path) -> list[int]:
        """
        Recognized frames of a video.

        Parameters
        ----------
        path : Path
            Video file.

        Returns
        -------
        list[int]
            Frame indices in ascending order; a copy.
        """
        return list(self._frame_indices.get(path, ()))

    def keys_of(self, path: Path) -> tuple[FrameKey, ...]:
        """
        Recognized pictures of one media file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        tuple[FrameKey, ...]
            The image key, or the recognized frames of the video in frame order.
        """
        image_key: FrameKey = FrameKey(path)
        if image_key in self._results:
            return (image_key,)
        return tuple(FrameKey(path, frame_index) for frame_index in self._frame_indices.get(path, ()))

    def displayed_key(self, frame_key: FrameKey) -> FrameKey | None:
        """
        Recognized picture whose result is shown for a picture.

        Parameters
        ----------
        frame_key : FrameKey
            Shown image or video frame.

        Returns
        -------
        FrameKey | None
            The key itself when recognized, ``None`` otherwise; a result is never shown on another frame.
        """
        return frame_key if frame_key in self._results else None

    def set_accepted(self, frame_key: FrameKey, indices: Iterable[int], is_accepted: bool) -> None:
        """
        Keep or reject some findings of one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture.
        indices : Iterable[int]
            Findings of its result.
        is_accepted : bool
            True to keep them, False to reject them.

        Raises
        ------
        KeyError
            If the picture has not been recognized.
        IndexError
            If an index is outside its findings; nothing changes then.
        """
        stored: StoredResult | None = self._results.get(frame_key)
        if stored is None:
            raise KeyError(f"{frame_key.label} has not been recognized")
        changed: StoredResult = stored.with_accepted(frozenset(indices), is_accepted)
        self._mark_changed(frame_key)
        self._results[frame_key] = changed

    def rescore(self, rescored: Callable[[FrameResult], FrameResult]) -> None:
        """
        Replace every result by a copy scored again, keeping its signature and rejections.

        A result that scoring leaves as it is stays stored as it is, so savers see it unchanged.

        Parameters
        ----------
        rescored : Callable[[FrameResult], FrameResult]
            Result scored again from a stored one.
        """
        for frame_key, stored in self._results.items():
            result: FrameResult = rescored(stored.result)
            if result is not stored.result:
                self._results[frame_key] = replace(stored, result=result)
            self._mark_changed(frame_key)

    def prompt_change_of(self, frame_key: FrameKey, current: PromptSignature) -> PromptChange | None:
        """
        How the classes changed since a picture was recognized.

        Parameters
        ----------
        frame_key : FrameKey
            Picture to look up.
        current : PromptSignature
            What the classes query now, narrowed to the query kinds of the model.

        Returns
        -------
        PromptChange | None
            ``None`` if it has not been recognized.
        """
        stored: StoredResult | None = self._results.get(frame_key)
        return None if stored is None else PromptChange.between(stored.signature, current)

    def remove(self, frame_key: FrameKey) -> None:
        """
        Forget the result of one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Picture to forget; nothing happens if it is not stored.
        """
        _ = self._withheld_rejections.pop(frame_key, None)
        removed: StoredResult | None = self._results.pop(frame_key, None)
        if removed is None:
            return
        self._forget_seconds(removed)
        self._mark_changed(frame_key)
        self._removed_at[frame_key.path] = self._changed_at.pop(frame_key)
        if frame_key.frame_index is None:
            return
        indices: list[int] = self._frame_indices.get(frame_key.path, [])
        position: int = bisect.bisect_left(indices, frame_key.frame_index)
        if position < len(indices) and indices[position] == frame_key.frame_index:
            indices.pop(position)
        if not indices:
            self._frame_indices.pop(frame_key.path, None)

    def remove_media(self, path: Path) -> bool:
        """
        Forget every result of one media file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        bool
            Whether the file had a result.
        """
        keys: tuple[FrameKey, ...] = self.keys_of(path)
        for frame_key in keys:
            self.remove(frame_key)
        return bool(keys)

    def _forget_seconds(self, stored: StoredResult | None) -> None:
        if stored is not None and stored.inference_seconds is not None:
            self._sorted_seconds.pop(bisect.bisect_left(self._sorted_seconds, stored.inference_seconds))

    def _mark_changed(self, frame_key: FrameKey) -> None:
        revision: int = self._revisions.get(frame_key.path, 0) + 1
        self._revisions[frame_key.path] = revision
        self._changed_at[frame_key] = revision
        self._revision += 1
