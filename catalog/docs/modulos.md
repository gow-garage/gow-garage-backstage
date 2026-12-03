<!-- Cópia de 3-grupos/template-grupo/GOW-GARAGE.md (gerada por scripts/gerar-catalogo.py) — edite a origem. -->
# Gow Garage — o sistema da oficina

O hands-on constrói o **Gow Garage**, sistema de uma oficina mecânica dividido em
**4 módulos** (um por grupo) + o **portal** (login e menu, da plataforma). Cada módulo
tem **seu próprio banco**, **funciona sozinho** e valida o login do portal; as
integrações entre módulos são o desafio extra.

> Vocês são o **<grupo>**, módulo **<módulo>** (`<modulo>`) —
> https://garage.gowsolucoes.dev/<modulo>/

## O fluxo da oficina

```
Cliente chega ──► ORÇAMENTO ──aprovado──► Ordem de Serviço ──► FINANCEIRO (a receber)
                   │     ▲                                          │
       busca ──────┘     └────── busca                              └─ pendente / pago
         PEÇAS                 SERVIÇOS
 (preço, estoque, veículo)  (mão de obra, tempo)
```

## Os módulos

| Grupo | Módulo | Namespace | URL pública | Endereço interno | Banco | Dificuldade |
|---|---|---|---|---|---|---|
| grupo 1 | **Peças** | `pecas` | https://garage.gowsolucoes.dev/pecas/ | `http://gow-garage-pecas-api.pecas.svc` | com carga | ●●○ |
| grupo 2 | **Serviços** | `servicos` | https://garage.gowsolucoes.dev/servicos/ | `http://gow-garage-servicos-api.servicos.svc` | com carga | ●○○ |
| grupo 3 | **Orçamentos e OS** | `orcamentos` | https://garage.gowsolucoes.dev/orcamentos/ | `http://gow-garage-orcamentos-api.orcamentos.svc` | quase vazio | ●●● |
| grupo 4 | **Financeiro** | `financeiro` | https://garage.gowsolucoes.dev/financeiro/ | `http://gow-garage-financeiro-api.financeiro.svc` | quase vazio | ●●○ |

O **endereço interno** é o Service `gow-garage-<modulo>-api` do namespace do módulo (`gow-garage-<modulo>-api.<modulo>.svc`):
a chamada não sai do cluster e **não tem o prefixo** — use direto `/api/...`.
Detalhes em [INTEGRACAO.md](INTEGRACAO.md).

As **tabelas já existem** no banco de cada módulo (criadas pela plataforma; abaixo os
nomes reais em `snake_case`). O JSON da API usa **camelCase**
(`preco_venda` → `precoVenda`; o Dapper faz esse mapeamento sozinho).

---

### 1. Peças (`/pecas`) — grupo 1
Estoque de peças e em quais veículos cada peça serve.

**Tabelas**
- `veiculos(id, marca, modelo, ano_inicio, ano_fim, codigo_fipe)`
- `pecas(id, codigo unique, nome, categoria, marca, preco_custo, preco_venda, quantidade, estoque_minimo)`
- `aplicacoes(peca_id → pecas, veiculo_id → veiculos)` — a peça serve no veículo

| Endpoint | O que faz |
|---|---|
| `GET /api/pecas?busca=&categoria=&veiculoId=&pagina=1&tamanho=20` | listar (busca por nome/código; `veiculoId` = só as que servem nesse veículo) |
| `GET /api/pecas/{id}` | detalhar, com a lista de veículos compatíveis |
| `POST /api/pecas` · `PUT /api/pecas/{id}` | cadastrar / editar |
| `POST /api/pecas/{id}/baixa` `{ "quantidade": 2 }` | tira do estoque (**409** se não houver) |
| `GET /api/pecas/estoque-baixo` | `quantidade < estoque_minimo` |
| `GET /api/veiculos?busca=` | veículos (marca/modelo) para o filtro |

Tela: busca por veículo → lista de peças com destaque para estoque baixo + formulário.

### 2. Serviços (`/servicos`) — grupo 2
Catálogo de mão de obra.

**Tabela** `servicos(id, nome, descricao, categoria, tempo_estimado_min, valor, ativo default true)`

| Endpoint | O que faz |
|---|---|
| `GET /api/servicos?categoria=&busca=&todos=false&pagina=1&tamanho=20` | listar (só `ativo` por padrão) |
| `GET /api/servicos/{id}` | detalhar |
| `GET /api/servicos/categorias` | categorias existentes |
| `POST /api/servicos` · `PUT /api/servicos/{id}` | cadastrar / editar |
| `POST /api/servicos/{id}/desativar` | `ativo = false` (não aparece para orçamento) |

Tela: catálogo em cards por categoria + formulário.

### 3. Orçamentos e Ordens de Serviço (`/orcamentos`) — grupo 3
O coração da oficina: cliente, veículo e o orçamento que vira OS.

**Tabelas**
- `orcamentos(id, cliente_nome, cliente_telefone, placa, veiculo, status default 'rascunho', total default 0, criado_em, criado_por)`
- `orcamento_itens(id, orcamento_id → orcamentos on delete cascade, tipo 'peca'|'servico', ref_id, descricao, quantidade, valor_unitario)`

Status: `rascunho` → `aprovado` → `em_execucao` → `pronto` → `entregue` (ou `recusado`).
`criado_por` = usuário logado (`User.Identity.Name`).

