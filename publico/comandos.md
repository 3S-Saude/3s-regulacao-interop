# Comandos: agendamento, falta e atendimento

O sistema do prestador informa o que aconteceu com cada encaminhamento que recebeu. O comando vale como se a pessoa
que operou o seu sistema tivesse feito a ação na tela da plataforma.

| Rota | Escopo | O que faz |
|---|---|---|
| `PUT /encaminhamentos/{codigo}/agendamento` | `agendamentos:informar` | Agenda ou remarca |
| `POST /encaminhamentos/{codigo}/falta` | `agendamentos:situacao` | Registra a falta do paciente |
| `POST /encaminhamentos/{codigo}/atendimento` | `agendamentos:concluir` | Registra o atendimento realizado |

Os três comandos:

- exigem o cabeçalho `Idempotency-Key` ([idempotência](#idempotência));
- exigem no corpo o `operador`, a pessoa que operou o seu sistema ([operador](#operador));
- respondem na hora com o resultado definitivo, sem processamento posterior.

```mermaid
sequenceDiagram
    participant T as Sistema do prestador
    participant A as API
    T->>A: GET /encaminhamentos?situacao=aguardando_agendamento
    A-->>T: códigos
    T->>A: PUT /encaminhamentos/{codigo}/agendamento (Idempotency-Key k1, operador, horario)
    A-->>T: 200 efeito agendado, situacao agendado
    Note over T,A: sem resposta (timeout): reenviar com a mesma k1 devolve a mesma resposta
    alt paciente faltou
        T->>A: POST .../falta (Idempotency-Key k2, operador)
        A-->>T: 200 efeito falta_registrada, situacao faltou ou devolvido
    else paciente atendido
        T->>A: POST .../atendimento (Idempotency-Key k3, operador, execucao)
        A-->>T: 200 efeito atendimento_registrado, situacao atendido
    end
```

## Resposta

A resposta traz `codigo`, `efeito`, a `situacao` depois do comando e o `agendamento` atual, nos mesmos códigos da
[leitura](encaminhamentos.md#situação-pública). `efeito` diz o que o comando fez:

| `efeito` | Quando |
|---|---|
| `agendado` | O encaminhamento aguardando agendamento, ou com falta, recebeu horário |
| `remarcado` | O encaminhamento agendado recebeu outro horário |
| `falta_registrada` | A falta foi registrada no agendamento ativo |
| `atendimento_registrado` | O atendimento foi registrado |
| `sem_alteracao` | O estado pedido já valia: mesmo horário, falta já registrada ou encaminhamento já atendido |

Os comandos são declarativos: dizem o estado que deve valer. Por isso o reenvio de um estado que já vale responde
`sem_alteracao`, sem nova escrita.

## Operador

O corpo de todo comando traz `operador.cpf` (11 dígitos, sem pontuação) e `operador.papel`, o papel com que a pessoa
operou o seu sistema:

| `papel` | Quem |
|---|---|
| `profissional_saude` | Profissional de saúde do prestador |
| `auxiliar_administrativo` | Auxiliar administrativo do prestador |

A plataforma procura o vínculo ativo dessa pessoa, nesse papel, no estabelecimento da integração, com acesso à
plataforma. O comando passa só se a integração tiver o escopo da rota e o vínculo da pessoa tiver a permissão da ação,
como na tela. A pessoa com os dois papéis no estabelecimento escolhe com qual age.

| Situação | Resposta |
|---|---|
| `operador` ausente, CPF mal formado ou papel fora da lista | 422, com o campo em `erros` |
| Nenhum vínculo ativo com acesso no papel e no estabelecimento (CPF desconhecido, vínculo inativo, de outro estabelecimento ou de outro papel) | 422 |
| Mais de um vínculo ativo no papel | 422, sem escolha automática |
| Vínculo ativo, mas sem a permissão da ação | 403 |

A pessoa é declarada pela integração, não autenticada pela plataforma: envie quem de fato operou o seu sistema. A
ação fica registrada em nome dela, com a indicação da integração.

## Idempotência

Cada intenção de escrita leva uma `Idempotency-Key` nova (um UUID, por exemplo). O reenvio da mesma intenção, depois
de um timeout ou de uma queda de conexão, repete a chave e recebe a mesma resposta, sem novo efeito.

- Sem o cabeçalho: 400.
- Mesma chave com outro corpo: 409. Uma intenção nova pede uma chave nova.
- Mesma chave depois de uma recusa do comando (404, 422 de regra ou 403 da permissão de remarcar): 409, com a
  orientação de gerar uma chave nova para tentar de novo.
- A recusa por trava em disputa (409 com `Retry-After`) não é definitiva: reenvie com a mesma chave depois do tempo
  indicado.
- As recusas anteriores ao comando não gastam a chave: escopo ausente (403), operador sem vínculo ativo (422) ou sem a
  permissão da ação (403) e corpo fora do contrato (422). Corrigido o problema, o reenvio com a mesma chave executa o
  comando.
- A chave pertence ao operador: a mesma chave com outro operador executa o comando de novo. Como os comandos são
  declarativos, o reenvio não duplica o efeito.

## Regras

### Agendamento

`PUT .../agendamento` informa o horário que deve valer.

| Estado do encaminhamento | Efeito |
|---|---|
| Aguardando agendamento ou com falta | Agenda (`agendado`) |
| Agendado no mesmo horário | `sem_alteracao` |
| Agendado em outro horário | Remarca (`remarcado`); exige também a permissão de remarcar, senão 403 |
| Encerrado (atendido, devolvido ou cancelado) | 422 |
| Com o agendamento anterior cancelado | 422 |

- O horário vai com o fuso (`2026-12-15T09:30:00-03:00`); sem ele, 422.
- O horário respeita a janela de agendamento do detalhe do encaminhamento; fora da janela ou no passado, 422.
- O paciente recebe a confirmação do agendamento, como no agendamento feito pela tela.

### Falta

- Registra a falta no agendamento ativo, a partir da data agendada; antes dela, 422.
- Abaixo do limite de faltas, a situação passa a `faltou` e o encaminhamento pode ser agendado de novo. No limite, ele
  é devolvido à regulação (`devolvido`).
- Se o último agendamento já está com falta: `sem_alteracao`.
- Sem agendamento ativo: 422.
- Reenvie uma falta sempre com a mesma chave. Com uma chave nova depois de uma remarcação, a falta recai sobre o
  agendamento novo.

### Atendimento

- Registra o atendimento no agendamento ativo, a partir da data agendada, e a situação passa a `atendido`.
- Encaminhamento já atendido: `sem_alteracao`.
- Na instância que registra a execução ambulatorial, `execucao` é obrigatória; nas demais, é ignorada. A coordenação
  informa se é o caso da sua instância.

  | Campo | Regra |
  |---|---|
  | `executante.cpf` e `executante.cbo` | Profissional de saúde com vínculo ativo no prestador e aquela ocupação; não encontrado, 422 |
  | `data_atendimento` | Data efetiva (`aaaa-mm-dd`), não futura |
  | `servico_classificacao` | Opcional, 6 dígitos (serviço e classificação do CNES) |
  | `numero_autorizacao` | Opcional, até 13 dígitos |

## Erros de domínio e conflitos

- **Regra recusada: 422.** O `detail` traz a mensagem da regra, como a tela mostraria (por exemplo, fora da janela de
  agendamento, com a primeira data permitida). Não repita o mesmo comando: corrija o dado ou a ação.
- **Encaminhamento inexistente ou de outro estabelecimento: 404**, a mesma resposta nos dois casos.
- **Trava em disputa: 409 com `Retry-After`.** Outra operação alterava o mesmo encaminhamento. Nada foi feito. Reenvie
  com a mesma `Idempotency-Key` depois do tempo indicado.
- **Duas chaves diferentes para o mesmo encaminhamento** são atendidas uma depois da outra. A segunda lê o estado
  deixado pela primeira e responde `sem_alteracao` quando o estado pedido já vale.

O contrato traz, em cada comando, exemplos nomeados dos erros mais comuns, que o [kit](../kit/README.md) devolve com o
cabeçalho `Prefer: code=<status>, example=<nome>`.
