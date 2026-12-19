"""Airflow lab extension, invoked by autograde validar and status."""

import hashlib
import json
import sys
import time
import uuid
from pathlib import Path

import requests

FILES = {"7.1": "minha_primeira_dag.py", "7.2": "bitcoin.py", "7.3": "openfda.py"}


def show(data):
    for key, label in [
        ("id", "Protocolo"),
        ("dag", "DAG"),
        ("state", "Estado"),
        ("message", "Resultado"),
        ("code_url", "GitHub"),
        ("code_sha256", "SHA-256"),
        ("run_url", "Execução"),
        ("logs_url", "Logs"),
        ("score", "Nota"),
    ]:
        if data.get(key) is not None:
            print(f"{label}: {data[key]}")
    if len(data.get("runs", {})) > 1:
        for index, run in sorted(data["runs"].items(), key=lambda item: int(item[0])):
            print(f"Execução {int(index) + 1}: {run['state']} {run.get('run_url') or ''}")
    if "used" in data:
        print(f"Execuções reservadas ou usadas: {data['used']}/20")


def follow_grade(call, receipt):
    """Follow one confirmed 7.1 submission using read-only requests."""
    pending = {"aguardando", "publicada", "importando", "executando"}
    if receipt.get("state") not in pending or receipt.get("score") is not None:
        return 0
    key = receipt["id"]
    print("Aguardando a nota. Ctrl+C interrompe só a consulta. A entrega continua.", flush=True)
    state = receipt["state"]
    deadline = time.monotonic() + 600
    try:
        while time.monotonic() + 15 <= deadline:
            time.sleep(15)
            current = call("/submissions/" + key)
            if current.get("id") != key:
                raise ValueError("Protocolo inesperado.")
            if current["state"] not in pending or current.get("score") is not None:
                show(current)
                return 1 if current["state"] in {"falha", "expirada"} else 0
            if state != current["state"]:
                state = current["state"]
                print(f"Estado: {state}", flush=True)
    except KeyboardInterrupt:
        print("\nConsulta interrompida.")
    except (ValueError, OSError, requests.RequestException, KeyError):
        print("Consulta temporariamente indisponível.")
    print(f"Entrega confirmada. Não reenvie. Consulte com autograde status {key}")
    return 0


def run(args, api, token):
    ex = args.exercicio_id

    def call(path, data=None):
        response = requests.request(
            "GET" if data is None else "POST",
            api.rstrip("/") + path,
            headers={"Authorization": "Bearer " + token},
            json=data,
            timeout=40,
            allow_redirects=False,
        )
        if response.status_code >= 300:
            msg = response.json().get("detail", "Confira seu login e a janela da atividade.")
            raise ValueError(msg if isinstance(msg, str) else "Confira o formato da entrega.")
        return response.json()

    try:
        if args.command == "status":
            if ex not in FILES:
                ex = uuid.UUID(ex).hex
            show(call("/submissions/" + ex))
            return 0
        source = Path(args.arquivo or FILES[ex]).read_text(encoding="utf-8-sig")
        name = ""
        if ex == "7.1":
            name = args.nome or input(
                "Se o nome ou apelido for composto, escreva sem espaços, como AnaClara.\n"
                "Primeiro nome ou apelido visível nos logs da turma (até 30 letras): "
            ).strip()
        payload = {"exercicio": ex, "dag_source": source, "lab_name": name, "run_at": args.agendar}
        pending = Path.home() / ".autograde" / "airflow"
        pending.mkdir(exist_ok=True, parents=True, mode=0o700)
        key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        saved = pending / key
        if not saved.exists():
            result = call("/grade-preview", payload)
            print(
                f"DAG {result['dag']}. "
                f"Saldo de tentativas após o envio: {result['remaining_after']}/20."
            )
            if (
                not args.auto_submit
                and input("Confirmar a publicação do código validado? [s/N] ").strip().lower()
                != "s"
            ):
                return 0
            with saved.open("x") as f:
                f.write(str(uuid.uuid4()))
        payload["submission_uuid"] = saved.read_text()
        result = call("/submissions", payload)
        saved.unlink()
        show(result)
        print("Para acompanhar, execute autograde status " + result["id"])
        if ex == "7.1":
            return follow_grade(call, result)
        return 0
    except (ValueError, OSError, requests.RequestException, KeyError) as error:
        print(f"Não foi possível concluir. {error}", file=sys.stderr)
        return 2
