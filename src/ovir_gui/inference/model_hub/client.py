from typing import override

from httpx2 import Client, Request, Response
from httpx2._client import USE_CLIENT_DEFAULT, UseClientDefault
from httpx2._types import AuthTypes

from .offline_switch import HubOfflineSwitch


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
