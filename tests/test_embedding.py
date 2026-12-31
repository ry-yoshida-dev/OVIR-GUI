import pytest

from ovir_gui.cli import CommandLine, LaunchOptions, RunOptions
from ovir_gui.web import EmbeddingPolicy

TOKEN = "0123456789abcdef-token"


class TestEmbeddingPolicy:
    """
    Embedding origins are normalized and checked, and limit framing through ``frame-ancestors``.
    """

    def test_origins_are_normalized_once(self) -> None:
        policy: EmbeddingPolicy = EmbeddingPolicy.from_origins(["HTTP://LocalHost:3000/", "http://localhost:3000"])
        assert policy.parent_origins == ("http://localhost:3000",)
        assert policy.is_embedding_allowed
        assert policy.content_security_policy == "frame-ancestors 'self' http://localhost:3000"

    @pytest.mark.parametrize(
        ("origin", "sent_by_browsers"),
        [
            ("https://labels.example.com:443", "https://labels.example.com"),
            ("http://labels.example.com:80/", "http://labels.example.com"),
            ("http://labels.example.com:443", "http://labels.example.com:443"),
            ("http://[::1]:80", "http://[::1]"),
            ("http://[::1]:3000", "http://[::1]:3000"),
        ],
    )
    def test_implied_port_is_left_out_as_browsers_do(self, origin: str, sent_by_browsers: str) -> None:
        assert EmbeddingPolicy.from_origins([origin]).parent_origins == (sent_by_browsers,)

    def test_without_origins_only_the_server_frames_itself(self) -> None:
        policy: EmbeddingPolicy = EmbeddingPolicy()
        assert not policy.is_embedding_allowed
        assert policy.content_security_policy == "frame-ancestors 'self'"

    @pytest.mark.parametrize(
        "origin",
        ["localhost:3000", "ftp://localhost", "http://localhost:3000/app", "http://localhost?x=1", "http://"],
    )
    def test_invalid_origins_are_refused(self, origin: str) -> None:
        with pytest.raises(ValueError):
            EmbeddingPolicy.from_origins([origin])


class TestCommandLineEmbedding:
    """
    Embedding origins come from repeated ``--embed-origin`` options and a fixed token from ``OVIR_GUI_TOKEN``.
    """

    def test_origins_and_token_are_read(self) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse(
            ["--embed-origin", "http://localhost:3000", "--embed-origin", "http://localhost:5173"],
            {CommandLine.TOKEN_VARIABLE: f"  {TOKEN}  "},
        )
        assert isinstance(options, LaunchOptions)
        assert options.embed_origins == ("http://localhost:3000", "http://localhost:5173")
        assert options.access_token == TOKEN

    def test_without_token_one_is_created_later(self) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse([], {})
        assert isinstance(options, LaunchOptions)
        assert options.embed_origins == ()
        assert options.access_token is None

    def test_short_token_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            _ = CommandLine().parse([], {CommandLine.TOKEN_VARIABLE: "short"})
