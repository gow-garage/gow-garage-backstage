#!/usr/bin/env python3
"""Gera catalog/*.yaml (catálogo inicial do Backstage) a partir da lista de módulos abaixo.
Contrato: docs/arquitetura-gow-garage.md e 3-grupos/template-grupo/GOW-GARAGE.md.
Rode de novo ao mudar módulos:  python3 scripts/gerar-catalogo.py
"""
import json, pathlib

CAT = pathlib.Path(__file__).resolve().parent.parent / "catalog"
PUBLICO = "https://garage.gowsolucoes.dev"
INTERNO = "http://garage.172.17.1.45.nip.io"
GRAFANA = "http://grafana.172.17.1.45.nip.io"
ARGOCD = "http://argocd.172.17.1.45.nip.io"

# id, nome, grupo dono, descrição, dependências (outros módulos)
MODULOS = [
    ("pecas", "Peças", "grupo-1", "Estoque de peças, veículos (FIPE) e compatibilidade peça x veículo.", []),
    ("servicos", "Serviços", "grupo-2", "Catálogo de mão de obra: categoria, tempo estimado e valor.", []),
    ("orcamentos", "Orçamentos e OS", "grupo-3",
     "Orçamento do cliente com peças e serviços; aprovado vira ordem de serviço.",
     ["pecas", "servicos", "financeiro"]),
    ("financeiro", "Financeiro", "grupo-4", "Contas a receber: lançamentos, baixa e resumo do mês.", []),
]

def doc(*partes):
    return "\n---\n".join(p.strip("\n") for p in partes) + "\n"

def links(modulo, caminho):
    return f"""\
  links:
    - url: {PUBLICO}{caminho}
      title: Publicado (garage.gowsolucoes.dev)
      icon: web
    - url: {INTERNO}{caminho}
      title: Rede do escritório
      icon: web
    - url: {GRAFANA}/d/gow-garage-modulo?var-namespace={modulo}
      title: Dashboard no Grafana
      icon: dashboard
    - url: {ARGOCD}/applications/argocd/{modulo}
      title: Application no Argo CD
      icon: cloud"""

def anotacoes(modulo):
    return f"""\
  annotations:
    github.com/project-slug: gow-garage/gow-garage-{modulo}
    backstage.io/source-location: url:https://github.com/gow-garage/gow-garage-{modulo}/tree/main/
    backstage.io/kubernetes-namespace: {modulo}
    backstage.io/kubernetes-label-selector: app.kubernetes.io/part-of=gow-garage
    argocd/app-name: {modulo}"""

def api(modulo, nome, dono, caminho_publico):
    return f"""\
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: gow-garage-{modulo}-api
  title: API {nome}
  description: API REST do módulo {nome}. Documento OpenAPI real em /openapi/v1.json do módulo (Swagger em /swagger).
  links:
    - url: {PUBLICO}{caminho_publico}swagger
      title: Swagger
spec:
  type: openapi
  lifecycle: experimental
  owner: group:{dono}
  system: gow-garage
  definition: |
    openapi: 3.0.3
    info:
      title: API {nome} (Gow Garage)
      version: "1.0"
      description: |
        Placeholder. O documento completo é gerado pelo próprio módulo em
        {INTERNO}{caminho_publico}openapi/v1.json — todos os endpoints exigem o JWT do portal
        (Authorization: Bearer), exceto /healthz, /metrics e /swagger.
        Endereço interno: http://gow-garage-{modulo}-api.{modulo}.svc
    servers:
      - url: {PUBLICO}{caminho_publico.rstrip('/')}
    paths:
      /healthz:
        get:
          summary: Saúde do módulo (anônimo)
          responses:
            "200": {{description: ok}}
"""

def banco(modulo, nome):
    return f"""\
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: gow-garage-{modulo}-db
  title: Banco {nome}
  description: PostgreSQL do módulo (CloudNativePG, Cluster gow-garage-{modulo}-db, banco app). Conexão no Secret gow-garage-{modulo}-db-app.
  annotations:
    backstage.io/kubernetes-namespace: {modulo}
    backstage.io/kubernetes-label-selector: cnpg.io/cluster=gow-garage-{modulo}-db
spec:
  type: database
  owner: group:plataforma
  system: gow-garage
"""

