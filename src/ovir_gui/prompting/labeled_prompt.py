from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from functools import cached_property

from ..media import FrameKey
from .picture_prompts.frame import FramePrompt
from .picture_prompts.snapshot import PicturePrompts
from .prompt_class import PromptClass
from .query_kind import QueryKind
from .staleness.signature import PromptSignature


@dataclass(frozen=True, eq=False)
class LabeledPrompt:
    """
    What a run recognizes, independent of the model library.

    It holds the classes with their queries, the exemplar boxes and object marks drawn on the pictures, and tells later
    whether a result is still current.

    Model adapters turn it into the prompt type of their library; class queries keep the order of ``prompt_labels``
    (every class in order, its phrases first, then its reference images), so a matched query index names its label.
    Models taking object marks ask for the marks of each picture instead, and automatic mask generation ignores the
    prompt.

    Attributes
    ----------
    classes : tuple[PromptClass, ...]
        Classes queried by phrases, reference images or exemplar boxes, in class-id order; empty for models taking
        object marks or nothing.
    class_signature : PromptSignature
        What every current class queries, with every query kind and without drawings.
    query_kinds : frozenset[QueryKind]
        Query kinds of the model, narrowing the signature of every result.
    picture_prompts : PicturePrompts
        Exemplar boxes and object marks of the media being recognized.
    is_sequential : bool
        Whether the model follows objects through a video, so each frame depends on the drawings of its whole file.
    run : object
        Identity of the run the prompt was built for, kept by copies such as one with shrunk drawings.
    """

    classes: tuple[PromptClass, ...]
    class_signature: PromptSignature
    query_kinds: frozenset[QueryKind]
    picture_prompts: PicturePrompts = field(default_factory=PicturePrompts)
    is_sequential: bool = False
    run: object = field(default_factory=object, repr=False)

    @property
    def class_names(self) -> tuple[str, ...]:
        """
        Names of the queried classes in class-id order.

        Returns
        -------
        tuple[str, ...]
            Name of every class.
        """
        return tuple(prompt_class.name for prompt_class in self.classes)

    @property
    def prompt_labels(self) -> tuple[str, ...]:
        """
        Label of every class query in query order.

        Returns
        -------
        tuple[str, ...]
            Phrases, reference image names and exemplar labels.
        """
        return tuple(label for prompt_class in self.classes for label in prompt_class.prompt_labels)

    @property
    def is_exemplar_queried(self) -> bool:
        """
        Whether exemplar boxes take part in the run.

        Returns
        -------
        bool
            True when the model takes exemplars and some are drawn.
        """
        return QueryKind.EXEMPLAR in self.query_kinds and bool(self.picture_prompts.exemplars)

    def frame_prompt_of(self, frame_key: FrameKey) -> FramePrompt:
        """
        Drawings of one picture the model takes.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture.

        Returns
        -------
        FramePrompt
            Its exemplar boxes and object marks, each kept only when the model takes it.
        """
        drawn: FramePrompt = self.picture_prompts.get_frame_prompt(frame_key)
        return FramePrompt(
            exemplars=drawn.exemplars if QueryKind.EXEMPLAR in self.query_kinds else (),
            marks=drawn.marks if QueryKind.MARK in self.query_kinds else (),
        )

    def signature_of(self, frame_key: FrameKey) -> PromptSignature:
        """
        Return what the result of one picture is recognized with.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture.

        Returns
        -------
        PromptSignature
            Classes with the drawings the picture depends on, narrowed to the query kinds of the model.
        """
        drawings: FramePrompt = self.picture_prompts.relevant_to(frame_key, self.is_sequential)
        signature: PromptSignature | None = self._signatures.get(drawings)
        if signature is None:
            signature = self.class_signature.with_drawings(drawings).for_query_kinds(self.query_kinds)
            self._signatures[drawings] = signature
        return signature

    def restricted_to(self, class_names: Iterable[str]) -> "LabeledPrompt":
        """
        Return the same prompt querying some of its classes only.

        Parameters
        ----------
        class_names : Iterable[str]
            Classes to keep.

        Returns
        -------
        LabeledPrompt
            Copy whose classes are those named, in class-id order.
        """
        kept: frozenset[str] = frozenset(class_names)
        return replace(self, classes=tuple(prompt_class for prompt_class in self.classes if prompt_class.name in kept))

    @cached_property
    def _signatures(self) -> dict[FramePrompt, PromptSignature]:
        # The pictures drawn alike share one signature, however many results of a run keep it.
        return {}
