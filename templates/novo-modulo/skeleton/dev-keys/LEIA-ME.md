# dev-keys — chaves SÓ DE DESENVOLVIMENTO

> **DEV. PÚBLICAS DE PROPÓSITO. NÃO SÃO SEGREDO E NÃO VALEM NO CLUSTER.**

| Arquivo | Uso |
|---|---|
| `dev-private.pem` | assina tokens de dev (`scripts/gerar-token-dev.sh`) |
| `dev-public.pem` | a API valida esses tokens **somente** com `ASPNETCORE_ENVIRONMENT=Development` |

- O par é o mesmo nos 4 repositórios (um token de dev vale em qualquer módulo rodando local).
- No cluster a API usa `Jwt__PublicKeyPem` do ConfigMap `plataforma` (chave do **portal**);
  a chave privada do portal fica num Secret e nunca aparece em repositório.
- Esta pasta não entra na imagem (`.dockerignore`).
