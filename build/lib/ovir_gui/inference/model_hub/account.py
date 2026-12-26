import os
from collections.abc import Sequence
from pathlib import Path
from time import monotonic
from typing import ClassVar, cast

from httpx2 import Client, HTTPError, Timeout, TransportError
from huggingface_hub import HfApi, get_token, login, logout, set_client_factory
from huggingface_hub._login import _save_oauth_token  # pyright: ignore[reportPrivateUsage]
from huggingface_hub.constants import HF_TOKEN_PATH
from huggingface_hub.errors import (
    DeviceCodeError,
    GatedRepoError,
    HfHubHTTPError,
    HFValidationError,
    OAuthErrorCode,
)
from huggingface_hub.utils._auth import get_stored_tokens
from huggingface_hub.utils._http import hf_request_event_hook
from huggingface_hub.utils._oauth_device import DeviceCodeInfo, poll_device_token, request_device_code

from ..weights.storage import WeightsStorage
from .access import WeightsAccess
from .access_error import WeightsAccessError
from .access_request import AccessRequest
from .browser_login import BrowserLogin
from .client import HubClient
from .offline_switch import HubOfflineSwitch


class ModelHubAccount:
    """
    The Hugging Face account this computer downloads weights with, and whether it may download a repository.

    A login is stored where ``hf auth login`` stores it, so the model libraries and other tools on this computer use
    it too. Logging in with the browser follows the device code flow of ``hf auth login``: the hub gives a code, the
    user approves it on the website, and the server waits for the token. That flow is not public in
    ``huggingface_hub`` and is reached through its private modules, which the locked version pins. Repositories found
    downloadable are remembered until the account changes, so choosing a model asks the hub once per repository.
    Weights completely on this computer stay usable whatever the hub answers. Every request gives up after
    ``REQUEST_TIMEOUT_SECONDS`` without an answer, where ``huggingface_hub`` would wait forever, and a hub that cannot
    be reached is not asked again for ``UNREACHABLE_RETRY_SECONDS``.
    """

    UNAUTHORIZED_STATUS: ClassVar[int] = 401
    REQUEST_WORDINGS: ClassVar[tuple[tuple[str, AccessRequest], ...]] = (
        ("awaiting a review", AccessRequest.PENDING),
        ("rejected", AccessRequest.DECLINED),
        ("not in the authorized list", AccessRequest.NOT_SENT),
    )
    TOKEN_VARIABLES: ClassVar[tuple[str, ...]] = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
    MANUAL_REVIEW: ClassVar[str] = "manual"
    UNREACHABLE_RETRY_SECONDS: ClassVar[float] = 60.0
    REQUEST_TIMEOUT_SECONDS: ClassVar[float] = 10.0

    def __init__(self) -> None:
        """Use the account stored on this computer, sending requests through clients waiting for offline loading."""
        set_client_factory(self._bounded_client)
        self._api: HfApi = HfApi()
        self._granted_repositories: set[str] = set()
        self._browser_logins: dict[str, BrowserLogin] = {}
        self._review_modes: dict[str, bool] = {}
        self._unreachable_until: float = 0.0

    @HubOfflineSwitch.online()
    def user_name(self) -> str | None:
        """
        Name of the account logged in on this computer.

        Returns
        -------
        str | None
            ``None`` when no token is stored or the hub refuses it; also when the hub cannot be reached.
        """
        token: str | None = get_token()
        if token is None:
            return None
        try:
            return self._name_of(token)
        except HTTPError:
            return None

    @HubOfflineSwitch.online()
    def access_to(self, repository: str) -> WeightsAccess:
        """
        Whether the weights of a repository can be downloaded with the account logged in.

        Parameters
        ----------
        repository : str
            Repository id on the hub, e.g. ``"facebook/sam3"``.

        Returns
        -------
        WeightsAccess
            ``UNKNOWN`` when the hub cannot be reached or is set offline, answers otherwise than expected, or the id is
            not of the hub.
        """
        if repository in self._granted_repositories:
            return WeightsAccess.GRANTED
        if HubOfflineSwitch.is_set_offline() or monotonic() < self._unreachable_until:
            return WeightsAccess.UNKNOWN
        token: str | None = get_token()
        try:
            self._api.auth_check(repository, token=token if token is not None else False)
        except GatedRepoError:
            return WeightsAccess.LOGIN_NEEDED if token is None else self._refused_access_of(token)
        except TransportError:
            self._unreachable_until = monotonic() + self.UNREACHABLE_RETRY_SECONDS
            return WeightsAccess.UNKNOWN
        except (HTTPError, HFValidationError):
            return WeightsAccess.UNKNOWN
        self._granted_repositories.add(repository)
        return WeightsAccess.GRANTED

    @HubOfflineSwitch.online()
    def access_request(self, repository: str) -> AccessRequest:
        """
        Where the logged-in account's request for access to a repository stands.

        The hub answers it only in the message refusing a download, e.g. *"Your request to access model ... is
        awaiting a review from the repo authors."*, so the message is matched against known wordings.

        Parameters
        ----------
        repository : str
            Repository id on the hub, e.g. ``"facebook/sam3"``.

        Returns
        -------
        AccessRequest
            ``UNCLEAR`` when no account is logged in, the account may download, the hub cannot be reached, or its
            message is not one of the known wordings.
        """
        token: str | None = get_token()
        if token is None:
            return AccessRequest.UNCLEAR
        try:
            self._api.auth_check(repository, token=token)
        except GatedRepoError as error:
            message: str = (error.server_message or str(error)).lower()
            return next(
                (request for wording, request in self.REQUEST_WORDINGS if wording in message), AccessRequest.UNCLEAR
            )
        except (HTTPError, HFValidationError):
            return AccessRequest.UNCLEAR
        return AccessRequest.UNCLEAR

    @HubOfflineSwitch.online()
    def is_reviewed_by_hand(self, repository: str) -> bool | None:
        """
        Whether the owner of a repository approves each request by hand, rather than the hub at once.

        Parameters
        ----------
        repository : str
            Repository id on the hub, e.g. ``"facebook/sam3"``.

        Returns
        -------
        bool | None
            ``None`` when the hub cannot be reached; a known answer is remembered.
        """
        if repository not in self._review_modes:
            try:
                gated: object = self._api.model_info(repository).gated
            except (HTTPError, HFValidationError, HfHubHTTPError):
                return None
            self._review_modes[repository] = gated == self.MANUAL_REVIEW
        return self._review_modes[repository]

    def access_to_weights(self, weights_path: str) -> WeightsAccess:
        """
        Whether the weights of a checkpoint can be loaded; Ultralytics files do not come from the hub.

        Parameters
        ----------
        weights_path : str
            Weights path of a preset, e.g. ``"facebook/sam3"`` or ``"yoloe-11l-seg.pt"``.

        Returns
        -------
        WeightsAccess
            ``GRANTED`` for Ultralytics files and for refused weights completely on this computer, otherwise as
            ``access_to``.
        """
        if weights_path.endswith(WeightsStorage.ULTRALYTICS_SUFFIX):
            return WeightsAccess.GRANTED
        access: WeightsAccess = self.access_to(weights_path)
        if access.is_refused and WeightsStorage.on_this_computer().is_complete(weights_path):
            return WeightsAccess.GRANTED
        return access

    def require_access(self, weights_paths: Sequence[str]) -> bool:
        """
        Make sure every checkpoint can be loaded before a model loads them.

        Parameters
        ----------
        weights_paths : Sequence[str]
            Weights paths the model loads.

        Returns
        -------
        bool
            True when the hub refuses a checkpoint but all of them are completely on this computer, so the model must
            load with the hub offline.

        Raises
        ------
        WeightsAccessError
            For the first checkpoint needing a login or the owner's approval to be downloaded.
        """
        storage: WeightsStorage = WeightsStorage.on_this_computer()
        for weights_path in weights_paths:
            if weights_path.endswith(WeightsStorage.ULTRALYTICS_SUFFIX):
                continue
            access: WeightsAccess = self.access_to(weights_path)
            if access.is_refused:
                if all(storage.is_complete(path) for path in weights_paths):
                    return True
                raise WeightsAccessError(weights_path, access)
        return False

    @HubOfflineSwitch.online()
    def log_in_with_token(self, token: str) -> str:
        """
        Check an access token with the hub and store it as the login of this computer.

        Parameters
        ----------
        token : str
            Access token created on the Hugging Face website.

        Returns
        -------
        str
            Name of the account the token belongs to.

        Raises
        ------
        ValueError
            If the token is empty, or the hub does not accept it.
        PermissionError
            If a token of the environment would be used instead of this one.
        ConnectionError
            If the hub cannot be reached.
        """
        self._refuse_ineffective_login()
        token = token.strip()
        if token == "":
            raise ValueError("Paste an access token.")
        try:
            name: str = self._name_of(token)
        except HfHubHTTPError as error:
            if error.response.status_code == self.UNAUTHORIZED_STATUS:
                raise ValueError("Hugging Face did not accept this token.") from error
            raise
        except TransportError as error:
            raise ConnectionError("Hugging Face cannot be reached. Check the connection and try again.") from error
        login(token=token, add_to_git_credential=False, skip_if_logged_in=False)
        self._granted_repositories.clear()
        return name

    @HubOfflineSwitch.online()
    def start_browser_login(self) -> BrowserLogin:
        """
        Ask the hub for a code the user approves on the website.

        Returns
        -------
        BrowserLogin
            Code and page to open; pass its code to ``finish_browser_login``.

        Raises
        ------
        PermissionError
            If a token of the environment would be used instead of the login.
        ConnectionError
            If the hub cannot be reached.
        """
        self._refuse_ineffective_login()
        try:
            device: DeviceCodeInfo = request_device_code()
        except DeviceCodeError as error:
            raise ConnectionError(str(error)) from error
        browser_login: BrowserLogin = BrowserLogin(
            user_code=device["user_code"], verification_url=device["verification_uri_complete"], device=device
        )
        self._browser_logins[browser_login.user_code] = browser_login
        return browser_login

    @HubOfflineSwitch.online()
    def finish_browser_login(self, user_code: str) -> str:
        """
        Wait until the user approves the code on the website, then store the login of this computer.

        Blocks for up to the lifetime of the code, about fifteen minutes, or until ``cancel_browser_login`` stops it.

        Parameters
        ----------
        user_code : str
            Code of a login started with ``start_browser_login``.

        Returns
        -------
        str
            Name of the account logged in.

        Raises
        ------
        KeyError
            If no login was started with this code.
        PermissionError
            If the user denied the request on the website.
        TimeoutError
            If the code expired before it was approved.
        InterruptedError
            If the login was cancelled.
        ConnectionError
            If the hub answered otherwise than expected.
        """
        browser_login: BrowserLogin | None = self._browser_logins.get(user_code)
        if browser_login is None:
            raise KeyError(f"No login is waiting for the code {user_code}.")
        try:
            _, name = _save_oauth_token(
                poll_device_token(browser_login.device, on_pending=browser_login.stop_if_cancelled)
            )
        except DeviceCodeError as error:
            match error.error_code:
                case OAuthErrorCode.ACCESS_DENIED:
                    raise PermissionError("The login was denied on Hugging Face.") from error
                case OAuthErrorCode.EXPIRED_TOKEN:
                    raise TimeoutError("The login code expired. Log in again.") from error
                case _:
                    raise ConnectionError(str(error)) from error
        finally:
            _ = self._browser_logins.pop(user_code, None)
        self._granted_repositories.clear()
        return name

    def cancel_browser_login(self, user_code: str) -> None:
        """
        Stop waiting for a browser login, e.g. once the user closed the dialog; the wait ends at its next poll.

        Parameters
        ----------
        user_code : str
            Code of a login started with ``start_browser_login``; a login no longer waiting is ignored.
        """
        browser_login: BrowserLogin | None = self._browser_logins.get(user_code)
        if browser_login is not None:
            browser_login.cancel()

    def cancel_browser_logins(self) -> None:
        """Stop waiting for every browser login, e.g. when the server quits; safe to call from any thread."""
        for browser_login in tuple(self._browser_logins.values()):
            browser_login.cancel()

    def log_out(self) -> None:
        """
        Remove the login of this computer, as ``hf auth logout`` does for the active token.

        Raises
        ------
        PermissionError
            If the token comes from an environment variable such as ``HF_TOKEN``, which only its owner can unset.
        """
        token: str | None = get_token()
        if token is None:
            return
        if self._is_given_by_environment(token):
            raise PermissionError("The token is set by the HF_TOKEN environment variable; unset it to log out.")
        active_names: list[str] = [name for name, stored in get_stored_tokens().items() if stored == token]
        if active_names:
            for name in active_names:
                logout(token_name=name)
        else:
            Path(HF_TOKEN_PATH).unlink()
        self._granted_repositories.clear()

    @classmethod
    def _is_given_by_environment(cls, token: str) -> bool:
        # The stored login may hold the same token, which the variable overrides all the same.
        if any(os.environ.get(name, "").strip() == token for name in cls.TOKEN_VARIABLES):
            return True
        token_file: Path = Path(HF_TOKEN_PATH)
        return not token_file.is_file() or token_file.read_text(encoding="utf-8").strip() != token

    def _refuse_ineffective_login(self) -> None:
        """Tell that a login would change nothing, as a token of the environment is used before the stored one."""
        token: str | None = get_token()
        if token is not None and self._is_given_by_environment(token):
            raise PermissionError(
                "The HF_TOKEN environment variable is used instead of a login; unset it and restart ovir-gui, "
                + "or set it to the token of the other account."
            )

    @classmethod
    def _bounded_client(cls) -> Client:
        return HubClient(
            event_hooks={"request": [hf_request_event_hook]},
            follow_redirects=True,
            timeout=Timeout(cls.REQUEST_TIMEOUT_SECONDS),
        )

    def _refused_access_of(self, token: str) -> WeightsAccess:
        try:
            _ = self._name_of(token)
        except TransportError:
            return WeightsAccess.UNKNOWN
        except HTTPError:
            return WeightsAccess.LOGIN_NEEDED
        return WeightsAccess.APPROVAL_NEEDED

    def _name_of(self, token: str) -> str:
        account: dict[str, object] = cast(dict[str, object], self._api.whoami(token=token, cache=True))
        name: object = account.get("name")
        if not isinstance(name, str):
            raise ValueError("Hugging Face answered without an account name.")
        return name
