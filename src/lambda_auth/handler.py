"""Entrypoint AWS Lambda, sem chamar serviços externos na inicialização."""

import logging

from lambda_auth.adapters.api_gateway import ApiGatewayAdapter
from lambda_auth.adapters.kms_token_signer import KmsTokenSigner, create_kms_client
from lambda_auth.adapters.os_service_customers import OsServiceCustomers
from lambda_auth.adapters.ssm_parameter import SsmParameter
from lambda_auth.application.authentication import AuthenticateCustomer
from lambda_auth.application.http_application import HttpApplication
from lambda_auth.settings import Settings

_settings = Settings.from_environment()
_token_signer = KmsTokenSigner(
    _settings.kms_key_id,
    _settings.jwt_kid,
    _settings.aws_region,
    # Criado na inicializacao: o API Gateway espera so 1,5 s pelo JWKS, mesmo num cold start.
    create_kms_client(_settings.aws_region) if _settings.auth_configured else None,
)
_customers = OsServiceCustomers(
    _settings.os_service_url,
    SsmParameter(_settings.internal_token_parameter, _settings.aws_region),
)
_application = HttpApplication(
    AuthenticateCustomer(_customers, _token_signer, _settings),
    _token_signer,
    _settings.jwt_issuer,
)
_adapter = ApiGatewayAdapter(_application, _settings.path_prefix)


def lambda_handler(event: object, context: object) -> dict[str, object]:
    logging.getLogger().setLevel(_settings.log_level)
    return _adapter.handle(event)
