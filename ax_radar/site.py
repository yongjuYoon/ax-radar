"""Reader page: one offline file with a side nav, one section at a time and a detail drawer.

The nav picks a section by the address hash (`#overview`, `#week`, `#weeks/2026-W49`, `#months/2026-12`, `#radar`,
`#criteria`). Every card and verdict-list entry is a one-line row; the row opens the full card in the drawer
(`#item/<id>`). Without script every section shows in order and every card's full text sits in the list at the end,
where the rows link to.
"""
import html
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from ax_radar import safety
from ax_radar.issue import (iso_week, month_label, month_of_week, read_cards, week_candidates, week_label, week_range,
                            week_span)
from ax_radar.render import STALE_DAYS, human_verdicts
from ax_radar.textfmt import COPY_CSS, COPY_SCRIPT, render_text
from ax_radar.rules import read_evidence, skill_repo
from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, RULES, VERDICT_INFO, VERDICT_SHORT, next_steps
from ax_radar.trial import agent_prompt
from ax_radar.vocab import TAGS, VERDICTS

CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
# One note per row list and news list; the script shows it when the filters hide every row beside it.
EMPTY_NOTE = '<p class="empty" hidden>고른 조건에 맞는 것이 없다. 직군을 전체로 바꾸거나 찾는 낱말을 지워 본다.</p>'
LIST_EMPTY_NOTE = ('<p class="empty" id="no-match" hidden>고른 조건에 맞는 것이 없다. '
                   "직군이나 판정을 전체로 바꾸거나 찾는 낱말을 지워 본다.</p>")
FILTER_TAGS = tuple(tag for tag in TAGS if tag != "공통")
STATEMENT = ("업무에 쓸 만한 AI 도구를 매주 고르고,", "써도 되는지를 알려 준다.")
TRY_VERDICTS = ("채택", "시범", "연구")
MONTH_GROUPS = (("써 볼 만한 것", ("채택", "시범")), ("확인 중인 것", ("연구",)), ("그 밖", ("참고", "보류")))
NO_NEWS_YET = "이 주는 소식을 모으기 전이다."
STEPS = (("내 직군을 고른다", ""), ("소개 카드를 읽는다", "#week"), ("써도 되는지 판정을 본다", "#radar"))
SCOPE_CAPTION = "점 하나가 판정 목록의 도구 하나다. 안쪽 고리일수록 바로 쓸 수 있다."
SCOPE_CROWDED = "자리가 모자라 점을 다 그리지 못했다. 건수는 위 숫자가 맞다."
ADMIN_URL = "http://127.0.0.1:8001/"
OVERVIEW_ROWS = 5
NAV_WEEKS = 6
ICON = ('<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{}</svg>')
HELP_ICON = ('<circle cx="10" cy="10" r="7.6"/><path d="M7.7 7.9a2.4 2.4 0 1 1 3.5 2.1c-.7.4-1.2.8-1.2 1.6"/>'
             '<path d="M10 14.2v.1"/>')
NAV = (("overview", "개요", '<path d="M3 15.5a7 7 0 0 1 14 0"/><path d="M6.5 15.5a3.5 3.5 0 0 1 7 0"/>'
                            '<path d="M10 15.5l3.6-4.3"/>'),
       ("week", "이번 주", '<rect x="3" y="4.5" width="14" height="12" rx="2"/><path d="M3 8.5h14M7 3v3M13 3v3"/>'),
       ("weeks", "주차별", '<path d="M4 5.5h12M4 10h12M4 14.5h12"/>'),
       ("months", "월별 추천", '<rect x="3" y="4.5" width="14" height="12" rx="2"/>'
                             '<path d="M7 3v3M13 3v3M6.5 11h2M11.5 11h2M6.5 14h2"/>'),
       ("radar", "판정 목록", '<path d="M3.5 6l1.5 1.5L7.5 5M3.5 13l1.5 1.5 2.5-2.5M10 6.5h6.5M10 13.5h6.5"/>'),
       ("criteria", "판정 기준", HELP_ICON))

# -- radar scope geometry (SVG user units; 0 degrees is right, angles run counter-clockwise) --------
SCOPE_W, SCOPE_H = 456, 270
SCOPE_CX, SCOPE_CY = 228, 244
RING_RADII = (60, 100, 140, 180, 216)                      # outer radius of each verdict's band, centre outward
RING_TRACKS = ((26, 46), (73, 88), (113, 128), (153, 168), (192, 207))   # (inner, outer) dot track of each band
BAND_TINTS = (0.3, 0.2, 0.13, 0.08, 0.04)                  # fill opacity of each band, centre outward
DOT_R = 6
DOT_STEP = 15                                              # least arc distance between two dots on one track
ARC_FROM, ARC_TO = 168.0, 12.0                             # dots run from the left end of the arc to the right end
TICKS = ((4.5, 5, 1, 5), (6, 8, 1.6, 30))                  # (beyond the outer ring, length, thickness, every n degrees)
SWEEP_START, SWEEP_TIME = 0.25, 1.4                        # seconds: the sweep waits, then crosses the half disc
BLIP_TIME = 0.42                                           # seconds a dot takes to appear (all in by 2 s)

