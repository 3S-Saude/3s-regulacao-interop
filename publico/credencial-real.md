# Passagem para a credencial real

O código escrito contra o [kit](../kit/README.md) é o mesmo que roda com a credencial real. Na troca, mudam só
endereços, credenciais e chaves.

## O que muda

| O quê | Kit | Ambiente real |
|---|---|---|
| Endereço da API | `http://localhost:4010/api/interop/v1` | O da instância, entregue pela coordenação |
| Keycloak e realm | `http://localhost:4011`, `interop` | Os da instância |
| `client_id` e `client_secret` | Fictícios, quaisquer valores | Os da credencial. O segredo aparece uma vez só, na emissão |
| Token | Sempre o mesmo, fictício | Vence em `expires_in`; renove antes ([token](acesso.md#token)) |
| Escopos, limites e regras | Não conferidos pelo mock | Conferidos a cada chamada ([acesso](acesso.md)) |
| Dados | Exemplos do contrato, sem estado | Encaminhamentos reais do estabelecimento |
| Chaves dos webhooks | A de teste, em `GET /webhooks/chaves` do mock | As de `GET /webhooks/chaves` da instância |
| Endpoint de webhook | Qualquer endereço local | HTTPS público na porta 443, em IPv4, cadastrado pela coordenação ([endpoint](webhooks.md#endpoint)) |
| Operador | O CPF fictício do exemplo | O CPF de quem operou o seu sistema, com vínculo ativo no estabelecimento |

Na [coleção do Postman](../postman/README.md), duplique o ambiente modelo para a instância e preencha os endereços e a
credencial; não versione nem compartilhe o ambiente preenchido.

## Antes da produção

Comece pela instância de homologação, quando a coordenação oferecer uma, sempre com dados fictícios.

- [ ] `GET /eu` com a credencial mostra a integração, o estabelecimento e os escopos combinados.
- [ ] O token é guardado e renovado antes de vencer, sem um pedido por chamada.
- [ ] 429 e 503 esperam o `Retry-After`; 401 não entra em laço.
- [ ] Carga inicial e reconciliação das situações em aberto funcionando, e `alterado_desde` com margem
      ([encaminhamentos](encaminhamentos.md)).
- [ ] Comandos com uma `Idempotency-Key` por intenção, reenvio com a mesma chave e o CPF e o papel de quem de fato
      operou ([comandos](comandos.md)).
- [ ] Endpoint de webhook com certificado válido, emitido por autoridade reconhecida, que resolve para IPv4 público e
      responde 2xx em até 10 segundos, sem redirecionamento.
- [ ] Assinatura verificada com as chaves de `GET /webhooks/chaves` da instância, nova busca das chaves quando nenhuma
      confere e tolerância de 5 minutos no horário ([assinatura](webhooks.md#assinatura)).
- [ ] Descarte da repetição pelo `webhook-id` e ordem pelo campo `ordem` de cada encaminhamento.
- [ ] Nenhuma chave de teste do kit configurada no receptor.
- [ ] Credencial guardada num cofre de segredos, fora do código e dos logs.

Na homologação, combine com a coordenação um roteiro: um encaminhamento criado, um agendamento alterado e um
cancelamento chegando ao seu endpoint, o receptor fora do ar por alguns minutos (as entregas voltam na ordem) e uma
rotação das chaves de assinatura.

## Troca da credencial

A coordenação emite uma credencial nova quando for preciso trocá-la. A anterior continua valendo pelo prazo de
convivência combinado (7 dias por padrão, até 30) e depois deixa de autenticar. `GET /eu` com a credencial anterior
mostra a situação `em_substituicao` e o `expira_em`. Troque a credencial no cofre e no seu sistema dentro do prazo.

A inativação de uma credencial, a suspensão e a revogação da integração valem na hora: a chamada seguinte responde
401, mesmo com um token ainda dentro do `expires_in`.
Se a credencial vazar, avise a coordenação imediatamente para inativá-la e emitir outra.
