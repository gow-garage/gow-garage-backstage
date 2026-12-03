// PLATAFORMA — ajustes no documento OpenAPI (/openapi/v1.json):
//  - botão "Authorize" no Swagger (Bearer JWT);
//  - "servers" com o prefixo do módulo (/${{ values.modulo }}) para o "Try it out" funcionar atrás do Traefik.
using Microsoft.AspNetCore.OpenApi;
using Microsoft.OpenApi;

namespace Api.Plataforma;

internal sealed class DocumentoOpenApi(IHttpContextAccessor contexto) : IOpenApiDocumentTransformer
{
    public Task TransformAsync(OpenApiDocument doc, OpenApiDocumentTransformerContext ctx, CancellationToken ct)
    {
        doc.Components ??= new OpenApiComponents();
        doc.Components.SecuritySchemes ??= new Dictionary<string, IOpenApiSecurityScheme>();
        doc.Components.SecuritySchemes["Bearer"] = new OpenApiSecurityScheme
        {
            Type = SecuritySchemeType.Http,
            Scheme = "bearer",
            BearerFormat = "JWT",
            Description = "Token do portal (ou de dev: scripts/gerar-token-dev.sh)",
        };
        doc.Security ??= [];
        doc.Security.Add(new OpenApiSecurityRequirement { [new OpenApiSecuritySchemeReference("Bearer", doc)] = [] });

        var prefixo = contexto.HttpContext?.Request.PathBase.Value;
        doc.Servers = [new OpenApiServer { Url = string.IsNullOrEmpty(prefixo) ? "/" : prefixo }];
        return Task.CompletedTask;
    }
}
