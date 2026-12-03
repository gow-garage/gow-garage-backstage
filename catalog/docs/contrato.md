<!-- Cópia de docs/arquitetura-gow-garage.md (gerada por scripts/gerar-catalogo.py) — edite a origem. -->
# Gow Garage — contrato da arquitetura

**Fonte da verdade** das decisões do hands-on. Plataforma, observabilidade, dados,
portal, lib de UI e template dos grupos seguem ESTE documento. Mudou algo aqui?
Avise todo mundo — os outros dependem disso.

Evento: *Gow Academy #1 — Hands-on: cluster Kubernetes on-premise e microserviços com GitOps*.

## 1. Visão geral

```
                      https://garage.gowsolucoes.dev/ (Cloudflare Tunnel — pendente)
                      http://garage.172.17.1.45.nip.io/ (rede do escritório — sempre funciona)
                                         │
                                Traefik (control plane)
     ┌──────────────┬───────────────┬────┴──────────┬────────────────┬──────────────┐
     /              /pecas/         /servicos/      /orcamentos/     /financeiro/
  ns portal      ns pecas         ns servicos     ns orcamentos    ns financeiro
  login, home,   grupo 1          grupo 2         grupo 3          grupo 4
  emite JWT      valida JWT       valida JWT      valida JWT       valida JWT
     │             └─ db (CNPG)     └─ db (CNPG)    └─ db (CNPG)     └─ db (CNPG)
     └─ chave privada (Secret)      chave PÚBLICA em todos os namespaces (ConfigMap "plataforma")

GitHub org (GITHUB_OWNER) ── repos gow-garage-* ── Actions → GHCR (público) → tag em k8s/
        ▲                                                         │
        └── Argo CD ApplicationSet (gerador SCM): todo repo gow-garage-* com
            k8s/kustomization.yaml vira uma Application no namespace do módulo
```

## 2. Nomes

| Módulo | Grupo | Namespace | Repo | Caminho público | Service interno |
|---|---|---|---|---|---|
| Portal (login/home) | plataforma | `portal` | `gow-garage-portal` | `/` | `http://gow-garage-portal-api.portal.svc` |
| Peças | grupo 1 | `pecas` | `gow-garage-pecas` | `/pecas/` | `http://gow-garage-pecas-api.pecas.svc` |
| Serviços | grupo 2 | `servicos` | `gow-garage-servicos` | `/servicos/` | `http://gow-garage-servicos-api.servicos.svc` |
| Orçamentos e OS | grupo 3 | `orcamentos` | `gow-garage-orcamentos` | `/orcamentos/` | `http://gow-garage-orcamentos-api.orcamentos.svc` |
| Financeiro | grupo 4 | `financeiro` | `gow-garage-financeiro` | `/financeiro/` | `http://gow-garage-financeiro-api.financeiro.svc` |
| Lib de UI | plataforma | — | `gow-garage-ui` | — | — |

- **Namespace = nome do módulo** = sufixo do repo (`gow-garage-<modulo>`). O ApplicationSet
  deriva o namespace do nome do repo.
- **Pods nunca têm nome genérico:** sempre `gow-garage-<modulo>-…`.
  - Deployment da API: **`gow-garage-<modulo>-api`** → pods `gow-garage-pecas-api-<hash>`.
  - Banco (CNPG Cluster): **`gow-garage-<modulo>-db`** → pod `gow-garage-pecas-db-1`,
    Service `gow-garage-<modulo>-db-rw`, Secret `gow-garage-<modulo>-db-app`.
  - Service e Ingress da API: **`gow-garage-<modulo>-api`**, porta 80 → container 8080.
- **Endereço interno** (integração entre módulos): `http://gow-garage-<modulo>-api.<modulo>.svc`.
- Label obrigatória nos pods: `app.kubernetes.io/name: api` e `app.kubernetes.io/part-of: gow-garage`
  (labels não mudam: dashboards, PodMonitor e o seletor do Service dependem delas).
- `GITHUB_OWNER` = organização do GitHub (`gow-garage`) — em `1-cluster/scripts-manuais/config.env`.
- Hosts: `PUBLIC_HOST` (Cloudflare) **e** `garage.<IP do CP>.nip.io` (fallback interno).
  Todo Ingress tem as duas regras.

## 3. Entrega (GitOps) — ninguém aplica nada à mão

1. Grupo faz push na `main` → GitHub Actions builda a imagem → `ghcr.io/<owner>/gow-garage-<modulo>:<sha>` (pacote **público**).
2. O mesmo workflow atualiza `newTag` em `k8s/kustomization.yaml` e faz commit.
3. Argo CD (ApplicationSet, gerador SCM na org, filtro `^gow-garage-`, exige `k8s/kustomization.yaml`)
   cria/atualiza a Application `<modulo>` → namespace `<modulo>`, projeto `<modulo>`. Sync automático, prune, self-heal.
