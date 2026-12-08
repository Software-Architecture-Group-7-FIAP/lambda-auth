"""Consulta de clientes na API interna do os-service, dono do cadastro."""

import json
from collections.abc import Callable
from typing import Any

import urllib3

# A leitura longa cobre o Aurora acordando da pausa; o API Gateway desiste em 30 s.
_TIMEOUT = urllib3.Timeout(connect=3, read=20)


class OsServiceCustomers:
    def __init__(
        self, base_url: str, internal_token: Callable[[], str], http: Any | None = None
    ) -> None:
        self._url = f"{base_url}/internal/customers/lookup"
        self._internal_token = internal_token
        self._http = http or urllib3.PoolManager()

    def find_active_customer_id_by_cpf(self, cpf: str) -> int | None:
        response = self._http.request(
            "POST",
            self._url,
            body=json.dumps({"document": cpf}).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Internal-Token": self._internal_token(),
            },
            timeout=_TIMEOUT,
            retries=False,
        )
        # So o 404 da propria aplicacao significa "sem cadastro". O do ingress e indisponibilidade.
        if response.status == 404 and _error_code(response.data) == "not_found":
            return None
        if response.status != 200:
            raise RuntimeError(f"os-service respondeu {response.status}")
        customer = json.loads(response.data)
        return int(customer["id"]) if customer["status"] == "Ativo" else None


def _error_code(data: bytes) -> object:
    try:
        body = json.loads(data)
    except ValueError:
        return None
    return body.get("code") if isinstance(body, dict) else None
