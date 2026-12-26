from enum import Enum


class WeightsAccess(Enum):
    """
    Whether this computer may download the weights of a repository on the Hugging Face hub.

    Attributes
    ----------
    GRANTED : str
        The weights can be downloaded with the account logged in, or without one.
    LOGIN_NEEDED : str
        The repository is shared on request, and no valid account is logged in.
    APPROVAL_NEEDED : str
        The repository is shared on request, and the owner has not approved the logged-in account.
    UNKNOWN : str
        The hub could not be asked, e.g. offline; loading the model tells.
    """

    GRANTED = "granted"
    LOGIN_NEEDED = "login_needed"
    APPROVAL_NEEDED = "approval_needed"
    UNKNOWN = "unknown"

    @property
    def is_refused(self) -> bool:
        """
        Whether the hub answered that the weights cannot be downloaded now.

        Returns
        -------
        bool
            True until the user logs in or the owner approves the account.
        """
        match self:
            case WeightsAccess.LOGIN_NEEDED | WeightsAccess.APPROVAL_NEEDED:
                return True
            case WeightsAccess.GRANTED | WeightsAccess.UNKNOWN:
                return False
