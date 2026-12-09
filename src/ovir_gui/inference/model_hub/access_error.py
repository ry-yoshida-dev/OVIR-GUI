from .access import WeightsAccess


class WeightsAccessError(PermissionError):
    """
    Weights of a model cannot be downloaded until the user logs in to Hugging Face or the owner approves the account;
    raised before the model loads, so nothing is downloaded.

    Attributes
    ----------
    repository : str
        Repository id on the hub, e.g. ``"facebook/sam3"``.
    access : WeightsAccess
        ``LOGIN_NEEDED`` or ``APPROVAL_NEEDED``.
    """

    def __init__(self, repository: str, access: WeightsAccess) -> None:
        """
        Parameters
        ----------
        repository : str
            Repository id on the hub.
        access : WeightsAccess
            What downloading its weights needs.
        """
        super().__init__(f"{repository} needs a Hugging Face login approved by its owner.")
        self.repository: str = repository
        self.access: WeightsAccess = access
