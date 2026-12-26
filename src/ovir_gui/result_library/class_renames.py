from ..prompting import PromptSignature


class ClassRenames:
    """Classes renamed since the application started, so findings are matched under the new name of their class."""

    def __init__(self) -> None:
        """Start without a renamed class."""
        self._latest_names: dict[str, str] = {}

    def add(self, name: str, new_name: str) -> None:
        """
        Note that a class was renamed, also when undoing or redoing it.

        Parameters
        ----------
        name : str
            Name before.
        new_name : str
            Name from now on.
        """
        renamed: dict[str, str] = {
            earlier: new_name if latest == name else latest for earlier, latest in self._latest_names.items()
        }
        renamed[name] = new_name
        self._latest_names = {earlier: latest for earlier, latest in renamed.items() if earlier != latest}

    def name_in(self, signature: PromptSignature, name: str) -> str:
        """
        Name a class of an earlier result goes by among the classes queried now.

        Parameters
        ----------
        signature : PromptSignature
            Classes queried now.
        name : str
            Name in the earlier result.

        Returns
        -------
        str
            The name itself while a class of this name is queried, otherwise the one it was renamed to, if any.
        """
        return name if signature.class_named(name) is not None else self._latest_names.get(name, name)