4. **Guarda:** a Application só sincroniza se existir o AppProject `<modulo>` (criado pela plataforma
   a partir do `2-plataforma/modulos.conf`). Repo novo sem AppProject = não sobe nada.

Repos e imagens públicos ⇒ Argo e cluster **sem token**. O gerador SCM usa a API do GitHub
sem token (60 req/h): `requeueAfterSeconds` ≥ 600.

Times **não têm kubectl**. Acesso: Argo CD UI (rede do escritório), usuário por grupo, papel
somente-leitura + sync no próprio projeto. Grafana (somente leitura) para logs e métricas.

## 4. Recursos da plataforma em cada namespace de módulo (não são do grupo)

| Recurso | Conteúdo |
|---|---|
| Namespace `<modulo>` | label `gow-garage/modulo: "true"` |
| ResourceQuota / LimitRange | como hoje |
| NetworkPolicy | entrada: mesmo ns, `traefik`, `cnpg-system`, `monitoring`, e namespaces com `gow-garage/modulo: "true"` |
| CNPG `Cluster` **gow-garage-<modulo>-db** (pod `gow-garage-<modulo>-db-1`) | 1 instância, no control plane; banco `app`, dono `app`; Secret **`gow-garage-<modulo>-db-app`** (chaves `host`, `port`, `dbname`, `user`, `password`, `uri`) |
| ConfigMap **`plataforma`** | ver abaixo |
| AppProject `<modulo>` | só o repo do módulo, só o namespace do módulo, sem recursos de cluster, não mexe em Quota/LimitRange/NetworkPolicy/Cluster CNPG |

ConfigMap `plataforma` (montado via `envFrom` no Deployment):

| Chave | Valor |
|---|---|
| `Jwt__Issuer` | `gow-garage` |
| `Jwt__Audience` | `gow-garage-api` |
| `Jwt__PublicKeyPem` | chave pública RSA (PEM) do portal |
| `Servicos__Pecas` | `http://gow-garage-pecas-api.pecas.svc` |
| `Servicos__Servicos` | `http://gow-garage-servicos-api.servicos.svc` |
| `Servicos__Orcamentos` | `http://gow-garage-orcamentos-api.orcamentos.svc` |
| `Servicos__Financeiro` | `http://gow-garage-financeiro-api.financeiro.svc` |
| `Modulo` | nome do módulo (ex.: `pecas`) |

## 5. Autenticação (todos os microserviços validam)

- **Portal** emite JWT **RS256**: `iss=gow-garage`, `aud=gow-garage-api`, validade 8 h.
  Claims: `sub` (login), `name`, `role` (`admin` | `grupo` | `convidado`), `grupo` (`pecas`… ou vazio).
- Chave privada: Secret `jwt-signing` no namespace `portal` (gerada pelo script da plataforma, nunca no Git).
  Chave pública: ConfigMap `plataforma` de cada namespace + `GET /.well-known/jwks.json` do portal.
- Usuários: Secret `portal-usuarios` (JSON com hash BCrypt): `admin`, `grupo1`..`grupo4`, `convidado`
  (para a plateia). Senhas geradas pelo script, salvas em `2-plataforma/segredos/` (fora do Git).
- Endpoints do portal: `POST /api/auth/login {usuario, senha}` → `{token, expiraEm, usuario:{...}}`,
  `GET /api/auth/me`, `GET /.well-known/jwks.json`.
- **APIs dos módulos:** `Microsoft.AspNetCore.Authentication.JwtBearer` validando issuer, audience,
  lifetime e assinatura com `Jwt__PublicKeyPem`. Todo `/api/**` exige token.
  **Anônimos:** `/healthz`, `/metrics`, `/swagger`, `/openapi/*` e os arquivos do front.
- **Front:** token no `localStorage` chave `gowgarage.token` (mesmo domínio ⇒ vale para todos os módulos).
  A lib de UI redireciona para `/login?volta=<url>` sem token válido e injeta `Authorization: Bearer`.
- **Chamada entre serviços:** repassar o `Authorization` do usuário (o orçamento chama peças com o
  token de quem está logado). Sem token de serviço.
- **Desenvolvimento local:** o template traz um par de chaves **só de dev** (`dev-keys/`, público,
  NUNCA usado no cluster) e um script `gerar-token-dev` que emite token assinado com ela.
  Em `ASPNETCORE_ENVIRONMENT=Development` a API usa a chave pública de dev.

