from datetime import date

import pytest

from ax_radar.cli import main
from ax_radar.render import load_radar, md_cell, md_link, render_radar
from helpers import NOW, ROOT

HEADER = [
    "# AX 레이더 판정표",
    "",
    "{summary}",
    "",
    "판정 기준: 채택(바로 쓴다) · 시범(작게 써 본다) · 연구(더 알아본다) · 참고(알고만 있는다) · 보류(지금은 쓰지 않는다)",
    "",
    "`radar.yaml`에서 만든 파일이다. 직접 고치지 않는다.",
]
TABLE_HEAD = ["| 이름 | 무엇인가 | 직군 | 근거 | 확인일 | 이슈 |", "| --- | --- | --- | --- | --- | --- |"]
ENTRIES = [
    {"name": "beta", "url": "https://example.com/b", "what": "둘째", "verdict": "보류", "reason": "외부 전송",
     "tags": ["SW"], "checked": date(2026, 5, 1), "issue": ""},
    {"name": "Alpha", "url": "https://example.com/a", "what": "첫째 | 설명", "verdict": "채택", "reason": "줄\n바꿈",
     "tags": ["SW", "공통"], "checked": date(2026, 12, 1), "issue": "0호"},
    {"name": "alpha2", "url": "https://example.com/a2", "what": "셋째", "verdict": "채택", "reason": "근거",
     "tags": ["설비"], "checked": date(2026, 6, 14), "issue": "0호"},
]

GOOD_RADAR = """\
- name: Alpha
  url: https://example.com/a
  what: 첫째
  verdict: 채택
  reason: 근거
  tags: [SW, 공통]
  checked: 2026-12-01
  issue: 0호
- name: beta
  url: https://example.com/b
  what: 둘째
  verdict: 보류
  reason: 외부 전송
  tags: [SW]
  checked: "2026-05-01"
"""

BAD_RADAR = """\
- name: Alpha
  url: https://example.com/a
  what: 첫째
  verdict: 최고
  reason: 근거
  tags: [SW]
  checked: 2026-12-01
- name: alpha
  url: ftp://example.com/b
  what: 둘째
  verdict: 보류
  tags: [SW, 영업]
  checked: 12월 1일
  owner: me
"""


def page(summary, *sections):
    lines = [line.replace("{summary}", summary) for line in HEADER]
    for section in sections:
        lines += ["", *section]
    return "\n".join(lines) + "\n"


def write(tmp_path, text):
    path = tmp_path / "radar.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_md_cell_escapes_pipes_and_newlines():
    assert md_cell("a|b\r\nc\nd") == "a\\|b c d"
    assert md_cell("  x ") == "x"
    assert md_cell(5) == "5"


def test_md_link_escapes_brackets_and_url_characters():
    assert md_link("[RFC] plan", "https://example.com/a (b)|c") == "[\\[RFC\\] plan](https://example.com/a%20%28b%29%7Cc)"


def test_render_radar_groups_sorts_and_flags_stale():
    expected = page(
        "전체 3건 · 채택 2 · 보류 1",
        ["## 채택 (2)", "", *TABLE_HEAD,
         "| [Alpha](https://example.com/a) | 첫째 \\| 설명 | SW, 공통 | 줄 바꿈 | 2026-12-01 | 0호 |",
         "| [alpha2](https://example.com/a2) | 셋째 | 설비 | 근거 | 2026-06-14 | 0호 |"],
        ["## 보류 (1)", "", *TABLE_HEAD,
         "| [beta](https://example.com/b) | 둘째 | SW | 외부 전송 | 2026-05-01 (재확인 필요) |  |"],
    )
    assert render_radar(ENTRIES, date(2026, 12, 11)) == expected


def test_render_radar_without_entries():
    assert render_radar([], date(2026, 12, 11)) == page("전체 0건")


def test_load_radar_normalises_dates_and_defaults(tmp_path):
    entries = load_radar(write(tmp_path, GOOD_RADAR))
    assert [e["checked"] for e in entries] == [date(2026, 12, 1), date(2026, 5, 1)]
    assert [e["issue"] for e in entries] == ["0호", ""]


def test_load_radar_reports_every_problem(tmp_path):
    with pytest.raises(ValueError) as error:
        load_radar(write(tmp_path, BAD_RADAR))
    message = str(error.value)
    for expected in ["1번 (Alpha): verdict:", "2번 (alpha): name: 이름이 중복됨", "2번 (alpha): url:",
                     "2번 (alpha): reason:", "2번 (alpha): tags:", "2번 (alpha): checked:",
                     "2번 (alpha): 알 수 없는 키: owner"]:
        assert expected in message


def test_load_radar_rejects_a_mapping(tmp_path):
    with pytest.raises(ValueError):
        load_radar(write(tmp_path, "entries: []\n"))


def test_seed_radar_file_loads():
    assert len(load_radar(ROOT / "radar.yaml")) >= 1


def test_committed_radar_md_lists_every_entry():
    text = (ROOT / "RADAR.md").read_text(encoding="utf-8")
    assert all(f"[{md_cell(entry['name'])}]" in text for entry in load_radar(ROOT / "radar.yaml"))


def test_render_command_writes_radar_md(tmp_path, capsys):
    write(tmp_path, GOOD_RADAR)
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 0
    assert capsys.readouterr().out == "판정표 생성: RADAR.md (2건)\n"
    expected = render_radar(load_radar(tmp_path / "radar.yaml"), NOW.date())
    assert (tmp_path / "RADAR.md").read_text(encoding="utf-8") == expected


def test_render_command_rejects_bad_file_and_writes_nothing(tmp_path, capsys):
    write(tmp_path, BAD_RADAR)
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 1번 (Alpha): verdict:")
    assert not (tmp_path / "RADAR.md").exists()


def test_md_cell_defuses_tags_and_images():
    assert md_cell("<img src=https://x.example/a.png>") == "&lt;img src=https://x.example/a.png>"
    assert md_cell("![a](https://x.example/a.png)") == "!&#91;a](https://x.example/a.png)"


def test_md_link_escapes_image_syntax_and_drops_unsafe_schemes():
    assert md_link("![a]", "https://x.example") == "[!&#91;a\\]](https://x.example)"
    assert md_link("이름", "javascript:alert(1)") == "이름"
    assert md_link("a|b", "data:text/html,x") == "a\\|b"
    assert md_link("카드", "cards/a.md") == "[카드](cards/a.md)"
    assert md_link("이름", "//x.example/a") == "이름"
