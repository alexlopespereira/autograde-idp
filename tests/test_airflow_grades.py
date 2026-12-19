from unittest.mock import Mock, patch

from autograde_idp import airflow_lab as client


def test_follow_only_reads_confirmed_submission(capsys):
    start = {"id": "abc", "state": "aguardando"}
    call = Mock(
        side_effect=[
            {"id": "abc", "state": "importando"},
            {"id": "abc", "state": "sucesso", "score": 100},
        ]
    )
    with patch.object(client.time, "sleep"):
        assert client.follow_grade(call, start) == 0
    assert [c.args for c in call.call_args_list] == [("/submissions/abc",)] * 2
    assert "Nota: 100" in capsys.readouterr().out


def test_failure_has_no_grade(capsys):
    call = Mock(return_value={"id": "abc", "state": "falha"})
    with patch.object(client.time, "sleep"):
        assert client.follow_grade(call, {"id": "abc", "state": "executando"}) == 1
    assert "Nota:" not in capsys.readouterr().out


def test_interrupted_poll_keeps_receipt(capsys):
    for error in [KeyboardInterrupt(), OSError()]:
        call = Mock(side_effect=error)
        with patch.object(client.time, "sleep"):
            assert client.follow_grade(call, {"id": "abc", "state": "publicada"}) == 0
        assert "autograde status abc" in capsys.readouterr().out
        call.assert_called_once_with("/submissions/abc")


def test_timeout_does_not_resubmit(capsys):
    call = Mock()
    with patch.object(client.time, "monotonic", side_effect=[0, 601]):
        assert client.follow_grade(call, {"id": "abc", "state": "importando"}) == 0
    call.assert_not_called()
    assert "Não reenvie" in capsys.readouterr().out


def test_validate_waits_on_the_same_protocol(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    src = tmp_path / "minha_primeira_dag.py"
    src.write_text("# stub", encoding="utf-8")
    args = SimpleNamespace(
        command="validar", exercicio_id="7.1", nome="Ana", arquivo=src, agendar=[], auto_submit=True
    )
    monkeypatch.setattr(client.Path, "home", lambda: tmp_path)
    pending = {"id": "abc", "state": "aguardando", "dag": "exercicio-7.1-ANA-SA"}
    responses = [
        dict(pending, remaining_after=19),
        pending,
        dict(pending, state="sucesso", score=100),
    ]
    calls = []

    def request(method, url, **kwargs):
        calls.append((method, url))
        response = Mock(status_code=200)
        response.json.return_value = responses.pop(0)
        return response

    with (
        patch.object(client.requests, "request", side_effect=request),
        patch.object(client.time, "sleep"),
    ):
        assert client.run(args, "https://example.invalid", "fake") == 0
    assert calls == [
        ("POST", "https://example.invalid/grade-preview"),
        ("POST", "https://example.invalid/submissions"),
        ("GET", "https://example.invalid/submissions/abc"),
    ]
    assert "Nota: 100" in capsys.readouterr().out
