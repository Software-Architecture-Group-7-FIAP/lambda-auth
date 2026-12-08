# lambda-auth

[![Quality gate](https://sonarcloud.io/api/project_badges/measure?project=Software-Architecture-Group-7-FIAP_lambda-auth&metric=alert_status)](https://sonarcloud.io/summary/overall?id=Software-Architecture-Group-7-FIAP_lambda-auth) [![Cobertura](https://sonarcloud.io/api/project_badges/measure?project=Software-Architecture-Group-7-FIAP_lambda-auth&metric=coverage)](https://sonarcloud.io/summary/overall?id=Software-Architecture-Group-7-FIAP_lambda-auth)

Function serverless de autenticação do cliente da oficina: recebe um CPF, confere no `os-service` se o cliente está ativo e emite um JWT de 15 minutos. Evolução da função da Fase 3 (código original na tag `fase-3`).

Tecnologias: Python 3.12, AWS Lambda, KMS (RS256), API Gateway HTTP API, Terraform.

Visão geral do sistema: [arquitetura da Fase 4](https://github.com/Software-Architecture-Group-7-FIAP/.github/blob/main/docs/arquitetura.md).

## Fluxo

```mermaid
sequenceDiagram
    actor C as Cliente
    participant G as API Gateway
    participant L as lambda-auth
    participant O as os-service
    participant K as KMS
    C->>G: POST /{env}/auth/customer/token {cpf}
    G->>L: invoca
    L->>O: POST /internal/customers/lookup (token interno)
    O-->>L: id e status do cliente
    L->>K: assina as claims (RS256)
    L-->>C: access_token
    C->>G: GET /{env}/os-service/customer/service-orders
    G->>G: valida o JWT (JWKS da lambda-auth)
    G->>O: encaminha
    O->>O: valida o JWT de novo
    O-->>C: ordens de serviço do cliente
```

## Endpoints

Base: URL do API Gateway + `/hml` ou `/prod`.

| Rota | Resposta |
|---|---|
| `POST /auth/customer/token` `{"cpf": "..."}` | 200 com o token; 422 CPF inválido; 401 sem cadastro ou inativo; 503 se o `os-service` ou o KMS falhar |
| `GET /.well-known/openid-configuration` | Documento de descoberta usado pelo authorizer do gateway |
| `GET /.well-known/jwks.json` | Chave pública |

## Decisões

- **Consulta por API, não por banco.** Na Fase 3 a função lia a tabela de clientes. Cada banco agora pertence a um serviço, então ela chama a API interna do `os-service`. A chamada é síncrona: um cliente recém-cadastrado já consegue entrar. Em troca, o login depende do `os-service` no ar.
- **Queda não vira "CPF inválido".** Só o 404 da própria aplicação significa "sem cadastro". Qualquer outra resposta inesperada é 503.
- **Fora da VPC.** Dentro dela, SSM e KMS exigiriam NAT ou VPC endpoints pagos. O trecho até a EC2 é HTTP, como o do API Gateway, porque o certificado fica na borda, não no nó.
- **O `os-service` valida o token de novo.** A EC2 também responde direto no IP público, sem passar pelo gateway.
- **Login só com CPF** é requisito do desafio. Por isso o token só dá acesso de leitura ao andamento das OS, sem link de aprovação de orçamento, e a rota tem limite de requisições.

## Desenvolvimento

```bash
uv sync
uv run poe check     # lint, formatação, Bandit, pip-audit e testes (mínimo de 80%)
uv run poe package   # monta build/lambda para o runtime da Lambda
uv run python -m lambda_auth.local < examples/events/health-v2.json
```

Os testes usam fakes e não chamam a AWS. A CI envia a cobertura ao Sonar: [relatório](https://sonarcloud.io/component_measures?id=Software-Architecture-Group-7-FIAP_lambda-auth&metric=coverage). As variáveis de ambiente estão em `.env.example`.

## Deploy

- **Infraestrutura:** `infra/terraform`. O merge em `develop` que muda o Terraform roda o `plan`, espera aprovação no environment `infra` e aplica aquele plano. Cria a função, a chave KMS e a role de deploy de cada ambiente. Depende de `/auto-shop/platform/*` (`k8s-infra`) e do token interno do `os-service`.
- **Código:** a CI publica em hml no push da `develop` e em prod no push da `main`.
- **Rotas e authorizer:** no `k8s-infra` (`terraform/platform/gateway.tf`).
