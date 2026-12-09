from dataclasses import dataclass, field
from threading import Event

from huggingface_hub.utils._oauth_device import DeviceCodeInfo


@dataclass(frozen=True)
class BrowserLogin:
    """
    Login waiting for the user to approve a code on the Hugging Face website.

    Attributes
    ----------
    user_code : str
        Code the website shows, so the user can tell the request is theirs.
    verification_url : str
        Page approving the code, with the code filled in.
    device : DeviceCodeInfo
        Device authorization the server polls the token with.
    """

    user_code: str
    verification_url: str
    device: DeviceCodeInfo
    _cancellation: Event = field(default_factory=Event, init=False, repr=False, compare=False)

    def cancel(self) -> None:
        """
        Stop waiting for the approval at the next poll.
        """
        self._cancellation.set()

    def stop_if_cancelled(self) -> None:
        """
        Called between polls of the hub to end a cancelled wait.

        Raises
        ------
        InterruptedError
            If the login was cancelled.
        """
        if self._cancellation.is_set():
            raise InterruptedError("The login was cancelled.")
