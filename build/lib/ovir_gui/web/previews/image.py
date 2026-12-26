from dataclasses import dataclass
from http import HTTPStatus
from typing import ClassVar

from fastapi import Response


@dataclass(frozen=True)
class ImagePreview:
    """
    Encoded image a browser can display.

    Attributes
    ----------
    content : bytes
        Encoded pixels.
    media_type : str
        MIME type of ``content``.
    """

    LASTING_CACHE_CONTROL: ClassVar[str] = "private, max-age=86400"
    REVALIDATED_CACHE_CONTROL: ClassVar[str] = "private, no-cache"

    content: bytes
    media_type: str

    def response(self, entity_tag: str | None = None) -> Response:
        """
        HTTP response carrying the image.

        Parameters
        ----------
        entity_tag : str | None, optional
            ``ETag`` the browser asks with again before every use, for an address that stays the same when the picture
            changes; without it the browser keeps the image for a day.

        Returns
        -------
        Response
            Response with the encoded pixels.
        """
        headers: dict[str, str] = {"Cache-Control": self.LASTING_CACHE_CONTROL}
        if entity_tag is not None:
            headers = self._revalidated_headers(entity_tag)
        return Response(content=self.content, media_type=self.media_type, headers=headers)

    @classmethod
    def unchanged_response(cls, entity_tag: str) -> Response:
        """
        HTTP response telling the browser to use the image it holds.

        Parameters
        ----------
        entity_tag : str
            ``ETag`` of the image.

        Returns
        -------
        Response
            Empty ``304 Not Modified`` response.
        """
        return Response(status_code=HTTPStatus.NOT_MODIFIED, headers=cls._revalidated_headers(entity_tag))

    @classmethod
    def _revalidated_headers(cls, entity_tag: str) -> dict[str, str]:
        return {"ETag": entity_tag, "Cache-Control": cls.REVALIDATED_CACHE_CONTROL}
