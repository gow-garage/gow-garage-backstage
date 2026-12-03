# =============================================================================
# Backstage do Gow Garage — imagem única (backend + frontend), build completo aqui
# dentro (multi-stage). Imagem: ghcr.io/gow-garage/gow-garage-backstage
# Node 24: o Backstage 1.57 exige Node ^24.15 || ^26.13 (engines do package.json).
# =============================================================================
ARG NODE_IMAGE=docker.io/library/node:24-bookworm-slim

# 1) Build: dependências completas, tsc e bundle do backend (inclui o app/frontend)
FROM ${NODE_IMAGE} AS build
RUN apt-get update && apt-get install -y --no-install-recommends python3 g++ make git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY .yarn ./.yarn
COPY .yarnrc.yml package.json yarn.lock backstage.json tsconfig.json ./
# app-config.yaml no build: a descoberta de plugins do frontend (app.packages: all) é feita aqui
COPY app-config.yaml app-config.production.yaml ./
COPY packages ./packages
COPY plugins ./plugins
RUN yarn install --immutable
RUN yarn tsc && yarn build:backend

# 2) Dependências de produção (com ferramentas de compilação para módulos nativos)
FROM ${NODE_IMAGE} AS deps
RUN apt-get update && apt-get install -y --no-install-recommends python3 g++ make ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY .yarn ./.yarn
COPY .yarnrc.yml backstage.json yarn.lock package.json ./
COPY --from=build /src/packages/backend/dist/skeleton.tar.gz ./
RUN tar xzf skeleton.tar.gz && rm skeleton.tar.gz \
 && yarn workspaces focus --all --production && yarn cache clean

# 3) Imagem final: Node + mkdocs (TechDocs gerado localmente), usuário não-root
FROM ${NODE_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && python3 -m venv /opt/mkdocs \
 && /opt/mkdocs/bin/pip install --no-cache-dir mkdocs-techdocs-core==1.7.1
ENV PATH=/opt/mkdocs/bin:$PATH \
    NODE_ENV=production \
    NODE_OPTIONS=--no-node-snapshot
WORKDIR /app
RUN chown node:node /app
# Daqui em diante como "node" (o tar como root aplicaria a permissão do pacote ao /app)
USER node
COPY --from=deps --chown=node:node /app ./
COPY --from=build --chown=node:node /src/packages/backend/dist/bundle.tar.gz ./
RUN tar xzf bundle.tar.gz --no-same-owner && rm bundle.tar.gz
# Catálogo (com o TechDocs do System em catalog/docs), template do Scaffolder
COPY --chown=node:node app-config.yaml app-config.production.yaml ./
COPY --chown=node:node catalog ./catalog
COPY --chown=node:node templates ./templates
EXPOSE 7007
# O TechDocs reescreve o mkdocs.yml antes de gerar e a raiz é somente leitura no cluster:
# o catálogo é copiado para /tmp (emptyDir) na subida e lido de lá (app-config.production.yaml).
CMD ["sh", "-c", "cp -r /app/catalog /tmp/catalog && exec node packages/backend --config app-config.yaml --config app-config.production.yaml \"$@\"", "--"]
