from collections.abc import Set
from itertools import count

import numpy as np
from geometry import Box2DFormat, Boxes2D
from open_vocabulary_detector import Prompt, PromptQuery, TextQuery, VisualQuery, VisualReference

from ...data_types import FloatArray
from ...prompting import LabeledPrompt, VisualExample


class DetectorPromptBuilder:
    """
    Turns a ``LabeledPrompt`` into the prompt of ``open_vocabulary_detector``, also used by the segmenters.

    A visual example becomes one visual query whose reference holds every box of the example. The query of an
    unchanged example of a class is reused, so the detector finds its embedding in its cache; queries of examples no
    longer prompted are forgotten. Equal examples of two classes stay two queries, since the library takes a query
    object once. A class queried by exemplar boxes alone gets a text query nothing else of the prompt uses, its name
    where that is free, which SAM 3 ignores where the boxes define the class.
    """

    def __init__(self) -> None:
        """Start with no visual queries remembered."""
        self._queries: dict[tuple[str, VisualExample], VisualQuery] = {}

    def build(self, prompt: LabeledPrompt) -> Prompt:
        """
        Library prompt of the classes.

        Parameters
        ----------
        prompt : LabeledPrompt
            Classes with their phrases and visual examples.

        Returns
        -------
        Prompt
            Prompt whose queries follow ``prompt.prompt_labels``.
        """
        used_queries: dict[tuple[str, VisualExample], VisualQuery] = {}
        used_texts: set[str] = {
            TextQuery(phrase).text.casefold() for prompt_class in prompt.classes for phrase in prompt_class.phrases
        }
        class_queries: dict[str, tuple[PromptQuery, ...]] = {}
        for prompt_class in prompt.classes:
            queries: list[PromptQuery] = [TextQuery(phrase) for phrase in prompt_class.phrases]
            if prompt_class.is_exemplar_only:
                placeholder: TextQuery = self._unused_text(prompt_class.name, used_texts)
                used_texts.add(placeholder.text.casefold())
                queries.append(placeholder)
            for example in prompt_class.visual_examples:
                query: VisualQuery = self._queries.get((prompt_class.name, example)) or self._query_of(example)
                used_queries[prompt_class.name, example] = query
                queries.append(query)
            class_queries[prompt_class.name] = tuple(queries)
        self._queries = used_queries
        return Prompt(class_queries)

    @staticmethod
    def _unused_text(class_name: str, used_texts: Set[str]) -> TextQuery:
        query: TextQuery = TextQuery(class_name)
        for number in count(2):
            if query.text.casefold() not in used_texts:
                break
            query = TextQuery(f"{class_name} {number}")
        return query

    @staticmethod
    def _query_of(example: VisualExample) -> VisualQuery:
        boxes: Boxes2D[FloatArray] = Boxes2D.register(
            value=np.array(example.boxes, dtype=np.float64).reshape(-1, 4), box2d_format=Box2DFormat.XYXY
        )
        return VisualQuery(references=(VisualReference(image=example.pixels, boxes=boxes),))
