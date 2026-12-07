# Coleção do Postman para integradores

Material de referência executável da API de interoperabilidade (`/api/interop/v1/`), gerado do
[contrato](../openapi/interop-v1.json). O uso de cada rota está no [guia do integrador](../publico/README.md).

| Arquivo | Conteúdo |
|---|---|
| `interop-v1.postman_collection.json` | Coleção (Postman Collection v2.1). Gerada; não editar à mão. |
| `ambiente-modelo.postman_environment.json` | Ambiente com todas as variáveis vazias. Gerado. |
| `ambiente-kit-mock.postman_environment.json` | Ambiente do mock do [kit do integrador](../kit/README.md), com valores fictícios. Gerado. |
| `scripts/token.js` | Pré-requisição da coleção: token do Keycloak por `client_credentials`. |
| `scripts/idempotencia.js` | Pré-requisição dos comandos: `Idempotency-Key` por intenção. |

## Usar

1. Importe a coleção e o ambiente modelo no Postman.
2. Duplique o ambiente modelo para a instância e preencha:
   - `base_url`: endereço da API até `/api/interop/v1`, sem barra final;
   - `keycloak_url`: endereço público do Keycloak, sem `/realms/...`;
   - `realm`: realm dos clients de terceiros. `{{keycloak_url}}/realms/{{realm}}` é o emissor do
     token, informado pela coordenação;
   - `client_id` e `client_secret`: entregues na emissão da credencial (o segredo aparece uma vez só).
3. Rode `Início > GET /eu`. O script da coleção obtém o token e o renova 30 s antes de vencer; a
   resposta mostra a integração, o estabelecimento, a credencial e os escopos concedidos.

Sem credencial, use o ambiente `ambiente-kit-mock` com o mock do [kit do integrador](../kit/README.md):
ele aponta para `localhost` e traz a credencial, o operador e o encaminhamento fictícios dos exemplos. O
mock responde com os exemplos do contrato; para ver um erro, acrescente `Prefer: code=<status>` ou
`Prefer: code=<status>, example=<nome>` na requisição.

`client_secret` e `access_token` são do tipo `secret` no ambiente. Não exporte o ambiente
preenchido nem o versione: endereços e segredos da instância ficam fora do controle de versão.

Para rodar no Newman, exporte o ambiente da instância para um arquivo fora do repositório:

```bash
newman run interop-v1.postman_collection.json -e <ambiente-da-instancia>.json
```

## Pastas

Cada pasta, menos `Início`, é um escopo ([escopos por rota](../publico/acesso.md#escopos)):

| Pasta | Rotas |
|---|---|
| `Início` | `GET /eu`, `GET /webhooks/chaves` e os exemplos dos erros comuns (401, 429, 500, 503) |
| `encaminhamentos:ler` | `GET /encaminhamentos` (primeira página e próxima página) e `GET /encaminhamentos/{codigo}` sem dado clínico |
| `encaminhamentos:ler_clinico` | `GET /encaminhamentos/{codigo}` com CID, comorbidades e justificativa |
| `agendamentos:informar` | `PUT /encaminhamentos/{codigo}/agendamento` (agendar e remarcar) |
| `agendamentos:situacao` | `POST /encaminhamentos/{codigo}/falta` |
| `agendamentos:concluir` | `POST /encaminhamentos/{codigo}/atendimento` |
| `webhooks:confirmar` | `POST /webhooks/confirmacao` (prova de posse do endpoint de webhook) |

A primeira página grava `proximo_cursor`, o primeiro `codigo_encaminhamento` e os filtros ativos
(`filtros_listagem`) no ambiente. Ative os filtros só na primeira página: a "próxima página" usa o
cursor, reaplica os mesmos filtros e, no Runner ou no Newman, se repete até a última página; o detalhe usa o
`codigo_encaminhamento`, que os comandos de `agendamentos:*` também usam.

Os comandos exigem a `Idempotency-Key`, gerada pelo script a cada envio (`reutilizar_idempotency_key` =
`sim` repete a última), e o CPF e o papel de quem operou o sistema do prestador. Preencha
`cpf_operador` no ambiente com o CPF de uma pessoa com vínculo ativo no estabelecimento da integração e
a permissão da ação, e `papel_operador` com o papel desse vínculo (`profissional_saude` ou
`auxiliar_administrativo`). Cada comando traz exemplos nomeados dos erros mais comuns (operador sem vínculo ou sem
permissão, trava em disputa, chave reusada com outro corpo e a recusa de regra da rota).

## Erros

Todas as respostas de erro são `application/problem+json`. O 401 é o mesmo para token ausente,
expirado, de audiência ou `azp` errados e para credencial ou integração não vigente: confira a
credencial com quem administra a integração. 429 e 503 trazem `Retry-After`.
