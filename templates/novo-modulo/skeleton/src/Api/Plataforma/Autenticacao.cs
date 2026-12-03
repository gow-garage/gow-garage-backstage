// PLATAFORMA — validação do JWT emitido pelo portal (contrato §5).
using System.Security.Cryptography;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Microsoft.IdentityModel.Tokens;

namespace Api.Plataforma;

internal static class Autenticacao
{
    public static void AdicionarAutenticacao(this WebApplicationBuilder builder)
    {
        var config = builder.Configuration;
        var rsa = RSA.Create();
        rsa.ImportFromPem(ChavePublicaPem(builder));

        builder.Services
            .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
            .AddJwtBearer(o =>
            {
                // Mantém os nomes dos claims do token (sub, name, role, grupo)
                o.MapInboundClaims = false;
                o.TokenValidationParameters = new TokenValidationParameters
                {
                    ValidIssuer = config["Jwt:Issuer"] ?? "gow-garage",
                    ValidAudience = config["Jwt:Audience"] ?? "gow-garage-api",
                    IssuerSigningKey = new RsaSecurityKey(rsa),
                    ValidAlgorithms = [SecurityAlgorithms.RsaSha256],
                    NameClaimType = "sub",     // User.Identity.Name = login (ex.: grupo1)
                    RoleClaimType = "role",    // admin | grupo | convidado
                    ClockSkew = TimeSpan.FromMinutes(1),
                };
                o.Events = new JwtBearerEvents
                {
                    // Token inválido/expirado: 1 linha Warning no log (ajuda a entender o 401)
                    OnAuthenticationFailed = ctx =>
                    {
                        ctx.HttpContext.RequestServices.GetRequiredService<ILoggerFactory>()
                            .CreateLogger("Api.Plataforma.Autenticacao")
                            .LogWarning("Token rejeitado: {Motivo}", ctx.Exception.Message.Split('\n')[0]);
                        return Task.CompletedTask;
                    },
                };
            });

        // Tudo exige usuário logado, EXCETO o que estiver marcado com AllowAnonymous
        // (/healthz, /metrics, /openapi, front). Swagger UI e arquivos do front são
        // servidos antes da autorização. Para liberar um endpoint seu: .AllowAnonymous()
        builder.Services.AddAuthorizationBuilder()
            .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());
    }

    private static string ChavePublicaPem(WebApplicationBuilder builder)
    {
        // Cluster: ConfigMap "plataforma" -> env Jwt__PublicKeyPem (chave do portal)
        var pem = builder.Configuration["Jwt:PublicKeyPem"];
        if (!string.IsNullOrWhiteSpace(pem))
            return pem.Replace("\\n", "\n");

        // Só em Development: chave pública de DEV do repositório (dev-keys/).
        // Tokens de dev: scripts/gerar-token-dev.sh. NUNCA vale no cluster.
        var arquivo = builder.Configuration["Jwt:PublicKeyFile"];
        if (builder.Environment.IsDevelopment() && !string.IsNullOrWhiteSpace(arquivo))
        {
            var caminho = Path.GetFullPath(arquivo, builder.Environment.ContentRootPath);
            if (File.Exists(caminho))
                return File.ReadAllText(caminho);
            throw new InvalidOperationException($"Chave pública de DEV não encontrada em {caminho}.");
        }

        throw new InvalidOperationException(
            "Jwt__PublicKeyPem não configurada. No cluster ela vem do ConfigMap 'plataforma' " +
            "(envFrom no Deployment — ver exemplos/deployment.yaml).");
    }
}
