from collections.abc import Iterable

from pydantic_core import to_json

from ..data_types import JsonObject, JsonValue


class JsonEncoder:
    """
    Writes JSON with a compiled encoder; numbers that are not finite become ``null``.

    The encoder lets no other thread run until it returns, and the values of a document of megabytes slow every
    collection of unused memory down. The entries of a long list are therefore encoded one by one as they are built and
    joined at the end.
    """

    @staticmethod
    def encode(value: JsonValue) -> bytes:
        """
        Encode a value at once.

        Parameters
        ----------
        value : JsonValue
            Document or part of one.

        Returns
        -------
        bytes
            UTF-8 JSON.
        """
        return to_json(value, inf_nan_mode="null")

    @classmethod
    def encode_with_list(cls, document: JsonObject, list_name: str, entries: Iterable[bytes]) -> bytes:
        """
        Encode a document with one more member, a list whose entries are encoded already.

        Parameters
        ----------
        document : JsonObject
            The other members, at least one.
        list_name : str
            Name of the list, not among the other members.
        entries : Iterable[bytes]
            JSON of every entry.

        Returns
        -------
        bytes
            UTF-8 JSON of the document with the list as its last member.

        Raises
        ------
        ValueError
            If the document has no member or one of the name of the list.
        """
        if not document or list_name in document:
            raise ValueError(f"the document must have members other than {list_name}. got {list(document)}")
        return cls.encode(document)[:-1] + b"," + cls.encode(list_name) + b":[" + b",".join(entries) + b"]}"
