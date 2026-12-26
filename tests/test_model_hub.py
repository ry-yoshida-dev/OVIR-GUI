from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import ConnectError, Request, Response
from huggingface_hub.errors import GatedRepoError, HfHubHTTPError
from huggingface_hub.utils._oauth_device import DeviceCodeInfo

from ovir_gui.inference import (
    AccessRequest,
    DeviceAvailability,
    ModelHubAccount,
    ModelSelector,
    PresetCatalog,
    WeightsAccess,
)
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
GATED_REPOSITORY = "facebook/sam3"
OPEN_REPOSITORY = "google/owlv2-base-patch16"
VALID_TOKEN = "hf_valid"
ACCOUNT_NAME = "someone"
REFUSALS: dict[str, str] = {
    "not_sent": (
        f"Access to model {GATED_REPOSITORY} is restricted and you are not in the authorized list. "
        f"Visit https://huggingface.co/{GATED_REPOSITORY} to ask for access."
    ),
    "pending": f"Your request to access model {GATED_REPOSITORY} is awaiting a review from the repo authors.",
    "declined": f"Your request to access model {GATED_REPOSITORY} has been rejected by the repo's authors.",
    "other": f"Access to model {GATED_REPOSITORY} is restricted.",
}


class FakeModelInfo:
    """Model information carrying only how the repository is gated."""

    def __init__(self, gated: str | bool) -> None:
        self.gated: str | bool = gated


class FakeHub:
    """
    Hugging Face hub answering ``auth_check``, ``whoami`` and ``model_info`` from a stored token, a gated repository
    reviewed by hand, the accounts its owner approved and the refusal it words, counting the access checks.
    """

    def __init__(self) -> None:
        self.stored_token: str | None = None
        self.approved_accounts: set[str] = set()
        self.is_offline: bool = False
        self.check_count: int = 0
        self.refusal: str = REFUSALS["not_sent"]
        self.info_count: int = 0

    def auth_check(self, repo_id: str, *, token: str | bool | None = None) -> None:
        self.check_count += 1
        if self.is_offline:
            raise ConnectError("offline")
        if repo_id != GATED_REPOSITORY:
            return
        if token != VALID_TOKEN or ACCOUNT_NAME not in self.approved_accounts:
            is_valid: bool = token == VALID_TOKEN
            raise GatedRepoError(
                "gated",
                response=self._response(403 if is_valid else 401),
                server_message=self.refusal if is_valid else "Please log in.",
            )

    def model_info(self, repo_id: str) -> FakeModelInfo:
        self.info_count += 1
        if self.is_offline:
            raise ConnectError("offline")
        return FakeModelInfo("manual" if repo_id == GATED_REPOSITORY else False)

    def whoami(self, token: str | None = None, *, cache: bool = False) -> dict[str, object]:
        if token != VALID_TOKEN:
            raise HfHubHTTPError("unauthorized", response=self._response(401))
        return {"name": ACCOUNT_NAME}

    @staticmethod
    def _response(status_code: int) -> Response:
        return Response(status_code, request=Request("GET", "https://huggingface.co"))


