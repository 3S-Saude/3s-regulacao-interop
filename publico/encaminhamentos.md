# Encaminhamentos: carga inicial, reconciliação e o que mudou

| Rota | Escopo | O que devolve |
|---|---|---|
| `GET /encaminhamentos` | `encaminhamentos:ler` | Código, situação e instante do encaminhamento, sem dado de paciente, por cursor |
| `GET /encaminhamentos/{codigo}` | `encaminhamentos:ler` (e `encaminhamentos:ler_clinico`, opcional) | Detalhe: paciente, procedimento, janela de agendamento e agendamento atual |

A API alcança só os encaminhamentos ambulatoriais (exame e especialidade) feitos ao estabelecimento da sua
integração. O estabelecimento vem da credencial, nunca de parâmetro.

```mermaid
sequenceDiagram
    participant T as Sistema do prestador
    participant A as API
    T->>A: GET /encaminhamentos?situacao=aguardando_agendamento&situacao=agendado&situacao=faltou
    A-->>T: itens + proximo_cursor
    loop até proximo_cursor nulo
        T->>A: mesma consulta + cursor=...
        A-->>T: itens + proximo_cursor
    end
    loop cada código novo ou com situação mudada
        T->>A: GET /encaminhamentos/{codigo}
        A-->>T: detalhe (paciente, procedimento, janela, agendamento)
    end
```

## Paginação

- `limite` vai de 1 a 500 itens por página; o padrão é 100.
- A resposta traz `proximo_cursor`. Envie-o em `cursor` para a página seguinte, até ele vir nulo.
- O cursor guarda só a posição. Repita em todas as páginas os mesmos filtros (`situacao`, `encaminhado_desde` e
  `alterado_desde`).
- A ordem é a do encaminhamento: do mais antigo para o mais novo.
- Cursor inválido, ou que deixou de valer, responde 422. Recomece da primeira página, ou use `encaminhado_desde`.

## Fluxo de consumo

### 1. Carga inicial

