from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from autograde_idp import cli, notas


def test_quiz_grades_cli_filter_and_legacy_dispatch(monkeypatch):
    run_notas = Mock(return_value=0)
    monkeypatch.setattr(cli, "run_notas", run_notas)
    assert cli.main(["notas", "--quizzes"]) == 0
    run_notas.assert_called_once_with(quizzes=True, disciplina=None)
    run_notas.reset_mock()
    assert cli.main(["notas", "--quizzes", "--disciplina", "IA"]) == 0
    run_notas.assert_called_once_with(quizzes=True, disciplina="ia")
    run_notas.reset_mock()
    assert cli.main(["notas"]) == 0
    run_notas.assert_called_once_with()
    with pytest.raises(SystemExit, match="2"):
        cli.main(["notas", "--disciplina", "td"])


def test_quiz_grades_renders_partial_results(monkeypatch, capsys):
    monkeypatch.setattr(notas, "_load_fresh_bundle", lambda: SimpleNamespace(id_token="token"))
    get = Mock(return_value={"turmas": [
        {
            "disciplina": "ia", "turma": "IA-2026-01", "estado": "publicado",
            "atualizado_em": "2026-12-05T10:00:00Z",
            "boletim": {
                "quizzes": [
                    {"titulo": "Aula 1", "pontos": 0, "maximo": 5, "estado": "corrigido"},
                    {"titulo": "Aula 2", "pontos": None, "maximo": 5, "estado": "sem_resposta"},
                    {"titulo": "Aula 3", "pontos": None, "maximo": 5, "estado": "em_apuracao"},
                ],
                "bonus": 0, "bonus_provisorio": True,
            },
        },
        {"disciplina": "td", "turma": "TD-2026-03", "estado": "indisponivel"},
    ]})
    monkeypatch.setattr(notas, "_get", get)
    assert notas.run_notas(quizzes=True) == 3
    get.assert_called_once_with(notas.api_url(), "/me/quiz-grades", "token")
    out = capsys.readouterr().out
    for expected in ("0 / 5", "Sem resposta identificada", "Em apuração", "Bônus (provisório)",
                     "TD-2026-03", "temporariamente indisponível"):
        assert expected in out

    get.return_value = {"turmas": []}
    assert notas.run_notas(quizzes=True, disciplina="td") == 0
    assert get.call_args.args[1] == "/me/quiz-grades?disciplina=td"