STYLE = """\
:root {
  color-scheme: light dark;
  --page: #f2f4f7; --surface: #ffffff; --ink: #17202e; --sub: #465264; --muted: #5f6b7c;
  --line: #e3e7ed; --line-strong: #cbd3de;
  --link: #1b5fd1; --accent: #2f6fed; --accent-ink: #ffffff; --accent-soft: #edf3ff; --accent-line: #c9d9f8;
  --chip: #eef1f5; --chip-ink: #3c4758; --bar: rgba(242, 244, 247, 0.9); --hover: #f6f8fb;
  --hero-a: #0a1a3c; --hero-b: #12306f; --hero-c: #1d4fbf; --hero-sub: #c9d6f2;
  --shadow-1: 0 1px 2px rgba(16, 24, 40, 0.05), 0 2px 8px rgba(16, 24, 40, 0.06);
  --shadow-2: 0 4px 10px -2px rgba(16, 24, 40, 0.1), 0 18px 36px -12px rgba(16, 24, 40, 0.2);
  --shadow-3: 0 24px 64px -12px rgba(8, 15, 30, 0.45);
  --채택-bg: #e3f6ec; --채택-ink: #0a6b3d; --채택-mark: #12a05c;
  --시범-bg: #e7f0ff; --시범-ink: #1750c4; --시범-mark: #2f6fed;
  --연구-bg: #fff3d6; --연구-ink: #8a4b00; --연구-mark: #c27a00;
  --참고-bg: #eef0f3; --참고-ink: #465161; --참고-mark: #7b8798;
  --보류-bg: #ffe9ea; --보류-ink: #b3202c; --보류-mark: #e5484d;
  --status-ok-bg: #e3f6ec; --status-ok-ink: #0a6b3d; --status-read-bg: #fdece9; --status-read-ink: #a8231a;
  --status-unknown-bg: #fff3d6; --status-unknown-ink: #8a4b00; --status-na-bg: #eef0f3; --status-na-ink: #465161;
  --measure: 40em; --leading: 1.7; --space-section: 1.75rem;
  --text-title: 1.375rem; --text-subtitle: 1.0625rem; --text-body: 1rem; --text-aux: 0.875rem;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #0e1116; --surface: #171b23; --ink: #e8ecf2; --sub: #b4bdca; --muted: #98a3b3;
    --line: #2a303b; --line-strong: #3d4553;
    --link: #8ab4ff; --accent: #5b93ff; --accent-ink: #0b1220; --accent-soft: #162441; --accent-line: #27407a;
    --chip: #232936; --chip-ink: #c3cbd8; --bar: rgba(14, 17, 22, 0.88); --hover: #1c212b;
    --hero-a: #071127; --hero-b: #0e2658; --hero-c: #17409c;
    --shadow-1: 0 1px 2px rgba(0, 0, 0, 0.4); --shadow-2: 0 14px 34px -12px rgba(0, 0, 0, 0.75);
    --shadow-3: 0 24px 64px -12px rgba(0, 0, 0, 0.85);
    --채택-bg: #12301f; --채택-ink: #5fdc98; --채택-mark: #34c77b;
    --시범-bg: #14274d; --시범-ink: #8ab4ff; --시범-mark: #5b93ff;
    --연구-bg: #3a2a08; --연구-ink: #f5c451; --연구-mark: #f0b429;
    --참고-bg: #262b34; --참고-ink: #b6bfcc; --참고-mark: #8793a3;
    --보류-bg: #421a1d; --보류-ink: #ff9aa0; --보류-mark: #f2686d;
    --status-ok-bg: #12301f; --status-ok-ink: #5fdc98; --status-read-bg: #44201b; --status-read-ink: #ffa294;
    --status-unknown-bg: #3a2a08; --status-unknown-ink: #f5c451; --status-na-bg: #262b34; --status-na-ink: #b6bfcc;
  }
}
.v-채택 { --v-bg: var(--채택-bg); --v-ink: var(--채택-ink); --v-mark: var(--채택-mark); --v-dot: #57e39a; }
.v-시범 { --v-bg: var(--시범-bg); --v-ink: var(--시범-ink); --v-mark: var(--시범-mark); --v-dot: #8fbcff; }
.v-연구 { --v-bg: var(--연구-bg); --v-ink: var(--연구-ink); --v-mark: var(--연구-mark); --v-dot: #ffd166; }
.v-참고 { --v-bg: var(--참고-bg); --v-ink: var(--참고-ink); --v-mark: var(--참고-mark); --v-dot: #d5dbe6; }
.v-보류 { --v-bg: var(--보류-bg); --v-ink: var(--보류-ink); --v-mark: var(--보류-mark); --v-dot: #ff9a9e; }
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--page); color: var(--ink);
  font-family: "Pretendard Variable", Pretendard, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo",
    "Malgun Gothic", "Noto Sans KR", sans-serif;
  font-size: 1rem; line-height: 1.65; word-break: keep-all; overflow-wrap: break-word;
}
h1, h2, h3, h4 { margin: 0; line-height: 1.3; }
p { margin: 0.25rem 0; }
p, dd, li, figcaption { text-wrap: pretty; }
ul, ol, dl, dd, figure { margin: 0; padding: 0; }
a { color: var(--link); text-underline-offset: 0.2em; overflow-wrap: anywhere; }
code { font-size: 0.95em; overflow-wrap: anywhere; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }

/* shell: blueprint side nav, one section, detail drawer */
.app { display: grid; grid-template-columns: 15rem minmax(0, 1fr); min-height: 100vh; }
.side, .hero, .appbar {
  color: #ffffff;
  background:
    linear-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px) 0 -1px / 100% 140px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.07) 1px, transparent 1px) -1px 0 / 140px 100%,
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px) 0 -1px / 100% 28px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px) -1px 0 / 28px 100%,
    linear-gradient(170deg, var(--hero-a) 0%, var(--hero-b) 100%);
}
.side :focus-visible, .hero :focus-visible, .appbar :focus-visible { outline-color: #ffffff; }
.side {
  position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto; display: flex; flex-direction: column; gap: 1.5rem;
  padding: 1.25rem 0.75rem 1rem; border-right: 1px solid rgba(255, 255, 255, 0.08);
}
.brand { display: flex; align-items: center; gap: 0.625rem; padding: 0.125rem 0.625rem; }
.brand h1 { font-size: 1.125rem; font-weight: 800; letter-spacing: -0.01em; }
.mark { width: 1.75rem; height: 1.75rem; flex: none; }
.nav-list { list-style: none; display: grid; gap: 0.125rem; }
.nav-link {
  display: flex; align-items: center; gap: 0.6875rem; min-height: 2.5rem; padding: 0.375rem 0.625rem; border-radius: 10px;
  color: #dbe5fa; font-size: 0.9375rem; font-weight: 600; text-decoration: none;
}
.nav-link svg { width: 1.125rem; height: 1.125rem; flex: none; opacity: 0.8; }
.nav-link:hover { background: rgba(255, 255, 255, 0.08); color: #ffffff; }
.nav-link[aria-current="page"] { background: rgba(255, 255, 255, 0.16); color: #ffffff; box-shadow: inset 3px 0 0 #8fbcff; }
.nav-link[aria-current="page"] svg { opacity: 1; }
.nav-count {
  margin-left: auto; min-width: 1.5rem; padding: 0 0.4375rem; border-radius: 999px; background: rgba(255, 255, 255, 0.12);
  color: #dbe5fa; font-size: 0.75rem; font-weight: 700; line-height: 1.375rem; text-align: center; font-variant-numeric: tabular-nums;
}
.nav-sub { list-style: none; display: grid; margin: 0.125rem 0 0.375rem 1.25rem; padding-left: 0.75rem; border-left: 1px solid rgba(255, 255, 255, 0.16); }
.nav-sub a { display: block; padding: 0.1875rem 0.5rem; border-radius: 6px; color: var(--hero-sub); font-size: 0.8125rem; text-decoration: none; }
.nav-sub a:hover { color: #ffffff; background: rgba(255, 255, 255, 0.06); }
.nav-sub a[aria-current="true"] { color: #ffffff; font-weight: 700; }
.side-foot { margin-top: auto; padding: 0.875rem 0.625rem 0; border-top: 1px solid rgba(255, 255, 255, 0.14); color: var(--hero-sub); font-size: 0.8125rem; }
.side-foot p { margin: 0; }
#admin-link {
  display: flex; align-items: center; justify-content: center; gap: 0.5rem; margin-top: 0.875rem; min-height: 2.375rem;
  border-radius: 10px; border: 1px solid rgba(255, 255, 255, 0.35); background: rgba(255, 255, 255, 0.1);
  color: #ffffff; font-size: 0.875rem; font-weight: 700; text-decoration: none;
}
#admin-link:hover { background: rgba(255, 255, 255, 0.2); }
#admin-link svg { width: 1rem; height: 1rem; }
.main-col { min-width: 0; display: flex; flex-direction: column; }
.appbar { display: none; }
.appbar-title { font-weight: 800; }
#menu {
  display: inline-flex; align-items: center; gap: 0.375rem; min-height: 2.5rem; padding: 0 0.75rem; border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.35); background: rgba(255, 255, 255, 0.1); color: #ffffff; font-weight: 700; cursor: pointer;
}
#menu svg { width: 1.125rem; height: 1.125rem; }

/* filter bar */
.topbar {
  position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; gap: 0.5rem 1.5rem; align-items: center; justify-content: space-between;
  padding: 0.625rem 2rem; background: var(--bar); border-bottom: 1px solid var(--line);
  -webkit-backdrop-filter: saturate(1.5) blur(10px); backdrop-filter: saturate(1.5) blur(10px);
}
.filter { display: flex; align-items: center; gap: 0.625rem; min-width: 0; }
.filter-name { color: var(--sub); font-size: 0.875rem; font-weight: 700; white-space: nowrap; }
.choices { display: flex; flex-wrap: wrap; gap: 0.375rem; }
.control {
  display: inline-flex; align-items: center; min-height: 2.125rem; padding: 0.125rem 0.8125rem; border-radius: 999px;
  border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); font-size: 0.875rem; text-decoration: none; cursor: pointer;
}
.control:hover { border-color: var(--ink); }
.control[aria-pressed="true"], .control[aria-current="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); font-weight: 700; }
#q {
  width: 15rem; max-width: 100%; min-height: 2.125rem; padding: 0.125rem 0.875rem; border-radius: 999px;
  border: 1px solid var(--line-strong); background: var(--surface); font-size: 0.9375rem;
}

/* sections */
.content { width: 100%; max-width: 76rem; margin: 0 auto; padding: 1.75rem 2rem 4rem; }
main > section + section, .library { margin-top: 3.5rem; }
.js main > section { margin-top: 0; }
.section-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.25rem 1rem; margin-bottom: 0.375rem; }
h2 { font-size: 1.625rem; font-weight: 800; letter-spacing: -0.02em; }
.week-of { display: flex; flex-wrap: wrap; gap: 0 0.5rem; align-items: baseline; margin: 0; color: var(--sub); font-size: 0.9375rem; }
.week-of b { color: var(--ink); }
.lead { max-width: 46rem; margin: 0 0 1.25rem; color: var(--sub); }
.sub-head { display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; margin: 2rem 0 0.75rem; font-size: 1.0625rem; font-weight: 800; }
.sub-head:first-child { margin-top: 0; }
.more-link { font-size: 0.9375rem; font-weight: 700; text-decoration: none; white-space: nowrap; }
.more-link:hover { text-decoration: underline; }
.empty, .none { margin: 0; padding: 0.875rem 1.25rem; border: 1px dashed var(--line-strong); border-radius: 14px; color: var(--muted); }
.rows + .empty, .group + .empty, .news-list > .empty { margin-top: 0.75rem; }
#no-match { margin-top: 1.5rem; }

/* verdict chip, plain chips, marks */
.badge {
  display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.0625rem 0.625rem 0.0625rem 0.5rem; border-radius: 8px;
  border: 1px solid transparent; background: var(--v-bg, var(--chip)); color: var(--v-ink, var(--chip-ink));
  font-size: 0.8125rem; font-weight: 700; line-height: 1.6; white-space: nowrap;
}
.badge::before { content: ""; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--v-mark, var(--muted)); }
.chip {
  display: inline-flex; align-items: center; padding: 0.0625rem 0.5rem; border-radius: 8px; border: 1px solid transparent;
  background: var(--chip); color: var(--chip-ink); font-size: 0.8125rem; font-weight: 600; line-height: 1.6; white-space: nowrap;
}
/* shared text style (reader and operator pages): one measure, one leading, four text levels */
.prose { max-width: var(--measure); font-size: var(--text-body); line-height: var(--leading); }
.prose ul, .prose ol { padding-left: 1.25rem; }
.prose li { margin: 0.3125rem 0; }
.prose li::marker { color: var(--muted); }
.prose li > strong:first-child { margin-right: 0.25rem; }
.prose .more, .more { display: block; margin-top: 0.125rem; color: var(--sub); font-size: var(--text-aux); }
.t-title { font-size: var(--text-title); font-weight: 800; line-height: 1.35; }
.t-subtitle { font-size: var(--text-subtitle); font-weight: 800; line-height: 1.4; }
.t-body { font-size: var(--text-body); line-height: var(--leading); }
.t-aux { color: var(--muted); font-size: var(--text-aux); }
/* status: ok = 문제 없음 or 예, read = 사람이 읽어야 함 or 아니오, unknown = 확인 못 함 or 모름, na = 해당 없음 */
.s-ok { --s-bg: var(--status-ok-bg); --s-ink: var(--status-ok-ink); }
.s-read { --s-bg: var(--status-read-bg); --s-ink: var(--status-read-ink); }
.s-unknown { --s-bg: var(--status-unknown-bg); --s-ink: var(--status-unknown-ink); }
.s-na, .s-none { --s-bg: var(--status-na-bg); --s-ink: var(--status-na-ink); }
.status {
  display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.0625rem 0.625rem 0.0625rem 0.5rem; border-radius: 999px;
  background: var(--s-bg, var(--chip)); color: var(--s-ink, var(--chip-ink)); font-size: 0.8125rem; font-weight: 700;
  line-height: 1.6; white-space: nowrap;
}
.status::before { content: ""; width: 0.5rem; height: 0.5rem; flex: none; border-radius: 50%; background: currentColor; }
.dot { display: inline-block; width: 0.625rem; height: 0.625rem; flex: none; border-radius: 50%; background: var(--v-mark, var(--muted)); }
.tags { list-style: none; display: flex; flex-wrap: wrap; gap: 0.3125rem; }

/* overview */
.hero {
  overflow: hidden; border-radius: 20px; box-shadow: var(--shadow-2);
  background:
    radial-gradient(40rem 24rem at 82% 108%, rgba(96, 165, 255, 0.42), transparent 62%),
    linear-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px) 0 -1px / 100% 140px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.07) 1px, transparent 1px) -1px 0 / 140px 100%,
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px) 0 -1px / 100% 28px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px) -1px 0 / 28px 100%,
    linear-gradient(120deg, var(--hero-a) 0%, var(--hero-b) 58%, var(--hero-c) 100%);
}
.hero-main {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 27rem); gap: 1.5rem 2.5rem; align-items: center;
  padding: 1.75rem 2rem 1.75rem 2.25rem;
}
.hero-top { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem 0.75rem; }
.edition {
  display: inline-flex; flex-wrap: wrap; gap: 0 0.625rem; align-items: baseline; margin: 0; padding: 0.1875rem 0.8125rem;
  border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.26); background: rgba(255, 255, 255, 0.1);
  font-size: 0.875rem; font-weight: 700;
}
.edition span + span { font-weight: 400; color: var(--hero-sub); }
.help-link {
  display: inline-flex; align-items: center; gap: 0.4375rem; min-height: 2rem; padding: 0.125rem 0.875rem 0.125rem 0.625rem;
  border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.4); background: rgba(255, 255, 255, 0.12);
  color: #ffffff; font-size: 0.875rem; font-weight: 700; text-decoration: none;
}
.help-link:hover { background: rgba(255, 255, 255, 0.22); }
.help-link svg { width: 1.125rem; height: 1.125rem; flex: none; }
.statement {
  margin: 1rem 0 0; font-size: clamp(1.5rem, 2.4vw, 1.9375rem); font-weight: 800; line-height: 1.32;
  letter-spacing: -0.02em; text-wrap: balance;
}
.statement span { display: block; }
.start { display: flex; flex-wrap: wrap; gap: 0.5rem 0.875rem; align-items: center; margin-top: 1.375rem; }
.start h3 { font-size: 0.9375rem; font-weight: 700; color: var(--hero-sub); }
.steps { list-style: none; display: flex; flex-wrap: wrap; gap: 0.5rem; counter-reset: step; }
.steps li {
  counter-increment: step; display: flex; align-items: center; gap: 0.5rem; padding: 0.25rem 0.875rem 0.25rem 0.3125rem;
  border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.18); background: rgba(255, 255, 255, 0.08);
  font-size: 0.9375rem;
}
.steps li::before {
  content: counter(step); display: inline-grid; place-items: center; width: 1.5rem; height: 1.5rem; flex: none;
  border-radius: 50%; background: #ffffff; color: #0a1a3c; font-size: 0.8125rem; font-weight: 800;
}
.steps a, .steps [data-step] { color: #ffffff; text-decoration: none; }
.steps a:hover, .steps [data-step].live:hover { text-decoration: underline; }
.steps [data-step].live { cursor: pointer; }
.scope-svg { display: block; width: 100%; height: auto; }
.rings { filter: drop-shadow(0 0 3px rgba(110, 170, 255, 0.95)); }
.ring { fill: none; stroke: rgba(196, 220, 255, 0.6); stroke-width: 1.25; }
.ring-4 { stroke: rgba(226, 238, 255, 0.95); stroke-width: 1.75; }
.spoke { stroke: rgba(255, 255, 255, 0.13); stroke-width: 1; }
.ticks { fill: none; stroke: rgba(214, 230, 255, 0.55); }
.base { stroke: rgba(226, 238, 255, 0.7); stroke-width: 1.25; }
.axis { fill: #e4ecfb; font-size: 12px; font-weight: 700; text-anchor: middle; }
.blip circle {
  fill: var(--v-dot); stroke: rgba(7, 17, 39, 0.55); stroke-width: 1; filter: drop-shadow(0 0 4px var(--v-dot));
  transform-box: fill-box; transform-origin: center;
}
.blip { cursor: pointer; }
.blip:hover circle { stroke: #ffffff; stroke-width: 2; }
.blip.off { opacity: 0.2; }
.sweep { opacity: 0; transform-origin: 228px 244px; }
.sweep line { stroke: rgba(210, 232, 255, 0.95); stroke-width: 1.5; }
.scope-legend {
  list-style: none; display: flex; flex-wrap: wrap; justify-content: center; gap: 0.125rem 1.125rem;
  margin-top: 0.625rem; font-size: 0.875rem;
}
.scope-legend li { display: flex; align-items: center; gap: 0.375rem; }
.scope-legend b { font-variant-numeric: tabular-nums; }
.hero .dot { background: var(--v-dot); }
.scope figcaption { margin-top: 0.375rem; text-align: center; color: #ffffff; font-size: 0.8125rem; text-wrap: balance; }
.crowded { display: block; color: #ffffff; }
.picks { list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.75rem; margin-top: 1.25rem; }

/* tiles: the five verdicts on the overview, the verdict filter on the list */
.tiles { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 0.625rem; }
.tile {
  position: relative; display: grid; gap: 0; min-width: 0; height: 100%; padding: 0.8125rem 1rem 0.75rem; text-align: left; border-radius: 12px;
  border: 1px solid var(--line); background: var(--surface); color: var(--ink); text-decoration: none; cursor: pointer;
}
.pick { box-shadow: var(--shadow-1); }
.pick::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 4px; border-radius: 12px 0 0 12px; background: var(--v-mark); }
.tile:disabled { color: var(--ink); cursor: default; }
.tile:not(:disabled):hover { border-color: var(--line-strong); box-shadow: var(--shadow-2); }
.tile-name { display: flex; align-items: center; gap: 0.4375rem; font-size: 0.9375rem; font-weight: 700; }
.tile-count { color: var(--sub); font-size: 0.9375rem; }
.tile-count b {
  margin-right: 0.125rem; color: var(--ink); font-size: 1.875rem; font-weight: 800; line-height: 1.25;
  letter-spacing: -0.02em; font-variant-numeric: tabular-nums;
}
.tile-zero .tile-count b { color: var(--muted); }
.tile-do { color: var(--muted); font-size: 0.8125rem; }
.tile:not(:disabled)[aria-pressed="true"] { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); background: var(--accent-soft); }
.tile:not(:disabled)[aria-pressed="true"]::after {
  content: ""; position: absolute; top: 0.9375rem; right: 1rem; width: 0.375rem; height: 0.6875rem;
  border-right: 2px solid var(--accent); border-bottom: 2px solid var(--accent); transform: rotate(45deg);
}
#count { margin: 0.875rem 0 0; color: var(--sub); font-size: 0.9375rem; }

/* one-line rows */
.rows { overflow: hidden; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: var(--shadow-1); }
.row {
  position: relative; display: grid; grid-template-columns: 4.75rem minmax(0, 14rem) minmax(0, 1fr) auto auto 0.5rem;
  align-items: center; gap: 0 1rem; min-height: 3.125rem; margin-top: -1px; padding: 0.5rem 1.125rem;
  border-top: 1px solid var(--line); color: var(--ink); text-decoration: none;
}
.row::before {
  content: ""; position: absolute; left: 0; top: 0.5rem; bottom: 0.5rem; width: 3px; border-radius: 0 3px 3px 0;
  background: var(--v-mark); opacity: 0;
}
.row:hover, .row.is-open { background: var(--hover); }
.row:hover::before, .row:focus-visible::before, .row.is-open::before { opacity: 1; }
.row.is-open { background: var(--accent-soft); }
.row:focus-visible { outline-offset: -3px; border-radius: 12px; }
.row .badge { justify-self: start; }
.row-name { overflow: hidden; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.row-line { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; color: var(--sub); font-size: 0.9375rem; }
.row-meta { color: var(--muted); font-size: 0.8125rem; white-space: nowrap; }
.row-marks { display: inline-flex; gap: 0.5rem; align-items: center; justify-self: end; }
.row-skill {
  padding: 0 0.5625rem; border-radius: 999px; border: 1px solid var(--accent-line); background: var(--accent-soft);
  color: var(--link); font-size: 0.75rem; font-weight: 700; line-height: 1.375rem; white-space: nowrap;
}
.row-try {
  display: inline-flex; align-items: center; gap: 0.3125rem; padding: 0 0.5625rem; border-radius: 999px;
  background: var(--채택-bg); color: var(--채택-ink); font-size: 0.75rem; font-weight: 700; line-height: 1.5rem; white-space: nowrap;
}
.row-try::before { content: ""; border-left: 0.4375rem solid currentColor; border-top: 0.25rem solid transparent; border-bottom: 0.25rem solid transparent; }
.row-go { width: 0.5rem; height: 0.5rem; border-right: 2px solid var(--line-strong); border-top: 2px solid var(--line-strong); transform: rotate(45deg); }
.row:hover .row-go { border-color: var(--ink); }

/* verdict groups */
.group + .group { margin-top: 1.25rem; }
.group-head, .group > summary {
  display: flex; flex-wrap: wrap; align-items: center; gap: 0.25rem 0.75rem; margin: 0 0 0.5rem; padding: 0.25rem 0;
  font-size: 1rem; font-weight: 800;
}
.group > summary { list-style: none; cursor: pointer; }
.group > summary::-webkit-details-marker { display: none; }
.group > summary::before {
  content: ""; width: 0.4375rem; height: 0.4375rem; margin: 0 0.125rem 0 0.25rem; border-right: 2px solid var(--muted);
  border-bottom: 2px solid var(--muted); transform: rotate(-45deg);
}
.group[open] > summary::before { transform: rotate(45deg); }
.group-count { color: var(--sub); font-size: 0.9375rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.group-note { color: var(--muted); font-size: 0.875rem; font-weight: 400; }
.group > .none { padding: 0.25rem 0 0 1.625rem; border: 0; font-size: 0.9375rem; }

/* weeks and months */
.switch { margin: 0 0 1.25rem; }
.week-panel + .week-panel, .month-panel + .month-panel { margin-top: 3rem; }
.js .week-panel + .week-panel, .js .month-panel + .month-panel { margin-top: 0; }
.week-panel > .week-of { margin-bottom: 1rem; }
.month-panel { display: grid; gap: 0.5rem; }
.month-group + .month-group { margin-top: 1rem; }

/* news */
.news-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 24rem), 1fr)); gap: 0.75rem; }
.news { min-width: 0; padding: 0.9375rem 1.25rem 1rem; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; }
.news-list > .empty { grid-column: 1 / -1; }
.news-title { margin: 0; font-weight: 800; line-height: 1.45; }
.news-title a { text-decoration: none; }
.news-title a:hover, .news-title a:focus-visible { text-decoration: underline; }
.news-meta { display: flex; flex-wrap: wrap; gap: 0.375rem 0.875rem; align-items: center; margin-top: 0.5rem; }
.meter { display: inline-flex; align-items: center; gap: 0.5rem; color: var(--sub); font-size: 0.8125rem; font-weight: 600; white-space: nowrap; }
.meter-bar { display: inline-flex; gap: 2px; }
.meter-bar i { width: 0.75rem; height: 0.375rem; border-radius: 2px; background: var(--line-strong); }
.meter-bar i.on { background: var(--accent); }
.news-lines { display: grid; grid-template-columns: 6.5rem minmax(0, 1fr); gap: 0.25rem 0.75rem; margin-top: 0.625rem; font-size: 0.9375rem; }
.news-lines dt { color: var(--muted); font-weight: 700; }

/* card and entry details: listed at the end, shown in the drawer */
.library > h3 { margin: 1.75rem 0 0.75rem; font-size: 1.0625rem; font-weight: 800; }
.anchor { scroll-margin-top: 4.5rem; }
.anchor + .anchor { margin-top: 1rem; }
.library .detail { overflow: hidden; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; box-shadow: var(--shadow-1); }
.anchor:target > .detail { box-shadow: 0 0 0 2px var(--accent), var(--shadow-2); }
.detail-head { position: relative; padding: 1.5rem 1.5rem 1.25rem; border-bottom: 1px solid var(--line); }
.detail-head::before { content: ""; position: absolute; inset: 0 0 auto 0; height: 4px; background: var(--v-mark, var(--line-strong)); }
.detail-verdict { display: flex; flex-wrap: wrap; gap: 0.25rem 0.5rem; align-items: center; margin: 0; }
.verdict-do { color: var(--v-ink, var(--sub)); font-size: 0.875rem; font-weight: 700; }
.detail-verdict .judged { margin-left: auto; color: var(--muted); font-size: 0.8125rem; }
.detail-title { margin-top: 0.625rem; font-size: 1.375rem; font-weight: 800; line-height: 1.35; letter-spacing: -0.01em; }
.detail-title a { color: var(--ink); text-decoration-color: var(--line-strong); }
.detail-title a:hover { text-decoration-color: currentColor; }
.one-liner { margin: 0.25rem 0 0; color: var(--sub); }
.detail-head .tags { margin-top: 0.75rem; }
.source { margin: 0.625rem 0 0; font-size: 0.9375rem; }
.source b { margin-right: 0.5rem; color: var(--muted); font-size: 0.8125rem; }
.detail-body { display: grid; gap: 1.25rem; padding: 1.25rem 1.5rem 1.5rem; }
.detail-part h4, .block h4 { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.reason { max-width: var(--measure); margin: 0; }
.detail-part .why { margin-top: 0.625rem; }
.card-text { display: grid; gap: var(--space-section); min-width: 0; }
.card-text > .block, .card-text > .safety { margin: 0; }
.card-text > .block > h4, .safety > h4 { margin: 0 0 0.5rem; color: var(--ink); font-size: var(--text-subtitle); font-weight: 800; }
.block { margin: 0 0 1.25rem; }
.block > :last-child { margin-bottom: 0; }
.block-warn { padding: 0.875rem 1.125rem; border-radius: 12px; border-left: 4px solid var(--연구-mark); background: var(--status-unknown-bg); }
.block-faq ul { list-style: none; padding: 0; }
.block-faq li + li { margin-top: 0.625rem; }
.block-faq li > strong:first-child { display: block; margin: 0; }
.example { display: grid; gap: 0.5rem; padding: 0.875rem 1.125rem; border-radius: 12px; border: 1px solid var(--line); background: var(--page); }
.example > div { display: grid; grid-template-columns: 2.75rem minmax(0, 1fr); gap: 0.75rem; }
.example dt { color: var(--muted); font-size: var(--text-aux); font-weight: 800; line-height: var(--leading); }
.example dd ul { list-style: none; padding: 0; }
.example dd li { margin: 0; }
.safety { padding: 1rem 1.125rem; border-radius: 12px; border: 1px solid var(--line); border-left: 4px solid var(--s-ink); background: var(--page); }
.safety-line { display: flex; flex-wrap: wrap; gap: 0.375rem 0.625rem; align-items: center; margin: 0; font-weight: 700; }
.safety-advice { margin: 0.375rem 0 0; color: var(--sub); }
.safety-rows { margin-top: 0.75rem; }
.checks { list-style: none; display: grid; gap: 0.875rem; margin-top: 0.75rem; padding: 0; }
.checks .check { display: grid; grid-template-columns: 6.5rem minmax(0, 1fr); gap: 0.125rem 0.75rem; margin: 0; }
.check .status { justify-self: start; align-self: start; }
.check-name { font-weight: 800; }
.check-text, .check-numbers, .check-tags { grid-column: 2; margin: 0; }
.tag-list { list-style: none; display: flex; flex-wrap: wrap; gap: 0.25rem 0.75rem; margin: 0.375rem 0 0; padding: 0; color: var(--muted); font-size: var(--text-aux); overflow-wrap: anywhere; }
.check-numbers { color: var(--muted); font-size: var(--text-aux); font-variant-numeric: tabular-nums; }
.check-limit { margin: 0.875rem 0 0; color: var(--muted); font-size: var(--text-aux); }
.fold { border-top: 1px solid var(--line); padding-top: 0.875rem; }
.safety .fold, .fold.more { border-top: 0; padding-top: 0; }
.fold.more { margin-top: 0.375rem; }
.fold-body { display: grid; gap: 1rem; margin-top: 0.75rem; }
.detail-verdict .status { font-size: 0.75rem; }
.facts { padding: 0.75rem 1rem; border-radius: 12px; background: var(--page); font-size: 0.9375rem; }
.facts > div { display: grid; grid-template-columns: 5rem minmax(0, 1fr); gap: 0.5rem; padding: 0.1875rem 0; }
.facts dt { color: var(--muted); font-weight: 700; }
.meta { list-style: none; display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; color: var(--muted); font-size: 0.875rem; }
.meta .stale { color: var(--ink); font-weight: 700; }
.why > summary, .fold > summary {
  display: flex; align-items: center; gap: 0.4375rem; width: fit-content; color: var(--link); font-size: 0.9375rem; font-weight: 700;
  list-style: none; cursor: pointer;
}
.why > summary::-webkit-details-marker, .fold > summary::-webkit-details-marker { display: none; }
.why > summary::after, .fold > summary::after {
  content: ""; width: 0.4375rem; height: 0.4375rem; flex: none; border-right: 2px solid currentColor; border-bottom: 2px solid currentColor;
  transform: translateY(-2px) rotate(45deg);
}
.why[open] > summary::after, .fold[open] > summary::after { transform: translateY(2px) rotate(225deg); }
.why-body { margin-top: 0.625rem; padding: 0.875rem 1.125rem; border-radius: 12px; background: var(--page); font-size: 0.9375rem; }
.rule-line { display: flex; flex-wrap: wrap; gap: 0.125rem 0.625rem; align-items: baseline; margin: 0 0 0.5rem; }
.rule-no { font-weight: 800; }
.rule-when { font-weight: 700; }
.grounds { list-style: none; margin: 0; padding: 0; }
.grounds li { margin: 0; padding: 0.5rem 0; border-top: 1px solid var(--line); }
.grounds li:first-child { padding-top: 0; border-top: 0; }
.ground-head { display: flex; flex-wrap: wrap; gap: 0 0.625rem; align-items: baseline; margin: 0; }
.ground-q { font-weight: 700; }
.ground-a { font-weight: 800; }
.ground { margin: 0.125rem 0 0; color: var(--sub); overflow-wrap: anywhere; }
.answers { display: grid; grid-template-columns: minmax(0, 1fr) auto; }
.answers dt, .answers dd { padding: 0.3125rem 0; border-top: 1px solid var(--line); }
.answers dd { padding-left: 1rem; text-align: right; }
.answers strong { font-weight: 800; }
.detail-foot { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; padding: 0.75rem 1.5rem; border-top: 1px solid var(--line); background: var(--surface); }
.detail-foot .control { min-height: 2.5rem; padding: 0.25rem 1.125rem; font-size: 0.9375rem; font-weight: 700; }
.detail-foot .try { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.detail-foot .try:hover { filter: brightness(1.08); }

/* drawer */
.drawer {
  position: fixed; top: 0; right: 0; bottom: 0; z-index: 20; display: flex; flex-direction: column; width: min(36rem, 100%);
  background: var(--surface); border-left: 1px solid var(--line); box-shadow: var(--shadow-3);
}
.drawer:focus-visible { outline: none; }
.drawer-head {
  display: flex; align-items: center; justify-content: space-between; gap: 1rem; min-height: 3.25rem; padding: 0.5rem 1rem 0.5rem 1.5rem;
  border-bottom: 1px solid var(--line);
}
.drawer-head p { margin: 0; color: var(--muted); font-size: 0.875rem; font-weight: 700; }
.drawer-body { flex: 1 1 auto; overflow-y: auto; overscroll-behavior: contain; }
.drawer .detail { display: flex; flex-direction: column; min-height: 100%; }
.drawer .detail-head { padding-top: 1.375rem; }
.drawer .detail-head::before { display: none; }
.drawer .detail-body { flex: 1 1 auto; }
.drawer .detail-foot { position: sticky; bottom: 0; box-shadow: 0 -8px 16px -12px rgba(16, 24, 40, 0.25); }
.scrim { position: fixed; inset: 0; z-index: 15; background: rgba(8, 15, 30, 0.4); }
#close-drawer, #close-trial {
  min-height: 2.25rem; padding: 0.1875rem 1rem; border-radius: 999px; border: 1px solid var(--line-strong); background: var(--surface);
  font-weight: 700; cursor: pointer;
}
#close-drawer:hover, #close-trial:hover { border-color: var(--ink); }

/* try it */
.trial { margin-top: 0.25rem; }
.trial > summary { font-weight: 800; cursor: pointer; }
.trial-tool { margin: 0.75rem 0 0; }
.trial-step h4 { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.trial-step { margin: 1rem 0 0; padding-left: 0.875rem; border-left: 2px solid var(--line-strong); }
.trial-step p { margin: 0 0 0.375rem; }
.trial-step pre { margin: 0 0 0.5rem; padding: 0.75rem 1rem; border-radius: 12px; background: var(--page); font-size: 0.875rem; white-space: pre-wrap; overflow-wrap: anywhere; }
.trial-result { white-space: pre-wrap; overflow-wrap: anywhere; }


/* try-it popup */
dialog {
  position: static; width: 100%; max-width: 46rem; margin: 3rem auto 0; padding: 0; color: var(--ink); background: var(--surface);
  border: 1px solid var(--line); border-radius: 20px;
}
dialog:modal {
  position: fixed; width: calc(100% - 2rem); max-height: calc(100% - 2rem); margin: auto; overflow: auto;
  border-color: transparent; box-shadow: var(--shadow-3);
}
dialog::backdrop { background: rgba(8, 15, 30, 0.6); }
.help-head {
  display: flex; gap: 1rem; align-items: center; justify-content: space-between; padding: 1rem 1.5rem;
  border-bottom: 1px solid var(--line); background: var(--surface); border-radius: 20px 20px 0 0;
}
dialog:modal .help-head { position: sticky; top: 0; z-index: 1; }
.help-head h2 { font-size: 1.25rem; }
.help-body { padding: 0.25rem 1.5rem 1.75rem; }

/* criteria */
.criteria-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; align-items: start; }
.criteria .block { margin: 0; padding: 1.25rem 1.5rem 1.375rem; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); box-shadow: var(--shadow-1); }
.criteria-grid > .block:nth-child(-n+2), .criteria-grid > .block:nth-child(5) { grid-column: 1 / -1; }
.criteria h3 { margin: 0 0 0.75rem; font-size: 1.125rem; font-weight: 800; }
.criteria h4 { margin: 1.125rem 0 0.375rem; font-size: 1rem; font-weight: 800; }
.criteria .questions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 2rem; }
.criteria .questions h4 { margin-top: 0.875rem; }
.terms { display: grid; grid-template-columns: 7.5rem minmax(0, 1fr); gap: 0 0.75rem; }
.terms dt, .terms dd { margin: 0; padding: 0.625rem 0; border-top: 1px solid var(--line); }
.terms dt:first-of-type, .terms dt:first-of-type + dd { border-top: 0; padding-top: 0; }
.terms dt { font-weight: 800; }
.terms dd p { margin: 0; }
.terms .do { color: var(--sub); font-size: 0.875rem; }
.rules li:first-child { border-top: 0; padding-top: 0; }
.rules .badge { align-self: start; justify-self: start; }
.rules .badge { flex-shrink: 0; white-space: nowrap; }
.criteria .block > ul:not([class]) { list-style: none; margin-bottom: 0.5rem; color: var(--sub); }
.how ul { list-style: none; display: grid; gap: 0.5rem; counter-reset: how; }
.how li { counter-increment: how; display: grid; grid-template-columns: 1.625rem minmax(0, 1fr); gap: 0.625rem; }
.how li::before {
  content: counter(how); display: inline-grid; place-items: center; width: 1.625rem; height: 1.625rem; margin-top: 0.0625rem;
  border-radius: 50%; background: var(--chip); color: var(--chip-ink); font-size: 0.8125rem; font-weight: 800;
}
.meanings { list-style: none; font-size: 0.9375rem; }
.meanings > li { display: grid; grid-template-columns: 3.5rem minmax(0, 1fr); gap: 0.5rem; margin: 0.25rem 0; }
.meanings .yes-items { grid-column: 2; margin: 0; padding-left: 1.125rem; list-style: disc; }
.rules { list-style: none; }
.rules li { display: grid; grid-template-columns: 3.75rem 4.5rem minmax(0, 1fr); gap: 0.125rem 0.75rem; align-items: baseline; padding: 0.625rem 0; border-top: 1px solid var(--line); }
.rules .rule-when { grid-column: 2 / -1; }
.rules .rule-badge { grid-column: 2; }
.rules .rule-then { grid-column: 3; }

@media (min-width: 62rem) {
  .why-body .answers { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto; }
  .why-body .answers dd:nth-of-type(odd) { margin-right: 2.5rem; }
  .drawer .why-body .answers { grid-template-columns: minmax(0, 1fr) auto; }
  .drawer .why-body .answers dd:nth-of-type(odd) { margin-right: 0; }
}
@media (max-width: 75rem) {
  .hero-main { grid-template-columns: minmax(0, 1fr); padding: 1.5rem; }
  .scope { width: 100%; max-width: 29rem; margin: 0 auto; }
  .tiles { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .row { grid-template-columns: 4.75rem minmax(0, 12rem) minmax(0, 1fr) auto 0.5rem; }
  .row-meta { display: none; }
}
@media (max-width: 62rem) {
  .criteria-grid, .criteria .questions { grid-template-columns: minmax(0, 1fr); }
  .picks { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
  .app { grid-template-columns: minmax(0, 1fr); }
  .side { position: static; height: auto; border-right: 0; }
  .js .side {
    position: fixed; top: 0; bottom: 0; left: 0; z-index: 30; width: min(17.5rem, 86vw); height: auto;
    transform: translateX(-105%); visibility: hidden; box-shadow: var(--shadow-3);
  }
  .js.nav-open .side { transform: none; visibility: visible; }
  .js .appbar {
    position: sticky; top: 0; z-index: 6; display: flex; align-items: center; gap: 0.75rem; min-height: 3.25rem; padding: 0.375rem 1rem;
  }
  .topbar { position: static; gap: 0.5rem; padding: 0.625rem 1rem; }
  .filter { width: 100%; }
  .filter-name { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .topbar .choices { flex-wrap: nowrap; overflow-x: auto; max-width: 100%; padding-bottom: 0.125rem; scrollbar-width: none; }
  .topbar .control { flex: none; }
  #q { width: 100%; }
  .content { padding: 1.25rem 1rem 3rem; }
  h2 { font-size: 1.375rem; }
  .hero { border-radius: 16px; }
  .hero-main { gap: 0.875rem; padding: 1.125rem 1.125rem 1rem; }
  .statement { margin-top: 0.75rem; font-size: 1.375rem; }
  .statement span { display: inline; }
  .start { margin-top: 0.875rem; gap: 0.375rem 0.75rem; }
  .steps li { padding: 0.125rem 0.6875rem 0.125rem 0.1875rem; font-size: 0.875rem; }
  .steps li::before { width: 1.375rem; height: 1.375rem; }
  .axis { font-size: 14px; }
  .picks, .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; }
  .row {
    grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "badge name try" "line line line";
    gap: 0.125rem 0.625rem; padding: 0.625rem 1rem;
  }
  .row .badge { grid-area: badge; }
  .row-name { grid-area: name; }
  .row-marks { grid-area: try; }
  .row-line { grid-area: line; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; white-space: normal; font-size: 0.875rem; }
  .row-meta, .row-go { display: none; }
  .drawer { width: 100%; border-left: 0; }
  .detail-head, .detail-body { padding-left: 1.125rem; padding-right: 1.125rem; }
  .checks .check { grid-template-columns: minmax(0, 1fr); }
  .check-text, .check-numbers { grid-column: 1; }
  .detail-foot { padding: 0.625rem 1.125rem; }
  .news-lines { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .news-lines dd { margin-bottom: 0.375rem; }
  .criteria .block { padding: 1rem 1.125rem; }
  .terms { grid-template-columns: minmax(0, 1fr); }
  .terms dd { border-top: 0; padding-top: 0; }
  .check-tags { grid-column: 1; }
}
@media (prefers-reduced-motion: no-preference) {
  .blip { transition: opacity 200ms ease; }
  .blip circle { animation: blip @BLIP@ease-out both; }
  .sweep { animation: sweep @SWEEP@cubic-bezier(0.4, 0, 0.6, 1) @START@ infinite; }
  .drawer { animation: drawer-in 220ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .scrim { animation: fade-in 200ms ease-out; }
  .js .side { transition: transform 220ms ease, visibility 220ms; }
  .group > summary::before, .why > summary::after, .fold > summary::after { transition: transform 160ms ease; }
  .row, .tile { transition: background-color 120ms ease, box-shadow 160ms ease; }
  dialog:modal { animation: open-help 180ms ease-out; }
}
@keyframes sweep { 0% { transform: rotate(0deg); opacity: 0; } 10% { opacity: 1; } 88% { opacity: 1; } 100% { transform: rotate(180deg); opacity: 0; } }
@keyframes blip { from { opacity: 0; transform: scale(0.2); } to { opacity: 1; transform: scale(1); } }
@keyframes drawer-in { from { transform: translateX(2.5rem); opacity: 0; } to { transform: none; opacity: 1; } }
@keyframes fade-in { from { opacity: 0; } to { opacity: 1; } }
@keyframes open-help { from { opacity: 0; transform: translateY(0.5rem); } to { opacity: 1; transform: none; } }
[hidden] { display: none !important; }"""