Liste as situações em aberto (`aguardando_agendamento`, `agendado` e `faltou`) pelo `proximo_cursor` e busque o
detalhe de cada código. O histórico encerrado (`atendido`, `devolvido` e `cancelado`) só é necessário se o seu sistema
precisar dele: ele aumenta muito o tempo da carga (veja [volume](#volume)).

### 2. Reconciliação

Repita a listagem das situações em aberto em intervalo fixo e busque o detalhe só dos códigos que o seu sistema ainda
não tem ou cuja situação mudou. Um código que sai da lista passou a uma situação encerrada; o detalhe diz qual.

A reconciliação é a rede de segurança das outras formas de acompanhamento: mantenha-a mesmo com webhooks e com
`alterado_desde`, num intervalo mais espaçado.

### 3. Novos entre reconciliações: `encaminhado_desde`

Para buscar os encaminhamentos novos, use `encaminhado_desde` com o `encaminhado_em` do último lido menos uma margem
de alguns minutos, e descarte os códigos que o seu sistema já conhece. O filtro inclui o próprio instante (`>=`), e a
margem repete itens de propósito: o instante de um encaminhamento é o da gravação, não o da confirmação, e um
encaminhamento feito em lote pode ficar visível depois de uma leitura que já passou por esse instante. Continuar do
último cursor tem a mesma lacuna. A reconciliação cobre o que escapar da margem, porque todo encaminhamento começa em
`aguardando_agendamento`.

### 4. O que mudou: `alterado_desde`

`alterado_desde` traz os encaminhamentos com alguma alteração a partir do instante: encaminhamento, cancelamento ou
devolução, agendamento, remarcação, cancelamento do agendamento, falta e atendimento. Use o instante da sua consulta
anterior menos alguns minutos de margem, pelo mesmo motivo do `encaminhado_desde`, e descarte os itens repetidos
comparando a situação com a que o seu sistema já tem. A margem precisa ser generosa: uma remarcação que escape dela não
volta pela reconciliação, porque a situação continua `agendado`.

O filtro combina com `situacao`, `encaminhado_desde` e o cursor, na mesma ordem da listagem. Ele só alcança o que mudou
depois que a integração passou a ter `encaminhamentos:ler`, com a integração ativa. O que veio antes vem da carga
inicial.

A instância que não registra as alterações responde 422 ao filtro, e não uma página vazia, que se confundiria com
"nada mudou":

```json
{"type": "about:blank", "title": "Entrada inválida", "status": 422, "detail": "O filtro alterado_desde não está disponível: esta instância não registra as alterações dos encaminhamentos. Para acompanhar o que mudou, liste as situações em aberto."}
```

Nesse caso, acompanhe pela reconciliação (passo 2), num intervalo mais curto, e tente o filtro de novo de tempos em
tempos ou quando a coordenação avisar que a instância passou a registrar as alterações. Os webhooks dependem do mesmo
registro: enquanto o filtro responder 422, nenhum evento é entregue.

### 5. Webhooks

Com um endpoint de [webhook](webhooks.md) cadastrado, o aviso de cada mudança chega na hora, e o seu sistema lê o
detalhe só do encaminhamento avisado. Os passos 2 e 4 continuam necessários: um endpoint fora do ar além da validade
de 7 dias perde entregas, e a reconciliação as recupera.

## Volume

A listagem não traz dado de paciente. O dado para agendar vem do detalhe, um por encaminhamento, e listagem e detalhe
contam no mesmo [limite da integração](acesso.md#limites). O tempo da carga é, aproximadamente,
(páginas + detalhes) / limite por minuto:

| Encaminhamentos lidos | Páginas de 500 | Tempo com 120 por minuto |
|---|---|---|
| 3 mil em aberto | 6 | cerca de 25 min |
| 12 mil em aberto | 24 | cerca de 1 h 40 |
| 50 mil com o histórico | 100 | cerca de 7 h |

Na reconciliação, o custo é só das páginas e dos detalhes de códigos novos ou com a situação mudada. Para uma carga
inicial grande, combine a janela com a coordenação.

## Situação pública

```mermaid
stateDiagram-v2
    [*] --> aguardando_agendamento: encaminhado
    aguardando_agendamento --> agendado: agendamento
    agendado --> aguardando_agendamento: agendamento cancelado ou vencido
    agendado --> faltou: falta abaixo do limite
    faltou --> agendado: remarcação
    agendado --> atendido: atendimento
    aguardando_agendamento --> devolvido: devolução do prestador ou prazo sem ação
    agendado --> devolvido: devolução do prestador ou limite de faltas
    faltou --> devolvido: devolução do prestador
    aguardando_agendamento --> cancelado: cancelamento ou solicitação cancelada
    agendado --> cancelado: cancelamento ou solicitação cancelada
    faltou --> cancelado: cancelamento ou solicitação cancelada
```

| Situação | Significado |
|---|---|
| `aguardando_agendamento` | Encaminhado ao prestador, sem agendamento vigente |
| `agendado` | Com agendamento vigente |
| `faltou` | O paciente faltou e a falta ficou abaixo do limite: pode ser agendado de novo |
| `atendido` | Atendimento registrado. Encerrada |
| `devolvido` | Devolvido à regulação: pelo prestador, por prazo sem ação ou por limite de faltas. Encerrada |
| `cancelado` | Cancelado, ou a solicitação foi cancelada. Encerrada |

Nas situações encerradas, o detalhe traz o motivo em `{id, nome}` (por exemplo, `limite_faltas` ou
`solicitacao_cancelada`); a lista completa está no contrato (`MotivoEncerramentoEncaminhamento`). A janela de
agendamento e o número de faltas só saem nas situações em aberto. O agendamento do detalhe é o mais recente, com a
situação dele: `agendado`, `faltou`, `realizado` ou `cancelado`.
