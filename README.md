# gow-garage-backstage — portal do desenvolvedor do Gow Garage

Backstage com o **catálogo** do Gow Garage (módulos, donos, APIs, bancos e dependências),
o **template "Criar novo módulo"** (repo novo na org a partir do template dos grupos),
**TechDocs** e as abas de **Kubernetes** e **Argo CD** em cada módulo.
Só na rede interna: http://backstage.172.17.1.45.nip.io (fora do túnel da Cloudflare).

```
navegador ─► Traefik (ipAllowList: rede do escritório) ─► Service gow-garage-backstage ─► pod gow-garage-backstage
                                                                  │
   Postgres  gow-garage-backstage-db (CNPG, 1 schema por plugin) ◄─┤
   API do Kubernetes (ServiceAccount, ClusterRole SÓ leitura) ◄───┤  abas Kubernetes
   argocd-server.argocd.svc (proxy, token de conta SÓ leitura) ◄──┤  aba ArgoCD
   GitHub (org gow-garage, GITHUB_TOKEN) ◄────────────────────────┘  template + descoberta de catalog-info.yaml
```

## O que está no MVP

| Item | Situação |
|---|---|
| Backstage **1.57.0** (`@backstage/create-app` 0.9.4), backend novo e **frontend novo** (plugins descobertos por `app.packages: all`) | ok |
| Catálogo inicial (`catalog/`, gerado por `scripts/gerar-catalogo.py`): Domain `oficina`, System `gow-garage`, 6 Groups (`plataforma`, `grupo-1..4`), 7 Components (portal, 4 módulos, lib de UI, backstage), 5 APIs, 6 Resources (bancos) — 30 entidades com a Location e o Template | ok, testado |
| Relações: Orçamentos `dependsOn` Peças, Serviços e Financeiro; cada módulo depende do seu banco e da lib de UI; APIs fornecidas/consumidas | ok, testado |
| Template **Criar novo módulo Gow Garage** (`templates/novo-modulo/`): `fetch:template` (skeleton = template dos grupos convertido por `scripts/gerar-skeleton.py`) → `publish:github` (repo público em `gow-garage`) → `catalog:register` | `fetch:template` testado em dry-run (39 arquivos, sem placeholder sobrando, `${{ github.* }}` preservado); publicar/registrar só com token |
| **TechDocs** (builder e generator locais, `mkdocs-techdocs-core` 1.7.1 na imagem): documentação do System (`catalog/docs/`: início, módulos, integração, contrato) | ok, testado (4 páginas) |
| **Kubernetes** (`@backstage/plugin-kubernetes` + backend): cluster in-cluster pela ServiceAccount; `Cluster` do CNPG como recurso customizado | config pronta; testado só sem cluster (aba aparece, aviso de cluster inacessível) |
| **Argo CD** (`@roadiehq/backstage-plugin-argo-cd` 2.13.1, frontend novo via `/alpha`): proxy `/argocd/api` → `argocd-server.argocd.svc` | aba aparece e chama o proxy (504 local, sem Argo); falta o token |
| Descoberta de `catalog-info.yaml` nos repos `gow-garage-*` (`catalog-backend-module-github`, a cada 30 min) | config pronta; sem token só registra "rate limit" no log |
| Login **guest** | ok (ver Autenticação) |

### O que ficou de fora (e por quê)
- **GitHub Actions** (`@backstage-community/plugin-github-actions`): a aba chama a API do
  GitHub **com o login do usuário** (OAuth do GitHub). Com login guest não funciona. Entra
  junto com o login pelo GitHub (OAuth App da org).
- **Backend do Argo CD da Roadie** (`@roadiehq/backstage-plugin-argo-cd-backend`): desnecessário
  com um Argo só — o proxy do Backstage basta.
- **TechDocs por módulo**: os repos dos grupos não têm `mkdocs.yml`/`docs/`. Os componentes
  mostram a aba TechDocs vazia. Próximo passo: incluir `mkdocs.yml` + `docs/` no template dos
  grupos e a anotação `backstage.io/techdocs-ref` no `catalog-info.yaml`.
- **Usuários reais / permissões**: tudo liberado (`allow-all-policy`) — ver Autenticação.

### Desvios do pedido original
- **Node 24** (não 22): o Backstage 1.57 exige `node ^24.15 || ^26.13` (o `create-app` recusa o 22).
  Imagens: `node:24-bookworm-slim`.
- TechDocs do System em `catalog/` (não na raiz): o `dir:` do TechDocs não pode sair da pasta do
  arquivo da entidade, e o generator reescreve o `mkdocs.yml` — por isso o catálogo é copiado
  para `/tmp/catalog` (emptyDir gravável) na subida do container.

## Autenticação
MVP com **login de convidado** (`guest`, com `dangerouslyAllowOutsideDevelopment: true`):
qualquer um que **alcance** a URL entra, e o acesso é limitado pela rede (Middleware
`ipAllowList`: Wi-Fi do escritório, cabo e localhost). **Não publicar no túnel.**
Quem roda o template age com o `GITHUB_TOKEN` do Backstage, não com a própria conta.
Próximo passo (se for além da apresentação): login pelo GitHub (OAuth App da org) e
`permission` com política própria.

