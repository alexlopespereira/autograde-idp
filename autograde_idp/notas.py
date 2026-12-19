"""autograde notas — lista histórico do aluno via GET /me/grades.

Também expõe `me_identity_call` usado por `whoami` para obter turma.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any, Callable, Optional
from urllib.parse import urlencode

import requests

from autograde_idp import erros
from autograde_idp.auth import (
    AuthError,
    TokenAgeExceededError,
    TokenBundle,
    TokenExpiredError,
    ensure_fresh_token,
    load_token,
)

DEFAULT_API_URL = "https://autograde-backend-1065810445001.southamerica-east1.run.app"
EMPTY_MESSAGE = (
    "Ainda não há notas registradas. Se enviou uma DAG, consulte "
    "autograde status seguido do número do exercício, por exemplo, autograde status 7.1."
)


class NotasError(Exception):
    """Erro durante autograde notas — mapeado para exit code != 0."""


class HttpError(NotasError):
    """Resposta HTTP nao-200 do backend.

    `ref` e o `X-Correlation-Id` que o backend gera por requisicao. Ele
    sempre existiu na resposta e a CLI sempre o jogou fora — entao o aluno
    reportava "HTTP 403 / not_in_roster" e nao havia como ligar aquilo a uma
    linha de log. Guardar aqui e imprimir no rodape do erro fecha esse elo:
    o aluno cola a ref, o professor consulta direto pelo correlation_id.
    """

    def __init__(self, status: int, text: str, ref: str = "") -> None:
        self.status = status
        self.text = text
        self.ref = ref
        super().__init__(f"HTTP {status}: {text}")


def api_url() -> str:
    return os.environ.get("AUTOGRADE_API_URL", DEFAULT_API_URL).rstrip("/")


def _get(api: str, path: str, token: str) -> dict[str, Any]:
    resp = requests.get(
        f"{api}{path}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if resp.status_code == 200:
        try:
            return resp.json()
        except ValueError as exc:
            raise NotasError(f"resposta inválida de {path}: {exc}") from exc
    text = erros.truncar_corpo(resp.text or "")
    raise HttpError(resp.status_code, text, resp.headers.get("X-Correlation-Id", ""))


def me_grades_call(api: str, token: str) -> dict[str, Any]:
    return _get(api, "/me/grades", token)


def me_identity_call(api: str, token: str) -> dict[str, Any]:
    return _get(api, "/me/identity", token)


def me_quiz_grades_call(api: str, token: str, disciplina: Optional[str]) -> dict[str, Any]:
    path = "/me/quiz-grades"
    if disciplina:
        path += "?" + urlencode({"disciplina": disciplina})
    return _get(api, path, token)


def _load_fresh_bundle() -> TokenBundle:
    bundle = load_token()
    if bundle is None:
        raise NotasError("Sem sessão ativa. Rode `autograde login`.")
    return ensure_fresh_token(bundle, api_url())


def _format_iso_local(ts: str) -> str:
    """Converte ISO-8601 (UTC) para string na timezone local do usuário."""
    if not ts:
        return ""
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return ts
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%d %H:%M")
    return dt.astimezone().strftime("%Y-%m-%d %H:%M %Z").strip()


def render_grades_table(grades: list[dict[str, Any]]) -> str:
    headers = ("Exercício", "Melhor Nota", "Tentativas", "Última Submissão")
    rows: list[tuple[str, str, str, str]] = []
    for g in grades:
        rows.append(
            (
                str(g.get("exercicio", "")),
                str(g.get("melhor_nota", "")),
                str(g.get("num_tentativas", "")),
                _format_iso_local(str(g.get("ultima_submissao_at", ""))),
            )
        )
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if len(cell) > widths[i]:
                widths[i] = len(cell)

    def fmt(cols: tuple[str, ...]) -> str:
        return " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))

    lines = [fmt(headers), "-+-".join("-" * w for w in widths)]
    for row in rows:
        lines.append(fmt(row))
    return "\n".join(lines)


def render_quiz_grades(turmas: list[dict[str, Any]]) -> str:
    names = {"td": "Transformação Digital", "ia": "Agentes de IA"}
    labels = {"sem_resposta": "Sem resposta identificada", "em_apuracao": "Em apuração"}
    sections = []
    for turma in turmas:
        disciplina = turma["disciplina"]
        lines = [f'{names.get(disciplina, disciplina)} ({turma["turma"]})']
        if turma["estado"] == "indisponivel":
            lines.append("Consulta temporariamente indisponível. Tente novamente.")
        elif turma["estado"] == "sem_boletim":
            lines.append("Boletim de quizzes ainda indisponível para este cadastro.")
        else:
            boletim = turma["boletim"]
            for quiz in boletim["quizzes"]:
                nota = labels.get(quiz["estado"])
                if nota is None:
                    nota = f'{quiz["pontos"]:g} / {quiz["maximo"]:g}'
                lines.append(f'{quiz["titulo"]} | {nota}')
            provisorio = " (provisório)" if boletim["bonus_provisorio"] else ""
            bonus = f'{boletim["bonus"]:.2f}'.replace(".", ",")
            lines.append(f"Bônus{provisorio} | {bonus} / 1,00")
            lines.append(f'Atualização | {_format_iso_local(turma["atualizado_em"])}')
        sections.append("\n".join(lines))
    return "\n\n".join(sections)


def run_notas(
    *,
    quizzes: bool = False,
    disciplina: Optional[str] = None,
    print_fn: Callable[[str], None] = print,
    err_print: Optional[Callable[[str], None]] = None,
) -> int:
    """Consulta e exibe as notas do aluno. Retorna exit code."""
    if err_print is None:

        def err_print(s: str) -> None:  # type: ignore[misc]
            print(s, file=sys.stderr)

    try:
        bundle = _load_fresh_bundle()
    except TokenAgeExceededError as exc:
        err_print(str(exc))
        return 2
    except TokenExpiredError as exc:
        err_print(f"sessão expirada: {exc}. Rode `autograde login` novamente.")
        return 2
    except (AuthError, NotasError) as exc:
        err_print(f"erro: {exc}")
        return 2

    api = api_url()
    try:
        if quizzes:
            payload = me_quiz_grades_call(api, bundle.id_token, disciplina)
        else:
            payload = me_grades_call(api, bundle.id_token)
    except requests.RequestException as exc:
        from autograde_idp import erros

        err_print(erros.explicar_rede(exc, acao="Buscar suas notas"))
        return 3
    except HttpError as exc:
        from autograde_idp import erros

        err_print(erros.explicar_http(
                exc.status, exc.text, acao="Buscar suas notas", ref=exc.ref
            ))
        if exc.status >= 500:
            return 3
        return 2 if exc.status == 401 else 1
    except NotasError as exc:
        err_print(f"erro: {exc}")
        return 3

    if quizzes:
        turmas = payload.get("turmas") or []
        if not turmas:
            msg = "Você não tem turmas cadastradas"
            print_fn(f"{msg} na disciplina {disciplina}." if disciplina else f"{msg}.")
            return 0
        print_fn(render_quiz_grades(turmas))
        return 3 if any(turma["estado"] == "indisponivel" for turma in turmas) else 0

    grades = payload.get("grades") or []
    if not grades:
        print_fn(EMPTY_MESSAGE)
        return 0
    print_fn(render_grades_table(grades))
    return 0
