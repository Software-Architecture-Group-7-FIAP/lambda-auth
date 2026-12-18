variable "region" {
  description = "Regiao AWS."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Prefixo dos recursos. O k8s-infra encontra a funcao por <name>-<ambiente>."
  type        = string
  default     = "auto-shop-auth"
}

variable "environments" {
  description = "Uma funcao, uma chave KMS e uma role de deploy por ambiente."
  type        = set(string)
  default     = ["hml", "prod"]
}

variable "github_sub_prefix" {
  description = "Prefixo do claim sub (formato imutavel) do token OIDC deste repo."
  type        = string
  default     = "repo:Software-Architecture-Group-7-FIAP@279547328/lambda-auth@1418895421"
}
