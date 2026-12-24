from fastapi import Response

from ..data_types import JsonObject
from .json_encoder import JsonEncoder


class JsonResponse(Response):
    """
    Response carrying a JSON document written by ``JsonEncoder``, either now or already on another thread.

    The results of thousands of pictures make documents of megabytes; returned as a plain ``dict``, FastAPI would
    check and convert every value of them on the event loop first.
    """

    media_type = "application/json"

    def render(self, content: JsonObject | bytes) -> bytes:
        """
        Encode the document.

        Parameters
        ----------
        content : JsonObject | bytes
            Document to send, or its JSON.

        Returns
        -------
        bytes
            UTF-8 JSON.
        """
        return content if isinstance(content, bytes) else JsonEncoder.encode(content)
