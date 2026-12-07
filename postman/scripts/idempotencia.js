// Pré-requisição dos comandos: uma Idempotency-Key por intenção de envio.
// Com reutilizar_idempotency_key = sim, repete a última chave para simular a nova tentativa da mesma submissão.
const reutilizar = String(pm.environment.get("reutilizar_idempotency_key") || "nao").toLowerCase() === "sim";

if (!reutilizar || !pm.environment.get("idempotency_key")) {
  pm.environment.set("idempotency_key", pm.variables.replaceIn("{{$guid}}"));
}
