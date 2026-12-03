# Desenvolvimento local

Rodar o módulo no seu notebook com o **mesmo banco** do cluster (dados de
`dados/dump.sql`) e login de **dev**.

```
 navegador :5173 ──► Vite (npm run dev) ──/api──► API :8080 (docker compose, dotnet watch)
                                                       │
                                                       └──► Postgres :5432 (docker compose, dados/dump.sql)
```

## Pré-requisitos

| Precisa | Para |
|---|---|
| **Docker** (Desktop ou Engine) ou Podman | API + banco (sem instalar .NET nem Postgres) |
| **Node.js 22** | front (`npm run dev`) |
| bash + openssl | token de dev (Linux, macOS ou **Git Bash** no Windows) |
| .NET 10 SDK | *opcional* — só se preferir `dotnet run` fora do container |

## Passo a passo

```bash
# 1. banco + API (primeira vez baixa as imagens: ~2 min)
docker compose up            # ou: podman compose up
#    API pronta quando aparecer: "Now listening on: http://[::]:8080"

# 2. token de DEV (outro terminal, na raiz do repo)
./scripts/gerar-token-dev.sh             # login "dev"
./scripts/gerar-token-dev.sh grupo1      # ou escolhendo o login
#    imprime o token e grava frontend/.env.development.local (o front entra logado)

# 3. testar a API
TOKEN=$(./scripts/gerar-token-dev.sh)
curl -s http://localhost:8080/healthz
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8080/api/exemplo
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/api/exemplo     # 401 sem token

# 4. front com recarga automática
cd frontend
npm install
npm run dev                  # http://localhost:5173
```

- **Swagger:** http://localhost:8080/swagger → botão **Authorize** → cole o token.
- Salvou um `.cs`? O `dotnet watch` recompila sozinho (veja o terminal do compose).
- Salvou algo no `frontend/`? O Vite atualiza o navegador.
- Sem `.env.development.local`, a lib pergunta o token no navegador (cole o do passo 2).

## Banco

```bash
docker compose exec db psql -U app -d app          # console SQL
\dt                                                # tabelas
select id, nome, preco_venda from pecas limit 5;
docker compose down -v && docker compose up        # zera o banco (recarrega o dump)
```

Conexão para DBeaver/DataGrip: `localhost:5432`, banco `app`, usuário `app`, senha `app` (só local).

## Sem Docker para a API (com .NET 10 instalado)

```bash
docker compose up db                 # só o banco
cd src/Api && dotnet run             # http://localhost:8080 (Development)
```
`appsettings.Development.json` já aponta para `localhost:5432` e para `dev-keys/dev-public.pem`.

## Token de dev × token do portal

| | Dev (local) | Cluster |
|---|---|---|
| Quem emite | `scripts/gerar-token-dev.sh` (chave `dev-keys/dev-private.pem`) | portal (login) |
| Quem aceita | API com `ASPNETCORE_ENVIRONMENT=Development` | API em Production (chave do ConfigMap `plataforma`) |
| Vale no outro? | **não** | **não** |

## Problemas comuns

| Sintoma | Solução |
|---|---|
| `port is already allocated` / `address already in use` (8080 ou 5432) | outro programa usa a porta: pare-o ou troque o lado esquerdo em `docker-compose.yml` (`"18080:8080"`) e o proxy em `frontend/vite.config.js` |
| API `banco: indisponível` no `/healthz` | o Postgres ainda está carregando o dump — espere o `healthy` |
| Tabelas vazias / dump novo não carregou | o dump só roda com volume novo: `docker compose down -v` |
| `401` mesmo com token | token de dev expirou (8 h) ou a API não está em Development |
| `npm install` falha em `gow-garage-ui` | precisa de `git` instalado e acesso ao GitHub |
| Windows: `./scripts/gerar-token-dev.sh` não abre | rode no **Git Bash** (`bash scripts/gerar-token-dev.sh`) |
| `Permission denied` em arquivos no Linux com Podman/SELinux | os volumes já usam `:z`; rode o compose como seu usuário |
