from .inference import InferenceJob


class WeightsAccessWait:
    """
    Recognition held back because its model needs weights the Hugging Face account may not download yet.

    While it waits, the background is paused and the job the user asked for, if any, is kept to run again once the
    user logs in. The user is asked to log in until they decline; a declined wait keeps the background paused without
    asking again.
    """

    def __init__(self) -> None:
        self._repository: str | None = None
        self._job: InferenceJob | None = None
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

    def hold(self, repository: str, job: InferenceJob | None) -> None:
        """
        Wait for access to a repository, keeping a job the user asked for.

        Parameters
        ----------
        repository : str
            Repository id on the hub.
        job : InferenceJob | None
            Foreground job to run again; ``None`` for the background, which resumes by itself. A job already kept is
            not replaced by ``None``.
        """
        self._repository = repository
        self._is_asking = True
        if job is not None:
            self._job = job

    def decline(self) -> None:
        """
        Keep waiting without asking the user again, dropping the kept job.
        """
        self._is_asking = False
        self._job = None

    def release(self) -> InferenceJob | None:
        """
        Stop waiting.

        Returns
        -------
        InferenceJob | None
            The kept foreground job, if any.
        """
        job: InferenceJob | None = self._job
        self._repository = None
        self._job = None
        self._is_asking = False
        return job
