# Deploy — GitOps com Argo CD

Vocês **não têm kubectl** e não precisam: o cluster se atualiza sozinho a partir
deste repositório. O que está na `main` é o que roda.

## O caminho de um `git push`

```
 git push (main)
    │
    ▼
 GitHub Actions — .github/workflows/release.yml                    aba "Actions"
    1. docker build (front Vite + API .NET) ─► ${{ values.imagem }}:<sha>
    2. sed newTag: <sha> em k8s/kustomization.yaml ─► commit "deploy: <sha> [skip ci]"
    │
    ▼
 Argo CD (dentro do cluster)                                       http://${{ values.argocdHost }}
    ApplicationSet "gow-garage" achou o repo ${{ values.repo }} ─► Application "${{ values.modulo }}"
    a cada ~3 min compara k8s/ (kustomize) com o cluster ─► aplica a diferença
    │
    ▼
 namespace ${{ values.modulo }}: Deployment "gow-garage-${{ values.modulo }}-api" troca os pods (rolling update, um por vez)
    │  readinessProbe /healthz ok ─► entra no Service "gow-garage-${{ values.modulo }}-api"
    ▼
 https://${{ values.publicHost }}/${{ values.modulo }}/
```

- Push que **só mexe em `k8s/`** (ex.: réplicas) não gera imagem: o Argo CD aplica direto.
- Push em código gera imagem nova (≈ 2–4 min de build) + deploy.
- O commit do Actions não dispara outro build (commits do `GITHUB_TOKEN` não disparam workflows).
- **Façam `git pull` antes de cada push** — o Actions comita no repo também.

## Escrevendo os manifestos

Em `k8s/` já existem `ingress.yaml` (plataforma) e `kustomization.yaml`. Faltam o
**Deployment** e o **Service** — o gabarito está em `exemplos/`.

```yaml
# k8s/kustomization.yaml — descomentem:
resources:
  - ingress.yaml
  - deployment.yaml
  - service.yaml
```

Checklist do Deployment (o Argo CD/Kubernetes reclamam se faltar):

| Item | Por quê |
|---|---|
| `metadata.name: gow-garage-${{ values.modulo }}-api` (Deployment) | nome do pod com produto e módulo (padrão da plataforma) |
| `name: gow-garage-${{ values.modulo }}-api` (Service) | o Ingress e os outros módulos procuram este nome |
| `selector` = labels do pod: `app.kubernetes.io/name: api` | é assim que o Service acha os pods |
| `app.kubernetes.io/part-of: gow-garage` no pod | o Prometheus coleta `/metrics` por ela |
| `image: app` | o kustomize troca por `${{ values.imagem }}:<tag>` |
| porta `8080` com `name: http` | Service (`targetPort: http`) e métricas |
| `envFrom: configMapRef: plataforma` | chave do JWT, URLs dos módulos, `Modulo` |
| env do Secret `gow-garage-${{ values.modulo }}-db-app` + `ConnectionStrings__Default` | banco |
| `ASPNETCORE_ENVIRONMENT=Production` | nunca `Development` no cluster |
| `replicas: 2`, `readinessProbe` e `livenessProbe` em `/healthz` | alta disponibilidade |
| `resources.requests` e `limits.memory` | a ResourceQuota exige |

Validar antes do push (opcional, se tiverem kubectl/kustomize instalado):

```bash
kubectl kustomize k8s/        # mostra o YAML final; erro de sintaxe aparece aqui
```

## Acompanhando no Argo CD

1. Abra http://${{ values.argocdHost }} (rede do escritório) → login **`${{ values.modulo }}`** (senha com a organização).
2. Application **`${{ values.modulo }}`**:
   - **Sync status**: *Synced* = cluster igual ao Git · *OutOfSync* = diferença pendente.
   - **Health**: *Healthy* · *Progressing* (subindo) · *Degraded* (algo quebrado).
3. Clique no **pod** → aba **LOGS** (logs JSON da app) e **EVENTS** (erros do Kubernetes).
4. Pressa? **REFRESH** (relê o Git) e **SYNC** (aplica agora) — vocês só podem no próprio projeto.

## Rollback

O Git é a fonte da verdade, então voltar é um commit:

```bash
git log --oneline -5           # achem o commit que quebrou
git revert <sha>               # cria um commit desfazendo
git push                       # Actions builda de novo e o Argo CD aplica
```

Mais rápido (só voltar a imagem): editem `newTag` em `k8s/kustomization.yaml` para o
sha anterior que funcionava e façam push — o Actions não roda (só mudou `k8s/`).
**Não** usem "Rollback" na UI do Argo CD: com sync automático o Git vence de novo.

## Escalar

```yaml
# k8s/deployment.yaml
spec:
  replicas: 3
```
`git commit -am "3 réplicas" && git push` → Argo CD aplica em até ~3 min.
`kubectl scale` não adiantaria: o *self-heal* volta para o que está no Git.

## Erros comuns

| Sintoma (Argo CD / pod) | Causa provável | Como resolver |
|---|---|---|
| Actions falha em **Build e push** com `denied`/`403` | permissão de packages do repo/org | avisem a organização (Settings → Actions → Workflow permissions) |
| Actions falha em **npm install** | lib `gow-garage-ui` não encontrada | conferir `frontend/package.json` (`github:${{ values.githubOwner }}/gow-garage-ui#v1.0.1`) |
| Actions falha em **git push** (`rejected`) | alguém deu push durante o build | o workflow tenta 3x; se falhar, rodar de novo em *Re-run jobs* |
| **ImagePullBackOff** / `ErrImagePull` | pacote no GHCR **privado** (1º build) ou tag que não existe | organização torna o pacote público; conferir `newTag` = um sha que o Actions publicou |
| **CrashLoopBackOff** + log `Jwt__PublicKeyPem não configurada` | faltou `envFrom` do ConfigMap `plataforma` | ver `exemplos/deployment.yaml` |
| **CrashLoopBackOff** / `/healthz` com `banco: indisponível` | connection string errada (chave do Secret, `$(VAR)` fora de ordem) | as envs `DB_*` têm que vir **antes** de `ConnectionStrings__Default`; chave é `user`, não `username` |
| `CreateContainerConfigError` | Secret/ConfigMap ou chave com nome errado | `gow-garage-${{ values.modulo }}-db-app` (chaves `host port dbname user password`), `plataforma` |
| Pod **Running mas 0/1 Ready** | readinessProbe errada (porta/caminho) | `path: /healthz`, `port: http` (ou 8080) |
| **OOMKilled** | `limits.memory` pequeno | 256Mi é suficiente para a API; não usem menos de 192Mi |
| `exceeded quota` nos eventos | requests somados passaram a quota | menos réplicas ou requests menores |
| Argo CD **OutOfSync** que não sincroniza / erro de permissão | recurso fora do permitido (outro namespace, recurso de cluster, Quota/NetworkPolicy) | só Deployment/Service/ConfigMap/etc. no próprio namespace |
| **404** em `/${{ values.modulo }}/` | Service não é `api`, porta ≠ 80 ou selector não bate | `kubectl kustomize k8s/` e comparar com `exemplos/` |
| **503** em `/${{ values.modulo }}/` | nenhum pod Ready | ver readinessProbe e logs |
| **401** na API | sem login / token vencido (8 h) / token de dev no cluster | entrar de novo pelo portal https://${{ values.publicHost }}/ |
| Mudou o código e nada mudou | build ainda rodando, ou Argo CD ainda não leu | aba Actions; no Argo CD **REFRESH** |