@pytest.fixture(autouse=True)
def empty_hub_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Weights downloaded on the computer running the tests do not count as stored."""
    monkeypatch.setattr("ovir_gui.inference.weights.storage.HF_HUB_CACHE", str(tmp_path / "hub"))


class TestModelHubAccount:
    """
    Access to weights shared on request asks for a login without a valid token and for the owner's approval with one;
    where the request stands is read from the hub's refusal, and how the owner reviews it is asked once; downloadable
    repositories are asked once until the account changes, an unreachable hub does not block and is not asked again for
    a while, a token is checked before it is stored, and a cancelled browser login stops waiting.
    """

    @pytest.fixture
    def hub(self, monkeypatch: pytest.MonkeyPatch) -> FakeHub:
        fake_hub: FakeHub = FakeHub()
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.get_token", lambda: fake_hub.stored_token)
        monkeypatch.setattr(
            "ovir_gui.inference.model_hub.account.login",
            lambda token, add_to_git_credential, skip_if_logged_in: setattr(fake_hub, "stored_token", token),
        )
        return fake_hub

    @pytest.fixture
    def account(self, hub: FakeHub, monkeypatch: pytest.MonkeyPatch) -> ModelHubAccount:
        model_hub_account: ModelHubAccount = ModelHubAccount()
        monkeypatch.setattr(model_hub_account, "_api", hub)
        return model_hub_account

    def test_gated_weights_need_a_login_without_a_token(self, account: ModelHubAccount) -> None:
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.LOGIN_NEEDED

    def test_gated_weights_need_a_login_with_a_refused_token(self, hub: FakeHub, account: ModelHubAccount) -> None:
        hub.stored_token = "hf_revoked"
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.LOGIN_NEEDED

    def test_gated_weights_need_approval_when_logged_in(self, hub: FakeHub, account: ModelHubAccount) -> None:
        hub.stored_token = VALID_TOKEN
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.APPROVAL_NEEDED
        assert account.user_name() == ACCOUNT_NAME

    @pytest.mark.parametrize(
        ("refusal", "access_request"),
        [
            (REFUSALS["not_sent"], AccessRequest.NOT_SENT),
            (REFUSALS["pending"], AccessRequest.PENDING),
            (REFUSALS["declined"], AccessRequest.DECLINED),
            (REFUSALS["other"], AccessRequest.UNCLEAR),
        ],
    )
    def test_request_is_told_by_the_refusal(
        self, hub: FakeHub, account: ModelHubAccount, refusal: str, access_request: AccessRequest
    ) -> None:
        hub.stored_token = VALID_TOKEN
        hub.refusal = refusal
        assert account.access_request(GATED_REPOSITORY) is access_request

    def test_request_is_unclear_without_a_login_or_hub(self, hub: FakeHub, account: ModelHubAccount) -> None:
        assert account.access_request(GATED_REPOSITORY) is AccessRequest.UNCLEAR
        hub.stored_token = VALID_TOKEN
        hub.is_offline = True
        assert account.access_request(GATED_REPOSITORY) is AccessRequest.UNCLEAR

    def test_review_by_hand_is_asked_once(self, hub: FakeHub, account: ModelHubAccount) -> None:
        assert account.is_reviewed_by_hand(GATED_REPOSITORY) is True
        assert account.is_reviewed_by_hand(GATED_REPOSITORY) is True
        assert account.is_reviewed_by_hand(OPEN_REPOSITORY) is False
        assert hub.info_count == 2

    def test_review_is_unknown_offline(self, hub: FakeHub, account: ModelHubAccount) -> None:
        hub.is_offline = True
        assert account.is_reviewed_by_hand(GATED_REPOSITORY) is None

    def test_approved_weights_are_granted_and_asked_once(self, hub: FakeHub, account: ModelHubAccount) -> None:
        hub.stored_token = VALID_TOKEN
        hub.approved_accounts.add(ACCOUNT_NAME)
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.GRANTED
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.GRANTED
        assert hub.check_count == 1

    def test_open_weights_are_granted_without_a_login(self, account: ModelHubAccount) -> None:
        assert account.access_to(OPEN_REPOSITORY) is WeightsAccess.GRANTED

    def test_unreachable_hub_does_not_block(self, hub: FakeHub, account: ModelHubAccount) -> None:
        hub.is_offline = True
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.UNKNOWN

    def test_unreachable_hub_is_not_asked_again_for_a_while(
        self, hub: FakeHub, account: ModelHubAccount, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now: list[float] = [100.0]
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.monotonic", lambda: now[0])
        hub.is_offline = True
        _ = account.access_to(GATED_REPOSITORY)
        hub.is_offline = False
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.UNKNOWN
        assert hub.check_count == 1
        now[0] += ModelHubAccount.UNREACHABLE_RETRY_SECONDS
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.LOGIN_NEEDED
        assert hub.check_count == 2

    def test_offline_mode_does_not_ask_the_hub(
        self, hub: FakeHub, account: ModelHubAccount, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("huggingface_hub.constants.HF_HUB_OFFLINE", True)
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.UNKNOWN
        assert hub.check_count == 0

    def test_token_login_stores_an_accepted_token(self, hub: FakeHub, account: ModelHubAccount) -> None:
        assert account.log_in_with_token(f"  {VALID_TOKEN} ") == ACCOUNT_NAME
        assert hub.stored_token == VALID_TOKEN
        assert account.access_to(GATED_REPOSITORY) is WeightsAccess.APPROVAL_NEEDED

    def test_token_login_refuses_a_wrong_or_empty_token(self, hub: FakeHub, account: ModelHubAccount) -> None:
        with pytest.raises(ValueError, match="did not accept"):
            _ = account.log_in_with_token("hf_wrong")
        with pytest.raises(ValueError, match="Paste"):
            _ = account.log_in_with_token("  ")
        assert hub.stored_token is None

    def test_token_login_tells_when_the_hub_cannot_be_reached(
        self, account: ModelHubAccount, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(*_: object, **__: object) -> None:
            raise ConnectError("no route")

        monkeypatch.setattr(FakeHub, "whoami", refuse)
        with pytest.raises(ConnectionError, match="cannot be reached"):
            _ = account.log_in_with_token(VALID_TOKEN)

    def test_login_a_token_of_the_environment_would_override_is_refused(
        self, hub: FakeHub, account: ModelHubAccount
    ) -> None:
        hub.stored_token = "hf_environment"
        with pytest.raises(PermissionError, match="HF_TOKEN"):
            _ = account.log_in_with_token(VALID_TOKEN)
        with pytest.raises(PermissionError, match="HF_TOKEN"):
            _ = account.start_browser_login()
        assert hub.stored_token == "hf_environment"

    def test_login_is_refused_when_the_environment_holds_the_stored_token(
        self, hub: FakeHub, account: ModelHubAccount, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        token_path: Path = tmp_path / "token"
        _ = token_path.write_text("hf_same", "utf-8")
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.HF_TOKEN_PATH", str(token_path))
        hub.stored_token = "hf_same"
        monkeypatch.setenv("HF_TOKEN", "hf_same")
        with pytest.raises(PermissionError, match="HF_TOKEN"):
            _ = account.log_in_with_token(VALID_TOKEN)
        with pytest.raises(PermissionError, match="HF_TOKEN"):
            account.log_out()
        assert token_path.is_file()
        monkeypatch.delenv("HF_TOKEN")
        assert account.log_in_with_token(VALID_TOKEN) == ACCOUNT_NAME

    def test_login_forgets_downloadable_repositories(self, hub: FakeHub, account: ModelHubAccount) -> None:
        _ = account.access_to(OPEN_REPOSITORY)
        _ = account.log_in_with_token(VALID_TOKEN)
        _ = account.access_to(OPEN_REPOSITORY)
        assert hub.check_count == 2

    def test_unknown_browser_login_is_refused(self, account: ModelHubAccount) -> None:
        with pytest.raises(KeyError):
            _ = account.finish_browser_login("NONE-0000")

    def test_cancelled_browser_login_stops_waiting(
        self, account: ModelHubAccount, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        device: DeviceCodeInfo = {
            "device_code": "device",
            "user_code": "ABCD-1234",
            "verification_uri": "https://huggingface.co/device",
            "verification_uri_complete": "https://huggingface.co/device?user_code=ABCD-1234",
            "interval": 5,
            "expires_in": 900,
        }

        def poll_while_pending(_: DeviceCodeInfo, *, on_pending: Callable[[], None]) -> dict[str, str]:
            on_pending()
            return {"access_token": VALID_TOKEN}

        monkeypatch.setattr("ovir_gui.inference.model_hub.account.request_device_code", lambda: device)
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.poll_device_token", poll_while_pending)
        user_code: str = account.start_browser_login().user_code
        account.cancel_browser_login(user_code)
        with pytest.raises(InterruptedError):
            _ = account.finish_browser_login(user_code)
        with pytest.raises(KeyError):
            _ = account.finish_browser_login(user_code)


class TestModelHubRoutes:
    """
    The access route answers Ultralytics weights without asking the hub, and tells the logged-in account, where its
    request stands and how the owner reviews it with weights waiting for approval.
    """

    @pytest.fixture
    def hub(self) -> FakeHub:
        return FakeHub()

    @pytest.fixture
    def client(self, tmp_path: Path, hub: FakeHub, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.get_token", lambda: hub.stored_token)
        web_application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [tmp_path],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
        )
        monkeypatch.setattr(web_application.context.model_hub_account, "_api", hub)
        application: FastAPI = web_application.build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def test_ultralytics_weights_are_granted_without_asking(self, client: TestClient, hub: FakeHub) -> None:
        response = client.get("/api/model-hub/access", params={"weights_path": "yoloe-11l-seg.pt"})
        assert response.json()["access"] == WeightsAccess.GRANTED.value
        assert hub.check_count == 0

    def test_weights_waiting_for_approval_tell_the_account(self, client: TestClient, hub: FakeHub) -> None:
        hub.stored_token = VALID_TOKEN
        hub.refusal = REFUSALS["pending"]
        response = client.get("/api/model-hub/access", params={"weights_path": GATED_REPOSITORY})
        assert response.json() == {
            "access": WeightsAccess.APPROVAL_NEEDED.value,
            "repository": GATED_REPOSITORY,
            "user_name": ACCOUNT_NAME,
            "request": AccessRequest.PENDING.value,
            "is_reviewed_by_hand": True,
        }

    def test_refused_token_is_answered_with_its_reason(self, client: TestClient) -> None:
        response = client.post("/api/model-hub/login/token", json={"token": "hf_wrong"})
        assert response.status_code == 400
        assert response.json()["detail"] == "Hugging Face did not accept this token."
