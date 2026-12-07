# Guia do integrador

Este guia é para quem integra um sistema (prontuário, sistema de gestão do prestador) à API de
interoperabilidade da plataforma de regulação. Pela API, o sistema do prestador:

- lê os encaminhamentos ambulatoriais (exame e especialidade) feitos ao estabelecimento;
- informa o agendamento, a falta e o atendimento de cada encaminhamento, em nome da pessoa que operou o sistema;
- recebe por webhook o aviso de cada mudança, sem precisar consultar a API o tempo todo.

A credencial é emitida pela coordenação que administra as integrações da instância, para um estabelecimento e
com os escopos combinados. Antes de recebê-la, você desenvolve e testa com o [kit do integrador](../kit/README.md),
que roda no seu computador sobre o mesmo contrato da API.

## Por onde começar

1. Suba o [kit](../kit/README.md) e faça as primeiras chamadas ao mock.
2. Importe a [coleção do Postman](../postman/README.md) com o ambiente do mock.
3. Leia as páginas abaixo, na ordem, e implemente a leitura, os comandos e o receptor de webhooks.
4. Ao receber a credencial, siga a [passagem para a credencial real](credencial-real.md).

## Páginas

| Página | Conteúdo |
|---|---|
| [Acesso](acesso.md) | Token, escopos por rota, limites de requisição e erros |
| [Encaminhamentos](encaminhamentos.md) | Carga inicial, reconciliação e acompanhamento do que mudou |
| [Comandos](comandos.md) | Agendamento, falta e atendimento: operador, idempotência e erros de domínio |
| [Webhooks](webhooks.md) | Prova de posse, assinatura, entrega, ordem, suspensão e chaves |
| [Credencial real](credencial-real.md) | O que muda ao sair do kit e o que conferir antes da produção |

## Contrato

O contrato da API é o [`openapi/interop-v1.json`](../openapi/interop-v1.json) (OpenAPI 3.1). Ele traz os campos,
os exemplos de cada resposta, os escopos de cada rota e o formato das mensagens de webhook (seção `webhooks`). Este
guia explica como usar a API; quando os dois divergirem, vale o contrato.

Convenções:

- endereço base: `<endereço da instância>/api/interop/v1`, informado pela coordenação;
- JSON em UTF-8, com datas e horas em ISO 8601 e o fuso (`2026-12-15T09:30:00-03:00`);
- códigos com rótulo saem como `{id, nome}`: use o `id` no seu código e o `nome` só para exibir;
- erros em `application/problem+json` (veja [erros](acesso.md#erros)).

Cada versão da plataforma atualiza este repositório. O histórico de commits mostra o que mudou no contrato, no kit
e no guia.
