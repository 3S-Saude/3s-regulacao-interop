"""Envia ao seu receptor um webhook assinado como a plataforma envia, para desenvolver sem credencial.

Uso:

    pip install cryptography
    python disparar.py --url http://localhost:8080/webhooks --tipo encaminhamento.criado
    python disparar.py --url http://localhost:8080/webhooks --tipo webhook.verificacao

Tipos: `encaminhamento.criado`, `encaminhamento.agendamento_alterado`, `encaminhamento.cancelado` e
`webhook.verificacao` (a prova de posse do endpoint). O corpo parte do caso válido do tipo em `vetores.json`, com
`id` novo e `ocorrido_em` atual, e sai assinado agora com a chave de teste, a mesma que o mock do kit devolve em
`GET /webhooks/chaves`.

Opções:

- `--codigo` e `--ordem`: o encaminhamento e a ordem do evento, para simular uma sequência;
- `--id`: repete um `webhook-id`, para testar o descarte de repetição;
- `--desafio`: o valor do desafio na verificação;
- `--assinatura-invalida`: assina com outra chave, para testar a recusa.

Como na plataforma, o envio não segue redirecionamento e espera a resposta por até 10 segundos; só 2xx conta como
recebido. A plataforma exige HTTPS público na porta 443; aqui vale qualquer endereço, para o receptor local.
"""

import argparse
import base64
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

TIPOS = (
    "encaminhamento.criado",
    "encaminhamento.agendamento_alterado",
    "encaminhamento.cancelado",
    "webhook.verificacao",
)
PRAZO_S = 10


def modelo(vetores: dict, tipo: str) -> dict:
    for caso in vetores["casos"]:
        if caso["valido"] and caso["nome"] == tipo:
            return json.loads(caso["corpo"])
    raise ValueError(f"Os vetores não têm caso válido do tipo {tipo}.")


def montar(
    modelo: dict,
    *,
    mensagem_id: str,
    ocorrido_em: str,
    codigo: str | None = None,
    ordem: int | None = None,
    desafio: str | None = None,
) -> dict:
    conteudo = dict(modelo, id=mensagem_id, ocorrido_em=ocorrido_em)
    if "recurso" in conteudo and codigo:
        conteudo["recurso"] = dict(conteudo["recurso"], codigo=codigo)
    if "ordem" in conteudo and ordem is not None:
        conteudo["ordem"] = ordem
    if "desafio" in conteudo and desafio:
        conteudo["desafio"] = desafio
    return conteudo


def serializar(conteudo: dict) -> bytes:
    """Compacto e em UTF-8, como a plataforma: a assinatura cobre exatamente estes bytes."""
    return json.dumps(conteudo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def assinar(semente: bytes, mensagem_id: str, timestamp: int, corpo: bytes) -> str:
    """Valor de `webhook-signature` com uma chave: `v1a,<Ed25519 de id.timestamp.corpo, em base64>`."""
    conteudo = f"{mensagem_id}.{timestamp}.".encode("utf-8") + corpo
    return "v1a," + base64.b64encode(Ed25519PrivateKey.from_private_bytes(semente).sign(conteudo)).decode("ascii")


def cabecalhos(semente: bytes, mensagem_id: str, timestamp: int, corpo: bytes) -> dict[str, str]:
    return {
        "webhook-id": mensagem_id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": assinar(semente, mensagem_id, timestamp, corpo),
    }


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def enviar(url: str, corpo: bytes, cabecalhos_assinados: dict[str, str]) -> int:
    requisicao = urllib.request.Request(
        url,
        data=corpo,
        method="POST",
        headers={"Content-Type": "application/json", **cabecalhos_assinados},
    )
    abridor = urllib.request.build_opener(_SemRedirecionamento)
    try:
        with abridor.open(requisicao, timeout=PRAZO_S) as resposta:
            return resposta.status
    except urllib.error.HTTPError as erro:
        return erro.code


def main(argumentos: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Envia um webhook assinado com a chave de teste do kit.")
    parser.add_argument("--url", required=True, help="Endereço do seu receptor.")
    parser.add_argument("--tipo", choices=TIPOS, default=TIPOS[0])
    parser.add_argument("--codigo", help="Código do encaminhamento (UUID).")
    parser.add_argument("--ordem", type=int, help="Ordem do evento no encaminhamento.")
    parser.add_argument("--id", dest="mensagem_id", help="webhook-id; por padrão, um UUID novo.")
    parser.add_argument("--desafio", help="Desafio da verificação do endpoint.")
    parser.add_argument(
        "--assinatura-invalida", action="store_true", help="Assina com uma chave que não é a de teste."
    )
    parser.add_argument("--vetores", default=str(Path(__file__).with_name("vetores.json")))
    opcoes = parser.parse_args(argumentos)

    vetores = json.loads(Path(opcoes.vetores).read_text(encoding="utf-8"))
    mensagem_id = opcoes.mensagem_id or str(uuid.uuid4())
    conteudo = montar(
        modelo(vetores, opcoes.tipo),
        mensagem_id=mensagem_id,
        ocorrido_em=datetime.now().astimezone().isoformat(timespec="milliseconds"),
        codigo=opcoes.codigo,
        ordem=opcoes.ordem,
        desafio=opcoes.desafio,
    )
    corpo = serializar(conteudo)
    semente = os.urandom(32) if opcoes.assinatura_invalida else bytes.fromhex(vetores["chave_de_teste"]["semente_hex"])
    assinados = cabecalhos(semente, mensagem_id, int(time.time()), corpo)

    print(f"POST {opcoes.url}")
    for nome, valor in assinados.items():
        print(f"{nome}: {valor}")
    print(corpo.decode("utf-8"))
    try:
        status = enviar(opcoes.url, corpo, assinados)
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        print(f"Sem resposta HTTP: {erro}. A plataforma contaria como falha e tentaria de novo com recuo.")
        return 1
    if 200 <= status < 300:
        print(f"Recebido: {status}.")
        return 0
    print(f"Recusado: {status}. Só 2xx conta como recebido; a plataforma tentaria de novo com recuo.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
