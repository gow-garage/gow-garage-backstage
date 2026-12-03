// =============================================================================
// EXEMPLO — troquem pelo domínio do módulo (GOW-GARAGE.md). Pode apagar a pasta.
//
// Mostra o "kit básico":
//   1. endpoint sob /api (exige token — a plataforma cuida disso)
//   2. usuário logado (User.Identity.Name = login, claim "name" = nome)
//   3. consulta ao banco com Dapper (as tabelas JÁ EXISTEM — sem migrations)
//   4. log estruturado ({Propriedade} vira campo no Grafana/Loki)
//   5. chamada a outro módulo (OutrosModulos) tratando falha
//
// Exemplo tipado (Dapper converte preco_venda -> PrecoVenda sozinho):
//
//   public record Peca(int Id, string Codigo, string Nome, decimal PrecoVenda, int Quantidade);
//
//   app.MapGet("/api/pecas", async (NpgsqlDataSource db, string? busca) =>
//   {
//       await using var conexao = await db.OpenConnectionAsync();
//       var pecas = await conexao.QueryAsync<Peca>(
//           "select id, codigo, nome, preco_venda, quantidade from pecas " +
//           "where @busca is null or nome ilike '%' || @busca || '%' order by nome limit 50",
//           new { busca });                       // SEMPRE parâmetro (@busca), nunca concatenar
//       return Results.Ok(new { itens = pecas });
//   });
// =============================================================================
using System.Security.Claims;
using System.Text.Json;
using Api.Plataforma;
using Dapper;
using Npgsql;

namespace Api.Exemplo;

public record TabelaInfo(string Tabela, long Linhas);

public static class ExemploEndpoints
{
    public static void MapExemplo(this WebApplication app)
    {
        var exemplo = app.MapGroup("/api").WithTags("Exemplo");

        // GET /api/exemplo -> quem sou eu + tabelas do banco do módulo
        exemplo.MapGet("/exemplo", async (ClaimsPrincipal user, NpgsqlDataSource db, ILogger<Program> log) =>
        {
            await using var conexao = await db.OpenConnectionAsync();
            var nomes = await conexao.QueryAsync<string>(
                "select table_name from information_schema.tables " +
                "where table_schema = 'public' and table_type = 'BASE TABLE' order by table_name");

            var tabelas = new List<TabelaInfo>();
            foreach (var nome in nomes)
                tabelas.Add(new TabelaInfo(nome,
                    await conexao.ExecuteScalarAsync<long>($"select count(*) from \"{nome}\"")));

            log.LogInformation("Exemplo consultado por {Login}: {QtdTabelas} tabelas",
                user.Identity?.Name, tabelas.Count);

            return Results.Ok(new
            {
                modulo = app.Configuration["Modulo"] ?? "local",
                usuario = new
                {
                    login = user.Identity?.Name,               // claim "sub"
                    nome = user.FindFirst("name")?.Value,
                    papel = user.FindFirst("role")?.Value,      // admin | grupo | convidado
                },
                pod = Environment.MachineName,
                tabelas,
            });
        });

        // GET /api/exemplo/chamar/{modulo} -> chama o /api/exemplo de OUTRO módulo
        // repassando o token. Se ele estiver fora, responde 200 com "aviso".
        exemplo.MapGet("/exemplo/chamar/{modulo}", async (string modulo, OutrosModulos outros) =>
        {
            var r = await outros.GetAsync<JsonElement?>(modulo, "api/exemplo");
            return Results.Ok(new { modulo, ok = r.Ok, resposta = r.Dados, aviso = r.Aviso });
        });
    }
}
