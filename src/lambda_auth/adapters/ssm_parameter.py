"""Segredo do SSM Parameter Store, lido na primeira chamada e mantido em memoria."""

from typing import Any

import boto3
from botocore.config import Config

_AWS_CLIENT_CONFIG = Config(
    connect_timeout=1,
    read_timeout=3,
    retries={"mode": "standard", "total_max_attempts": 1},
)


class SsmParameter:
    def __init__(self, name: str, region: str, client: Any | None = None) -> None:
        self._name = name
        self._region = region
        self._client = client
        self._value: str | None = None

    def client(self) -> Any:
        return self._client or boto3.client(
            "ssm", region_name=self._region, config=_AWS_CLIENT_CONFIG
        )

    def __call__(self) -> str:
        if self._value is None:
            response = self.client().get_parameter(Name=self._name, WithDecryption=True)
            self._value = str(response["Parameter"]["Value"])
        return self._value
