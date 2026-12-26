from .purpose import JobPurpose


class WeightsAccessWait:
    """
    Recognition held back because its model needs weights the Hugging Face account may not download yet.

    While it waits, the background is paused and the purpose of the job the user asked for, if any, is kept to start
    it again once the user logs in, with the classes, media and model settings of that moment. The user is asked to
    log in until they decline; a declined wait keeps the background paused without asking again.
    """

    def __init__(self) -> None:
        self._repository: str | None = None
        self._purpose: JobPurpose | None = None
        self._is_asking: bool = False

    @property
    def repository(self) -> str | None:
        """
        Repository whose weights the waiting recognition needs.

        Returns
        -------
        str | None
            ``None`` while nothing waits.
        """
        return self._repository

    @property
    def asked_repository(self) -> str | None:
        """
        Repository the user is asked to log in for.

        Returns
        -------
        str | None
            ``None`` while nothing waits or the user declined.
        """
        return self._repository if self._is_asking else None

    def hold(self, repository: str, purpose: JobPurpose | None) -> None:
        """
        Wait for access to a repository, keeping what the user asked for.

        Parameters
        ----------
        repository : str
            Repository id on the hub.
        purpose : JobPurpose | None
            Foreground job to start again; ``None`` for the background, which resumes by itself. A job already kept is
            not replaced by ``None``.
        """
        self._repository = repository
        self._is_asking = True
        if purpose is not None:
            self._purpose = purpose

    def decline(self) -> None:
        """Keep waiting without asking the user again, dropping the kept job."""
        self._is_asking = False
        self._purpose = None

    def release(self) -> JobPurpose | None:
        """
        Stop waiting.

        Returns
        -------
        JobPurpose | None
            Purpose of the kept foreground job, if any.
        """
        purpose: JobPurpose | None = self._purpose
        self._repository = None
        self._purpose = None
        self._is_asking = False
        return purpose
