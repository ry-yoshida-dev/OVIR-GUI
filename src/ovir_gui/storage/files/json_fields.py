import json
from typing import cast

from ...data_types import JsonValue


class JsonFields:
    """Typed access to parsed JSON values, raising ``TypeError`` naming the field when a value has another type."""

    @staticmethod
    def parse(text: str) -> JsonValue:
        """
        Parse JSON text.

        Parameters
        ----------
        text : str
            JSON document.

        Returns
        -------
        JsonValue
            Parsed value.

        Raises
        ------
        json.JSONDecodeError
            If ``text`` is not valid JSON.
        """
        return cast(JsonValue, json.loads(text))

    @staticmethod
    def object_of(value: JsonValue, description: str) -> dict[str, JsonValue]:
        """
        Read a JSON object.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        dict[str, JsonValue]
            The object.

        Raises
        ------
        TypeError
            If ``value`` is not an object.
        """
        if not isinstance(value, dict):
            raise TypeError(f"{description} must be a JSON object. got {type(value).__name__}")
        return value

    @staticmethod
    def list_of(value: JsonValue, description: str) -> list[JsonValue]:
        """
        Read a JSON array.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        list[JsonValue]
            The array.

        Raises
        ------
        TypeError
            If ``value`` is not an array.
        """
        if not isinstance(value, list):
            raise TypeError(f"{description} must be a JSON array. got {type(value).__name__}")
        return value

    @staticmethod
    def string_of(value: JsonValue, description: str) -> str:
        """
        Read a JSON string.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        str
            The string.

        Raises
        ------
        TypeError
            If ``value`` is not a string.
        """
        if not isinstance(value, str):
            raise TypeError(f"{description} must be a string. got {type(value).__name__}")
        return value

    @staticmethod
    def number_of(value: JsonValue, description: str) -> float:
        """
        Read a JSON number.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        float
            The number.

        Raises
        ------
        TypeError
            If ``value`` is not a number; booleans are rejected.
        """
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise TypeError(f"{description} must be a number. got {value!r}")
        return float(value)

    @classmethod
    def numbers_of(cls, value: JsonValue, description: str, count: int) -> tuple[float, ...]:
        """
        Read a JSON array holding a fixed count of numbers, e.g. the corners of a box.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.
        count : int
            Numbers the array must hold.

        Returns
        -------
        tuple[float, ...]
            The numbers.

        Raises
        ------
        TypeError
            If ``value`` is not an array of numbers.
        ValueError
            If the array holds another count of numbers.
        """
        numbers: tuple[float, ...] = tuple(
            cls.number_of(number, description) for number in cls.list_of(value, description)
        )
        if len(numbers) != count:
            raise ValueError(f"{description} needs {count} numbers. got {list(numbers)}")
        return numbers

    @staticmethod
    def integer_of(value: JsonValue, description: str) -> int:
        """
        Read a JSON integer.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        int
            The integer.

        Raises
        ------
        TypeError
            If ``value`` is not an integer; booleans are rejected.
        """
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{description} must be an integer. got {value!r}")
        return value

    @staticmethod
    def boolean_of(value: JsonValue, description: str) -> bool:
        """
        Read a JSON boolean.

        Parameters
        ----------
        value : JsonValue
            Parsed value.
        description : str
            Name of the field, used in the error message.

        Returns
        -------
        bool
            The boolean.

        Raises
        ------
        TypeError
            If ``value`` is not a boolean.
        """
        if not isinstance(value, bool):
            raise TypeError(f"{description} must be a boolean. got {value!r}")
        return value