## 6. Padrão de logs (stdout, JSON, uma linha por evento)

```json
{"ts":"2026-12-02T14:03:11.123Z","level":"Information","msg":"HTTP GET /api/pecas 200 12ms",
 "modulo":"pecas","traceId":"4bf92f...","user":"grupo1",
 "method":"GET","path":"/api/pecas","route":"/api/pecas","status":200,"durationMs":12.4}
```

| Campo | Sempre? | Descrição |
|---|---|---|
| `ts` | sim | UTC ISO 8601 |
| `level` | sim | `Debug` `Information` `Warning` `Error` `Fatal` |
| `msg` | sim | mensagem renderizada |
| `modulo` | sim | do ConfigMap (`Modulo`) |
| `traceId` | quando houver | W3C trace id (`Activity.Current`) |
| `user` | quando autenticado | claim `sub` |
| `method` `path` `route` `status` `durationMs` | log de requisição | uma linha por request (exceto `/healthz` e `/metrics`) |
| `exception` | em erro | stack trace |

Implementação de referência no template: Serilog + `ExpressionTemplate`. Coleta: Grafana Alloy → Loki,
labels `namespace`, `pod`, `container`, `app`. Consulta: `{namespace="pecas"} | json | level="Error"`.

## 7. Métricas

- Cada API expõe **`/metrics`** (OpenTelemetry + exporter Prometheus) com instrumentação ASP.NET Core
  (`http_server_request_duration_seconds` — labels `http_request_method`, `http_route`,
  `http_response_status_code`), HttpClient e runtime .NET.
- Coleta: **PodMonitor** da plataforma (namespace `monitoring`) seleciona pods com
  `app.kubernetes.io/part-of: gow-garage`, porta nomeada **`http`**, caminho `/metrics`.
- Dashboards "Gow Garage — visão geral" (os 5 módulos lado a lado: up, réplicas prontas, req/s,
  erros 5xx, latência p95, logs de erro, status do Argo CD) e "Gow Garage — módulo" (variável namespace).

## 8. Bancos (schema criado pela plataforma; dono `app`)

Tabelas em `snake_case`, dinheiro `numeric(12,2)`. Scripts em `3-grupos/dados/<modulo>/`
(`schema.sql`, `seed.sql`, `dump.sql`). O grupo **não cria tabelas** — usa estas (pode adicionar colunas/tabelas extras).

**pecas** (com carga)
- `veiculos(id serial pk, marca text, modelo text, ano_inicio int, ano_fim int, codigo_fipe text)`
- `pecas(id serial pk, codigo text unique, nome text, categoria text, marca text, preco_custo numeric(12,2), preco_venda numeric(12,2), quantidade int, estoque_minimo int)`
- `aplicacoes(peca_id int fk pecas, veiculo_id int fk veiculos, pk(peca_id, veiculo_id))` — em quais veículos a peça serve

**servicos** (com carga)
- `servicos(id serial pk, nome text, descricao text, categoria text, tempo_estimado_min int, valor numeric(12,2), ativo boolean default true)`

**orcamentos** (vazio)
- `orcamentos(id serial pk, cliente_nome text, cliente_telefone text, placa text, veiculo text, status text default 'rascunho', total numeric(12,2) default 0, criado_em timestamptz default now(), criado_por text)`
- `orcamento_itens(id serial pk, orcamento_id int fk on delete cascade, tipo text check (tipo in ('peca','servico')), ref_id int, descricao text, quantidade numeric(10,2), valor_unitario numeric(12,2))`

**financeiro** (vazio)
- `recebimentos(id serial pk, orcamento_id int, cliente text, descricao text, valor numeric(12,2), vencimento date, status text default 'pendente', forma_pagamento text, pago_em timestamptz, criado_em timestamptz default now())`

## 9. Lib de UI (`gow-garage-ui`)

- **Web Components** (funcionam em Vite puro, React ou Vue): `<gow-garage-shell modulo="pecas">`
  (cabeçalho, sidebar com os 5 itens, usuário logado, sair) envolvendo o conteúdo do módulo.
- JS: `import { api, usuario, sair } from 'gow-garage-ui'` — `api(path, opts)` = fetch relativo ao
  módulo com `Authorization` e redirect ao login em 401.
- Instalação nos módulos: `npm i github:<owner>/gow-garage-ui#v1.0.1` (repo público, `dist/` versionado na tag).
- Visual: identidade GOW (cores e fonte do manual da marca), responsivo.

## 10. Desenvolvimento local de cada grupo

`docker compose up` no repo do grupo sobe Postgres com `dados/dump.sql` do módulo + a API;
`npm run dev` no front com proxy `/api` → API local; token de dev via `gerar-token-dev`.
