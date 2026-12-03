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
