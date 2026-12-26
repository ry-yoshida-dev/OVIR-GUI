from dataclasses import dataclass, replace

from ...storage import ClassSet


@dataclass(frozen=True)
class ClassState:
    """
    Classes of one task at one moment, with the saved class set they belonged to.

    Attributes
    ----------
    class_set : ClassSet
        Classes with their phrases and reference images.
    class_set_name : str
        Saved class set the classes were last loaded from or saved to; empty for none.
    is_edited : bool
        Whether the classes differ from those restored, loaded or saved last.
    """

    class_set: ClassSet
    class_set_name: str
    is_edited: bool

    def has_same_classes(self, other: "ClassState") -> bool:
        """
        Whether two states list the same classes with the same phrases and reference boxes.

        Parameters
        ----------
        other : ClassState
            State to compare with.

        Returns
        -------
        bool
            True when they differ at most in the class set they belong to.
        """
        return self.class_set.has_same_classes(other.class_set)

    def after_saving(self, name: str, saved: ClassSet) -> "ClassState":
        """
        Tell anew whether the classes differ from their class set, once a set was written.

        Parameters
        ----------
        name : str
            Name of the class set written.
        saved : ClassSet
            Classes written.

        Returns
        -------
        ClassState
            The same state for classes of another set.
        """
        if self.class_set_name.casefold() != name.casefold():
            return self
        return replace(self, is_edited=not self.class_set.has_same_classes(saved))

    def following_rename(self, name: str, new_name: str) -> "ClassState":
        """
        Keep the classes tied to their class set when it is renamed.

        Parameters
        ----------
        name : str
            Former set name.
        new_name : str
            New set name.

        Returns
        -------
        ClassState
            The same state for classes of another set.
        """
        return replace(self, class_set_name=new_name) if self.class_set_name == name else self
