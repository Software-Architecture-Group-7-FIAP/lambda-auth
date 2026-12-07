import json
from collections.abc import Mapping
from types import SimpleNamespace

import pytest
import urllib3

from lambda_auth.adapters.os_service_customers import OsServiceCustomers

CPF = "52998224725"
ACTIVE = {"id": 42, "name": "Maria", "status": "Ativo"}


class FakeHttp:
    def __init__(self, status: int = 200, body: object = ACTIVE, error: Exception | None = None):
        self.response = SimpleNamespace(
            status=status, data=body if isinstance(body, bytes) else json.dumps(body).encode()
        )
        self.error = error
        self.request_args: tuple[object, ...] = ()
        self.request_options: Mapping[str, object] = {}

    def request(self, *args: object, **options: object) -> SimpleNamespace:
        self.request_args, self.request_options = args, options
        if self.error is not None:
            raise self.error
        return self.response


def _find(http: FakeHttp) -> int | None:
    customers = OsServiceCustomers("http://os.test/hml/os-service", lambda: "secret", http)
    return customers.find_active_customer_id_by_cpf(CPF)


def test_active_customer_is_found_with_the_internal_token() -> None:
    http = FakeHttp()

    assert _find(http) == 42
    assert http.request_args == ("POST", "http://os.test/hml/os-service/internal/customers/lookup")
    assert json.loads(http.request_options["body"]) == {"document": CPF}
    assert http.request_options["headers"]["X-Internal-Token"] == "secret"


def test_request_has_bounded_timeouts_and_no_retries() -> None:
    http = FakeHttp()

    _find(http)

    timeout = http.request_options["timeout"]
    assert (timeout.connect_timeout, timeout.read_timeout) == (3, 20)
    assert http.request_options["retries"] is False


def test_unknown_customer_is_none() -> None:
    assert _find(FakeHttp(404, {"detail": "Cliente não encontrado", "code": "not_found"})) is None


def test_inactive_customer_is_none() -> None:
    assert _find(FakeHttp(200, {**ACTIVE, "status": "Inativo"})) is None


@pytest.mark.parametrize(
    "http",
    [
        pytest.param(FakeHttp(404, b"404 page not found\n"), id="ingress-without-route"),
        pytest.param(FakeHttp(404, {"detail": "Not Found"}), id="old-version-without-endpoint"),
        pytest.param(FakeHttp(404, []), id="unexpected-json"),
        pytest.param(FakeHttp(401, {"code": "unauthorized"}), id="wrong-internal-token"),
        pytest.param(FakeHttp(503, b"no available server"), id="no-pods"),
        pytest.param(FakeHttp(error=urllib3.exceptions.ConnectTimeoutError("x")), id="timeout"),
    ],
)
def test_outage_is_an_error_and_never_an_unknown_customer(http: FakeHttp) -> None:
    with pytest.raises((RuntimeError, urllib3.exceptions.HTTPError)) as error:
        _find(http)

    assert CPF not in str(error.value)
