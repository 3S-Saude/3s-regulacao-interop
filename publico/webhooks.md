# Webhooks

A plataforma avisa o seu sistema, por um POST assinado no seu endpoint HTTPS, a cada mudança num encaminhamento feito
ao estabelecimento da integração. O aviso só diz o que mudou e em qual encaminhamento: o detalhe vem de
`GET /encaminhamentos/{codigo}`, com o seu token.

```mermaid
sequenceDiagram
    participant P as Plataforma
    participant R as Seu receptor
    participant S as Seu sistema
    P->>R: POST assinado (webhook-id, webhook-timestamp, webhook-signature)
    R->>R: verifica a assinatura e guarda o evento
    R-->>P: 2xx em até 10 s
    S->>P: GET /encaminhamentos/{codigo}
    P-->>S: detalhe atual
```

## Endpoint

A coordenação cadastra o endpoint a seu pedido; a API não tem rota para cadastrar endereço. Informe:

- o endereço: `https://`, na porta 443, com nome de host público que resolva para IPv4 público, sem IP literal,
  usuário, senha ou fragmento, e até 500 caracteres. Nomes internos (`localhost`, `.local`, `.internal` e
  semelhantes) e endereços privados são recusados. O certificado precisa ser válido para o nome e emitido por
  autoridade reconhecida (TLS 1.2 ou mais);
- os tipos de evento que o endpoint assina: um ou mais de `encaminhamento.criado`,
  `encaminhamento.agendamento_alterado` e `encaminhamento.cancelado`.

Cada integração tem até dois endpoints, com endereços diferentes. A entrega não segue redirecionamento: uma resposta
`3xx` conta como recusa.

| Situação do endpoint | Recebe eventos | Sai dela por |
|---|---|---|
| `aguardando_confirmacao` | Não | Prova de posse confirmada pela integração (`ativo`) |
| `ativo` | Sim | 72 h sem nenhuma entrega com sucesso (`suspenso`) ou desativação pela coordenação |
| `suspenso` | Não. Os eventos continuam gerando entregas, que esperam a reativação | Reativação pela coordenação (`ativo`) |
| `desativado` | Não. As entregas pendentes são canceladas | Estado final |

O endpoint só recebe com a integração ativa e com `encaminhamentos:ler`.

## Prova de posse

O endpoint novo recebe, assinada como qualquer webhook, uma mensagem `webhook.verificacao` com um desafio:

```json
{"id": "6f1c2b9e-0d3a-4c8e-9f6b-2a7d5e4c3b1a", "tipo": "webhook.verificacao", "ocorrido_em": "2026-12-04T10:00:00-03:00", "endpoint": {"codigo": "3b6f1f52-8d6e-4b8b-9d8e-1a2b3c4d5e6f"}, "desafio": "q8Yd7S2v0kVqN1x3h5TzP9wR4mB6cE2uL0aJ8fG1sKo"}
```

Verifique a assinatura e devolva o desafio com uma credencial da mesma integração e o escopo `webhooks:confirmar`:

```http
POST /api/interop/v1/webhooks/confirmacao
Authorization: Bearer <token>
Content-Type: application/json

{"endpoint": "3b6f1f52-8d6e-4b8b-9d8e-1a2b3c4d5e6f", "desafio": "q8Yd7S2v0kVqN1x3h5TzP9wR4mB6cE2uL0aJ8fG1sKo"}
```

- O desafio vale 24 horas e é de uso único. Vencido ou diferente: 422; peça à coordenação o reenvio do desafio.
- Endpoint de outra integração: 404. Endpoint suspenso ou desativado: 409.
- Confirmar de novo um endpoint já ativo devolve o mesmo resultado; a rota dispensa `Idempotency-Key`.
- Responda 2xx à mensagem de verificação, como a qualquer webhook.

## Mensagens