| Endpoint | O que faz |
|---|---|
| `GET /api/orcamentos?status=&placa=&pagina=1&tamanho=20` | listar |
| `GET /api/orcamentos/{id}` | detalhar com itens |
| `POST /api/orcamentos` | abrir orçamento |
| `POST /api/orcamentos/{id}/itens` · `DELETE /api/orcamentos/{id}/itens/{itemId}` | incluir / remover item (recalcula `total`) |
| `POST /api/orcamentos/{id}/aprovar` | `rascunho` → `aprovado` (vira OS) |
| `POST /api/orcamentos/{id}/status` `{ "status": "pronto" }` | avança a OS (**409** se a transição não vale) |

Tela: quadro por status + tela do orçamento com itens e total.

### 4. Financeiro (`/financeiro`) — grupo 4
Contas a receber da oficina.

**Tabela** `recebimentos(id, orcamento_id, cliente, descricao, valor, vencimento, status default 'pendente', forma_pagamento, pago_em, criado_em)`

| Endpoint | O que faz |
|---|---|
| `GET /api/recebimentos?status=&mes=2026-12&pagina=1&tamanho=20` | listar |
| `GET /api/recebimentos/{id}` | detalhar |
| `POST /api/recebimentos` | lançar (manual ou vindo do orçamento) |
| `POST /api/recebimentos/{id}/pagar` `{ "formaPagamento": "pix" }` | dar baixa (`pago`, `pago_em = now()`; **409** se já pago) |
| `GET /api/resumo?mes=2026-12` | recebido, pendente e vencido no mês |

Tela: resumo do mês em cards + lista com botão "receber".

---

## Padrões de API (todos os módulos)

**JSON** em camelCase, datas ISO 8601, dinheiro `decimal` (C#) / `numeric(12,2)` (Postgres) — **nunca `double`**.

**Listas paginadas** (`pagina` começa em 1, `tamanho` padrão 20, máximo 100):

```json
{ "itens": [ { "id": 1, "codigo": "FLT-OLEO-0001", "nome": "Filtro de óleo", "precoVenda": 25.90 } ],
  "pagina": 1, "tamanho": 20, "total": 137 }
```

```sql
select ... from pecas where ... order by nome limit @tamanho offset (@pagina - 1) * @tamanho;
select count(*) from pecas where ...;
```

**Erros** no formato padrão `ProblemDetails` (`application/problem+json`) — é o que o
ASP.NET já devolve em `Results.Problem(...)` / `Results.NotFound()` e o que a
`api()` da lib de UI mostra na tela:

```json
{ "type": "https://tools.ietf.org/html/rfc9110#section-15.5.10", "title": "Estoque insuficiente",
  "status": 409, "detail": "Peça 12 tem 1 unidade; pedido de 2." }
```
```csharp
return Results.Problem(title: "Estoque insuficiente", detail: $"Peça {id} tem {qtd}...", statusCode: 409);
return Results.ValidationProblem(new Dictionary<string, string[]> { ["nome"] = ["obrigatório"] }); // 400
```

| Código | Quando |
|---|---|
| `200` | ok (GET, PUT, ações) |
| `201` | criado (`POST`) — `Results.Created($"/api/pecas/{id}", objeto)` |
| `204` | removido (`DELETE`) |
| `400` | validação (campo faltando/inválido) |
| `401` | sem token / token vencido (a plataforma responde sozinha) |
| `403` | logado mas sem permissão (ex.: `convidado` tentando gravar — opcional) |
| `404` | não existe |
| `409` | regra de negócio (estoque insuficiente, status inválido, já pago) |
| `500` | bug — aparece no Grafana como erro, com stack trace |

**Usuário logado** (claims do token do portal): `sub` = login (`User.Identity.Name`),
`name`, `role` (`admin` | `grupo` | `convidado`), `grupo`. Dica: o `convidado` (plateia)
pode ficar só com leitura — `.RequireAuthorization(p => p.RequireRole("admin", "grupo"))`.

## Regras para nenhum grupo travar o outro

1. **Cada módulo funciona sozinho**, com os dados do próprio banco.
2. **O orçamento copia** descrição e preço do item no momento em que ele é incluído
   (`ref_id` só guarda a referência). Se peças estiver fora, dá para digitar o item.
3. **O Financeiro aceita lançamento manual**; a integração com orçamentos é extra.
4. **Toda chamada a outro módulo** tem timeout curto e trata a falha ([INTEGRACAO.md](INTEGRACAO.md)).

## Integrações (desafio extra)

| Quem chama | Quando | Chamada |
|---|---|---|
| Orçamentos → Peças | buscar peça (do veículo) | `GET http://gow-garage-pecas-api.pecas.svc/api/pecas?busca=...&veiculoId=...` |
| Orçamentos → Serviços | buscar serviço | `GET http://gow-garage-servicos-api.servicos.svc/api/servicos?busca=...` |
| Orçamentos → Peças | ao **aprovar** | `POST http://gow-garage-pecas-api.pecas.svc/api/pecas/{refId}/baixa` |
| Orçamentos → Financeiro | ao **aprovar** | `POST http://gow-garage-financeiro-api.financeiro.svc/api/recebimentos` |

## Outros extras (para quem terminar antes)
- **Peças:** histórico de movimentação do estoque; alerta de estoque baixo.
- **Serviços:** mecânicos e agenda (qual mecânico faz qual OS).
- **Orçamentos:** visualização para o cliente aprovar pelo celular.
- **Financeiro:** contas a pagar (fornecedores de peças) e fluxo de caixa.
