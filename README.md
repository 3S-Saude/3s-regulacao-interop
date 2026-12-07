<!-- Publicado como README.md na raiz do repositório público: os links são relativos àquela raiz. -->

# API de interoperabilidade: guia e kit do integrador

Material para quem integra um sistema (prontuário, sistema de gestão do prestador) à API de interoperabilidade da
plataforma de regulação: o guia, o contrato da API, a coleção do Postman e um kit para desenvolver sem credencial.

| Pasta | Conteúdo |
|---|---|
| [`publico/`](publico/README.md) | Guia do integrador: acesso, encaminhamentos, comandos, webhooks e passagem para a credencial real |
| [`kit/`](kit/README.md) | Kit offline: mock da API e do token, vetores da assinatura e disparo de webhooks para o seu receptor |
| [`postman/`](postman/README.md) | Coleção e ambientes do Postman |
| [`openapi/`](openapi/interop-v1.json) | Contrato da API (OpenAPI 3.1) |

Comece pelo [guia](publico/README.md).

O conteúdo deste repositório é atualizado a cada versão da plataforma. Credencial, escopos, endereço da instância e
cadastro de endpoint de webhook são combinados com a coordenação que administra as integrações da sua instância.

Licença: [MIT](LICENSE).
