from enum import StrEnum


class ResponseMessageKind(StrEnum):
    """
    Type of an ASGI message sending an HTTP response.

    Servers may support extensions that send messages of other types, so a type is compared with these members rather
    than converted to one.
    """

    START = "http.response.start"
    BODY = "http.response.body"
    TRAILERS = "http.response.trailers"