CAT.mkdir(exist_ok=True)

(CAT / "sistema.yaml").write_text(doc(f"""
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: oficina
  title: Oficina mecânica
  description: Gestão de oficina mecânica — produto do hands-on do Gow Academy.
spec:
  owner: group:plataforma
""", f"""
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: gow-garage
  title: Gow Garage
  description: Sistema da oficina em microserviços — portal + 4 módulos, cada um com seu banco, entregues por GitOps (GitHub Actions → GHCR → Argo CD).
  annotations:
    backstage.io/techdocs-ref: dir:.
  links:
    - url: {PUBLICO}/
      title: Gow Garage (público)
      icon: web
    - url: {GRAFANA}/d/gow-garage-geral
      title: Grafana — visão geral
      icon: dashboard
    - url: {ARGOCD}/applications
      title: Argo CD
      icon: cloud
spec:
  owner: group:plataforma
  domain: oficina
"""))

grupos = [f"""
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: gow-academy
  title: Gow Academy
  description: Participantes do hands-on.
spec:
  type: organization
  children: [plataforma, grupo-1, grupo-2, grupo-3, grupo-4]
""", """
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: plataforma
  title: Plataforma
  description: Cluster, GitOps, observabilidade, portal e bancos (Lucas, Thiago e Lipe).
spec:
  type: team
  parent: gow-academy
  children: []
"""]
for i, (m, nome, dono, _, _) in enumerate(MODULOS, 1):
    grupos.append(f"""
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: {dono}
  title: Grupo {i} — {nome}
spec:
  type: team
  parent: gow-academy
  children: []
""")
(CAT / "grupos.yaml").write_text(doc(*grupos))

comps = [f"""
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: gow-garage-portal
  title: Portal
  description: Login (emite o JWT RS256 que todos os módulos validam), home e assistente de IA (sidecar Claude Code, em teste).
{anotacoes("portal")}
{links("portal", "/")}
spec:
  type: website
  lifecycle: production
  owner: group:plataforma
  system: gow-garage
  providesApis: [gow-garage-portal-api]
  dependsOn:
    - component:gow-garage-ui
    - resource:gow-garage-portal-db
    - resource:gow-garage-pecas-db
    - resource:gow-garage-servicos-db
    - resource:gow-garage-orcamentos-db
    - resource:gow-garage-financeiro-db
""", """
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: gow-garage-ui
  title: Lib de UI (gow-garage-ui)
  description: Web Components (<gow-garage-shell>), api() com JWT e CSS da GOW. npm i github:gow-garage/gow-garage-ui#v1.0.1
  annotations:
    github.com/project-slug: gow-garage/gow-garage-ui
    backstage.io/source-location: url:https://github.com/gow-garage/gow-garage-ui/tree/main/
spec:
  type: library
  lifecycle: production
  owner: group:plataforma
  system: gow-garage
""", """
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: gow-garage-backstage
  title: Backstage
  description: Portal do desenvolvedor do Gow Garage (este catálogo).
  annotations:
    github.com/project-slug: gow-garage/gow-garage-backstage
    backstage.io/kubernetes-namespace: backstage
    backstage.io/kubernetes-label-selector: app.kubernetes.io/part-of=gow-garage
    argocd/app-name: backstage
spec:
  type: website
  lifecycle: experimental
  owner: group:plataforma
  system: gow-garage
  dependsOn: [resource:gow-garage-backstage-db]
"""]
for m, nome, dono, desc, deps in MODULOS:
    dep = "\n".join(f"    - component:gow-garage-{d}" for d in deps)
    cons = "".join(f"\n    - gow-garage-{d}-api" for d in deps)
    comps.append(f"""
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: gow-garage-{m}
  title: {nome}
  description: {json.dumps(desc, ensure_ascii=False)}
{anotacoes(m)}
{links(m, f"/{m}/")}
spec:
  type: service
  lifecycle: experimental
  owner: group:{dono}
  system: gow-garage
  providesApis: [gow-garage-{m}-api]
  consumesApis:
    - gow-garage-portal-api{cons}
  dependsOn:
    - resource:gow-garage-{m}-db
    - component:gow-garage-ui
{dep}
""".rstrip("\n") + "\n")
(CAT / "componentes.yaml").write_text(doc(*comps))

