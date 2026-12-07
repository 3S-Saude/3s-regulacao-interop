# Acesso: token, escopos, limites e erros

## Token

A API aceita o token de acesso do Keycloak da instância, obtido por `client_credentials` com o `client_id` e o
`client_secret` da credencial:

```http
POST <keycloak>/realms/<realm>/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=<client_id>&client_secret=<client_secret>
```

A resposta traz `access_token`, `expires_in` (em segundos) e `token_type`.

- Envie o token em `Authorization: Bearer <token>` em toda chamada.
- Guarde o token e peça outro um pouco antes de vencer, pelo `expires_in`. Não peça um token por chamada.
- Trate o token como opaco: não leia nem valide o conteúdo.
- `GET /eu` devolve a integração, o estabelecimento, a credencial e os escopos concedidos. Use essa rota para
  conferir a credencial.

Toda recusa de autenticação é o mesmo 401: token ausente ou vencido, credencial inativada ou vencida, integração
suspensa ou revogada. Diante de um 401, peça um token novo uma vez. Se continuar, a credencial não está vigente:
fale com a coordenação, sem repetir a chamada em laço.

## Escopos

Cada rota exige um escopo, publicado no contrato na extensão `x-escopo` da operação. A integração recebe só os
escopos combinados com a coordenação. Sem o escopo da rota, a resposta é 403, com o nome do escopo no `detail`.

| Rota | Escopo exigido |
|---|---|
| `GET /eu` | nenhum |
| `GET /encaminhamentos` | `encaminhamentos:ler` |
| `GET /encaminhamentos/{codigo}` | `encaminhamentos:ler` |
| `PUT /encaminhamentos/{codigo}/agendamento` | `agendamentos:informar` |
| `POST /encaminhamentos/{codigo}/falta` | `agendamentos:situacao` |
| `POST /encaminhamentos/{codigo}/atendimento` | `agendamentos:concluir` |
| `POST /webhooks/confirmacao` | `webhooks:confirmar` |
| `GET /webhooks/chaves` | nenhum |

`encaminhamentos:ler_clinico` é opcional e nenhuma rota o exige. Com ele, o detalhe do encaminhamento traz também
`clinico`: o CID principal, as comorbidades e a justificativa clínica. Ele não dispensa `encaminhamentos:ler`. O
contrato o publica em `x-escopos-opcionais` do detalhe, com o exemplo da resposta com o escopo. Peça só os escopos
que o seu sistema usa.

Para receber webhooks, a integração precisa de `encaminhamentos:ler`, porque o evento só avisa e o detalhe vem da
leitura, e de `webhooks:confirmar`, para a prova de posse do endpoint.

## Limites

| Limite | Valor padrão | Resposta |
|---|---|---|
| Requisições por IP de origem | 300 a cada 60 s | 429 com `Retry-After` |
| Requisições por integração | 120 a cada 60 s | 429 com `Retry-After` |
| Tamanho do corpo da requisição | 64 KiB | 413 |

- Todas as rotas contam no limite da integração, inclusive a listagem e o detalhe. As credenciais de uma mesma
  integração dividem o contador.
- Diante de 429, espere os segundos de `Retry-After` antes de tentar de novo.
- 503 com `Retry-After` é indisponibilidade temporária. Espere o tempo indicado e tente de novo.
- A coordenação informa se a sua instância usa outros valores. O tempo da carga inicial depende do limite da
  integração (veja [volume](encaminhamentos.md#volume)).

## Erros

Todos os erros saem em `application/problem+json`:

```json
{"type": "about:blank", "title": "Entrada inválida", "status": 422, "detail": "O corpo ou os parâmetros não atendem ao contrato.", "erros": [{"campo": "dados.operador.cpf", "mensagem": "..."}]}
```

`detail` é texto escrito para o integrador; registre-o no seu log, mas decida pelo `status` e, no 422, pelos
`erros` (`campo` e `mensagem`). O contrato traz exemplos nomeados dos erros de cada rota.

| Status | Quando | O que fazer |
|---|---|---|
| 400 | Comando sem `Idempotency-Key` | Envie o cabeçalho ([idempotência](comandos.md#idempotência)) |
| 401 | Token ou credencial não aceitos | Peça um token novo uma vez; se continuar, fale com a coordenação |
| 403 | Integração sem o escopo da rota, ou operador sem a permissão da ação | Confira os escopos em `GET /eu` ou a permissão da pessoa |
| 404 | Encaminhamento inexistente ou de outro estabelecimento (a mesma resposta) | Não repita; confira o código |
| 409 | Trava em disputa, chave de idempotência reusada ou endpoint de webhook suspenso ou desativado | Veja [conflitos](comandos.md#erros-de-domínio-e-conflitos) |
| 413 | Corpo acima de 64 KiB | Reduza o corpo |
| 422 | Corpo ou parâmetro fora do contrato, ou regra de domínio recusada | Corrija conforme `detail` e `erros`; não repita igual |
| 429 | Limite de requisições | Espere o `Retry-After` |
| 500 | Erro interno | Tente mais tarde; se persistir, informe à coordenação a rota e o horário |
| 503 | Indisponibilidade temporária | Espere o `Retry-After` |
