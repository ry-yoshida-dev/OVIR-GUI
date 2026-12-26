from pathlib import Path

from fastapi import APIRouter

from ...data_types import JsonObject, JsonValue
from ..context import WebContext
from ..embedding.policy import EmbeddingPolicy
from ..json_response import JsonResponse
from ..request_bodies.embedding.result_document import ResultDocumentBody


class EmbeddingRoutes:
    """
    Requests of the user interface shown inside another application.

    They tell which parent pages it may talk to, and build the documents of recognized objects it hands to them.
    """

    def __init__(self, context: WebContext, policy: EmbeddingPolicy) -> None:
        """
        Handle requests on the shared workspace for the pages of a policy.

        Parameters
        ----------
        context : WebContext
            Shared workspace and helpers.
        policy : EmbeddingPolicy
            Origins allowed to embed the interface.
        """
        self._context: WebContext = context
        self._policy: EmbeddingPolicy = policy

    def router(self) -> APIRouter:
        """
        Routes of the embedding requests.

        Returns
        -------
        APIRouter
            Router under ``/api``.
        """
        router: APIRouter = APIRouter(prefix="/api")
        context: WebContext = self._context
        policy: EmbeddingPolicy = self._policy

        @router.get("/embedding")
        async def embedding() -> JsonObject:
            origins: list[JsonValue] = list(policy.parent_origins)
            return {"parent_origins": origins}

        @router.post("/results/document")
        async def result_document(body: ResultDocumentBody) -> JsonResponse:
            paths: list[Path] | None = None if body.paths is None else context.open_paths_of(body.paths)
            return JsonResponse(await context.documents.results(context.workspace, paths))

        return router
