// Pré-requisição da coleção: obtém o token do Keycloak (client_credentials) e o guarda no ambiente.
// O mesmo texto vai embutido em interop-v1.postman_collection.json.
const MARGEM_MS = 30 * 1000;
const tokenAtual = pm.environment.get("access_token");
const expiraEm = Number(pm.environment.get("access_token_expira_em") || 0);
// Emissor e client do token em cache: trocar a credencial no ambiente não pode reaproveitar o token
// da anterior, que fica inativa ou em substituição.
const origem = [pm.environment.get("keycloak_url"), pm.environment.get("realm"), pm.environment.get("client_id")].join(
  "|"
);

if (!tokenAtual || expiraEm - Date.now() <= MARGEM_MS || pm.environment.get("access_token_origem") !== origem) {
  const ausentes = ["keycloak_url", "realm", "client_id", "client_secret"].filter(
    (nome) => !pm.environment.get(nome)
  );
  if (ausentes.length) {
    throw new Error("Preencha no ambiente: " + ausentes.join(", ") + ".");
  }

  const endereco =
    pm.environment.get("keycloak_url").replace(/\/+$/, "") +
    "/realms/" +
    encodeURIComponent(pm.environment.get("realm")) +
    "/protocol/openid-connect/token";

  pm.sendRequest(
    {
      url: endereco,
      method: "POST",
      header: { "Content-Type": "application/x-www-form-urlencoded" },
      body: {
        mode: "urlencoded",
        urlencoded: [
          { key: "grant_type", value: "client_credentials" },
          { key: "client_id", value: pm.environment.get("client_id") },
          { key: "client_secret", value: pm.environment.get("client_secret") },
        ],
      },
    },
    (erro, resposta) => {
      if (erro || resposta.code !== 200) {
        // Só o status: o corpo da recusa do Keycloak não vai para o console.
        const motivo = erro ? erro.message : "status " + resposta.code + " " + resposta.status;
        console.error("Falha ao obter o token no Keycloak: " + motivo);
        pm.environment.unset("access_token");
        if (pm.execution && pm.execution.skipRequest) {
          pm.execution.skipRequest();
        }
        return;
      }
      const dados = resposta.json();
      pm.environment.set("access_token", dados.access_token);
      pm.environment.set("access_token_expira_em", String(Date.now() + dados.expires_in * 1000));
      pm.environment.set("access_token_origem", origem);
    }
  );
}