STYLE = (STYLE.replace("@BLIP@", f"{round(BLIP_TIME * 1000)}ms ")
         .replace("@SWEEP@", f"{SWEEP_TIME:g}s ").replace("@START@", f"{SWEEP_START:g}s")) + "\n" + COPY_CSS
SCRIPT = """\
(function () {
  var body = document.body;
  var app = document.querySelector(".app");
  var side = document.getElementById("side");
  var menu = document.getElementById("menu");
  var filters = document.getElementById("filters");
  var query = document.getElementById("q");
  var count = document.getElementById("count");
  var library = document.getElementById("library");
  var drawer = document.getElementById("drawer");
  var drawerBody = drawer.querySelector(".drawer-body");
  var scrim = document.getElementById("scrim");
  var adminLink = document.getElementById("admin-link");
  var sections = document.querySelectorAll("main > section");
  var navLinks = document.querySelectorAll(".side a[data-route]");
  var items = document.querySelectorAll(".item");
  var notes = document.querySelectorAll(".empty");
  var groups = document.querySelectorAll(".group");
  var tagButtons = document.querySelectorAll("button[data-filter-tag]");
  var verdictButtons = document.querySelectorAll("button[data-filter-verdict]");
  var picks = document.querySelectorAll("a[data-pick]");
  var dots = document.querySelectorAll("a[data-jump]");
  var weekLinks = document.querySelectorAll("a[data-week]");
  var weekPanels = document.querySelectorAll("[data-week-panel]");
  var monthLinks = document.querySelectorAll("a[data-month]");
  var monthPanels = document.querySelectorAll("[data-month-panel]");
  var tryBox = document.getElementById("trial");
  var tryFill = tryBox ? tryBox.querySelector(".trial-fill") : null;
  var tryButtons = document.querySelectorAll("button[data-trial]");
  var chosen = { tag: "전체", verdict: "전체" };
  var texts = [];
  var dotOf = {};
  var current = "";
  var opened = null;
  var trigger = null;
  var clicked = false;
  var depth = 0;

  body.classList.add("js");
  library.hidden = true;
  filters.hidden = false;
  if (location.hostname === "127.0.0.1") {
    adminLink.hidden = false;
  }

  function decode(text) {
    try {
      return decodeURIComponent(text);
    } catch (error) {
      return "";
    }
  }

  function target(link) {
    var href = link.getAttribute("href") || "";
    return href.indexOf("#item/") === 0 ? decode(href.slice(6)) : "";
  }

  function searchText(node) {
    var copy = node.cloneNode(true);
    var skip = copy.querySelectorAll(".answers, .rule-line, .trial, .try, .safety");
    for (var s = 0; s < skip.length; s++) {
      skip[s].parentNode.removeChild(skip[s]);
    }
    return copy.textContent.toLowerCase();
  }

  for (var i = 0; i < items.length; i++) {
    var detail = target(items[i]) ? document.getElementById(target(items[i])) : null;
    texts.push(searchText(items[i]) + (detail ? " " + searchText(detail) : ""));
  }
  for (var d = 0; d < dots.length; d++) {
    dotOf[target(dots[d])] = dots[d];
  }

  function mark(element, name, on) {
    if (on) {
      element.classList.add(name);
    } else {
      element.classList.remove(name);
    }
  }

  function press(buttons, name, value) {
    for (var b = 0; b < buttons.length; b++) {
      buttons[b].setAttribute("aria-pressed", buttons[b].getAttribute(name) === value ? "true" : "false");
    }
  }

  function visibleIn(scope) {
    var inside = scope.querySelectorAll(".item");
    var seen = 0;
    for (var v = 0; v < inside.length; v++) {
      if (!inside[v].hidden) {
        seen += 1;
      }
    }
    return { all: inside.length, seen: seen };
  }

  function apply() {
    var words = query.value.trim().toLowerCase();
    var narrowed = chosen.tag !== "전체" || words !== "";
    var total = 0;
    var shown = 0;
    var matched = 0;
    var facet = {};
    for (var n = 0; n < items.length; n++) {
      var item = items[n];
      var listed = item.getAttribute("data-kind") === "verdict";
      var verdict = item.getAttribute("data-verdict");
      var tags = (item.getAttribute("data-tags") || "").split(" ");
      var tagOk = chosen.tag === "전체" || tags.indexOf(chosen.tag) >= 0 || tags.indexOf("공통") >= 0;
      var wordOk = words === "" || texts[n].indexOf(words) >= 0;
      var verdictOk = !listed || chosen.verdict === "전체" || verdict === chosen.verdict;
      item.hidden = !(tagOk && wordOk && verdictOk);
      if (listed) {
        total += 1;
        if (tagOk && wordOk) {
          matched += 1;
          facet[verdict] = (facet[verdict] || 0) + 1;
        }
        if (!item.hidden) {
          shown += 1;
        }
        if (dotOf[target(item)]) {
          mark(dotOf[target(item)], "off", item.hidden);
        }
      }
    }
    if (count) {
      count.textContent = "판정 목록 " + total + "건 가운데 " + shown + "건이 보인다";
    }
    for (var t = 0; t < verdictButtons.length; t++) {
      var value = verdictButtons[t].getAttribute("data-filter-verdict");
      var number = value === "전체" ? matched : (facet[value] || 0);
      verdictButtons[t].querySelector("b").textContent = number;
      mark(verdictButtons[t], "tile-zero", number === 0);
    }
    for (var g = 0; g < groups.length; g++) {
      var group = groups[g];
      var state = visibleIn(group);
      var label = group.querySelector(".group-count");
      if (label) {
        label.textContent = state.seen + "건";
      }
      var other = group.classList.contains("listed") && chosen.verdict !== "전체" &&
        group.getAttribute("data-group") !== chosen.verdict;
      group.hidden = other || (narrowed && state.seen === 0);
    }
    for (var e = 0; e < notes.length; e++) {
      var near = visibleIn(notes[e].parentNode);
      notes[e].hidden = near.all === 0 || near.seen > 0;
    }
  }

  function bind(buttons, name, key) {
    for (var b = 0; b < buttons.length; b++) {
      buttons[b].disabled = false;
      buttons[b].addEventListener("click", function () {
        chosen[key] = this.getAttribute(name);
        press(buttons, name, chosen[key]);
        apply();
      });
    }
  }

  bind(tagButtons, "data-filter-tag", "tag");
  bind(verdictButtons, "data-filter-verdict", "verdict");
  query.addEventListener("input", apply);
  for (var p = 0; p < picks.length; p++) {
    picks[p].addEventListener("click", function () {
      chosen.verdict = this.getAttribute("data-pick");
      press(verdictButtons, "data-filter-verdict", chosen.verdict);
      apply();
    });
  }
  apply();

  function pick(links, panels, name, value) {
    var found = "";
    for (var q = 0; q < panels.length; q++) {
      if (panels[q].getAttribute(name + "-panel") === value) {
        found = value;
      }
    }
    if (!found && panels.length) {
      found = panels[0].getAttribute(name + "-panel");
    }
    for (var r = 0; r < panels.length; r++) {
      panels[r].hidden = panels[r].getAttribute(name + "-panel") !== found;
    }
    for (var l = 0; l < links.length; l++) {
      if (links[l].getAttribute(name) === found) {
        links[l].setAttribute("aria-current", "true");
      } else {
        links[l].removeAttribute("aria-current");
      }
    }
    return found;
  }

  function setScrim() {
    scrim.hidden = !(opened || body.classList.contains("nav-open"));
  }

  function setNav(open) {
    mark(body, "nav-open", open);
    menu.setAttribute("aria-expanded", open ? "true" : "false");
    setScrim();
  }

  function show(name, sub) {
    var known = false;
    for (var s = 0; s < sections.length; s++) {
      if (sections[s].id === name) {
        known = true;
      }
    }
    if (!known) {
      name = "overview";
      sub = "";
    }
    if (name === "weeks") {
      sub = pick(weekLinks, weekPanels, "data-week", sub);
    } else if (name === "months") {
      sub = pick(monthLinks, monthPanels, "data-month", sub);
    } else {
      sub = "";
      pick(weekLinks, [], "data-week", "");
    }
    for (var u = 0; u < sections.length; u++) {
      sections[u].hidden = sections[u].id !== name;
    }
    for (var w = 0; w < navLinks.length; w++) {
      if (navLinks[w].getAttribute("data-route") === name) {
        navLinks[w].setAttribute("aria-current", "page");
      } else {
        navLinks[w].removeAttribute("aria-current");
      }
    }
    filters.hidden = name === "criteria";
    var route = sub ? name + "/" + sub : name;
    if (route !== current) {
      window.scrollTo(0, 0);
    }
    current = route;
    setNav(false);
  }

  function putBack() {
    if (!opened) {
      return;
    }
    var home = document.getElementById("item/" + opened.id);
    if (home) {
      home.appendChild(opened);
    }
    opened = null;
  }

  function markTrigger(on) {
    if (trigger && trigger.classList) {
      mark(trigger, "is-open", on);
    }
  }

  function rowFor(id) {
    var found = document.querySelectorAll("main > section:not([hidden]) a.row");
    for (var k = 0; k < found.length; k++) {
      if (target(found[k]) === id && found[k].offsetParent !== null) {
        return found[k];
      }
    }
    return null;
  }

  function openDrawer(article) {
    if (opened !== article) {
      putBack();
      opened = article;
      drawerBody.appendChild(article);
      drawer.setAttribute("aria-labelledby", article.getAttribute("aria-labelledby"));
    }
    drawer.hidden = false;
    app.inert = true;
    drawerBody.scrollTop = 0;
    markTrigger(true);
    setScrim();
    drawer.focus();
  }

  function closeDrawer() {
    if (!opened) {
      return;
    }
    var id = opened.id;
    putBack();
    drawer.hidden = true;
    app.inert = false;
    markTrigger(false);
    setScrim();
    var back = trigger || rowFor(id);
    if (back) {
      back.focus();
    } else {
      var heading = document.querySelector("main > section:not([hidden]) h2");
      if (heading) {
        heading.setAttribute("tabindex", "-1");
        heading.focus();
      }
    }
    trigger = null;
  }

  function route() {
    var hash = decode(location.hash.slice(1));
    var fromClick = clicked;
    clicked = false;
    var cut = hash.indexOf("/");
    var name = cut < 0 ? hash : hash.slice(0, cut);
    var sub = cut < 0 ? "" : hash.slice(cut + 1);
    if (name === "item") {
      var article = document.getElementById(sub);
      if (article && article.classList.contains("detail")) {
        depth = fromClick ? depth + 1 : Math.max(depth - 1, 0);
        if (!current) {
          var home = (article.getAttribute("data-home") || "overview").split("/");
          show(home[0], home[1] || "");
        }
        openDrawer(article);
        return;
      }
      name = "";
    }
    depth = 0;
    closeDrawer();
    show(name || "overview", sub);
  }

  function leave() {
    if (depth === 1) {
      history.back();
    } else if (depth > 1) {
      history.go(-depth);
    } else {
      history.replaceState(null, "", "#" + (current || "overview"));
      route();
    }
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest ? event.target.closest("a") : null;
    if (link && target(link)) {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) {
        return;
      }
      clicked = !opened || opened.id !== target(link);
      if (!drawer.contains(link)) {
        markTrigger(false);
        trigger = link;
      }
    }
  });
  document.addEventListener("keydown", function (event) {
    if (tryBox && tryBox.open) {
      return;
    }
    if (event.key === "Tab" && opened) {
      var stops = drawer.querySelectorAll("a[href], button:not([hidden]), summary, input, [tabindex='0']");
      var usable = [];
      for (var m = 0; m < stops.length; m++) {
        if (stops[m].offsetParent !== null) {
          usable.push(stops[m]);
        }
      }
      if (!usable.length) {
        return;
      }
      var first = usable[0];
      var last = usable[usable.length - 1];
      if (event.shiftKey && (document.activeElement === first || document.activeElement === drawer)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
      return;
    }
    if (event.key !== "Escape") {
      return;
    }
    if (body.classList.contains("nav-open")) {
      setNav(false);
      menu.focus();
    } else if (opened) {
      event.preventDefault();
      leave();
    }
  });
  document.getElementById("close-drawer").addEventListener("click", leave);
  scrim.addEventListener("click", function () {
    if (body.classList.contains("nav-open")) {
      setNav(false);
    } else {
      leave();
    }
  });
  menu.addEventListener("click", function () {
    setNav(!body.classList.contains("nav-open"));
  });
  side.addEventListener("click", function (event) {
    if (event.target.closest && event.target.closest("a")) {
      setNav(false);
    }
  });
  window.addEventListener("hashchange", route);
  route();
  window.addEventListener("load", function () {
    setTimeout(function () {
      if (!opened) {
        window.scrollTo(0, 0);
      }
    }, 0);
  });

  var step = document.querySelector("[data-step]");
  if (step) {
    step.classList.add("live");
    step.setAttribute("tabindex", "0");
    step.setAttribute("role", "button");
    var toFilters = function () {
      tagButtons[0].focus();
    };
    step.addEventListener("click", toFilters);
    step.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toFilters();
      }
    });
  }

  function copyText(button) {
    var pre = button.parentNode.querySelector("pre");
    var fail = function () {
      var range = document.createRange();
      range.selectNodeContents(pre);
      var selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "복사하지 못했다. 골라 둔 글을 직접 복사한다";
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(pre.textContent).then(function () {
        button.textContent = "복사했다";
      }, fail);
    } else {
      fail();
    }
  }

  function openTrial(id) {
    var card = document.getElementById(id);
    var source = card ? card.querySelector("details.trial > .trial-body") : null;
    if (!source) {
      return;
    }
    while (tryFill.firstChild) {
      tryFill.removeChild(tryFill.firstChild);
    }
    var copy = source.cloneNode(true);
    var copies = copy.querySelectorAll("button[data-copy]");
    for (var c = 0; c < copies.length; c++) {
      copies[c].hidden = false;
      copies[c].addEventListener("click", function () {
        copyText(this);
      });
    }
    tryFill.appendChild(copy);
    tryBox.showModal();
  }

  if (tryBox) {
    var foldedTrials = document.querySelectorAll("details.trial");
    for (var f = 0; f < foldedTrials.length; f++) {
      foldedTrials[f].hidden = true;
    }
    for (var y = 0; y < tryButtons.length; y++) {
      tryButtons[y].hidden = false;
      tryButtons[y].addEventListener("click", function () {
        openTrial(this.getAttribute("data-trial"));
      });
    }
    document.getElementById("close-trial").addEventListener("click", function () {
      tryBox.close();
    });
    tryBox.addEventListener("click", function (event) {
      if (event.target === tryBox) {
        tryBox.close();
      }
    });
  }
})();"""
ANSWER_KEYS = (("yes", "예"), ("no", "아니오"), ("unknown", "모름"))
INSTALL_TEXT = {"필요": "설치 필요", "불필요": "설치 없이 사용"}


