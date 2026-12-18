#!/usr/bin/env python3
"""Ponte do `nevada listen --exec` para uma rotina de webhook do OpenBot.

Lê o pacote da Nevada (JSON) na entrada padrão e envia à rotina só o `pack_id`
e os pares `{thread_id, delivery_id}` (de `threads[].pending[]` e `stale[]`),
sem o texto das mensagens. A rotina puxa a caixa com a CLI e responde.

A URL do webhook e o caminho do arquivo com o segredo de assinatura vêm de
argumentos (`--url` e `--secret-file`) ou de variáveis de ambiente
(`OPENBOT_WEBHOOK_URL` e `OPENBOT_WEBHOOK_SECRET_FILE`). O segredo nunca vai
na linha de comando nem no arquivo do serviço.

A stdout fica vazia: texto na stdout do `--exec` viraria resposta no canal.
Diagnósticos vão para a stderr. Sai 0 só quando o OpenBot responde 200
(duplicata já recebida) ou 202 (aceito).

Python 3.9 ou mais novo, só biblioteca padrão.
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_EVENT_TYPE = "nevada.bell"
DEFAULT_TIMEOUT = 30


def log(msg):
    sys.stderr.write(f"openbot-bell: {msg}\n")
    sys.stderr.flush()


def ids_do_pacote(pack):
    itens = []
    vistos = set()
    for th in pack.get("threads") or []:
        if not isinstance(th, dict):
            continue
        for p in th.get("pending") or []:
            if not isinstance(p, dict):
                continue
            did = p.get("delivery_id") or p.get("id")
            if not did:
                continue
            did = str(did)
            if did in vistos:
                continue
            vistos.add(did)
            itens.append({
                "thread_id": p.get("thread_id") or th.get("thread_id"),
                "delivery_id": did,
            })
    for p in pack.get("stale") or []:
        if not isinstance(p, dict):
            continue
        did = p.get("delivery_id") or p.get("id")
        if not did:
            continue
        did = str(did)
        if did in vistos:
            continue
        vistos.add(did)
        itens.append({
            "thread_id": p.get("thread_id"),
            "delivery_id": did,
        })
    return itens


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Envia um toque assinado do nevada listen para uma rotina de webhook do OpenBot.",
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("OPENBOT_WEBHOOK_URL", ""),
        help="URL da rotina de webhook do OpenBot (ou OPENBOT_WEBHOOK_URL).",
    )
    parser.add_argument(
        "--secret-file",
        default=os.environ.get("OPENBOT_WEBHOOK_SECRET_FILE", ""),
        help="Caminho do arquivo com o segredo de assinatura no cofre do OpenBot (ou OPENBOT_WEBHOOK_SECRET_FILE).",
    )
    parser.add_argument(
        "--event-type",
        default=os.environ.get("OPENBOT_WEBHOOK_EVENT_TYPE", DEFAULT_EVENT_TYPE),
        help=f"Tipo do evento no JSON enviado ao OpenBot (padrão: {DEFAULT_EVENT_TYPE}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Tempo limite do POST em segundos (padrão: {DEFAULT_TIMEOUT}).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    url = (args.url or "").strip()
    secret_file = (args.secret_file or "").strip()
    event_type = (args.event_type or DEFAULT_EVENT_TYPE).strip()

    if not url:
        log("falta a URL do webhook: passe --url ou defina OPENBOT_WEBHOOK_URL")
        return 2
    if not url.startswith(("https://", "http://")):
        log("URL do webhook inválida: precisa começar com https://")
        return 2
    if not secret_file:
        log("falta o arquivo de segredo: passe --secret-file ou defina OPENBOT_WEBHOOK_SECRET_FILE")
        return 2

    try:
        raw = sys.stdin.buffer.read().decode("utf-8")
        pack = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        log("pacote não é JSON válido; confira se o listen roda com --json")
        return 2
    if not isinstance(pack, dict):
        log("pacote JSON inesperado; esperava um objeto")
        return 2

    secret_path = os.path.expanduser(secret_file)
    try:
        with open(secret_path, "rb") as f:
            secret = f.read().strip()
    except OSError as e:
        log(f"não foi possível ler o arquivo de segredo ({secret_path}): {e.strerror or e}")
        return 3
    if not secret:
        log(f"o arquivo de segredo está vazio ({secret_path})")
        return 3

    itens = ids_do_pacote(pack)
    chave = ",".join(sorted(i["delivery_id"] for i in itens)) or str(pack.get("pack_id") or time.time())
    delivery = "nevada-" + hashlib.sha256(chave.encode("utf-8")).hexdigest()[:40]
    body = json.dumps(
        {
            "type": event_type,
            "data": {"pack_id": pack.get("pack_id"), "deliveries": itens},
        },
        separators=(",", ":"),
    ).encode("utf-8")

    ts = str(int(time.time()))
    sig = hmac.new(secret, f"{ts}.{delivery}.".encode("utf-8") + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "x-openbot-timestamp": ts,
            "x-openbot-delivery-id": delivery,
            "x-openbot-signature": "sha256=" + sig,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as r:
            status = r.status
    except urllib.error.HTTPError as e:
        status = e.code
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", None) or str(e)
        log(f"rede: {reason}")
        return 4

    log(f"OpenBot respondeu {status} ({len(itens)} entrega(s))")
    return 0 if status in (200, 202) else 5


if __name__ == "__main__":
    sys.exit(main())
