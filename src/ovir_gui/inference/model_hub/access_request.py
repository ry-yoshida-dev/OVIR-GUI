from enum import Enum


class AccessRequest(Enum):
    """
    Where the logged-in account's request for a repository shared on request stands, as the hub tells it.

    The hub tells it only in the wording of its refusal, so a wording not recognized is ``UNCLEAR``.

    Attributes
    ----------
    NOT_SENT : str
        The account has not asked for access yet.
    PENDING : str
        The account asked, and the owner has not reviewed the request yet.
    DECLINED : str
        The owner declined the request.
    UNCLEAR : str
        The hub did not tell, e.g. offline, or in a wording not recognized.
    """

    NOT_SENT = "not_sent"
    PENDING = "pending"
    DECLINED = "declined"
    UNCLEAR = "unclear"
