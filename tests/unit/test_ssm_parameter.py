from collections.abc import Mapping

import pytest

from lambda_auth.adapters.ssm_parameter import SsmParameter


class FakeSsm:
    def __init__(self) -> None:
        self.calls: list[Mapping[str, object]] = []

    def get_parameter(self, **request: object) -> Mapping[str, object]:
        self.calls.append(request)
        return {"Parameter": {"Value": "secret"}}


def test_parameter_is_decrypted_once_and_kept_in_memory() -> None:
    client = FakeSsm()
    parameter = SsmParameter("/app/token", "us-east-1", client)

    assert [parameter(), parameter()] == ["secret", "secret"]
    assert client.calls == [{"Name": "/app/token", "WithDecryption": True}]


def test_client_uses_bounded_network_timeouts(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "testing")
    config = SsmParameter("/app/token", "us-east-1").client().meta.config

    assert (config.connect_timeout, config.read_timeout) == (1, 3)
