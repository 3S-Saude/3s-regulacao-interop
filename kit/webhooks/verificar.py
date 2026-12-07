"""Verificação de referência da assinatura dos webhooks da API de interoperabilidade.

Formato: Standard Webhooks, variante assimétrica `v1a`, com Ed25519. A plataforma assina
`<webhook-id>.<webhook-timestamp>.<corpo>` com cada chave vigente e envia as assinaturas, separadas por espaço,
em `webhook-signature`. Basta uma conferir com uma das chaves de `GET /webhooks/chaves`.

Uso, para conferir os vetores de teste do kit:

    pip install cryptography
    python verificar.py [vetores.json]

Leve a função `verificar` para o seu receptor. Ela é testada contra a plataforma a cada mudança do contrato.
"""

import base64
import binascii
import json
from pathlib import Path
import sys
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

VERSAO_ASSINATURA = "v1a"
# Recuse mensagens com timestamp a mais de 5 minutos do seu relógio: protege contra repetição.
TOLERANCIA_S = 300


def verificar(
    chaves_publicas: list[str],
    cabecalhos: dict[str, str],
    corpo: bytes,
    *,
    agora: int | None = None,
    tolerancia: int = TOLERANCIA_S,
) -> bool:
    """Diz se a mensagem veio da plataforma.

    - `chaves_publicas`: o campo `chave_publica` (base64) de cada item de `GET /webhooks/chaves`. Guarde-as e
      busque de novo quando nenhuma conferir: na rotação, a chave nova aparece lá antes de assinar sozinha.
    - `cabecalhos`: os cabeçalhos da requisição, com os nomes em minúsculas.
    - `corpo`: os bytes recebidos, exatamente como chegaram. Não reformate o JSON antes de verificar.
    """
    try:
        mensagem_id = cabecalhos["webhook-id"]
        timestamp = int(cabecalhos["webhook-timestamp"])
        assinaturas = cabecalhos["webhook-signature"].split(" ")
    except (KeyError, ValueError):
        return False
    agora = int(time.time()) if agora is None else agora
    if abs(agora - timestamp) > tolerancia:
        return False

    conteudo = f"{mensagem_id}.{timestamp}.".encode("utf-8") + corpo
    publicas = [Ed25519PublicKey.from_public_bytes(base64.b64decode(chave)) for chave in chaves_publicas]
    for assinatura in assinaturas:
        versao, _, valor = assinatura.partition(",")
        if versao != VERSAO_ASSINATURA:
            continue
        try:
            bruta = base64.b64decode(valor, validate=True)
        except (binascii.Error, ValueError):
            continue
        for publica in publicas:
            try:
                publica.verify(bruta, conteudo)
                return True
            except InvalidSignature:
                continue
    return False


def conferir_vetores(vetores: dict) -> list[tuple[str, bool, bool]]:
    """(nome, esperado, obtido) de cada caso, com a chave de teste e o relógio fixo dos vetores."""
    chave = vetores["chave_de_teste"]["chave_publica"]
    return [
        (
            caso["nome"],
            caso["valido"],
            verificar(
                [chave],
                caso["cabecalhos"],
                caso["corpo"].encode("utf-8"),
                agora=vetores["agora"],
                tolerancia=vetores["tolerancia_segundos"],
            ),
        )
        for caso in vetores["casos"]
    ]


def main(argumentos: list[str]) -> int:
    caminho = Path(argumentos[0]) if argumentos else Path(__file__).with_name("vetores.json")
    resultados = conferir_vetores(json.loads(caminho.read_text(encoding="utf-8")))
    for nome, esperado, obtido in resultados:
        situacao = "ok" if esperado == obtido else "ERRO"
        print(
            f"[{situacao}] {nome}: esperado {'válido' if esperado else 'inválido'}, obtido {'válido' if obtido else 'inválido'}"
        )
    return 0 if all(esperado == obtido for _, esperado, obtido in resultados) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
