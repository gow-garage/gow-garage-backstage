# =============================================================================
# UMA imagem com front (Vite) + API (.NET 10). Porta 8080, usuário não-root.
#   frontend/  -> build do Vite -> wwwroot/ da API
#   src/Api/   -> dotnet publish
# Build local (sem push):  docker build -t ${{ values.repo }}:local .
# =============================================================================

# 1) Front — git é necessário para instalar a gow-garage-ui direto do GitHub
FROM node:22-alpine AS front
RUN apk add --no-cache git
WORKDIR /front
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY frontend/ ./
RUN npm run build

# 2) API
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS api
WORKDIR /src
COPY src/Api/Api.csproj Api/
RUN dotnet restore Api/Api.csproj
COPY src/ ./
RUN dotnet publish Api/Api.csproj -c Release -o /app --no-restore

# 3) Runtime (imagem aspnet, usuário "app" sem privilégios)
FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=api /app ./
COPY --from=front /front/dist ./wwwroot
ENV ASPNETCORE_HTTP_PORTS=8080 \
    ASPNETCORE_ENVIRONMENT=Production
EXPOSE 8080
USER $APP_UID
ENTRYPOINT ["dotnet", "Api.dll"]
