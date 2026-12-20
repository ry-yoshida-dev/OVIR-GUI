from collections.abc import Generator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from contextvars import ContextVar
from threading import RLock
from typing import ClassVar, override

from httpx2 import Client, Request, Response
from httpx2._client import USE_CLIENT_DEFAULT, UseClientDefault
from httpx2._types import AuthTypes
from huggingface_hub import constants


class HubOfflineSwitch:
    """
    Sets ``huggingface_hub`` and ``transformers`` offline while a model loads from the files on this computer alone.

    The setting is one for the whole process, and ``huggingface_hub`` fails every request made while it is on. The
    account's requests, made on other threads, therefore wait inside ``online`` for a model loading offline to finish
    and are then sent online, and no model starts loading offline while one of them is on its way. Requests made by the
    loading model itself, on whatever thread, still fail at once, so the wait never blocks the loading it waits for.
    """

    _lock: ClassVar[RLock] = RLock()
    _waits_online: ClassVar[ContextVar[bool]] = ContextVar("waits_online", default=False)
    _is_later_loading_offline: ClassVar[ContextVar[bool]] = ContextVar("is_later_loading_offline", default=False)

    @classmethod
    @contextmanager
    def offline(cls) -> Generator[None]:
        """
        Make the hub read only the files on this computer.

        Loading a cached model still asks the hub for files the repository does not have, and fails where the hub
        refuses the account, so such a model is loaded offline.

        Yields
        ------
        None
            While the hub is offline for the whole process.
        """
        with cls._lock:
            was_offline: bool = constants.HF_HUB_OFFLINE
            constants.HF_HUB_OFFLINE = True
            try:
                yield
            finally:
                constants.HF_HUB_OFFLINE = was_offline

    @classmethod
    @contextmanager
    def loading_later(cls, is_offline: bool) -> Generator[None]:
        """
        Decide how a model loaded later on this thread, such as one reading marks while pictures are recognized, loads.

        Parameters
        ----------
        is_offline : bool
            Whether the recognizing model was loaded offline, so the later one loads offline too.

        Yields
        ------
        None
            While a later load follows the decision.
        """
        token = cls._is_later_loading_offline.set(is_offline)
        try:
            yield
        finally:
            cls._is_later_loading_offline.reset(token)

    @classmethod
    def for_later_loading(cls) -> AbstractContextManager[None]:
        """
        Context to load a model in later, offline when the recognizing model was loaded offline.

        Returns
        -------
        AbstractContextManager[None]
            ``offline`` inside ``loading_later(True)``; one doing nothing otherwise.
        """
        return cls.offline() if cls._is_later_loading_offline.get() else nullcontext()

    @classmethod
    @contextmanager
    def online(cls) -> Generator[None]:
        """
        Let the hub requests of this thread wait for a model loading offline instead of failing.

        Yields
        ------
        None
            While the requests of this thread wait for the hub to be online again.
        """
        token = cls._waits_online.set(True)
        try:
            yield
        finally:
            cls._waits_online.reset(token)

    @classmethod
    def is_set_offline(cls) -> bool:
        """
        Whether the hub is offline by the user's own setting, such as ``HF_HUB_OFFLINE=1``.

        Returns
        -------
        bool
            The setting once no model is loading offline.
        """
        with cls._lock:
            return constants.HF_HUB_OFFLINE

    @classmethod
    @contextmanager
    def sending(cls) -> Generator[None]:
        """
        Hold a request of a thread inside ``online`` until no model loads offline, and until it is answered.

        Yields
        ------
        None
            While the request is sent.
        """
        if not cls._waits_online.get():
            yield
            return
        with cls._lock:
            yield


class HubClient(Client):
    """Client of ``huggingface_hub`` whose requests made inside ``HubOfflineSwitch.online`` wait to be sent."""

    @override
    def send(
        self,
        request: Request,
        *,
        stream: bool = False,
        auth: AuthTypes | UseClientDefault | None = USE_CLIENT_DEFAULT,
        follow_redirects: bool | UseClientDefault = USE_CLIENT_DEFAULT,
    ) -> Response:
        """Send a request, once no model loads offline if it is made inside ``HubOfflineSwitch.online``."""
        with HubOfflineSwitch.sending():
            return super().send(request, stream=stream, auth=auth, follow_redirects=follow_redirects)