## Configuração (env)
| Variável | De onde | Para quê |
|---|---|---|
| `POSTGRES_HOST/PORT/USER/PASSWORD` | Secret `gow-garage-backstage-db-app` (CNPG) | banco (`app`, `pluginDivisionMode: schema`) |
| `GITHUB_TOKEN` | Secret `gow-garage-backstage` (opcional) | template (criar repo) e descoberta |
| `ARGOCD_TOKEN` | Secret `gow-garage-backstage` (opcional) | aba Argo CD (cookie `argocd.token`) |

`app-config.yaml` (base + local) e `app-config.production.yaml` (cluster). Nada de segredo nos arquivos.

## Rodar local
Node **24** e Yarn 4 (vem em `.yarn/releases`). Sem Node no host, use um container:
```bash
podman run --rm -it -p 3000:3000 -p 7007:7007 -v $PWD:/work:Z -w /work docker.io/library/node:24-bookworm-slim \
  sh -c 'apt-get update && apt-get install -y python3 g++ make git && yarn install && yarn start'
```
Abre em http://localhost:3000 (SQLite em memória, catálogo de `catalog/`).

Imagem (o build completo roda dentro do Dockerfile):
```bash
podman build -t gow-garage-backstage .
```
Testado localmente: ~3 min sem cache, **~990 MB**; sobe em ~6 s com Postgres, com raiz somente
leitura (`--read-only --tmpfs /tmp`), usuário 1000.

Depois de mudar o template dos grupos ou os módulos:
```bash
python3 scripts/gerar-skeleton.py    # templates/novo-modulo/skeleton <- 3-grupos/template-grupo
python3 scripts/gerar-catalogo.py    # catalog/*.yaml + catalog/docs (cópia dos docs do contrato)
```

## Deploy (GitOps, igual aos módulos)
- `.github/workflows/release.yml`: build → `ghcr.io/gow-garage/gow-garage-backstage:<sha>` → troca o
  `newTag` em `k8s/kustomization.yaml` → o Argo CD aplica. O pacote do GHCR herda a visibilidade
  pública do repo.
- `k8s/`: ServiceAccount, Deployment `gow-garage-backstage` (1 réplica, `Recreate`, **no control
  plane** como o Argo, raiz somente leitura, porta **`backstage`** — não `http`, senão o PodMonitor
  da plataforma tentaria raspar `/metrics` e acusaria alvo fora), Service e Ingress
  `gow-garage-backstage` + Middleware de rede interna.

## O que a PLATAFORMA precisa (não incluído aqui)
O Backstage é **módulo de plataforma**, como o portal. Pelo `modulos.conf` ele ganharia
namespace `backstage`, AppProject, ResourceQuota/LimitRange/NetworkPolicy, banco CNPG
`gow-garage-backstage-db` (Secret `gow-garage-backstage-db-app`) e ConfigMap `plataforma` —
tudo de que precisa. Mas hoje os scripts tratam todo módulo que não é `portal` como **módulo de
grupo**. Antes de incluir `backstage` no `modulos.conf`, ajustar:
1. `lib.sh` → `modulos_grupos()` excluir os módulos de plataforma (ex.: marcar no `modulos.conf`
   com a descrição terminando em `— plataforma` e filtrar por isso, em vez de `grep -vx portal`).
2. `criar-modulos.sh` → `usuarios_portal()` pular `backstage` (não criar `grupo5`); com o item 1,
   `Servicos__Backstage` e a entrada no `assistente-bancos` deixam de ser gerados.
3. `gerar-repos-grupos.sh` → pular `backstage` (o repo vem daqui, não do template dos grupos).
4. Aplicar o RBAC cluster-scoped: `kubectl apply -f 2-plataforma/manifests/backstage-rbac.yaml`
   (ClusterRole `gow-garage-backstage-leitura`: pods, logs, deployments, replicasets, services,
   ingresses, events, configmaps, jobs, HPAs e `clusters.postgresql.cnpg.io` — **sem Secrets**).
5. Argo CD: conta `backstage` só leitura e o token dela (no `argocd-values.yaml`):
   ```yaml
   configs:
     cm:
       accounts.backstage: apiKey
     rbac:
       policy.csv: |
         p, role:backstage-leitura, applications, get, */*, allow
         p, role:backstage-leitura, projects, get, *, allow
         g, backstage, role:backstage-leitura
   ```
   Token: `argocd account generate-token --account backstage` → arquivo em
   `2-plataforma/segredos/` → chave `ARGOCD_TOKEN` do Secret `gow-garage-backstage`.
6. Secret opcional (criado à mão, fora do Git):
   ```bash
   kubectl -n backstage create secret generic gow-garage-backstage \
     --from-file=GITHUB_TOKEN=2-plataforma/segredos/github-token-backstage \
     --from-file=ARGOCD_TOKEN=2-plataforma/segredos/argocd-token-backstage
   ```

### Token do GitHub
**Fine-grained token** com dono **gow-garage** (a org precisa permitir fine-grained tokens),
acesso a **todos os repositórios** (o template cria repos novos):
- Repository permissions: **Administration: Read and write** (criar repo), **Contents: Read and
  write**, **Workflows: Read and write** (o skeleton tem `.github/workflows`), **Metadata: Read**.

Alternativa (classic): escopos `repo`, `workflow` e `read:org`.

### Ainda não verificado
- `publish:github` e `catalog:register` reais (dependem do token).
- Template + descoberta juntos podem registrar o mesmo `catalog-info.yaml` por duas Locations
  (aviso de conflito no log); se incomodar, tirar o passo `catalog:register` e esperar a descoberta.
- Abas Kubernetes e Argo CD com o cluster de verdade.
