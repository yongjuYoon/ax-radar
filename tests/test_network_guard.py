import shutil
import urllib.request

import pytest

from ax_radar.cli import main
from ax_radar.collect import (NETWORK_ENV, NETWORK_OFF, Config, Source, clean_text, collect, fetch_url,
                              network_allowed, parse_feed)
from ax_radar.render import md_cell
from helpers import FIXTURES, NOW, ROOT, fake_fetch


@pytest.fixture(autouse=True)
def no_real_connection(monkeypatch):
    monkeypatch.delenv(NETWORK_ENV, raising=False)
    calls = []

    def boom(*args, **kwargs):
        calls.append(args)
        raise AssertionError("a connection was attempted")

    monkeypatch.setattr(urllib.request, "build_opener", boom)
    return calls


def one_source_config():
    return Config(max_age_days=14, keywords=(), sources=(Source(name="s", type="feed", url="https://example.com/feed"),))


@pytest.mark.parametrize("value", [None, "", "0", "true", "1 "])
def test_network_is_off_unless_the_variable_is_exactly_1(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(NETWORK_ENV, value)
    assert network_allowed() is False


def test_network_is_on_when_the_variable_is_1(monkeypatch):
    monkeypatch.setenv(NETWORK_ENV, "1")
    assert network_allowed() is True


def test_fetch_url_refuses_before_connecting(no_real_connection):
    with pytest.raises(PermissionError) as error:
        fetch_url("https://example.com/feed")
    assert str(error.value) == NETWORK_OFF
    assert no_real_connection == []


def test_collect_function_refuses_with_the_real_fetcher(no_real_connection):
    with pytest.raises(PermissionError) as error:
        collect(one_source_config(), set(), NOW)
    assert str(error.value) == NETWORK_OFF
    assert no_real_connection == []


def test_collect_function_runs_with_an_injected_fetcher():
    fetch = fake_fetch({"https://example.com/feed": (FIXTURES / "sample_rss.xml").read_bytes()})
    result = collect(one_source_config(), set(), NOW, fetch)
    assert result.failed == [] and result.fetched > 0


def test_collect_command_writes_nothing_when_blocked(tmp_path, capsys):
    shutil.copy(ROOT / "sources.yaml", tmp_path / "sources.yaml")
    assert main(["--root", str(tmp_path), "collect"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"오류: {NETWORK_OFF}\n"
    assert not (tmp_path / "data").exists()


def test_parse_feed_does_not_open_a_path():
    with pytest.raises(ValueError, match="피드 형식이 아님"):
        parse_feed(str(FIXTURES / "sample_rss.xml").encode())


def test_clean_text_then_cell_keeps_tags_dead():
    assert "<" not in md_cell(clean_text("&lt;img src=x&gt; 제목"))
