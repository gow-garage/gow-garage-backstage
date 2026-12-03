#!/usr/bin/env python3
"""Gera templates/novo-modulo/skeleton a partir de 3-grupos/template-grupo.

Converte as variáveis do envsubst (usadas pelo 2-plataforma/gerar-repos-grupos.sh)
para a sintaxe do Scaffolder do Backstage (nunjucks com delimitador ${{ }}):
  ${MODULO} -> ${{ values.modulo }}   etc.
Expressões do GitHub Actions (${{ github.sha }}) são escapadas para saírem literais.
Rode de novo sempre que o template-grupo mudar:  python3 scripts/gerar-skeleton.py
"""
import pathlib, shutil, sys

AQUI = pathlib.Path(__file__).resolve().parent.parent
ORIGEM = AQUI.parent / "template-grupo"
DESTINO = AQUI / "templates" / "novo-modulo" / "skeleton"

VARS = {
    "MODULO": "modulo", "MODULO_NOME": "nome", "GRUPO": "grupo",
    "USUARIO_PORTAL": "usuarioPortal", "REPO": "repo", "IMAGEM": "imagem",
    "GITHUB_OWNER": "githubOwner", "PUBLIC_HOST": "publicHost",
    "GARAGE_HOST": "garageHost", "ARGOCD_HOST": "argocdHost", "GRAFANA_HOST": "grafanaHost",
}
IGNORAR = {"node_modules", "bin", "obj"}

if DESTINO.exists():
    shutil.rmtree(DESTINO)
for f in sorted(ORIGEM.rglob("*")):
    rel = f.relative_to(ORIGEM)
    if f.is_dir() or IGNORAR & set(rel.parts) or f.name.endswith(".local"):
        continue
    alvo = DESTINO / rel
    alvo.parent.mkdir(parents=True, exist_ok=True)
    dados = f.read_bytes()
    try:
        texto = dados.decode("utf-8")
    except UnicodeDecodeError:
        shutil.copy2(f, alvo)          # binário: copia como está
        continue
    if "{%" in texto or "{#" in texto:
        sys.exit(f"ERRO: {rel} tem '{{%' ou '{{#' (tag do nunjucks) — trate antes de gerar")
    texto = texto.replace("${{", "${{ '${{' }}")          # GitHub Actions -> literal
    for var, chave in VARS.items():
        texto = texto.replace("${" + var + "}", "${{ values." + chave + " }}")
    alvo.write_text(texto, encoding="utf-8")
    alvo.chmod(f.stat().st_mode)

# Extras que só o repo gerado pelo Backstage tem
(DESTINO / "dados").mkdir(exist_ok=True)
(DESTINO / "dados" / "dump.sql").write_text(
    "-- Módulo novo: o banco começa vazio. Crie as tabelas aqui (schema) para o docker compose.\n")
(DESTINO / "catalog-info.yaml").write_text("""\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.repo }}
  title: ${{ values.nome }}
  description: Módulo ${{ values.nome }} do Gow Garage (${{ values.grupo }})
  annotations:
    github.com/project-slug: ${{ values.githubOwner }}/${{ values.repo }}
    backstage.io/kubernetes-namespace: ${{ values.modulo }}
    backstage.io/kubernetes-label-selector: app.kubernetes.io/part-of=gow-garage
    argocd/app-name: ${{ values.modulo }}
  links:
    - url: https://${{ values.publicHost }}/${{ values.modulo }}/
      title: Módulo publicado
    - url: http://${{ values.grafanaHost }}/d/gow-garage-modulo?var-namespace=${{ values.modulo }}
      title: Dashboard no Grafana
    - url: http://${{ values.argocdHost }}/applications/argocd/${{ values.modulo }}
      title: Application no Argo CD
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: gow-garage
  dependsOn:
    - resource:gow-garage-${{ values.modulo }}-db
""")
print(f"skeleton gerado em {DESTINO.relative_to(AQUI)}: "
      f"{sum(1 for p in DESTINO.rglob('*') if p.is_file())} arquivos")
