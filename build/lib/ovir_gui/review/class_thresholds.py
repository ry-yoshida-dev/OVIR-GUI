from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True)
class ClassThresholds:
    """
    Minimum confidence a finding needs to be kept: a default one, replaced per class, in turn replaced per prompt.

    Findings below their minimum stay stored but are dimmed or hidden in the results and the image, and left out of
    exports, so the cut can be tuned without recognizing again. A prompt is the phrase or reference image that matched
    a finding, so a class queried by several prompts can keep a loose prompt strict. Minimums are keyed by class name
    and prompt, so they survive reordering the classes.

    Attributes
    ----------
    default_minimum : float
        Minimum of every class without its own, in ``[0, 1]``; 0 keeps every detection.
    class_minimums : Mapping[str, float]
        Own minimum of some classes, in ``[0, 1]``; kept as a read-only copy.
    prompt_minimums : Mapping[str, Mapping[str, float]]
        Own minimum of some prompts by class name and prompt, in ``[0, 1]``; kept as a read-only copy without classes
        lacking prompts.

    Raises
    ------
    ValueError
        If a minimum is outside ``[0, 1]`` or a class name or prompt is blank.
    """

    default_minimum: float = 0.0
    # Read-only mappings are not hashable, so the hash is taken from the default alone.
    class_minimums: Mapping[str, float] = field(default_factory=lambda: MappingProxyType({}), hash=False)
    prompt_minimums: Mapping[str, Mapping[str, float]] = field(default_factory=lambda: MappingProxyType({}), hash=False)

    def __post_init__(self) -> None:
        minimums: dict[str, float] = dict(self.class_minimums)
        prompts: dict[str, MappingProxyType[str, float]] = {
            class_name: MappingProxyType(dict(by_prompt))
            for class_name, by_prompt in self.prompt_minimums.items()
            if by_prompt
        }
        named_minimums: list[tuple[str, float]] = [
            ("default", self.default_minimum),
            *minimums.items(),
            *(
                (f"{class_name}/{prompt}", minimum)
                for class_name, by_prompt in prompts.items()
                for prompt, minimum in by_prompt.items()
            ),
        ]
        for name, minimum in named_minimums:
            if not 0.0 <= minimum <= 1.0:
                raise ValueError(f"minimum confidence of {name} must be in [0, 1]. got {minimum}")
        if any(not class_name.strip() for class_name in (*minimums, *prompts)):
            raise ValueError(f"class names must not be blank. got {[*minimums, *prompts]}")
        if any(not prompt.strip() for by_prompt in prompts.values() for prompt in by_prompt):
            raise ValueError(f"prompts must not be blank. got {[list(by_prompt) for by_prompt in prompts.values()]}")
        object.__setattr__(self, "class_minimums", MappingProxyType(minimums))
        object.__setattr__(self, "prompt_minimums", MappingProxyType(prompts))

    def minimum_of(self, class_name: str, matched_prompt: str | None = None) -> float:
        """
        Minimum confidence of one class or one of its prompts.

        Parameters
        ----------
        class_name : str
            Class to look up.
        matched_prompt : str | None, optional
            Matched prompt of the class; ``None`` looks up the class alone.

        Returns
        -------
        float
            The own minimum of the prompt, else of the class, else the default one.
        """
        if matched_prompt is not None:
            by_prompt: Mapping[str, float] | None = self.prompt_minimums.get(class_name)
            prompt_minimum: float | None = None if by_prompt is None else by_prompt.get(matched_prompt)
            if prompt_minimum is not None:
                return prompt_minimum
        return self.class_minimums.get(class_name, self.default_minimum)

    def is_reaching_minimum(self, class_name: str, matched_prompt: str | None, confidence: float) -> bool:
        """
        Whether a finding reaches the minimum of its prompt.

        Parameters
        ----------
        class_name : str
            Class of the finding.
        matched_prompt : str | None
            Prompt that matched the finding; ``None`` for a classification whose prompts were merged, which takes the
            minimum of its class.
        confidence : float
            Confidence of the finding.

        Returns
        -------
        bool
            True when ``confidence`` is at least the minimum of the prompt of ``class_name``.
        """
        return confidence >= self.minimum_of(class_name, matched_prompt)

    def with_class_renamed(self, old_name: str, new_name: str, renamed_prompts: Mapping[str, str]) -> "ClassThresholds":
        """
        Minimums with one class name replaced, so a renamed class keeps its own ones.

        Parameters
        ----------
        old_name : str
            Previous class name.
        new_name : str
            Current class name; a minimum left over from an earlier class of this name is replaced.
        renamed_prompts : Mapping[str, str]
            Current prompt of each prompt renamed along with the class.

        Returns
        -------
        ClassThresholds
            Copy whose minimums of ``old_name`` belong to ``new_name``.
        """
        if old_name == new_name:
            return self
        class_minimums: dict[str, float] = dict(self.class_minimums)
        prompt_minimums: dict[str, dict[str, float]] = {
            class_name: dict(by_prompt) for class_name, by_prompt in self.prompt_minimums.items()
        }
        _ = class_minimums.pop(new_name, None)
        _ = prompt_minimums.pop(new_name, None)
        if old_name in class_minimums:
            class_minimums[new_name] = class_minimums.pop(old_name)
        if old_name in prompt_minimums:
            prompt_minimums[new_name] = {
                renamed_prompts.get(prompt, prompt): minimum
                for prompt, minimum in prompt_minimums.pop(old_name).items()
            }
        return ClassThresholds(self.default_minimum, class_minimums, prompt_minimums)
