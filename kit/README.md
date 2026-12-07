# Kit do integrador: desenvolver sem credencial

Com este kit, quem vai integrar com a API de interoperabilidade (`/api/interop/v1`) desenvolve e testa a
integração antes de receber a credencial. A credencial de verdade é criada pela coordenação para cada
estabelecimento. O kit roda tudo no seu computador, sobre o mesmo contrato da API, sem dado real.

O código que você escrever contra o kit é o mesmo que vai usar com a credencial real. Na troca, mudam só
endereços e credenciais (veja [Ao receber a credencial](#ao-receber-a-credencial)). O fluxo de consumo, os limites,
os comandos e as regras de entrega dos webhooks estão no [guia do integrador](../publico/README.md).

## O que o kit cobre

| Etapa | No kit | Fica para o ambiente real |
|---|---|---|
| Token | Mock do endpoint de token do Keycloak: mesmo caminho, mesmos parâmetros, mesma resposta | Validação da credencial (segredo, client desabilitado) |
| Chamadas à API | Mock de todas as rotas, com os exemplos do contrato e a exigência do `Authorization: Bearer` | Conteúdo do token (audiência, credencial revogada), escopos, limites e dados reais |
| Erros | Todos os erros do contrato em `application/problem+json`, escolhidos por cabeçalho | Quando cada erro acontece de verdade |
| Comandos | Corpo e cabeçalhos validados pelo contrato | Efeito no encaminhamento e idempotência real |
| Webhooks | Vetores de teste da assinatura, verificação de referência e script que envia webhooks assinados ao seu receptor | Entrega real, nova tentativa e ordem |

O mock não guarda estado. Ele responde com os exemplos do contrato, então agendar e depois ler o encaminhamento
não mostra o agendamento novo.

## Pré-requisitos

- Docker com Compose, para o mock.
- Python 3.10 ou mais novo, com `pip install cryptography`, para os scripts de webhook. Eles servem de
  referência: o seu receptor pode ser em qualquer linguagem.

## 1. Subir o mock

Nesta pasta:

```bash
docker compose up
```

| Serviço | Endereço |
|---|---|
| API | `http://localhost:4010/api/interop/v1` |
| Token | `http://localhost:4011/realms/interop/protocol/openid-connect/token` |

## 2. Obter o token

A mesma chamada que você fará ao Keycloak da instância, por `client_credentials`:

```bash
curl -s -X POST http://localhost:4011/realms/interop/protocol/openid-connect/token \
  -d grant_type=client_credentials -d client_id=kit-integrador -d client_secret=segredo-ficticio-do-kit
```

A resposta traz `access_token`, `expires_in` (em segundos) e `token_type`. Guarde o token e peça outro um pouco
antes de vencer, pelo `expires_in`. Trate o token como opaco: não leia nem valide o conteúdo. O do mock é
fictício e sempre o mesmo, e qualquer `client_id` e `client_secret` são aceitos.

Para ver a recusa da credencial, peça o erro ao mock:

```bash
curl -s -X POST http://localhost:4011/realms/interop/protocol/openid-connect/token \
  -H 'Prefer: code=401' -d grant_type=client_credentials -d client_id=x -d client_secret=y
```

Recusa no token é credencial inválida, inativada ou vencida. Não repita em laço: fale com quem administra a
integração.

## 3. Chamar a API

```bash
TOKEN=$(curl -s -X POST http://localhost:4011/realms/interop/protocol/openid-connect/token \
  -d grant_type=client_credentials -d client_id=kit-integrador -d client_secret=segredo-ficticio-do-kit \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -s http://localhost:4010/api/interop/v1/eu -H "Authorization: Bearer $TOKEN"
curl -s http://localhost:4010/api/interop/v1/encaminhamentos -H "Authorization: Bearer $TOKEN"
```

Sem o cabeçalho `Authorization`, o mock responde 401, como a API.

Os comandos exigem `Idempotency-Key` (uma chave por intenção, repetida só na nova tentativa da mesma
submissão) e o operador, a pessoa que operou o seu sistema:

```bash
curl -s -X PUT http://localhost:4010/api/interop/v1/encaminhamentos/3f2b8c1e-5d4a-4b6f-9a0e-1c2d3e4f5a6b/agendamento \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: $(python3 -c 'import uuid; print(uuid.uuid4())')" \
  -d '{"horario": "2026-12-15T09:30:00-03:00", "operador": {"cpf": "00000000191", "papel": "auxiliar_administrativo"}}'
```

Datas e horas vão em ISO 8601 com o fuso (`-03:00`, por exemplo).

### Escolher o erro

O mock devolve o primeiro sucesso do contrato. Para testar o tratamento de erro, use o cabeçalho `Prefer`:

| Cabeçalho | Resposta |
|---|---|
| `Prefer: code=404` | O erro do status, com o corpo do contrato (o primeiro exemplo, quando o status tem vários) |
| `Prefer: code=409, example=trava-em-disputa-reenviar-com-a-mesma-chave` | Um exemplo nomeado do status |

Os nomes dos exemplos estão no contrato (`../openapi/interop-v1.json`), em `responses.<status>.content`, e na
coleção do Postman, como respostas salvas de cada requisição. O que o seu código precisa tratar:

| Status | O que fazer |
|---|---|
| 401 | Peça um token novo uma vez. Se continuar, a credencial não está vigente. |
| 403 | A integração não tem o escopo da rota, ou o operador não tem a permissão da ação. |
| 404 | O encaminhamento não existe ou é de outro estabelecimento. |
| 409 | Trava em disputa: reenvie com a mesma `Idempotency-Key` depois do `Retry-After`. Mesma chave com outro corpo: gere uma chave nova para a nova intenção. |
| 422 | O corpo ou a regra da ação foi recusado; o `detail` e os `erros` dizem o motivo. |
| 429 e 503 | Aguarde o `Retry-After` e tente de novo. |

Requisição fora do contrato (corpo, parâmetro ou cabeçalho obrigatório ausente ou com tipo errado) recebe do
mock 422 com o exemplo `corpo-ou-parametros-fora-do-contrato`, e o cabeçalho `sl-violations`, que só o mock
envia, diz o que foi recusado. Onde o mock difere da API real:

- o 422 da API real traz em `erros` o campo e o motivo;
- na API real, a falta de `Idempotency-Key` responde 400;
- o 409 de trava em disputa da API real traz `Retry-After`; o do mock vem sem esse cabeçalho.

## 4. Postman

Importe a coleção `../postman/interop-v1.postman_collection.json` e o ambiente
`../postman/ambiente-kit-mock.postman_environment.json`. O ambiente aponta para o mock e já traz a credencial
fictícia, o operador e o encaminhamento dos exemplos. O script da coleção obtém e renova o token como faria
com o Keycloak da instância.

## 5. Webhooks

A API avisa o seu sistema por webhook: `encaminhamento.criado`, `encaminhamento.agendamento_alterado` e
`encaminhamento.cancelado`. O evento só avisa; o detalhe vem de `GET /encaminhamentos/{codigo}`. As mensagens
são assinadas com Ed25519, no formato do Standard Webhooks (variante assimétrica `v1a`).

### Verificar a assinatura

`webhooks/verificar.py` é a verificação de referência. Confira os vetores de teste:

```bash
cd webhooks
python verificar.py
```

`webhooks/vetores.json` traz a chave de teste, mensagens válidas de cada tipo e casos que precisam ser
recusados: corpo alterado, chave de fora, `webhook-id` trocado e timestamp fora da tolerância. Rode o seu
verificador com os mesmos casos. Use o relógio em `agora` e verifique os bytes do corpo exatamente como
chegaram, sem reformatar o JSON.

A chave de teste é a do teste 1 do RFC 8032, pública por definição. `GET /webhooks/chaves` no mock devolve
justamente essa chave. Com isso, o seu receptor busca as chaves pela API, como fará em produção, e verifica
as mensagens do script de disparo sem mudança no código. A plataforma nunca assina com essa chave nem a
publica em `GET /webhooks/chaves` de uma instância real.

### Receber webhooks

Suba o seu receptor e envie mensagens assinadas para ele:

```bash
python disparar.py --url http://localhost:8080/webhooks --tipo encaminhamento.criado
python disparar.py --url http://localhost:8080/webhooks --tipo encaminhamento.cancelado --ordem 3
python disparar.py --url http://localhost:8080/webhooks --tipo encaminhamento.criado --id 5e0c1a2b-3c4d-4e5f-8a6b-7c8d9e0f1a21
python disparar.py --url http://localhost:8080/webhooks --tipo encaminhamento.criado --assinatura-invalida
```

O que o seu receptor precisa fazer:

1. Verificar a assinatura antes de qualquer outra coisa. Guarde as chaves de `GET /webhooks/chaves` e,
   quando nenhuma conferir, busque-as de novo antes de recusar: na rotação, a chave nova aparece lá antes
   de assinar sozinha, e uma chave comprometida sai na hora, sem período de convivência. Recuse a mensagem
   que não confere nem com as chaves atualizadas.
2. Guardar o evento e responder 2xx em até 10 segundos. Processe depois, fora da requisição.
3. Descartar a repetição pelo `webhook-id` e responder 2xx a ela: a mesma mensagem pode chegar mais de uma
   vez, e recusar a repetida segura as mensagens seguintes do mesmo encaminhamento.
4. Ignorar um evento com `ordem` menor que a já processada para o mesmo encaminhamento.
5. Reler o encaminhamento por `GET /encaminhamentos/{codigo}` para saber a situação atual.

Só 2xx conta como recebido. O que a plataforma faz com cada resposta:

| Resposta do seu receptor | O que acontece |
|---|---|
| 2xx em até 10 s | Entregue. |
| Falha de rede, prazo esgotado, TLS, 408, 429 ou 5xx | O receptor está indisponível: nada sai para o endpoint até a próxima tentativa, com recuo de 30 s até 1 h. Um `Retry-After` em segundos maior que o recuo é respeitado, até 1 h. |
| Outro status (4xx, 3xx, inclusive redirecionamento) | Recusa da mensagem: ela volta com recuo, e as seguintes do mesmo encaminhamento esperam por ela. As dos outros encaminhamentos seguem. |

- Para pedir uma pausa, por exemplo numa manutenção, responda 503 com `Retry-After` em segundos.
- Uma mensagem sem 2xx expira 7 dias depois de criada e libera as seguintes do mesmo encaminhamento.
- Cinco falhas seguidas, contando a primeira recusa de mensagens diferentes, também param o envio ao
  endpoint. Se depois disso ele passar 72 horas sem nenhuma entrega com sucesso, é suspenso: os eventos
  esperam, e a coordenação o reativa depois de combinar a correção com você.
- Por isso, não recuse uma mensagem válida que o seu sistema ainda não consegue processar: guarde-a,
  responda 2xx e trate depois.

### Prova de posse do endpoint

Antes de receber eventos, o endpoint cadastrado pela coordenação recebe uma mensagem `webhook.verificacao` com
um desafio. O seu sistema confirma com `POST /webhooks/confirmacao`. Para simular:

```bash
python disparar.py --url http://localhost:8080/webhooks --tipo webhook.verificacao
curl -s -X POST http://localhost:4010/api/interop/v1/webhooks/confirmacao \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"endpoint": "6f1c2b0e-4d1a-4a77-9a55-0b8f2c3d4e5f", "desafio": "q3Vt0kE2m8YbJ5wR1sXcN7aP4dLzF6hGuTiOyB9eKvA"}'
```

Na confirmação, use o `endpoint.codigo` e o `desafio` que chegaram na mensagem.

## Ao receber a credencial

| O quê | Kit | Ambiente real |
|---|---|---|
| Endereço da API | `http://localhost:4010/api/interop/v1` | O da instância, entregue pela coordenação |
| Keycloak e realm | `http://localhost:4011`, `interop` | Os da instância |
| `client_id` e `client_secret` | Fictícios | Os da credencial. O segredo aparece uma vez só. |
| Chaves dos webhooks | A de teste, em `GET /webhooks/chaves` do mock | As de `GET /webhooks/chaves` da instância |
| Endpoint de webhook | Qualquer endereço local | HTTPS público na porta 443, em IPv4, cadastrado pela coordenação |
| Operador | O CPF fictício do exemplo | O CPF de quem operou o seu sistema, com vínculo ativo no estabelecimento |

Nenhuma chave de teste pode ficar configurada no receptor de produção: confie só nas chaves que a instância
publica. A lista do que conferir antes da produção está na
[passagem para a credencial real](../publico/credencial-real.md).

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `docker-compose.yml` | Mock da API e do token (Prism) |
| `token/token-keycloak.json` | Contrato do endpoint de token simulado. Gerado. |
| `webhooks/vetores.json` | Vetores de teste da assinatura. Gerado. |
| `webhooks/verificar.py` | Verificação de referência |
| `webhooks/disparar.py` | Envia webhooks assinados ao seu receptor |
| `../openapi/interop-v1.json` | Contrato da API |
| `../postman/` | Coleção e ambientes do Postman |
| `../publico/` | Guia do integrador |