Formato do [Standard Webhooks](https://www.standardwebhooks.com), na variante assimétrica (`v1a`, Ed25519):

| Cabeçalho | Conteúdo |
|---|---|
| `webhook-id` | `id` do evento. Repete nas novas tentativas: é a chave para descartar a repetição |
| `webhook-timestamp` | Instante do envio, em segundos desde 1970-01-01 (UTC). Muda a cada tentativa |
| `webhook-signature` | `v1a,<assinatura em base64>`, uma por chave vigente, separadas por espaço |
| `Content-Type` | `application/json` (UTF-8, JSON compacto) |
| `User-Agent` | `RegulacaoSUS-Webhooks/1` |

O corpo é o evento, sem dado de paciente:

```json
{"id":"0b7f0a52-6c1e-4f4e-9d0b-0f0f5f1e2a77","tipo":"encaminhamento.agendamento_alterado","ocorrido_em":"2026-12-03T10:15:00-03:00","recurso":{"tipo":"encaminhamento","codigo":"5f0e8b9a-3c2d-4e1f-9a8b-7c6d5e4f3a2b"},"ordem":3,"causa":{"id":"remarcado","nome":"Remarcado"}}
```

| Campo | Significado |
|---|---|
| `id` | Identificador único do evento, o mesmo do `webhook-id` |
| `tipo` | `encaminhamento.criado`, `encaminhamento.agendamento_alterado` ou `encaminhamento.cancelado` |
| `ocorrido_em` | Instante em que a mudança foi gravada |
| `recurso.codigo` | Código do encaminhamento, o mesmo da leitura |
| `ordem` | Posição do evento na história do encaminhamento, a partir de 1. Ordena o que chegar fora de ordem |
| `causa` | Por que o evento aconteceu, em `{id, nome}` |

As causas do `encaminhamento.agendamento_alterado` são `agendado`, `remarcado`, `agendamento_cancelado`,
`falta_registrada`, `atendimento_registrado`, `agendamento_expirado`, `descentralizacao_inativada` e `reconciliacao`.
A do `encaminhamento.cancelado` é o motivo do encerramento, o mesmo que o detalhe devolve. A lista completa está no
contrato (`CausaEventoIntegracao`), e os dois formatos de mensagem, na seção `webhooks` do contrato.

A causa `reconciliacao` é um evento corretivo: a plataforma confere todo dia a situação de cada encaminhamento com a
última avisada e avisa a diferença que ficou sem evento. Trate-o como qualquer outro: releia o detalhe.

## Assinatura

O conteúdo assinado é `<webhook-id>.<webhook-timestamp>.<corpo>`, com o corpo exatamente como chegou. A verificação
de referência, em Python, é o [`verificar.py`](../kit/webhooks/verificar.py) do kit, e os
[vetores de teste](../kit/webhooks/vetores.json) trazem mensagens válidas e casos que precisam ser recusados.

- Verifique os bytes do corpo antes de qualquer parse, sem reformatar o JSON.
- Recuse a mensagem com `webhook-timestamp` a mais de 5 minutos do seu relógio: protege contra a repetição de uma
  mensagem antiga. Mantenha o relógio do servidor sincronizado.
- Basta uma das assinaturas do cabeçalho conferir com uma das chaves publicadas.

## Chaves

As chaves públicas estão em `GET /webhooks/chaves` (com o token, sem escopo), em base64 (32 bytes) e em PEM:

```json
{"chaves": [{"id": "21fe31dfa154a261", "algoritmo": "Ed25519", "chave_publica": "11qYAYKxCrfVS/7TyWQHOg7hcvPapiMlrwIaaPcHURo=", "pem": "-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----\n"}]}
```

Guarde as chaves e busque a lista de novo quando nenhuma conferir com a mensagem. Com isso, o seu receptor acompanha a
troca de chaves sem mudança de código nem de configuração:

- **Rotação.** A chave nova aparece na lista antes de assinar sozinha. Durante a troca, as duas assinam e as duas são
  publicadas; depois, a antiga sai da lista.
- **Chave comprometida.** A chave sai na hora, sem convivência: a lista passa a ter só a nova, e a assinatura com a
  antiga deixa de conferir. O receptor que busca as chaves de novo quando nenhuma confere passa a aceitar a nova sem
  intervenção. Uma entrega recusada nesse intervalo volta com nova tentativa.

Para não transformar mensagens falsas em consultas à API, limite a nova busca das chaves (por exemplo, uma por minuto).
Se depois dela nenhuma chave conferir, recuse a mensagem: a plataforma tenta de novo. Nunca confie numa chave que não
veio de `GET /webhooks/chaves` da instância, e não deixe a chave de teste do kit configurada no receptor de produção.

## Receber

O seu receptor precisa:

1. verificar a assinatura antes de qualquer outra coisa e recusar a mensagem que não confere;
2. guardar o evento e responder 2xx em até 10 segundos, contando DNS, conexão, TLS e envio; processe depois, fora da
   requisição. O corpo da sua resposta não é lido;
3. descartar a repetição pelo `webhook-id`, respondendo 2xx também à repetida;
4. ignorar o evento com `ordem` menor que a já processada para o mesmo encaminhamento;
5. reler o encaminhamento por `GET /encaminhamentos/{codigo}` para saber a situação atual.

## Entrega e novas tentativas

A entrega é "pelo menos uma vez": a mesma mensagem pode chegar mais de uma vez, por exemplo quando a sua resposta se
perde. Só 2xx conta como recebido.

| Sua resposta | O que a plataforma faz |
|---|---|
| 2xx | Entregue |
| Falha de rede, prazo esgotado, erro de TLS, 408, 429 ou 5xx | Falha do receptor: pausa a entrega ao endpoint inteiro e tenta de novo depois do recuo. A entrega que falhou é a primeira a sair quando a pausa acabar |
| Outro 4xx ou 3xx | Recusa desta entrega: só o encaminhamento dela espera o recuo, e os outros seguem |
| 5 falhas seguidas | Pausa também a entrega ao endpoint inteiro |

- **Recuo.** 30 s × 2<sup>n−1</sup>, com teto de 1 hora e até 10% de variação aleatória.
- **`Retry-After`.** Numa resposta 408, 429 ou 5xx, o `Retry-After` em segundos é respeitado quando maior que o recuo,
  até 1 hora. Use-o quando o seu receptor estiver sobrecarregado ou em manutenção.
- **Validade.** A entrega pendente vence 7 dias depois de criada. A coordenação pode reenviar uma entrega vencida.
- Recuse (4xx) só a mensagem que você não vai aceitar nunca, como a de assinatura inválida. Para dizer "agora não",
  use 503 com `Retry-After`.

### Ordem por encaminhamento

Enquanto um encaminhamento tiver entrega pendente, as seguintes dele esperam: uma recusa ou um receptor fora do ar não
inverte a ordem de um mesmo encaminhamento. Entre encaminhamentos diferentes não há ordem garantida, e o campo `ordem`
continua sendo a referência.

Por isso, uma recusa segura as entregas seguintes do mesmo encaminhamento até a recusada ser aceita ou vencer, em até 7
dias. Responda 2xx à mensagem repetida; recusá-la (com 409, por exemplo) prende o encaminhamento.

A entrega que a coordenação reenvia depois de encerrada (vencida ou já entregue) é avulsa: sai fora da ordem e não
segura as seguintes. O campo `ordem` diz qual é a mais recente.

### Suspensão

O endpoint ativo que passa 72 horas falhando sem nenhuma entrega com sucesso é suspenso. Contam as falhas do receptor e
as recusas que pausam o endpoint inteiro; a recusa repetida de uma mesma entrega não conta sozinha, e a primeira resposta
de um receptor que volta ao ar zera a contagem.

Enquanto o endpoint está suspenso, os eventos continuam gerando entregas, que não saem. Corrija o receptor e peça à
coordenação a reativação. Na reativação, as entregas pendentes saem na ordem de cada encaminhamento, sem esperar o
recuo. As que venceram nos 7 dias, a coordenação reenvia; o que passar disso, a [reconciliação](encaminhamentos.md#2-reconciliação)
do seu sistema recupera.

## Testar com o kit

O [`disparar.py`](../kit/webhooks/disparar.py) do kit envia ao seu receptor mensagens assinadas com a chave de teste,
inclusive a de verificação, uma repetida (`--id`), uma fora de ordem (`--ordem`) e uma com assinatura inválida. O
`GET /webhooks/chaves` do mock devolve a chave de teste, e o seu receptor verifica sem mudança de código. Veja a
seção de webhooks do [README do kit](../kit/README.md#5-webhooks).
