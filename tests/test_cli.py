import re

import pytest

from ax_radar.cli import main

COMMANDS = ["collect", "render", "inbox", "triage-apply", "issue", "judge", "digest", "site", "serve", "admin",
            "egress-check", "check-all"]


def help_of(capsys, argv):
    with pytest.raises(SystemExit) as stop:
        main(argv)
    assert stop.value.code == 0
    return capsys.readouterr().out


def test_help_is_korean(capsys):
    out = help_of(capsys, ["--help"])
    for word in ("사용법:", "명령:", "옵션:", "도움말을 보이고 끝낸다"):
        assert word in out
    for word in ("usage:", "positional arguments", "options:", "show this help"):
        assert word not in out


def test_bad_command_error_is_korean(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["nonsense"])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert "잘못된 선택" in err and "invalid choice" not in err and "usage:" not in err


def test_missing_and_unknown_arguments_are_korean(capsys):
    for argv, expected in ((["triage-apply"], "다음 인자가 필요함"), (["render", "--zzz"], "알 수 없는 인자"),
                           (["inbox", "--limit", "x"], "정수 값이 잘못됨"),
                           (["render", "--help=3"], "받지 않는 값"), (["inbox", "--limit"], "값이 하나 필요함")):
        with pytest.raises(SystemExit):
            main(argv)
        err = capsys.readouterr().err
        assert expected in err and "error:" not in err


@pytest.mark.parametrize("command", COMMANDS)
def test_every_subcommand_help_has_no_english_sentence(capsys, command):
    out = help_of(capsys, [command, "--help"])
    assert "사용법:" in out and "usage:" not in out and "show this help" not in out
    body = "\n".join(line for line in out.splitlines()
                     if not line.startswith("사용법:") and not (line.startswith("  -") or line.strip().startswith("-")))
    cleaned = re.sub(r"--?[\w-]+|\{[^}]*\}|<[^>]*>|\[[^\]]*\]|\([^)]*\)", " ", body)
    assert not re.search(r"\b[a-z]+ [a-z]+ [a-z]+\b", cleaned), out
