import asyncio

from fastapi import APIRouter

from ...data_types import JsonObject
from ...inference import AccessRequest, BrowserLogin, ModelHubAccount, WeightsAccess
from ..context import WebContext
from ..request_bodies.model_hub.browser_login import BrowserLoginBody
from ..request_bodies.model_hub.token import TokenBody


class ModelHubRoutes:
    """
    Requests about the Hugging Face account.

    They tell whether the weights of a model can be downloaded, log in with the browser or an access token, log out, and
    go on with or leave the recognition waiting for a login. Requests asking the hub run off the event loop.
    """

    def __init__(self, context: WebContext) -> None:
        """
        Handle requests on the shared account and workspace.

        Parameters
        ----------
        context : WebContext
            Shared workspace and helpers.
        """
        self._context: WebContext = context

    def router(self) -> APIRouter:
        """
        Routes of the account requests.

        Returns
        -------
        APIRouter
            Router under ``/api/model-hub``.
        """
        router: APIRouter = APIRouter(prefix="/api/model-hub")
        context: WebContext = self._context
        account: ModelHubAccount = context.model_hub_account

        @router.get("/access")
        async def access(weights_path: str) -> JsonObject:
            weights_access: WeightsAccess = await asyncio.to_thread(account.access_to_weights, weights_path)
            answer: JsonObject = {
                "access": weights_access.value,
                "repository": weights_path,
                "user_name": None,
                "request": None,
                "is_reviewed_by_hand": None,
            }
            if weights_access is WeightsAccess.APPROVAL_NEEDED:
                request: AccessRequest = await asyncio.to_thread(account.access_request, weights_path)
                answer["user_name"] = await asyncio.to_thread(account.user_name)
                answer["request"] = request.value
                answer["is_reviewed_by_hand"] = await asyncio.to_thread(account.is_reviewed_by_hand, weights_path)
            return answer

        @router.post("/login/token")
        async def log_in_with_token(body: TokenBody) -> JsonObject:
            return {"user_name": await asyncio.to_thread(account.log_in_with_token, body.token)}

        @router.post("/login/browser")
        async def start_browser_login() -> JsonObject:
            browser_login: BrowserLogin = await asyncio.to_thread(account.start_browser_login)
            return {"user_code": browser_login.user_code, "verification_url": browser_login.verification_url}

        @router.post("/login/browser/wait")
        async def finish_browser_login(body: BrowserLoginBody) -> JsonObject:
            return {"user_name": await asyncio.to_thread(account.finish_browser_login, body.user_code)}

        @router.post("/login/browser/cancel")
        async def cancel_browser_login(body: BrowserLoginBody) -> JsonObject:
            account.cancel_browser_login(body.user_code)
            return {}

        @router.post("/logout")
        async def log_out() -> JsonObject:
            await asyncio.to_thread(account.log_out)
            return {}

        @router.post("/recognition/resume")
        async def resume_recognition() -> JsonObject:
            context.workspace.jobs.resume_after_access()
            return {}

        @router.post("/recognition/decline")
        async def decline_recognition() -> JsonObject:
            context.workspace.jobs.decline_access()
            return {}

        return router
