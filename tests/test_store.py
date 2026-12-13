import hashlib

import pytest

from ax_radar.store import append_jsonl, item_id, normalize_url, read_jsonl, utc_stamp
from helpers import NOW


@pytest.mark.parametrize("raw, expected", [
    ("HTTPS://Blog.Example.com/Posts/A/?utm_source=x&id=7&utm_medium=y#frag", "https://blog.example.com/Posts/A?id=7"),
    ("https://example.com/", "https://example.com"),
    ("https://example.com/a?b=1&a=2", "https://example.com/a?b=1&a=2"),
])
def test_normalize_url(raw, expected):
    assert normalize_url(raw) == expected


def test_item_id_is_stable_12_hex():
    assert item_id("https://example.com/a/") == item_id("https://example.com/a#x")
    assert item_id("https://example.com/a") == hashlib.sha1(b"https://example.com/a").hexdigest()[:12]


def test_utc_stamp_converts_to_utc():
    assert utc_stamp(NOW) == "2026-12-11T00:00:00Z"


def test_jsonl_roundtrip_appends_and_keeps_korean(tmp_path):
    path = tmp_path / "data" / "items.jsonl"
    assert read_jsonl(path) == []
    append_jsonl(path, [{"id": "1", "title": "제조 로봇"}])
    append_jsonl(path, [{"id": "2"}])
    assert read_jsonl(path) == [{"id": "1", "title": "제조 로봇"}, {"id": "2"}]
    assert "제조 로봇" in path.read_text(encoding="utf-8")


def test_append_jsonl_with_nothing_creates_no_file(tmp_path):
    append_jsonl(tmp_path / "x.jsonl", [])
    assert not (tmp_path / "x.jsonl").exists()


def test_read_jsonl_names_the_broken_line(tmp_path):
    path = tmp_path / "x.jsonl"
    path.write_text('{"id": "1"}\nnot json\n', encoding="utf-8")
    with pytest.raises(ValueError, match="x.jsonl:2"):
        read_jsonl(path)


def test_write_text_replaces_whole_file_and_leaves_no_temp(tmp_path):
    from ax_radar.store import write_text
    target = tmp_path / "radar.yaml"
    target.write_text("old\n", encoding="utf-8")
    write_text(target, "new\n")
    assert target.read_bytes() == b"new\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["radar.yaml"]


def test_write_text_cleans_up_when_the_swap_fails(tmp_path, monkeypatch):
    from pathlib import Path
    from ax_radar.store import write_text
    target = tmp_path / "radar.yaml"
    target.write_bytes(b"old\n")

    def refuse(self, other):
        raise OSError("disk gone")
    monkeypatch.setattr(Path, "replace", refuse)
    try:
        write_text(target, "new\n")
    except OSError:
        pass
    assert target.read_bytes() == b"old\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["radar.yaml"]