apis = [api("portal", "Portal (login e JWT)", "plataforma", "/").replace(
    "description: API REST do módulo Portal (login e JWT).",
    "description: POST /api/auth/login (emite o JWT), GET /api/auth/me, /.well-known/jwks.json.")]
apis += [api(m, nome, dono, f"/{m}/") for m, nome, dono, _, _ in MODULOS]
(CAT / "apis.yaml").write_text(doc(*apis))

bancos = [banco(m, nome) for m, nome, *_ in [("portal", "Portal")] + MODULOS]
bancos.append(banco("backstage", "Backstage"))
(CAT / "bancos.yaml").write_text(doc(*bancos))

(CAT / "all.yaml").write_text("""\
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: gow-garage
  description: Catálogo inicial do Gow Garage (gerado por scripts/gerar-catalogo.py)
spec:
  targets:
    - ./sistema.yaml
    - ./grupos.yaml
    - ./componentes.yaml
    - ./apis.yaml
    - ./bancos.yaml
""")
print("catálogo gerado:", ", ".join(sorted(p.name for p in CAT.glob("*.yaml"))))

# TechDocs do System gow-garage: catalog/mkdocs.yml + catalog/docs/ (techdocs-ref dir:.)
RAIZ = CAT  # catalog/: o techdocs-ref (dir:.) não pode sair da pasta do arquivo da entidade
MONO = CAT.parent.parent.parent  # gow-academy-k8s
(RAIZ / "docs").mkdir(exist_ok=True)
subs = {"${PUBLIC_HOST}": "garage.gowsolucoes.dev", "${MODULO}": "<modulo>", "${MODULO_NOME}": "<módulo>",
        "${GRUPO}": "<grupo>"}
def copiar(origem, destino, titulo):
    t = (MONO / origem).read_text(encoding="utf-8")
    for a, b in subs.items():
        t = t.replace(a, b)
    (RAIZ / "docs" / destino).write_text(
        f"<!-- Cópia de {origem} (gerada por scripts/gerar-catalogo.py) — edite a origem. -->\n" + t,
        encoding="utf-8")
copiar("docs/arquitetura-gow-garage.md", "contrato.md", "Contrato")
copiar("3-grupos/template-grupo/GOW-GARAGE.md", "modulos.md", "Módulos")
copiar("3-grupos/template-grupo/INTEGRACAO.md", "integracao.md", "Integração")
(RAIZ / "docs" / "index.md").write_text("""\
# Gow Garage

Sistema de uma oficina mecânica em **microserviços**, construído no hands-on do Gow Academy
num cluster Kubernetes on-premise (3 notebooks), entregue por **GitOps**:

```
push no GitHub ─► GitHub Actions ─► imagem no GHCR ─► Argo CD ─► Kubernetes
```

| Peça | Onde |
|---|---|
| Portal (login, home) | https://garage.gowsolucoes.dev/ |
| Módulos | `/pecas/`, `/servicos/`, `/orcamentos/`, `/financeiro/` |
| Argo CD | http://argocd.172.17.1.45.nip.io (rede do escritório) |
| Grafana | http://grafana.172.17.1.45.nip.io (rede do escritório) |

- [Módulos e endpoints](modulos.md)
- [Integração entre módulos](integracao.md)
- [Contrato da plataforma](contrato.md)
""", encoding="utf-8")
(RAIZ / "mkdocs.yml").write_text("""\
site_name: Gow Garage
docs_dir: docs
nav:
  - Início: index.md
  - Módulos: modulos.md
  - Integração: integracao.md
  - Contrato da plataforma: contrato.md
plugins:
  - techdocs-core
""", encoding="utf-8")
print("techdocs: mkdocs.yml + docs/ (index, modulos, integracao, contrato)")
