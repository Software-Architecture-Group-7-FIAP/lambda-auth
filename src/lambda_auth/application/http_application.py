"""Roteamento HTTP interno para saúde, autenticação e documentos públicos do emissor."""

from collections.abc import Mapping
from types import MappingProxyType

from lambda_auth.application.authentication import AuthenticateCustomer
from lambda_auth.application.health import HealthApplication
from lambda_auth.application.http import HttpRequest, HttpResponse
from lambda_auth.application.ports.token_signer import TokenSigner

_JWKS_PATH = "/.well-known/jwks.json"
_DISCOVERY_PATH = "/.well-known/openid-configuration"


class HttpApplication:
    def __init__(
        self,
        authenticate_customer: AuthenticateCustomer,
        token_signer: TokenSigner,
        issuer: str,
    ) -> None:
        self._authenticate_customer = authenticate_customer
        self._token_signer = token_signer
        self._issuer = issuer
        self._health = HealthApplication()

    def execute(self, request: HttpRequest) -> HttpResponse:
        if request.path == "/health":
            return self._health.execute(request)

        if request.path == "/auth/customer/token":
            if request.method != "POST":
                return _method_not_allowed("POST")
            return self._authenticate_customer.execute(request.body.get("cpf"))

        if request.path in {_JWKS_PATH, _DISCOVERY_PATH}:
            if request.method != "GET":
                return _method_not_allowed("GET")
            if request.path == _DISCOVERY_PATH:
                return _public_document(self._discovery())
            try:
                return _public_document(self._token_signer.get_jwks())
            except Exception:
                return HttpResponse(503, MappingProxyType({"error": "service_unavailable"}))

        return HttpResponse(404, MappingProxyType({"error": "not_found"}))

    def _discovery(self) -> Mapping[str, object]:
        """O authorizer JWT do API Gateway descobre as chaves por aqui."""
        return {
            "issuer": self._issuer,
            "jwks_uri": f"{self._issuer}{_JWKS_PATH}",
            "response_types_supported": ["token"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
        }


def _public_document(body: Mapping[str, object]) -> HttpResponse:
    return HttpResponse(
        200,
        MappingProxyType(dict(body)),
        MappingProxyType(
            {
                "content-type": "application/json; charset=utf-8",
                "cache-control": "public, max-age=300",
                "x-content-type-options": "nosniff",
            }
        ),
    )


def _method_not_allowed(allowed_method: str) -> HttpResponse:
    return HttpResponse(
        405,
        MappingProxyType({"error": "method_not_allowed"}),
        MappingProxyType(
            {
                "content-type": "application/json; charset=utf-8",
                "cache-control": "no-store",
                "x-content-type-options": "nosniff",
                "allow": allowed_method,
            }
        ),
    )
