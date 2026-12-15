from fastapi import Response
from pydantic_core import to_json

from ..data_types import JsonObject


class JsonResponse(Response):
    """
    Response carrying a JSON document written by a compiled encoder.

    The results of thousands of pictures make documents of megabytes; returned as a plain ``dict``, FastAPI would
    check and convert every value of them on the event loop first. Numbers that are not finite become ``null``.
    """

    media_type = "application/json"

    def render(self, content: JsonObject) -> bytes:
        """
        Encode the document.

        Parameters
        ----------
        content : JsonObject
            Document to send.

        Returns
        -------
        bytes
            UTF-8 JSON.
        """
        return to_json(content, inf_nan_mode="null")