def _anchor(label: str, url: str) -> str:
    """Build a link from text that is already escaped."""
    if not url.startswith(("http://", "https://")):
        return label
    return f'<a href="{url}" rel="noreferrer noopener" target="_blank">{label}</a>'


def link(text: str, url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return html.escape(text)
    return _anchor(html.escape(text), html.escape(url))


def load_issues(root: Path, items: list[dict], triage: list[dict], top: int = 10) -> list[dict]:
    issues_dir = root / "issues"
    weeks = []
    if issues_dir.is_dir():
        for path in issues_dir.iterdir():
            try:
                week_range(path.name)
            except ValueError:
                continue
            if path.is_dir():
                weeks.append(path.name)
    return [{"week": week, "cards": _with_evidence(read_cards(issues_dir / week / "cards"), issues_dir / week / "evidence"),
             "candidates": week_candidates(items, triage, week, top)} for week in sorted(weeks, reverse=True)]


def _with_evidence(cards: list[dict], folder: Path) -> list[dict]:
    """Each card with the evidence file named like it (issues/<week>/evidence/<card>.yaml); {} when absent or broken."""
    for card in cards:
        try:
            card["evidence"] = read_evidence(folder / (Path(card["file"]).stem + ".yaml"))
        except Exception:  # a hand-edited evidence file must not break the page
            card["evidence"] = {}
    return cards


def _e(value: object) -> str:
    return html.escape(str(value))


def _host(url: str) -> str:
    """The host name as the visible text of a source link; the whole address when it has none."""
    try:
        return urlsplit(url).hostname or url
    except ValueError:
        return url


def _badge(verdict: str) -> str:
    return f'<span class="badge v-{_e(verdict)}">{_e(verdict)}</span>'


def _facts(values: list[str]) -> str:
    """A row of chips; each value is already escaped."""
    cells = "".join(f'<li class="chip">{value}</li>' for value in values if value)
    return f'<ul class="tags">{cells}</ul>' if cells else ""


def _week_text(week: str) -> str:
    return week_label(week) if week else "초기 목록"


def entry_ids(entries: list[dict]) -> dict[str, str]:
    """Name -> the address id (`r-<slug>`) of each verdict-list entry, the same on every build.

    The slug is the lower-cased name with every run of characters that are not letters or digits (Hangul counts as
    letters) turned into one `-`, and with `-` trimmed from both ends; `entry` when nothing is left. When several
    names give one slug, they go by name and the second and later get `-2`, `-3`, skipping any number that is another name's own slug."""
    names = sorted({entry["name"] for entry in entries}, key=lambda name: (name.casefold(), name))
    slugs = {name: re.sub(r"[\W_]+", "-", name.lower()).strip("-") or "entry" for name in names}
    used = set()
    ids: dict[str, str] = {}
    for name in names:  # a suffix goes on until the id is free and is not another name's own slug
        slug = slugs[name]
        if slug in used:
            count = 2
            while f"{slug}-{count}" in used or f"{slug}-{count}" in slugs.values():
                count += 1
            slug = f"{slug}-{count}"
        used.add(slug)
        ids[name] = f"r-{slug}"
    return ids


def _frag(value: str) -> str:
    """An id as it goes after `#item/`: `%`, `#` and white space are percent-encoded; the script decodes them."""
    return "".join(f"%{ord(ch):02X}" if ch in "%#" or ch.isspace() else ch for ch in value)


def _rank(verdict: str) -> int:
    return VERDICTS.index(verdict) if verdict in VERDICTS else len(VERDICTS)


# -- radar scope ---------------------------------------------------------------


def scope_capacity(ring: int) -> int:
    """How many dots one ring holds: dots alternate between two tracks, so the inner track decides."""
    span = math.radians(ARC_FROM - ARC_TO)
    return int(2 * RING_TRACKS[ring][0] * span // DOT_STEP)


def scope_points(ring: int, count: int) -> list[tuple[float, float, float]]:
    """Where the dots of one ring go, left to right: (x, y, angle in degrees). Never more than the ring holds."""
    inner, outer = RING_TRACKS[ring]
    count = min(count, scope_capacity(ring))
    points = []
    for i in range(count):
        angle = ARC_FROM - (i + 0.5) / count * (ARC_FROM - ARC_TO)
        radius = (outer if i % 2 == 0 else inner) + (i * 7) % 5 - 2
        points.append((round(SCOPE_CX + radius * math.cos(math.radians(angle)), 1),
                       round(SCOPE_CY - radius * math.sin(math.radians(angle)), 1), angle))
    return points


def _scope(groups: list[tuple[str, list[dict]]], ids: dict[str, str]) -> list[str]:
    cx, cy, top = SCOPE_CX, SCOPE_CY, RING_RADII[-1]
    dome = f"M{cx - top} {cy}A{top} {top} 0 0 1 {cx + top} {cy}Z"
    stops, inner = [], 0
    for radius, tint in zip(RING_RADII, BAND_TINTS):           # hard steps: one flat tint per band
        stops += [f'<stop offset="{inner / top:.4f}" stop-color="#8fbcff" stop-opacity="{tint}"/>',
                  f'<stop offset="{radius / top:.4f}" stop-color="#8fbcff" stop-opacity="{tint}"/>']
        inner = radius
    lines = [f'<svg class="scope-svg" viewBox="0 0 {SCOPE_W} {SCOPE_H}" aria-hidden="true" focusable="false">',
             f'<defs><clipPath id="scope-dome"><path d="{dome}"/></clipPath>'
             f'<radialGradient id="scope-bands" cx="{cx}" cy="{cy}" r="{top}" gradientUnits="userSpaceOnUse">'
             + "".join(stops) + "</radialGradient>"
             f'<radialGradient id="scope-glow" cx="{cx}" cy="{cy}" r="{top}" gradientUnits="userSpaceOnUse">'
             '<stop offset="0" stop-color="#d9e8ff" stop-opacity="0.38"/>'
             '<stop offset="0.55" stop-color="#9cc3ff" stop-opacity="0.06"/>'
             '<stop offset="1" stop-color="#9cc3ff" stop-opacity="0"/></radialGradient>'
             f'<linearGradient id="scope-beam" gradientUnits="userSpaceOnUse" x1="{cx - top}" y1="{cy + 96}" '
             f'x2="{cx - top}" y2="{cy}"><stop offset="0" stop-color="#bfdcff" stop-opacity="0"/>'
             '<stop offset="1" stop-color="#bfdcff" stop-opacity="0.42"/></linearGradient></defs>',
             f'<path class="bands" d="{dome}" fill="url(#scope-bands)"/>',
             f'<path class="dome" d="{dome}" fill="url(#scope-glow)"/>']
    first = RING_RADII[0]
    for degrees in (30, 60, 90, 120, 150):
        cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        lines.append(f'<line class="spoke" x1="{cx + first * cos:.1f}" y1="{cy - first * sin:.1f}" '
                     f'x2="{cx + top * cos:.1f}" y2="{cy - top * sin:.1f}"/>')
    for beyond, length, thickness, every in TICKS:             # tick marks: a dashed arc outside the outer ring
        radius = top + beyond
        period = math.pi * radius * every / 180
        lines.append(f'<path class="ticks" d="M{cx - radius:g} {cy}A{radius:g} {radius:g} 0 0 1 {cx + radius:g} {cy}" '
                     f'stroke-width="{length}" stroke-dasharray="{thickness} {period - thickness:.3f}" '
                     f'stroke-dashoffset="{thickness / 2}"/>')
    lines.append('<g class="rings">')
    for index, radius in enumerate(RING_RADII):
        lines.append(f'<path class="ring ring-{index}" d="M{cx - radius} {cy}A{radius} {radius} 0 0 1 {cx + radius} {cy}"/>')
    lines += ["</g>", f'<line class="base" x1="0" y1="{cy}" x2="{SCOPE_W}" y2="{cy}"/>']
    trail = math.radians(30)
    bx, by = round(cx - top * math.cos(trail), 1), round(cy + top * math.sin(trail), 1)
    lines.append(f'<g clip-path="url(#scope-dome)"><g class="sweep">'
                 f'<path d="M{cx} {cy}L{bx} {by}A{top} {top} 0 0 1 {cx - top} {cy}Z" fill="url(#scope-beam)"/>'
                 f'<line x1="{cx}" y1="{cy}" x2="{cx - top}" y2="{cy}"/></g></g>')
    by_verdict = dict(groups)
    for ring, verdict in enumerate(VERDICTS):
        entries = by_verdict.get(verdict, [])
        for entry, (x, y, angle) in zip(entries, scope_points(ring, len(entries))):
            delay = SWEEP_START + SWEEP_TIME * (180 - angle) / 180
            lines.append(f'<a class="blip v-{_e(verdict)}" href="#item/{_e(_frag(ids[entry["name"]]))}" data-jump tabindex="-1">'
                         f'<circle cx="{x}" cy="{y}" r="{DOT_R}" style="animation-delay:{delay:.2f}s">'
                         f'<title>{_e(entry["name"])} ({_e(verdict)})</title></circle></a>')
    inner = 0
    for ring, verdict in enumerate(VERDICTS):
        middle = (inner + RING_RADII[ring]) / 2 if ring else 0
        inner = RING_RADII[ring]
        for x in ((cx,) if ring == 0 else (cx - middle, cx + middle)):
            lines.append(f'<text class="axis" x="{x:g}" y="{cy + 18}">{_e(verdict)}</text>')
    return lines + ["</svg>"]


# -- shell: side nav, filter bar, drawer --------------------------------------------


def _side(total: int, issues: list[dict], today: date) -> list[str]:
    counts = {"week": len(issues[0]["cards"]) if issues else 0, "weeks": len(issues), "radar": total}
    lines = ['<nav class="side" id="side" aria-label="구역">',
             '<div class="brand"><svg class="mark" viewBox="0 0 28 28" aria-hidden="true" focusable="false">'
             '<path d="M3 22a11 11 0 0 1 22 0" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M8.5 22a5.5 5.5 0 0 1 11 0" fill="none" stroke="#ffffff" stroke-opacity="0.65" stroke-width="2.2" '
             'stroke-linecap="round"/><circle cx="19.5" cy="10.5" r="2.6" fill="#57e39a"/></svg><h1>AX 레이더</h1></div>',
             '<ul class="nav-list">']
    for key, label, icon in NAV:
        number = f'<span class="nav-count">{counts[key]}</span>' if key in counts else ""
        lines.append(f'<li><a class="nav-link" href="#{key}" data-route="{key}">{ICON.format(icon)}'
                     f"<span>{label}</span>{number}</a>")
        if key == "weeks" and issues:
            lines.append('<ul class="nav-sub">' + "".join(
                f'<li><a href="#weeks/{_e(i["week"])}" data-week="{_e(i["week"])}">{_e(week_label(i["week"]))}</a></li>'
                for i in issues[:NAV_WEEKS]) + "</ul>")
        lines.append("</li>")
    lines += ["</ul>", '<div class="side-foot">', f"<p>화면 갱신 {today.isoformat()}</p>",
              f"<p>판정 {total}건, 주간 브리핑 {len(issues)}개</p>",
              f'<a id="admin-link" href="{ADMIN_URL}" rel="noopener noreferrer" target="_blank" hidden>'
              + ICON.format('<path d="M8 4H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1v-3M11 4h5v5M16 4l-7 7"/>')
              + "운영자 화면</a>", "</div>", "</nav>"]
    return lines


def _appbar() -> list[str]:
    """The small bar that opens the nav on narrow screens (shown only when the script runs)."""
    return ['<div class="appbar"><button type="button" id="menu" aria-controls="side" aria-expanded="false">'
            + ICON.format('<path d="M3.5 6h13M3.5 10h13M3.5 14h13"/>') + "메뉴</button>"
            '<span class="appbar-title">AX 레이더</span></div>']


def _filters() -> list[str]:
    def button(value: str) -> str:
        pressed = "true" if value == "전체" else "false"
        return (f'<button type="button" class="control" data-filter-tag="{_e(value)}" aria-pressed="{pressed}">'
                f"{_e(value)}</button>")

    return ['<div class="topbar" id="filters" role="search" aria-label="걸러 보기" hidden>',
            '<div class="filter"><span class="filter-name">직군</span>'
            f'<div class="choices" role="group" aria-label="직군">{"".join(button(tag) for tag in ("전체", *FILTER_TAGS))}'
            "</div></div>",
            '<div class="filter"><label for="q" class="filter-name">찾기</label>'
            '<input type="search" id="q" placeholder="이름이나 낱말"></div>', "</div>"]


def _drawer() -> list[str]:
    return ['<aside id="drawer" class="drawer" role="dialog" aria-modal="true" aria-label="자세히 보기" tabindex="-1" hidden>',
            '<div class="drawer-head"><p>자세히 보기</p><button type="button" id="close-drawer">닫기</button></div>',
            '<div class="drawer-body"></div>', "</aside>", '<div class="scrim" id="scrim" hidden></div>']


# -- rows -------------------------------------------------------------------------------


def _row(target: str, kind: str, verdict: str, tags: list, name: str, line: str = "", meta: str = "",
         tryable: bool = False, skill: bool = False) -> str:
    """One line: verdict chip, name, one-line summary, a note, and marks when the card can be tried or used as skills."""
    marks = ('<span class="row-skill">' + SKILL_BADGE + "</span>" if skill else "") + (
        '<span class="row-try">써 보기</span>' if tryable else "")
    try_mark = f'<span class="row-marks">{marks}</span>' if marks else "<span></span>"
    return (f'<a class="row item v-{_e(verdict)}" href="#item/{_e(_frag(target))}" data-kind="{kind}" '
            f'data-tags="{_e(" ".join(str(tag) for tag in tags))}" data-verdict="{_e(verdict)}">'
            f'{_badge(verdict)}<span class="row-name">{_e(name)}</span><span class="row-line">{_e(line)}</span>'
            f'<span class="row-meta">{_e(meta)}</span>{try_mark}<span class="row-go" aria-hidden="true"></span></a>')


def _shown_verdict(card: dict, overrides: dict[str, dict]) -> str:
    human = overrides.get(card["title"].casefold())
    return human["verdict"] if human else card["verdict"]


def _tryable(card: dict, overrides: dict[str, dict]) -> bool:
    return bool(card.get("trial")) and _shown_verdict(card, overrides) in TRY_VERDICTS


def _card_id(week: str, card: dict) -> str:
    return f"c-{week}-{card.get('slug') or Path(card['file']).stem}"


def _card_row(card: dict, overrides: dict[str, dict], week: str, kind: str = "card", meta: str = "",
              verdict: str = "", full: bool = True) -> str:
    return _row(_card_id(week, card), kind, verdict or _shown_verdict(card, overrides), card["tags"], card["title"],
                card["one_liner"] if full else "", meta, _tryable(card, overrides), bool(skill_repo(card.get("evidence"))))


SKILL_BADGE = "스킬로 바로 사용"
# Card body sections in reading order, each with the older names that count as it (cards written before v0.6.1).
CARD_SECTIONS = (("이런 일을 해 준다", ("무엇인가",)), ("이런 분께", ("업무 적용 분야",)), ("써 보면 이렇게", ()),
                 ("쓰기 전에 알아 둘 것", ("주의",)), ("시작하는 법", ("써 보려면",)), ("자주 묻는 질문", ()),
                 ("판정과 근거", ()), ("출처", ()))
SECTION_CLASS = {"쓰기 전에 알아 둘 것": "block block-warn", "자주 묻는 질문": "block block-faq"}
EXAMPLE_LABELS = ("입력", "결과")
CHECK_ORDER = ("read", "unknown", "ok", "na")      # inside "안전한가", what needs a reader comes first
REPO_ADDRESS = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:[/?#].*)?")


def _skill_use(kind: str, count: int | None, url: str) -> list[str]:
    """The drawer part for a repository that works as skills: the count and how to install it."""
    lines = ['<section class="detail-part skill-use">', f"<h4>{SKILL_BADGE}</h4>"]
    if count is not None:
        lines.append(f"<p>SKILL.md 폴더 {count}개</p>")
    found = REPO_ADDRESS.fullmatch(url)
    if found:
        owner, repo = found.groups()
        if kind == "marketplace":
            lines.append(render_text(f"```\n/plugin marketplace add {owner}/{repo}\n```"))
        elif kind == "plugin":
            lines.append(f'<p>설치 방법은 {link("저장소의 플러그인 안내", f"https://github.com/{owner}/{repo}#readme")}를 따른다.</p>')
        else:
            lines += [render_text(f"```\ngit clone https://github.com/{owner}/{repo}\n```"),
                      "<p>내려받은 폴더에서 SKILL.md가 든 폴더를 <code>~/.claude/skills/</code>에 복사한다.</p>"]
    return lines + ["</section>"]


def _tags_text(tags: list) -> str:
    return ", ".join(str(tag) for tag in tags)


def _card_groups(cards: list[dict], overrides: dict[str, dict], week: str) -> list[str]:
    """A week's cards as folding groups, one per verdict that has cards."""
    lines = []
    verdicts = sorted({_shown_verdict(c, overrides) for c in cards}, key=lambda v: (_rank(v), v))
    for verdict in verdicts:
        group = [c for c in cards if _shown_verdict(c, overrides) == verdict]
        lines += [f'<details class="group" data-group="{_e(verdict)}" open>',
                  f'<summary>{_badge(verdict)}<span class="group-count">{len(group)}건</span>'
                  f'<span class="group-note">{_e(VERDICT_SHORT.get(verdict, ""))}</span></summary>',
                  '<div class="rows">', *(_card_row(c, overrides, week, meta=_tags_text(c["tags"])) for c in group),
                  "</div>", "</details>"]
    return lines


# -- overview -----------------------------------------------------------------------------


def _overview(groups: list[tuple[str, list[dict]]], ids: dict[str, str], latest: dict | None,
              overrides: dict[str, dict], today: date) -> list[str]:
    counts = {verdict: len(group) for verdict, group in groups}
    drawn = sum(min(counts.get(verdict, 0), scope_capacity(ring)) for ring, verdict in enumerate(VERDICTS))
    crowded = f' <span class="crowded">{SCOPE_CROWDED}</span>' if drawn < sum(counts.get(v, 0) for v in VERDICTS) else ""
    edition = (f'<p class="edition"><span>{_e(week_label(latest["week"]))}</span>'
               f'<span>{_e(week_span(latest["week"]))}</span></p>') if latest else ""
    lines = ['<section id="overview">', '<div class="hero">', '<div class="hero-main">', '<div class="hero-text">',
             f'<div class="hero-top">{edition}<a class="help-link" href="#criteria">{ICON.format(HELP_ICON)}'
             "판정 기준 보기</a></div>",
             '<h2 class="statement">' + " ".join(f"<span>{_e(part)}</span>" for part in STATEMENT) + "</h2>",
             '<div class="start"><h3>처음이라면</h3><ol class="steps">'
             + "".join(f'<li><a href="{href}">{_e(step)}</a></li>' if href else f"<li><span data-step>{_e(step)}</span></li>"
                       for step, href in STEPS) + "</ol></div>", "</div>",
             '<figure class="scope">', *_scope(groups, ids),
             '<ul class="scope-legend">'
             + "".join(f'<li><span class="dot v-{_e(v)}"></span>{_e(v)} <b>{counts.get(v, 0)}</b></li>' for v in VERDICTS)
             + "</ul>", f"<figcaption>{SCOPE_CAPTION}{crowded}</figcaption>", "</figure>", "</div>", "</div>",
             '<ul class="picks">']
    for verdict in VERDICTS:
        number = counts.get(verdict, 0)
        zero = " tile-zero" if number == 0 else ""
        lines.append(f'<li><a class="tile pick v-{_e(verdict)}{zero}" href="#radar" data-pick="{_e(verdict)}">'
                     f'<span class="tile-name"><span class="dot v-{_e(verdict)}"></span>{_e(verdict)}</span>'
                     f'<span class="tile-count"><b>{number}</b>건</span>'
                     f'<span class="tile-do">{_e(VERDICT_SHORT.get(verdict, ""))}</span></a></li>')
    lines.append("</ul>")
    if latest:
        title = "이번 주 새로 들어온 것" if latest["week"] == iso_week(today) else "최근 들어온 것"
        cards = sorted(latest["cards"], key=lambda c: _rank(_shown_verdict(c, overrides)))[:OVERVIEW_ROWS]
        lines.append(f'<h3 class="sub-head"><span>{title}</span>'
                     f'<a class="more-link" href="#week">전체 보기 {len(latest["cards"])}건</a></h3>')
        if cards:
            lines += ["<div>", '<div class="rows">',
                      *(_card_row(c, overrides, latest["week"], meta=week_label(latest["week"])) for c in cards),
                      "</div>", EMPTY_NOTE, "</div>"]
        else:
            lines.append('<p class="none">아직 소개 카드가 없다.</p>')
    return lines + ["</section>"]


# -- this week, weeks, months ------------------------------------------------------------------


def _news(c: dict) -> list[str]:
    chips = [_e(c["kind"]), *(_e(tag) for tag in c["tags"]), "설치 필요" if c["installable"] else "설치 없이 사용"]
    try:
        level = max(0, min(5, int(c["relevance"])))
    except (TypeError, ValueError):
        level = 0
    bar = "".join('<i class="on"></i>' if step < level else "<i></i>" for step in range(5))
    return [f'<div class="item news" data-kind="news" data-tags="{_e(" ".join(str(t) for t in c["tags"]))}">',
            f'<p class="news-title">{link(c["title"], c["url"])}</p>',
            f'<div class="news-meta">{_facts(chips)}'
            f'<span class="meter"><span class="meter-bar" aria-hidden="true">{bar}</span>'
            f'관련도 {_e(c["relevance"])}/5</span></div>',
            f'<dl class="news-lines"><dt>요약</dt><dd>{_e(c["summary_ko"])}</dd>'
            f'<dt>업무 연관성</dt><dd>{_e(c["reason"])}</dd></dl>', "</div>"]


def _week_of(week: str, count: int) -> str:
    return (f'<p class="week-of"><b>{_e(week_label(week))}</b><span>({_e(week_span(week))})</span>'
            f"<span>{count}건</span></p>")


def _week_body(issue: dict, overrides: dict[str, dict], today: date) -> list[str]:
    week = issue["week"]
    lines = [f'<h3 class="sub-head">소개 카드 {len(issue["cards"])}건</h3>']
    if issue["cards"]:
        lines += ['<div class="week-cards">', *_card_groups(issue["cards"], overrides, week), EMPTY_NOTE, "</div>"]
    else:
        lines.append('<p class="none">아직 소개 카드가 없다.</p>')
    lines.append(f'<h3 class="sub-head">눈여겨볼 소식 {len(issue["candidates"])}건</h3>')
    if issue["candidates"]:
        lines += ['<div class="news-list">', *(line for c in issue["candidates"] for line in _news(c)), EMPTY_NOTE, "</div>"]
    elif week == iso_week(today):
        lines.append('<p class="none">이 주에는 관련도 3 이상인 소식이 없다.</p>')
    else:
        lines.append(f'<p class="none">{NO_NEWS_YET}</p>')
    return lines


def _week_section(issues: list[dict], overrides: dict[str, dict], today: date) -> list[str]:
    if not issues:
        return ['<section id="week">', '<div class="section-head"><h2>이번 주 소개 카드</h2></div>',
                '<p class="none">아직 주간 브리핑이 없다.</p>', "</section>"]
    latest = issues[0]
    title = "이번 주 소개 카드" if latest["week"] == iso_week(today) else "최근 소개 카드"
    return ['<section id="week">', f'<div class="section-head"><h2>{title}</h2>'
            f'{_week_of(latest["week"], len(latest["cards"]))}</div>',
            '<p class="lead">가장 최근 주차에 고른 도구와 눈여겨볼 소식이다. 줄을 누르면 오른쪽에 카드 전체가 열린다.</p>',
            *_week_body(latest, overrides, today), "</section>"]


def _weeks_section(issues: list[dict], overrides: dict[str, dict], today: date) -> list[str]:
    lines = ['<section id="weeks">', '<div class="section-head"><h2>주차별</h2></div>']
    if not issues:
        return lines + ['<p class="none">아직 주간 브리핑이 없다.</p>', "</section>"]
    lines += ['<p class="lead">주차를 고르면 그 주에 고른 도구와 눈여겨볼 소식이 보인다.</p>',
              '<div class="choices switch" role="group" aria-label="주차">'
              + "".join(f'<a class="control" href="#weeks/{_e(i["week"])}" data-week="{_e(i["week"])}">'
                        f'{_e(week_label(i["week"]))}</a>' for i in issues) + "</div>"]
    for issue in issues:
        lines += [f'<div class="week-panel" id="weeks/{_e(issue["week"])}" data-week-panel="{_e(issue["week"])}">',
                  _week_of(issue["week"], len(issue["cards"])), *_week_body(issue, overrides, today), "</div>"]
    return lines + ["</section>"]


def _months_section(issues: list[dict], entries: list[dict], overrides: dict[str, dict]) -> list[str]:
    lines = ['<section id="months">', '<div class="section-head"><h2>월별 추천</h2></div>']
    if not any(issue["cards"] for issue in issues):
        return lines + ['<p class="none">아직 월별 추천이 없다.</p>', "</section>"]
    named = {e["name"].casefold(): e["verdict"] for e in entries}
    months: dict[str, list[dict]] = {}
    for issue in issues:                                  # newest week first, so rows keep that order
        rows = months.setdefault(month_of_week(issue["week"]), [])
        for card in issue["cards"]:
            key = card["title"].casefold()
            verdict = overrides[key]["verdict"] if key in overrides else named.get(key, card["verdict"])
            rows.append({"card": card, "verdict": verdict, "week": issue["week"]})
    ordered = sorted(months, reverse=True)
    lines += ['<p class="lead">달마다 그 달 주차의 카드를 판정 순으로 모았다. 기본은 가장 최근 달이다.</p>',
              '<div class="choices switch" role="group" aria-label="달">'
              + "".join(f'<a class="control" href="#months/{_e(m)}" data-month="{_e(m)}">{_e(month_label(m))}</a>'
                        for m in ordered) + "</div>"]
    for month in ordered:
        lines.append(f'<div class="month-panel" id="months/{_e(month)}" data-month-panel="{_e(month)}">')
        if not months[month]:
            lines += ['<p class="none">이 달에는 소개한 카드가 없다.</p>', "</div>"]
            continue
        for name, verdicts in MONTH_GROUPS:
            rows = sorted((r for r in months[month] if r["verdict"] in verdicts),
                          key=lambda r: verdicts.index(r["verdict"]))
            full = verdicts[0] != "참고"
            lines += ['<div class="group month-group">',
                      f'<h3 class="group-head">{name}<span class="group-count">{len(rows)}건</span></h3>']
            if rows:
                lines += ['<div class="rows">', *(_card_row(r["card"], overrides, r["week"], "month", week_label(r["week"]),
                                                            r["verdict"], full) for r in rows), "</div>", EMPTY_NOTE]
            else:
                lines.append('<p class="none">이 달에는 아직 없다.</p>')
            lines.append("</div>")
        lines.append("</div>")
    return lines + ["</section>"]


# -- verdict list -------------------------------------------------------------------------


def _answer(value: str) -> str:
    return _e(value) if value == "예" else f"<strong>{_e(value)}</strong>"


SOURCE_ADDRESS = re.compile(r"(?<!\]\()https?://[^\s<>\"'`)\]]+")


def _ground_html(text: str) -> str:
    """A card's sentence of grounds as one line of HTML; every address in it becomes the link word 출처."""
    def short(match: re.Match) -> str:
        url = match.group(0).rstrip(".,;:!?")
        return f"[출처]({url})" + match.group(0)[len(url):]
    one = render_text("- " + SOURCE_ADDRESS.sub(short, text.strip()))
    return re.sub(r"^<ul>\n<li>|</li>\n</ul>$", "", one)


def _split_grounds(texts: list[str]) -> tuple[dict[str, str], list[str]]:
    """The "판정과 근거" text of a card, split into the line of each of the six questions (by the question's
    name, without the answer word) and the text that is left over."""
    questions = {c["question"]: c["id"] for c in CRITERIA}
    grounds: dict[str, str] = {}
    left: list[str] = []
    for text in texts:
        rest: list[str] = []
        last = None
        for line in text.splitlines():
            found = re.fullmatch(r"\s*[-*] (.+?): (.*)", line)
            if found and found.group(1) in questions and questions[found.group(1)] not in grounds:
                last = questions[found.group(1)]
                grounds[last] = re.sub(r"^(?:예|아니오|모름)\.?\s*", "", found.group(2)).strip()
            elif last and line.startswith((" ", "\t")) and line.strip():
                grounds[last] += " " + line.strip()
            else:
                last = None
                rest.append(line)
        left.append("\n".join(rest))
    return grounds, [text for text in left if text.strip()]


def _rule_detail(rule: int | None, rule_text: str, criteria: dict, grounds: dict[str, str] | None = None) -> list[str]:
    """The rule that decided, then the six numbered answers; answers other than 예 are bold. With the card's
    grounds each question shows once: its answer, then its sentence."""
    lines = []
    if rule in RULE_CONDITIONS:
        lines.append(f'<p class="rule-line"><span class="rule-no">규칙 {rule}</span>'
                     f'<span class="rule-when">{_e(RULE_CONDITIONS[rule])}</span><span>{_e(rule_text)}</span></p>')
    if grounds:
        lines.append('<ul class="grounds">')
        for number, c in enumerate(CRITERIA, start=1):
            ground = grounds.get(c["id"])
            lines.append(f'<li><p class="ground-head"><span class="ground-q">{number}. {_e(c["question"])}</span>'
                         f'<span class="ground-a">{_answer(str(criteria.get(c["id"], "")))}</span></p>'
                         + (f'<p class="ground">{_ground_html(ground)}</p>' if ground else "") + "</li>")
        return lines + ["</ul>"]
    lines.append('<dl class="answers">')
    lines += [f"<dt>{number}. {_e(c['question'])}</dt><dd>{_answer(str(criteria.get(c['id'], '')))}</dd>"
              for number, c in enumerate(CRITERIA, start=1)]
    return lines + ["</dl>"]


def _why(human: bool, rule: int | None, rule_text: str, criteria: dict, grounds: dict[str, str] | None = None) -> list[str]:
    lines = ['<details class="why">', "<summary>왜 이 판정인가</summary>", '<div class="why-body">']
    if human or not criteria:
        return lines + ["<p>사람이 정한 판정이다.</p>", "</div>", "</details>"]
    return lines + _rule_detail(rule, rule_text, criteria, grounds) + ["</div>", "</details>"]


def _tile(value: str, count: int, action: str) -> str:
    mark = f'<span class="dot v-{_e(value)}"></span>' if value != "전체" else ""
    pressed = "true" if value == "전체" else "false"
    zero = " tile-zero" if count == 0 else ""
    return (f'<button type="button" class="tile{zero}" data-filter-verdict="{_e(value)}" aria-pressed="{pressed}" disabled>'
            f'<span class="tile-name">{mark}{_e(value)}</span>'
            f'<span class="tile-count"><b>{count}</b>건</span><span class="tile-do">{_e(action)}</span></button>')


def _radar_section(groups: list[tuple[str, list[dict]]], ids: dict[str, str], tries: dict[str, str],
                   skills: dict[str, tuple]) -> list[str]:
    total = sum(len(group) for _, group in groups)
    lines = ['<section id="radar">', '<div class="section-head"><h2>판정 목록</h2></div>']
    if not total:
        return lines + ['<p class="none">아직 판정이 없다.</p>', "</section>"]
    lines += ['<p class="lead">지금까지 살펴본 도구와 판정이다. 판정을 누르면 그 판정만 보이고, 줄을 누르면 근거가 열린다.</p>',
              '<div class="tiles" role="group" aria-label="판정">', _tile("전체", total, "모두 본다"),
              *(_tile(verdict, len(group), VERDICT_SHORT.get(verdict, "")) for verdict, group in groups), "</div>",
              f'<p id="count">판정 목록 {total}건 가운데 {total}건이 보인다</p>']
    for verdict, group in groups:
        meaning = VERDICT_INFO.get(verdict)
        note = f'<span class="group-note">{_e(meaning[0])}. {_e(meaning[1])}.</span>' if meaning else ""
        lines += [f'<details class="group listed" data-group="{_e(verdict)}" open>',
                  f'<summary>{_badge(verdict)}<span class="group-count">{len(group)}건</span>{note}</summary>']
        if group:
            lines.append('<div class="rows">')
            for entry in group:
                tryable = bool(tries.get(entry["name"].casefold())) and entry["verdict"] in TRY_VERDICTS
                lines.append(_row(ids[entry["name"]], "verdict", entry["verdict"], entry["tags"], entry["name"],
                                  entry["what"], _tags_text(entry["tags"]), tryable, entry["name"].casefold() in skills))
            lines.append("</div>")
        else:
            lines.append(f'<p class="none">아직 {_e(verdict)} 판정을 받은 것이 없다.</p>')
        lines.append("</details>")
    return lines + [LIST_EMPTY_NOTE, "</section>"]


# -- details: the full card behind each row ------------------------------------------------


def _try_button(card_id: str) -> str:
    return f'<button type="button" class="control try" data-trial="{_e(card_id)}" hidden>바로 써 보기</button>'


def _open_questions(card: dict) -> list[str]:
    """The questions 1-5 still answered 모름, as the study card's try instruction lists them."""
    try:
        steps = next_steps(card["criteria"])["steps"]
    except ValueError:
        return []
    return [f"질문 {step['number']}({step['question']})" for step in steps if step["current"] == "모름" and step["number"] <= 5]


def _copy_step(title: str, text: str) -> list[str]:
    return ['<section class="trial-step">', f"<h4>{title}</h4>", f"<pre>{_e(text)}</pre>",
            '<button type="button" class="control" data-copy hidden>복사</button>', "</section>"]


def _commands_section(card: dict, css: str) -> list[str]:
    trial = card["trial"]
    commands = "\n".join(["```", *trial["setup"], trial["check"].strip(), "```"])
    return [f'<section class="{css}">', "<h4>설치와 확인 명령</h4>", render_text(commands), "</section>"]


def _trial_details(card: dict, verdict: str) -> list[str]:
    """The try-it text folded into the card (read as is without script; the popup copies it)."""
    trial = card["trial"]
    questions = _open_questions(card) if verdict == "연구" else []
    lines = ['<details class="trial">', "<summary>바로 써 보기</summary>", '<div class="trial-body">',
             f'<p class="trial-tool"><strong>{_e(card["title"])}</strong> {_badge(verdict)}</p>']
    if questions:
        lines += ["<p>아직 확인이 남은 도구다. 남은 것:</p>", "<ul>" + "".join(f"<li>{_e(q)}</li>" for q in questions) + "</ul>"]
    lines += ['<section class="trial-step">', "<h4>미리 해 본 결과</h4>"]
    if "verified" in trial:
        lines += [f"<p>확인한 날: {_e(trial['verified'])}</p>", f"<p>환경: {_e(trial['verified_on'])}</p>",
                  f'<div class="trial-result">{render_text(trial["verified_result"])}</div>']
    else:
        lines.append("<p>아직 설치해 검증하지 않았다.</p>")
    lines.append("</section>")
    lines += _copy_step("내 PC에 설치하고 점검하기", agent_prompt(card, verdict, questions))
    lines += _copy_step("써 보기 예시", trial["prompt"])
    # The setup and check commands are shown once, in the card body just above; not again here.
    return lines + ["</div>", "</details>"]


def _card_parts(body: str) -> tuple[str, dict[str, list[str]], list[tuple[str, str]]]:
    """The text before the first `## ` heading, the text of each known section by its new name (old names count as
    the new one), and the other sections in file order."""
    lead: list[str] = []
    chunks: list[tuple[str, list[str]]] = []
    for line in body.splitlines():
        if line.startswith("## "):
            chunks.append((line[3:].strip(), []))
        elif chunks:
            chunks[-1][1].append(line)
        else:
            lead.append(line)
    slot_of = {old: name for name, olds in CARD_SECTIONS for old in (name, *olds)}
    slots: dict[str, list[str]] = {}
    extra: list[tuple[str, str]] = []
    for name, text in chunks:
        if name in slot_of:
            slots.setdefault(slot_of[name], []).append("\n".join(text))
        else:
            extra.append((name, "\n".join(text)))
    return "\n".join(lead), slots, extra


def _example(text: str) -> str:
    """`입력:` and `결과:` lines as a labelled box (a text stand-in for a screenshot); other lines as usual."""
    pairs: list[tuple[str, list[str]]] = []
    rest: list[str] = []
    current: list[str] | None = None
    for line in text.splitlines():
        label, sep, value = line.strip().partition(":")
        if sep and label in EXAMPLE_LABELS:
            current = [value.strip()]
            pairs.append((label, current))
        elif line.strip() and current is not None:
            current.append(line.strip())
        else:
            current = None
            rest.append(line)
    if not pairs:
        return render_text(text)
    box = "".join(f"<div><dt>{_e(label)}</dt><dd>{render_text(' '.join(lines))}</dd></div>" for label, lines in pairs)
    return f'<dl class="example">{box}</dl>' + render_text("\n".join(rest))


CAUTIONS = "쓰기 전에 알아 둘 것"
CAUTIONS_SHOWN = 4                 # a list longer than CAUTIONS_SHOWN + 1 shows this many; the rest sits in a fold


def _fold_long_list(rendered: str) -> str:
    """The first bullet list of rendered text; with more than CAUTIONS_SHOWN + 1 items, the first CAUTIONS_SHOWN
    stay and the rest go in a "더 보기" fold."""
    found = re.search(r"<ul>\n(.*?)\n</ul>", rendered, re.S)
    items = re.findall(r"<li>.*?</li>", found.group(1), re.S) if found else []
    if len(items) <= CAUTIONS_SHOWN + 1:
        return rendered
    shown, rest = items[:CAUTIONS_SHOWN], items[CAUTIONS_SHOWN:]
    folded = (f'<ul>\n{chr(10).join(shown)}\n</ul>\n<details class="fold more"><summary>더 보기({len(rest)}개)</summary>'
              f'\n<ul>\n{chr(10).join(rest)}\n</ul>\n</details>')
    return rendered[:found.start()] + folded + rendered[found.end():]


def _block(name: str, text: str) -> str:
    inner = _example(text) if name == "써 보면 이렇게" else render_text(text)
    if name == CAUTIONS:
        inner = _fold_long_list(inner)
    return f'<section class="{SECTION_CLASS.get(name, "block")}"><h4>{_e(name)}</h4>{inner}</section>'


def _blocks(slots: dict[str, list[str]], *names: str) -> list[str]:
    return [_block(name, text) for name in names for text in slots.get(name, [])]


def _safety_signal(report: dict) -> str:
    level = report["level"]
    return f'<span class="status s-{level}">안전 점검: {_e(safety.LABELS[level])}</span>'


def _safety(report: dict, with_rows: bool) -> list[str]:
    """The "안전한가" part: the signal, one headline and one thing to do; the four checks folded below."""
    level = report["level"]
    lines = [f'<section class="safety s-{level}">', "<h4>안전한가</h4>",
             f'<p class="safety-line"><span class="status s-{level}">{_e(safety.LABELS[level])}</span>'
             f"<span>{_e(report['headline'])}</span></p>", f'<p class="safety-advice">{_e(safety.ADVICE[level])}</p>']
    if with_rows:
        rows = sorted(report["rows"], key=lambda row: CHECK_ORDER.index(row["state"]))
        lines += ['<details class="fold safety-rows">', "<summary>점검 항목 보기</summary>", '<ul class="checks">']
        for row in rows:
            lines.append(f'<li class="check"><span class="status s-{row["state"]}">'
                         f'{_e(safety.STATE_LABELS[row["state"]])}</span><b class="check-name">{_e(row["name"])}</b>'
                         f'<p class="check-text">{_e(row["text"])}</p>'
                         + (f'<p class="check-numbers">{_e(row["numbers"])}</p>' if row["numbers"] else "")
                         + (f'<details class="fold check-tags"><summary>분석기가 찾은 표시 {len(row["tags"])}개 보기</summary>'
                            '<ul class="tag-list">' + "".join(f"<li>{_e(tag)}</li>" for tag in row["tags"])
                            + "</ul></details>" if row["tags"] else "") + "</li>")
        lines += ["</ul>", f'<p class="check-limit">{_e(safety.LIMITS)}</p>', "</details>"]
    return lines + ["</section>"]


def _detail_open(detail_id: str, verdict: str, home: str) -> list[str]:
    return [f'<div class="anchor" id="item/{_e(detail_id)}">',
            f'<article class="detail v-{_e(verdict)}" id="{_e(detail_id)}" aria-labelledby="{_e(detail_id)}-title" '
            f'data-home="{_e(home)}">']


def _card_detail(card: dict, overrides: dict[str, dict], week: str, home: str, today: date) -> list[str]:
    """One card in reading order: what it does, for whom, an example, cautions, safety, how to start, questions;
    the verdict with its grounds and the sources folded at the end."""
    human = overrides.get(card["title"].casefold())
    verdict, judged = (human["verdict"], "사람 판정") if human else (card["verdict"], "AI 판정")
    card_id = _card_id(week, card)
    tryable = _tryable(card, overrides)
    evidence = card.get("evidence")
    report = safety.summarize(evidence, card["url"], today)
    lead, slots, extra = _card_parts(card["body"])
    chips = [_e(INSTALL_TEXT.get(card["install"], "")), f"처음 써 보는 데 약 {_e(card['time'])}" if card["time"] else "",
             *(_e(tag) for tag in card["tags"]), _e(week_label(week))]
    lines = [*_detail_open(card_id, verdict, home), '<header class="detail-head">',
             f'<p class="detail-verdict">{_badge(verdict)}<span class="verdict-do">{_e(VERDICT_SHORT.get(verdict, ""))}</span>'
             f'{_safety_signal(report)}<span class="judged">{judged}</span></p>',
             f'<h3 class="detail-title" id="{_e(card_id)}-title">{_e(card["title"])}</h3>',
             f'<p class="one-liner">{_e(card["one_liner"])}</p>', _facts(chips)]
    if card["url"]:
        lines.append(f'<p class="source"><b>주소</b>{link(_host(card["url"]), card["url"])}</p>')
    lines += ["</header>", '<div class="detail-body">', '<div class="card-text prose">']
    if lead.strip():
        lines.append(f'<section class="block">{render_text(lead)}</section>')
    lines += _blocks(slots, "이런 일을 해 준다", "이런 분께", "써 보면 이렇게", "쓰기 전에 알아 둘 것")
    lines += _safety(report, bool(evidence) and isinstance(evidence, dict))
    lines += _blocks(slots, "시작하는 법")
    skill = skill_repo(evidence)
    if skill:
        lines += _skill_use(skill[0], skill[1], card["url"])
    if tryable:
        lines += _commands_section(card, "detail-part")
        lines += _trial_details(card, verdict)
    lines += _blocks(slots, "자주 묻는 질문")
    lines += [_block(name, text) for name, text in extra]
    lines += ["</div>", '<details class="fold">', "<summary>판정과 근거</summary>", '<div class="fold-body">',
              '<section class="detail-part">', "<h4>판정 이유</h4>", f'<p class="reason">{_e(card["reason"])}</p>']
    texts = slots.get("판정과 근거", [])
    grounds, texts = ({}, texts) if human or not card["criteria"] else _split_grounds(texts)
    if not human:
        lines += _why(False, card["rule"], card["rule_text"], card["criteria"], grounds)
    lines.append("</section>")
    lines += [f'<div class="prose">{render_text(text)}</div>' for text in texts]
    # The card's own `scan:` line only when there is no evidence file; the safety part above replaces it otherwise.
    facts = [("보안 검사", "" if evidence else card["scan"]), ("확인", card["checked"])]
    if any(value for _, value in facts):
        lines += ['<dl class="facts">', *(f"<div><dt>{name}</dt><dd>{_e(value)}</dd></div>" for name, value in facts if value),
                  "</dl>"]
    lines += ["</div>", "</details>"]
    if slots.get("출처"):
        lines += ['<details class="fold">', "<summary>출처</summary>", '<div class="fold-body prose">',
                  *(render_text(text) for text in slots["출처"]), "</div>", "</details>"]
    lines.append("</div>")
    if tryable:
        lines.append(f'<div class="detail-foot">{_try_button(card_id)}</div>')
    return [line for line in lines if line] + ["</article>", "</div>"]


def _entry_detail(entry: dict, detail_id: str, today: date, try_id: str, card_id: str, skill: tuple | None = None) -> list[str]:
    facts = [_e(INSTALL_TEXT.get(entry["install"], "")), f"{_e(entry['judged_by'])} 판정",
             f"확인 {entry['checked'].isoformat()}"]
    meta = "".join(f"<li>{value}</li>" for value in facts if value)
    if (today - entry["checked"]).days > STALE_DAYS:
        meta += '<li class="stale">확인한 지 오래됨</li>'
    meta += f"<li>들어온 때 {_e(_week_text(entry['week']))}</li>"
    verdict = entry["verdict"]
    lines = [*_detail_open(detail_id, verdict, "radar"), '<header class="detail-head">',
             f'<p class="detail-verdict">{_badge(verdict)}<span class="verdict-do">{_e(VERDICT_SHORT.get(verdict, ""))}</span>'
             f'<span class="judged">{_e(entry["judged_by"])} 판정</span></p>',
             f'<h3 class="detail-title" id="{detail_id}-title">{link(entry["name"], entry["url"])}</h3>',
             f'<p class="one-liner">{_e(entry["what"])}</p>', _facts([_e(tag) for tag in entry["tags"]]), "</header>",
             '<div class="detail-body">', '<section class="detail-part">', "<h4>판정 이유</h4>",
             f'<p class="reason">{_e(entry["reason"])}</p>',
             *_why(entry["judged_by"] == "사람", entry["rule"], entry["rule_text"], entry["criteria"]), "</section>",
             f'<ul class="meta">{meta}</ul>', *(_skill_use(*skill) if skill else []), "</div>"]
    if try_id or card_id:
        lines.append('<div class="detail-foot">' + (_try_button(try_id) if try_id else "")
                     + (f'<a class="control" href="#item/{_e(_frag(card_id))}">소개 카드 보기</a>' if card_id else "") + "</div>")
    return [line for line in lines if line] + ["</article>", "</div>"]


def _library(issues: list[dict], overrides: dict[str, dict], groups: list[tuple[str, list[dict]]], ids: dict[str, str],
             today: date, tries: dict[str, str], newest: dict[str, str], skills: dict[str, tuple]) -> list[str]:
    """Every card and every verdict-list entry in full. The rows link here; the script shows one at a time."""
    lines = ['<div class="library" id="library">', '<div class="section-head"><h2>카드 전체</h2></div>',
             '<p class="lead">목록의 줄이 가리키는 카드와 판정의 전체 내용이다.</p>']
    if any(issue["cards"] for issue in issues):
        lines.append("<h3>소개 카드</h3>")
        for n, issue in enumerate(issues):
            home = "week" if n == 0 else f"weeks/{issue['week']}"
            for card in issue["cards"]:
                lines += _card_detail(card, overrides, issue["week"], home, today)
    entries = [entry for _, group in groups for entry in group]
    if entries:
        lines.append("<h3>판정 목록</h3>")
        for entry in entries:
            key = entry["name"].casefold()
            try_id = tries.get(key, "") if entry["verdict"] in TRY_VERDICTS else ""
            lines += _entry_detail(entry, ids[entry["name"]], today, try_id, newest.get(key, ""), skills.get(key))
    return lines + ["</div>"]


# -- criteria -------------------------------------------------------------------------------


WORDS = (("관련도", "눈여겨볼 소식이 업무와 가까운 정도다. 0에서 5까지 적는다."),
         ("설치 필요, 설치 없이 사용", "내 PC나 서버에 설치해야 쓰는지, 접속만 하면 쓰는지를 적는다."),
         ("공통", "직군을 가리지 않고 쓸 만한 것이다. 어느 직군을 골라도 보인다."),
         ("AI 판정, 사람 판정", "AI 판정은 AI가 답한 여섯 질문에서 규칙이 낸 판정이다. 사람 판정은 사람이 정하거나 바꾼 판정이다."),
         ("확인한 지 오래됨", f"내용을 마지막으로 확인한 지 {STALE_DAYS}일이 넘었다. 지금은 다를 수 있다."),
         ("실행에 쓰는 부품", "도구가 돌 때 쓰는 부품이다. 개발할 때만 쓰는 부품과 나눠서 본다."),
         ("위험도가 아직 매겨지지 않은 취약점", "알려진 보안 구멍인데 위험도 점수가 아직 붙지 않은 것이다. 치명일 수도 있어 사람이 읽는다."))


READER_FIT_YES = "이 화면의 직군 설명에 적힌 업무 가운데 구체적인 업무를 하나 이상 댈 수 있다"  # the rubric's own wording names CONTEXT.md, for the agents


def _meaning(criterion: dict, key: str, word: str) -> str:
    """One answer of a question as the list row `예`, `아니오` or `모름` with its meaning; a meaning with several
    conditions (`yes_items`) is a list."""
    if key == "yes" and criterion.get("yes_items"):
        items = "".join(f"<li>{_e(item)}</li>" for item in criterion["yes_items"])
        return (f'<li><strong>{word}</strong><span class="yes-text">{_e(criterion["yes_lead"])}</span>'
                f'<ul class="yes-items">{items}</ul></li>')
    text = READER_FIT_YES if criterion["id"] == "fit" and key == "yes" else criterion[key]
    return f"<li><strong>{word}</strong>{_e(text)}</li>"


def _criteria_section() -> list[str]:
    how = ["- AI가 여섯 질문에 근거를 대고 답한다. 답은 예, 아니오, 모름 가운데 하나이고, 확인하지 못하면 모름이다.",
           "- 판정은 정해진 규칙이 낸다. 아래 규칙을 위에서부터 보고 처음 맞는 것을 쓴다.",
           "- 사람은 필요할 때만 판정을 바꾼다. 그런 판정에는 사람 판정이라고 적는다."]
    lines = ['<section id="criteria" class="criteria">', '<div class="section-head"><h2>판정 기준</h2></div>',
             '<p class="lead">판정이 어떻게 정해지는지, 각 판정이 무엇을 뜻하는지 적었다.</p>', '<div class="criteria-grid">',
             '<section class="block">', "<h3>판정이란</h3>", f'<div class="how">{render_text(chr(10).join(how))}</div>',
             "</section>", '<section class="block">', "<h3>여섯 질문</h3>", '<div class="questions">']
    for number, c in enumerate(CRITERIA, start=1):
        lines += ["<div>", f"<h4>{number}. {_e(c['question'])}</h4>", '<ul class="meanings">',
                  *(_meaning(c, key, word) for key, word in ANSWER_KEYS), "</ul>", "</div>"]
    lines += ["</div>", "</section>", '<section class="block">', "<h3>규칙 순서</h3>",
              render_text("위에서부터 보고 처음 맞는 규칙이 판정을 낸다."), '<ol class="rules">',
              *(f'<li class="rule"><span class="rule-no">규칙 {number}</span>'
                f'<span class="rule-when">{_e(RULE_CONDITIONS[number])}</span>'
                f'<span class="rule-badge">{_badge(verdict)}</span><span class="rule-then">{_e(sentence)}</span></li>'
                for number, verdict, sentence in RULES), "</ol>", "</section>",
              '<section class="block">', "<h3>판정별 뜻</h3>", '<dl class="terms legend">']
    for verdict, (meaning, action) in VERDICT_INFO.items():
        lines.append(f'<dt>{_badge(verdict)}</dt><dd><p>{_e(meaning)}</p><p class="do">할 일: {_e(action)}</p></dd>')
    lines += ["</dl>", "</section>", '<section class="block">', "<h3>낱말 풀이</h3>", '<dl class="terms words">']
    for term, meaning in WORDS:
        lines.append(f"<dt>{_e(term)}</dt><dd><p>{_e(meaning)}</p></dd>")
    lines += ["</dl>", "</section>", "</div>", "</section>"]
    return lines


def _trial_dialog() -> list[str]:
    return ['<dialog id="trial" aria-label="바로 써 보기">', '<div class="help">',
            '<div class="help-head"><h2>바로 써 보기</h2><button type="button" id="close-trial">닫기</button></div>',
            '<div class="help-body trial-fill"></div>', "</div>", "</dialog>"]


# -- page ------------------------------------------------------------------------------


def render_site(entries: list[dict], issues: list[dict], today: date) -> str:
    overrides = human_verdicts(entries)
    verdicts = [*VERDICTS, *sorted({e["verdict"] for e in entries} - set(VERDICTS))]
    groups = [(verdict, sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold()))
              for verdict in verdicts]
    ids = entry_ids(entries)
    tries: dict[str, str] = {}                            # card name -> id of its newest card with a try button
    newest: dict[str, str] = {}                           # card name -> id of its newest card
    skills: dict[str, tuple] = {}                         # card name -> (kind, count, url) of its newest skill card
    for issue in issues:
        for c in issue["cards"]:
            newest.setdefault(c["title"].casefold(), _card_id(issue["week"], c))
            found = skill_repo(c.get("evidence"))
            if found:
                skills.setdefault(c["title"].casefold(), (*found, c["url"]))
            if _tryable(c, overrides):
                tries.setdefault(c["title"].casefold(), _card_id(issue["week"], c))
    latest = issues[0] if issues else None
    lines = ["<!DOCTYPE html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">',
             f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
             '<meta name="referrer" content="no-referrer">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>AX 레이더</title>", "<style>", STYLE, "</style>", "</head>", "<body>", '<div class="app">',
             *_side(len(entries), issues, today), '<div class="main-col">', *_appbar(), *_filters(),
             '<main id="main" class="content">',
             *_overview(groups, ids, latest, overrides, today), *_week_section(issues, overrides, today),
             *_weeks_section(issues, overrides, today), *_months_section(issues, entries, overrides),
             *_radar_section(groups, ids, tries, skills), *_criteria_section(),
             *_library(issues, overrides, groups, ids, today, tries, newest, skills), "</main>", "</div>", "</div>",
             *_drawer(), *(_trial_dialog() if tries else []), "<script>", SCRIPT, COPY_SCRIPT, "</script>",
             "</body>", "</html>"]
    return "\n".join(lines) + "\n"
