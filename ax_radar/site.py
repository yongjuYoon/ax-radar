"""Reader page: a radar of the verdicts over the weekly cards, the verdict list and the older weeks, as one offline file.

The scope in the hero draws one dot per entry of the verdict list, in the ring of its verdict. Everything below it
is plain reading: this week's cards, the list with its filters, the news, older weeks, and the help dialog.
"""
import html
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from ax_radar.issue import (card_sections, iso_week, month_label, month_of_week, read_cards, week_candidates,
                            week_label, week_range, week_span)
from ax_radar.render import STALE_DAYS, human_verdicts
from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, RULES, VERDICT_INFO, VERDICT_SHORT, next_steps
from ax_radar.trial import agent_prompt
from ax_radar.vocab import TAGS, VERDICTS

CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
# One note per card grid and news grid (the verdict choice does not apply there), and one for the whole verdict list.
EMPTY_NOTE = '<p class="empty" hidden>고른 조건에 맞는 것이 없다. 직군을 전체로 바꾸거나 찾는 낱말을 지워 본다.</p>'
LIST_EMPTY_NOTE = ('<p class="empty" id="no-match" hidden>고른 조건에 맞는 것이 없다. '
                   "직군이나 판정을 전체로 바꾸거나 찾는 낱말을 지워 본다.</p>")
FILTER_TAGS = tuple(tag for tag in TAGS if tag != "공통")
STATEMENT = ("우리 일에 쓸 만한 AI 도구를 매주 고르고,", "써도 되는지를 알려 준다.")
TRY_VERDICTS = ("채택", "시범", "연구")
MONTH_GROUPS = (("써 볼 만한 것", ("채택", "시범")), ("확인 중인 것", ("연구",)), ("그 밖", ("참고", "보류")))
NO_NEWS_YET = "이 주는 소식을 모으기 전이다."
STEPS = (("내 직군을 고른다", ""), ("소개 카드를 읽는다", "#cards"), ("써도 되는지 판정을 본다", "#radar"))
SCOPE_CAPTION = "점 하나가 판정 목록의 도구 하나다. 안쪽 고리일수록 바로 쓸 수 있다."
SCOPE_CROWDED = "자리가 모자라 점을 다 그리지 못했다. 건수는 위 숫자가 맞다."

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
  --chip: #eef1f5; --chip-ink: #3c4758; --bar: rgba(242, 244, 247, 0.9);
  --hero-a: #0a1a3c; --hero-b: #12306f; --hero-c: #1d4fbf; --hero-sub: #c9d6f2;
  --shadow-1: 0 1px 2px rgba(16, 24, 40, 0.05), 0 2px 8px rgba(16, 24, 40, 0.06);
  --shadow-2: 0 4px 10px -2px rgba(16, 24, 40, 0.1), 0 18px 36px -12px rgba(16, 24, 40, 0.2);
  --shadow-3: 0 24px 64px -12px rgba(8, 15, 30, 0.45);
  --채택-bg: #e3f6ec; --채택-ink: #0a6b3d; --채택-mark: #12a05c;
  --시범-bg: #e7f0ff; --시범-ink: #1750c4; --시범-mark: #2f6fed;
  --연구-bg: #fff3d6; --연구-ink: #8a4b00; --연구-mark: #c27a00;
  --참고-bg: #eef0f3; --참고-ink: #465161; --참고-mark: #7b8798;
  --보류-bg: #ffe9ea; --보류-ink: #b3202c; --보류-mark: #e5484d;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #0e1116; --surface: #171b23; --ink: #e8ecf2; --sub: #b4bdca; --muted: #98a3b3;
    --line: #2a303b; --line-strong: #3d4553;
    --link: #8ab4ff; --accent: #5b93ff; --accent-ink: #0b1220; --accent-soft: #162441; --accent-line: #27407a;
    --chip: #232936; --chip-ink: #c3cbd8; --bar: rgba(14, 17, 22, 0.88);
    --hero-a: #071127; --hero-b: #0e2658; --hero-c: #17409c;
    --shadow-1: 0 1px 2px rgba(0, 0, 0, 0.4); --shadow-2: 0 14px 34px -12px rgba(0, 0, 0, 0.75);
    --shadow-3: 0 24px 64px -12px rgba(0, 0, 0, 0.85);
    --채택-bg: #12301f; --채택-ink: #5fdc98; --채택-mark: #34c77b;
    --시범-bg: #14274d; --시범-ink: #8ab4ff; --시범-mark: #5b93ff;
    --연구-bg: #3a2a08; --연구-ink: #f5c451; --연구-mark: #f0b429;
    --참고-bg: #262b34; --참고-ink: #b6bfcc; --참고-mark: #8793a3;
    --보류-bg: #421a1d; --보류-ink: #ff9aa0; --보류-mark: #f2686d;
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
.wrap { max-width: 72rem; margin: 0 auto; padding: 0 1.25rem; }
h1, h2, h3, h4 { margin: 0; line-height: 1.3; }
p { margin: 0.25rem 0; }
p, dd, li, figcaption { text-wrap: pretty; }
ul, ol, dl, dd, figure { margin: 0; padding: 0; }
a { color: var(--link); text-underline-offset: 0.2em; overflow-wrap: anywhere; }
code { font-size: 0.95em; overflow-wrap: anywhere; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }

/* hero: the one bold element */
.hero {
  color: #ffffff;
  background:
    radial-gradient(46rem 26rem at 82% 108%, rgba(96, 165, 255, 0.42), transparent 62%),
    linear-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px) 0 -1px / 100% 140px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.07) 1px, transparent 1px) -1px 0 / 140px 100%,
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px) 0 -1px / 100% 28px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px) -1px 0 / 28px 100%,
    linear-gradient(120deg, var(--hero-a) 0%, var(--hero-b) 58%, var(--hero-c) 100%);
}
.hero :focus-visible { outline-color: #ffffff; }
.hero-top { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 1.125rem 0 0; }
.brand { display: flex; align-items: center; gap: 0.625rem; }
.brand h1 { font-size: 1.1875rem; font-weight: 800; }
.mark { width: 1.75rem; height: 1.75rem; flex: none; }
#open-help {
  display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.5rem; padding: 0.375rem 1.125rem 0.375rem 0.875rem;
  border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.4); background: rgba(255, 255, 255, 0.12);
  color: #ffffff; font-weight: 700; cursor: pointer;
}
#open-help:hover { background: rgba(255, 255, 255, 0.22); }
#open-help svg { width: 1.25rem; height: 1.25rem; flex: none; }
.hero-main {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 29rem); gap: 1.5rem 3rem; align-items: center;
  padding: 1.75rem 0 2.25rem;
}
.edition {
  display: inline-flex; flex-wrap: wrap; gap: 0 0.625rem; align-items: baseline; margin: 0; padding: 0.1875rem 0.8125rem;
  border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.26); background: rgba(255, 255, 255, 0.1);
  font-size: 0.875rem; font-weight: 700;
}
.edition span + span { font-weight: 400; color: var(--hero-sub); }
.statement {
  margin: 0.875rem 0 0; font-size: clamp(1.5rem, 2.7vw, 2rem); font-weight: 800; line-height: 1.32;
  letter-spacing: -0.02em; text-wrap: balance;
}
.statement span { display: block; }
.start { display: flex; flex-wrap: wrap; gap: 0.5rem 0.875rem; align-items: center; margin-top: 1.375rem; }
.start h2 { font-size: 0.9375rem; font-weight: 700; color: var(--hero-sub); }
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
.updated { margin: 1.125rem 0 0; color: var(--hero-sub); font-size: 0.8125rem; }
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

/* filter bar */
.filters { background: var(--bar); border-bottom: 1px solid var(--line); }
.filters-row { display: flex; flex-wrap: wrap; gap: 0.5rem 1.5rem; align-items: center; justify-content: space-between; padding-top: 0.625rem; padding-bottom: 0.625rem; }
.filter { display: flex; align-items: center; gap: 0.625rem; min-width: 0; }
.filter-name { color: var(--sub); font-size: 0.9375rem; font-weight: 700; white-space: nowrap; }
.choices { display: flex; flex-wrap: wrap; gap: 0.375rem; }
.control {
  min-height: 2.25rem; padding: 0.1875rem 0.875rem; border-radius: 999px; border: 1px solid var(--line-strong);
  background: var(--surface); font-size: 0.9375rem; cursor: pointer;
}
.control:hover { border-color: var(--ink); }
.control[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); font-weight: 700; }
#q {
  width: 16rem; max-width: 100%; min-height: 2.25rem; padding: 0.1875rem 0.875rem; border-radius: 999px;
  border: 1px solid var(--line-strong); background: var(--surface);
}

/* sections */
main { padding-bottom: 4rem; }
main > section { margin-top: 3.25rem; scroll-margin-top: 4.5rem; }
.section-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.125rem 0.875rem; }
h2 { font-size: 1.5rem; font-weight: 800; letter-spacing: -0.02em; }
.week-of { display: flex; flex-wrap: wrap; gap: 0 0.5rem; align-items: baseline; margin: 0; color: var(--sub); font-size: 0.9375rem; }
.week-of b { color: var(--ink); }
.lead { max-width: 44rem; margin: 0.25rem 0 1.125rem; color: var(--sub); }
.empty, .none { margin: 0; padding: 0.875rem 1.25rem; border: 1px dashed var(--line-strong); border-radius: 14px; color: var(--muted); }
.card-grid > .empty, .news-grid > .empty { grid-column: 1 / -1; }
#no-match { margin-top: 1.5rem; }

/* verdict chip, plain chips, marks */
.badge {
  display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.0625rem 0.625rem 0.0625rem 0.5rem; border-radius: 8px;
  border: 1px solid transparent; background: var(--v-bg, var(--chip)); color: var(--v-ink, var(--chip-ink));
  font-size: 0.875rem; font-weight: 700; line-height: 1.6; white-space: nowrap;
}
.badge::before { content: ""; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--v-mark, var(--muted)); }
.chip {
  display: inline-flex; align-items: center; padding: 0.0625rem 0.5rem; border-radius: 8px; border: 1px solid transparent;
  background: var(--chip); color: var(--chip-ink); font-size: 0.8125rem; font-weight: 600; line-height: 1.6; white-space: nowrap;
}
.dot { display: inline-block; width: 0.625rem; height: 0.625rem; flex: none; border-radius: 50%; background: var(--v-mark, var(--muted)); }
.tags { list-style: none; display: flex; flex-wrap: wrap; gap: 0.3125rem; }

/* weekly cards: raised */
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 19.5rem), 1fr)); gap: 1rem; }
.card {
  position: relative; display: flex; flex-direction: column; overflow: hidden; background: var(--surface);
  border: 1px solid var(--line); border-radius: 16px; box-shadow: var(--shadow-1);
}
.card::before { content: ""; position: absolute; inset: 0 0 auto 0; height: 4px; background: var(--v-mark, var(--line-strong)); }
.card:not([open]):hover { box-shadow: var(--shadow-2); transform: translateY(-2px); }
.card[open] { grid-column: 1 / -1; box-shadow: var(--shadow-2); }
.card > summary {
  flex: 1 1 auto; display: flex; flex-direction: column; gap: 0.375rem; padding: 1.375rem 1.25rem 1.125rem;
  list-style: none; cursor: pointer;
}
.card > summary::-webkit-details-marker { display: none; }
.card > summary:focus-visible { outline-offset: -5px; border-radius: 14px; }
.card-verdict { display: flex; flex-wrap: wrap; gap: 0.25rem 0.5rem; align-items: center; }
.verdict-do { color: var(--v-ink, var(--sub)); font-size: 0.875rem; font-weight: 700; }
.card-verdict .judged { margin-left: auto; color: var(--muted); font-size: 0.8125rem; }
.card-title { display: block; margin-top: 0.5rem; font-size: 1.1875rem; font-weight: 800; line-height: 1.38; letter-spacing: -0.01em; }
.one-liner { display: block; color: var(--sub); }
.card > summary > .tags { margin-top: 0.375rem; }
.excerpts { display: grid; gap: 0.625rem; margin-top: 0.625rem; padding-top: 0.875rem; border-top: 1px solid var(--line); }
.excerpt { display: block; }
.excerpt-name { display: block; color: var(--muted); font-size: 0.8125rem; font-weight: 700; }
.excerpt-text { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; font-size: 0.9375rem; line-height: 1.6; }
.card-foot { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-top: auto; padding-top: 0.875rem; }
.more { display: inline-flex; align-items: center; gap: 0.4375rem; margin-left: auto; color: var(--link); font-size: 0.9375rem; font-weight: 700; }
.more::after, .why > summary::after {
  content: ""; width: 0.4375rem; height: 0.4375rem; flex: none; border-right: 2px solid currentColor; border-bottom: 2px solid currentColor;
  transform: translateY(-2px) rotate(45deg);
}
.card[open] .more::after, .why[open] > summary::after { transform: translateY(2px) rotate(225deg); }
.card:not([open]) .when-open, .card[open] .when-closed, .card[open] .excerpts { display: none; }
.card-body { display: grid; gap: 1.5rem 2.5rem; padding: 1.25rem 1.25rem 1.5rem; border-top: 1px solid var(--line); }
.card-text { max-width: 68ch; min-width: 0; }
.card-text h4 { margin: 1.25rem 0 0.25rem; font-size: 1rem; font-weight: 800; }
.card-text h4:first-child { margin-top: 0; }
.card-text ul { padding-left: 1.25rem; }
.block { margin: 0 0 1.25rem; padding-left: 0.875rem; border-left: 2px solid var(--line-strong); }
.block h4, .card-text .block h4:first-child { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.block > :last-child { margin-bottom: 0; }
.card-text li { margin: 0.25rem 0; }
.card-facts { align-self: start; min-width: 0; padding: 1rem 1.125rem; border-radius: 12px; background: var(--page); font-size: 0.9375rem; }
.facts > div { display: grid; grid-template-columns: 5rem minmax(0, 1fr); gap: 0.5rem; padding: 0.3125rem 0; }
.facts dt { color: var(--muted); font-weight: 700; }
.facts .judged { margin-left: 0.375rem; color: var(--sub); }
.card-why { margin-top: 0.75rem; padding-top: 0.875rem; border-top: 1px solid var(--line-strong); }
.card-why h4 { margin-bottom: 0.5rem; color: var(--muted); font-size: 0.875rem; font-weight: 700; }

/* verdict list */
.tiles { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 0.625rem; }
.tile {
  position: relative; display: grid; gap: 0; min-width: 0; padding: 0.8125rem 1rem 0.75rem; text-align: left; border-radius: 12px;
  border: 1px solid var(--line); background: var(--surface); cursor: pointer;
}
.tile:disabled { color: var(--ink); cursor: default; }
.tile:not(:disabled):hover { border-color: var(--line-strong); box-shadow: var(--shadow-1); }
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
.group { margin-top: 1.5rem; }
.group-head { display: flex; flex-wrap: wrap; gap: 0.25rem 0.875rem; align-items: baseline; margin-bottom: 0.5rem; }
.group-head h3 { display: flex; align-items: center; gap: 0.5rem; font-size: 1.0625rem; font-weight: 800; }
.group-head p { margin: 0; color: var(--sub); font-size: 0.9375rem; }
.group > .none { margin-top: -0.25rem; padding: 0; border: 0; font-size: 0.9375rem; }
.panel { overflow: hidden; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; }
.panel > .item { margin-top: -1px; border-top: 1px solid var(--line); }
.entry { padding: 0.75rem 1.25rem; scroll-margin-top: 5rem; }
.entry:target { background: var(--accent-soft); box-shadow: inset 4px 0 0 var(--accent); }
.entry-head { display: flex; flex-wrap: wrap; gap: 0.25rem 0.625rem; align-items: center; }
.name { margin-right: auto; font-size: 1.0625rem; font-weight: 800; }
.name a, .news-title a { text-decoration: none; }
.name a:hover, .name a:focus-visible, .news-title a:hover, .news-title a:focus-visible { text-decoration: underline; }
.what { margin: 0.1875rem 0 0; font-weight: 700; line-height: 1.55; }
.reason { max-width: 44rem; margin: 0; color: var(--sub); font-size: 0.9375rem; line-height: 1.6; }
.meta {
  list-style: none; display: flex; flex-wrap: wrap; gap: 0 calc(1.5rem + 1px); margin-top: 0.375rem; padding-right: 9.5rem;
  overflow: hidden; color: var(--muted); font-size: 0.875rem; line-height: 1.5rem;
}
.meta li { display: flex; align-items: center; gap: 0.75rem; margin-left: calc(-1.5rem - 1px); }
.meta li::before { content: ""; width: 1px; height: 0.75rem; margin-left: 0.75rem; background: var(--line-strong); }
.meta .stale { color: var(--ink); font-weight: 700; }
.why { margin-top: -1.5rem; }
.why > summary {
  display: flex; align-items: center; gap: 0.4375rem; width: fit-content; height: 1.5rem; margin-left: auto;
  color: var(--link); font-size: 0.9375rem; font-weight: 700; list-style: none; cursor: pointer;
}
.why > summary::-webkit-details-marker { display: none; }
.why-body { margin-top: 0.75rem; padding: 0.875rem 1.125rem; border-radius: 12px; background: var(--page); font-size: 0.9375rem; }
.rule-line { display: flex; flex-wrap: wrap; gap: 0.125rem 0.625rem; align-items: baseline; margin: 0 0 0.5rem; }
.rule-no { font-weight: 800; }
.rule-when { font-weight: 700; }
.answers { display: grid; grid-template-columns: minmax(0, 1fr) auto; }
.answers dt, .answers dd { padding: 0.3125rem 0; border-top: 1px solid var(--line); }
.answers dd { padding-left: 1rem; text-align: right; }
.answers strong { font-weight: 800; }

/* news: flat */
.news-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 26rem), 1fr)); gap: 0.75rem; }
.news { min-width: 0; padding: 1rem 1.25rem 1.0625rem; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; }
.news-title { margin: 0; font-weight: 800; line-height: 1.45; }
.news-meta { display: flex; flex-wrap: wrap; gap: 0.375rem 0.875rem; align-items: center; margin-top: 0.5rem; }
.meter { display: inline-flex; align-items: center; gap: 0.5rem; color: var(--sub); font-size: 0.8125rem; font-weight: 600; white-space: nowrap; }
.meter-bar { display: inline-flex; gap: 2px; }
.meter-bar i { width: 0.75rem; height: 0.375rem; border-radius: 2px; background: var(--line-strong); }
.meter-bar i.on { background: var(--accent); }
.news-lines { display: grid; grid-template-columns: 6.5rem minmax(0, 1fr); gap: 0.25rem 0.75rem; margin-top: 0.625rem; font-size: 0.9375rem; }
.news-lines dt { color: var(--muted); font-weight: 700; }

/* weekly panels and monthly recommendations */
.switch { margin: 0 0 1.125rem; }
.week-panel > .week-of { margin-bottom: 0.875rem; }
.week-panel h3, .month-group h3 { margin: 1.5rem 0 0.625rem; font-size: 1rem; font-weight: 800; }
.week-panel > h3:first-of-type { margin-top: 0; }
.month-panel { display: grid; gap: 0.5rem; }
.month-group h3 { display: flex; flex-wrap: wrap; gap: 0 0.625rem; align-items: baseline; }
.month-group h3 span { color: var(--sub); font-size: 0.9375rem; font-weight: 400; }
.month-group > .none { padding: 0; border: 0; font-size: 0.9375rem; }
.month-list { list-style: none; margin: 0; padding: 0; }
.month-row { display: flex; flex-wrap: wrap; gap: 0.25rem 0.75rem; align-items: baseline; padding: 0.625rem 1.25rem; }
.month-row strong { font-weight: 800; }
.month-row .one-liner { flex: 1 1 14rem; color: var(--sub); }
.month-row .month-week { color: var(--muted); font-size: 0.875rem; }

/* try it */
.try { margin-left: 0.25rem; }
.month-row .try, .entry-head .try { margin-left: auto; }
.trial { margin-top: 0.5rem; }
.trial > summary { font-weight: 800; cursor: pointer; }
.trial-tool { margin: 0.75rem 0 0; }
.help .trial-step h4, .trial-step h4 { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.trial-step { margin: 1rem 0 0; padding-left: 0.875rem; border-left: 2px solid var(--line-strong); }
.trial-step p { margin: 0 0 0.375rem; }
.trial-step pre { margin: 0 0 0.5rem; padding: 0.75rem 1rem; border-radius: 12px; background: var(--page); font-size: 0.875rem; white-space: pre-wrap; overflow-wrap: anywhere; }
.trial-result { white-space: pre-wrap; overflow-wrap: anywhere; }

/* request */
.request { padding: 1.375rem 1.5rem; border-radius: 16px; border: 1px solid var(--accent-line); background: var(--accent-soft); }
.request h2 { font-size: 1.1875rem; }
.request p { margin: 0.25rem 0 0; }

/* popup */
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
#close-help, #close-trial { min-height: 2.25rem; padding: 0.1875rem 1rem; border-radius: 999px; border: 1px solid var(--line-strong); background: var(--surface); font-weight: 700; cursor: pointer; }
#close-help:hover, #close-trial:hover { border-color: var(--ink); }
.help-body { padding: 0.25rem 1.5rem 1.75rem; }
.help h3 { margin: 1.75rem 0 0.625rem; font-size: 1.0625rem; font-weight: 800; }
.help h4 { margin: 1.125rem 0 0.375rem; font-size: 1rem; font-weight: 800; }
.legend-row { display: grid; grid-template-columns: 4.75rem minmax(0, 1fr); gap: 0.75rem; padding: 0.625rem 0; border-top: 1px solid var(--line); }
.legend-row p { margin: 0; }
.legend-row .do { color: var(--sub); font-size: 0.9375rem; }
.how { list-style: none; display: grid; gap: 0.5rem; counter-reset: how; }
.how li { counter-increment: how; display: grid; grid-template-columns: 1.625rem minmax(0, 1fr); gap: 0.625rem; }
.how li::before {
  content: counter(how); display: inline-grid; place-items: center; width: 1.625rem; height: 1.625rem; margin-top: 0.0625rem;
  border-radius: 50%; background: var(--chip); color: var(--chip-ink); font-size: 0.8125rem; font-weight: 800;
}
.meanings { display: grid; grid-template-columns: 3.75rem minmax(0, 1fr); gap: 0.25rem 0.75rem; font-size: 0.9375rem; }
.meanings dt { font-weight: 800; }
.rules { list-style: none; }
.rules li { display: grid; grid-template-columns: 3.75rem minmax(0, 1fr); gap: 0.125rem 0.75rem; padding: 0.625rem 0; border-top: 1px solid var(--line); }
.rules .rule-then { grid-column: 2; display: flex; flex-wrap: wrap; gap: 0.25rem 0.625rem; align-items: baseline; }
.words dt { margin-top: 0.625rem; font-weight: 800; }

@media (min-width: 48rem) {
  .filters { position: sticky; top: 0; z-index: 5; -webkit-backdrop-filter: saturate(1.5) blur(10px); backdrop-filter: saturate(1.5) blur(10px); }
}
@media (min-width: 62rem) {
  .card-body { grid-template-columns: minmax(0, 1fr) minmax(0, 23rem); }
  .why-body .answers { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto; }
  .why-body .answers dd:nth-of-type(odd) { margin-right: 2.5rem; }
}
@media (max-width: 62rem) {
  .hero-main { grid-template-columns: minmax(0, 1fr); padding-top: 1.5rem; }
  .scope { width: 100%; max-width: 29rem; margin: 0 auto; }
  .tiles { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 30rem) {
  .wrap { padding: 0 1rem; }
  .hero-top { padding-top: 0.75rem; }
  #open-help { min-height: 2.25rem; padding: 0.25rem 0.875rem 0.25rem 0.625rem; font-size: 0.9375rem; }
  .hero-main { gap: 0.875rem; padding: 1rem 0 1.125rem; }
  .statement { margin-top: 0.75rem; }
  .statement span { display: inline; }
  .start { gap: 0.375rem 0.875rem; margin-top: 0.875rem; }
  .steps { gap: 0.375rem; }
  .steps li { gap: 0.375rem; padding: 0.125rem 0.6875rem 0.125rem 0.1875rem; font-size: 0.875rem; }
  .steps li::before { width: 1.375rem; height: 1.375rem; }
  .updated { margin-top: 0.625rem; }
  .axis { font-size: 14px; }
  .scope-legend { gap: 0.125rem 0.75rem; margin-top: 0.375rem; }
  .scope figcaption { margin-top: 0.25rem; }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .filters-row { padding-top: 0.75rem; padding-bottom: 0.75rem; }
  .filter { flex-wrap: wrap; }
  #q { width: 100%; }
  .news-lines { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .news-lines dd { margin-bottom: 0.375rem; }
  .entry, .card > summary, .card-body { padding-left: 1rem; padding-right: 1rem; }
  .meta { padding-right: 0; }
  .why { margin-top: 0.25rem; }
  .why > summary { margin-left: 0; }
}
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
  .blip { transition: opacity 200ms ease; }
  .blip circle { animation: blip @BLIP@ease-out both; }
  .sweep { animation: sweep @SWEEP@cubic-bezier(0.4, 0, 0.6, 1) @START@; }
  .card { transition: box-shadow 160ms ease, transform 160ms ease; }
  .more::after, .why > summary::after { transition: transform 160ms ease; }
  dialog:modal { animation: open-help 180ms ease-out; }
}
@keyframes sweep { 0% { transform: rotate(0deg); opacity: 0; } 10% { opacity: 1; } 88% { opacity: 1; } 100% { transform: rotate(180deg); opacity: 0; } }
@keyframes blip { from { opacity: 0; transform: scale(0.2); } to { opacity: 1; transform: scale(1); } }
@keyframes open-help { from { opacity: 0; transform: translateY(0.5rem); } to { opacity: 1; transform: none; } }
[hidden] { display: none; }"""

STYLE = (STYLE.replace("@BLIP@", f"{round(BLIP_TIME * 1000)}ms ")
         .replace("@SWEEP@", f"{SWEEP_TIME:g}s ").replace("@START@", f"{SWEEP_START:g}s"))
SCRIPT = """\
(function () {
  var help = document.getElementById("help");
  var filters = document.getElementById("filters");
  var query = document.getElementById("q");
  var count = document.getElementById("count");
  var listNote = document.getElementById("no-match");
  var items = document.querySelectorAll(".item");
  var notes = document.querySelectorAll(".card-grid > .empty, .news-grid > .empty");
  var tryBox = document.getElementById("trial");
  var tryFill = tryBox ? tryBox.querySelector(".trial-fill") : null;
  var tryButtons = document.querySelectorAll("button[data-trial]");
  var groups = document.querySelectorAll(".group");
  var monthGroups = document.querySelectorAll(".month-group");
  var tagButtons = document.querySelectorAll("button[data-filter-tag]");
  var verdictButtons = document.querySelectorAll("button[data-filter-verdict]");
  var dots = document.querySelectorAll("a[data-jump]");
  var weekButtons = document.querySelectorAll("button[data-week]");
  var weekPanels = document.querySelectorAll("[data-week-panel]");
  var monthButtons = document.querySelectorAll("button[data-month]");
  var monthPanels = document.querySelectorAll("[data-month-panel]");
  var chosen = { tag: "전체", verdict: "전체" };
  var texts = [];
  var dotOf = {};
  for (var i = 0; i < items.length; i++) {
    var copy = items[i].cloneNode(true);
    var skip = copy.querySelectorAll(".answers, .rule-line, .trial, .try");
    for (var s = 0; s < skip.length; s++) {
      skip[s].parentNode.removeChild(skip[s]);
    }
    texts.push(copy.textContent.toLowerCase());
  }
  for (var d = 0; d < dots.length; d++) {
    dotOf[dots[d].getAttribute("href").slice(1)] = dots[d];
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

  function pick(buttons, panels, name, value) {
    press(buttons, name, value);
    for (var p = 0; p < panels.length; p++) {
      panels[p].hidden = panels[p].getAttribute(name + "-panel") !== value;
    }
  }

  function tabs(buttons, panels, name) {
    if (!buttons.length) {
      return;
    }
    buttons[0].parentNode.hidden = false;
    for (var b = 0; b < buttons.length; b++) {
      buttons[b].addEventListener("click", function () {
        pick(buttons, panels, name, this.getAttribute(name));
        apply();
      });
    }
    pick(buttons, panels, name, buttons[0].getAttribute(name));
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
        if (dotOf[item.id]) {
          mark(dotOf[item.id], "off", item.hidden);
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
      for (var g = 0; g < groups.length; g++) {
        if (groups[g].getAttribute("data-group") === value) {
          groups[g].querySelector(".group-count").textContent = number + "건";
          groups[g].hidden = (chosen.verdict !== "전체" && chosen.verdict !== value) || (narrowed && number === 0);
        }
      }
    }
    if (listNote) {
      listNote.hidden = !(narrowed && shown === 0);
    }
    for (var e = 0; e < notes.length; e++) {
      var siblings = notes[e].parentNode.children;
      var any = false;
      for (var s = 0; s < siblings.length; s++) {
        if (siblings[s].classList.contains("item") && !siblings[s].hidden) {
          any = true;
        }
      }
      notes[e].hidden = any;
    }
    for (var m = 0; m < monthGroups.length; m++) {
      var rows = monthGroups[m].querySelectorAll(".item");
      var seen = 0;
      for (var r = 0; r < rows.length; r++) {
        if (!rows[r].hidden) {
          seen += 1;
        }
      }
      monthGroups[m].querySelector(".group-n").textContent = seen + "건";
      var none = monthGroups[m].querySelector(".empty");
      if (none) {
        none.hidden = seen > 0;
      }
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
  for (var j = 0; j < dots.length; j++) {
    dots[j].addEventListener("click", function () {
      chosen.tag = "전체";
      chosen.verdict = "전체";
      query.value = "";
      press(tagButtons, "data-filter-tag", "전체");
      press(verdictButtons, "data-filter-verdict", "전체");
      apply();
    });
  }
  filters.hidden = false;
  tabs(weekButtons, weekPanels, "data-week");
  tabs(monthButtons, monthPanels, "data-month");
  apply();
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

  if (help.open) {
    help.close();
  }
  document.getElementById("open-help").addEventListener("click", function () {
    help.showModal();
  });
  document.getElementById("close-help").addEventListener("click", function () {
    help.close();
  });
  help.addEventListener("click", function (event) {
    if (event.target === help) {
      help.close();
    }
  });
})();"""
CODE_OR_LINK = re.compile(r"`([^`]+)`|(?<!!)\[([^\]]*)\]\((https?://[^)\s]*)\)")
ANSWER_KEYS = (("yes", "예"), ("no", "아니오"), ("unknown", "모름"))
INSTALL_TEXT = {"필요": "설치 필요", "불필요": "설치 없이 사용"}


def _anchor(label: str, url: str) -> str:
    """Build a link from text that is already escaped."""
    return f'<a href="{url}" rel="noreferrer noopener" target="_blank">{label}</a>'


def link(text: str, url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return html.escape(text)
    return _anchor(html.escape(text), html.escape(url))


def _inline(escaped: str) -> str:
    def replace(match: re.Match) -> str:
        if match.group(1) is not None:
            return f"<code>{match.group(1)}</code>"
        return _anchor(match.group(2), match.group(3))
    return CODE_OR_LINK.sub(replace, escaped)


def md_to_html(text: str) -> str:
    blocks = []
    for block in re.split(r"\n\s*\n", html.escape(text)):
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        if not lines:
            continue
        if len(lines) == 1 and lines[0].startswith("## "):
            blocks.append(f"<h4>{_inline(lines[0][3:])}</h4>")
        elif all(line.startswith("- ") for line in lines):
            items = "\n".join(f"<li>{_inline(line[2:])}</li>" for line in lines)
            blocks.append(f"<ul>\n{items}\n</ul>")
        else:
            blocks.append(f"<p>{_inline(' '.join(lines))}</p>")
    return "\n".join(blocks)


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
    return [{"week": week, "cards": read_cards(issues_dir / week / "cards"),
             "candidates": week_candidates(items, triage, week, top)} for week in sorted(weeks, reverse=True)]


def _first_paragraph(text: str) -> str:
    """The first paragraph as one plain line: code marks and link addresses are dropped, the words stay."""
    first = re.split(r"\n\s*\n", text.strip())[0]
    plain = CODE_OR_LINK.sub(lambda m: m.group(1) if m.group(1) is not None else m.group(2), first)
    return " ".join(line.strip().removeprefix("- ") for line in plain.splitlines() if line.strip())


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


def _facts(values: list[str], inline: bool = False) -> str:
    """A row of chips; each value is already escaped. Spans where only phrasing content is allowed (a summary)."""
    row, cell = ("span", "span") if inline else ("ul", "li")
    cells = "".join(f'<{cell} class="chip">{value}</{cell}>' for value in values if value)
    return f'<{row} class="tags">{cells}</{row}>' if cells else ""


def _item_attrs(kind: str, tags: list, verdict: str | None) -> str:
    attrs = f'data-kind="{kind}" data-tags="{_e(" ".join(str(tag) for tag in tags))}"'
    return attrs + (f' data-verdict="{_e(verdict)}"' if verdict else "")


def _week_text(week: str) -> str:
    return week_label(week) if week else "초기 목록"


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


def _scope(groups: list[tuple[str, list[dict]]], ids: dict[int, int]) -> list[str]:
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
            lines.append(f'<a class="blip v-{_e(verdict)}" href="#v{ids[id(entry)]}" data-jump tabindex="-1">'
                         f'<circle cx="{x}" cy="{y}" r="{DOT_R}" style="animation-delay:{delay:.2f}s">'
                         f'<title>{_e(entry["name"])} ({_e(verdict)})</title></circle></a>')
    inner = 0
    for ring, verdict in enumerate(VERDICTS):
        middle = (inner + RING_RADII[ring]) / 2 if ring else 0
        inner = RING_RADII[ring]
        for x in ((cx,) if ring == 0 else (cx - middle, cx + middle)):
            lines.append(f'<text class="axis" x="{x:g}" y="{cy + 18}">{_e(verdict)}</text>')
    return lines + ["</svg>"]


def _hero(groups: list[tuple[str, list[dict]]], ids: dict[int, int], latest: dict | None, today: date) -> list[str]:
    counts = {verdict: len(group) for verdict, group in groups}
    drawn = sum(min(counts.get(verdict, 0), scope_capacity(ring)) for ring, verdict in enumerate(VERDICTS))
    crowded = f' <span class="crowded">{SCOPE_CROWDED}</span>' if drawn < sum(counts.get(v, 0) for v in VERDICTS) else ""
    lines = ['<header class="hero">', '<div class="wrap">', '<div class="hero-top">',
             '<div class="brand"><svg class="mark" viewBox="0 0 28 28" aria-hidden="true" focusable="false">'
             '<path d="M3 22a11 11 0 0 1 22 0" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M8.5 22a5.5 5.5 0 0 1 11 0" fill="none" stroke="#ffffff" stroke-opacity="0.65" stroke-width="2.2" '
             'stroke-linecap="round"/><circle cx="19.5" cy="10.5" r="2.6" fill="#57e39a"/></svg><h1>AX 레이더</h1></div>',
             '<button type="button" id="open-help"><svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">'
             '<circle cx="10" cy="10" r="8.4" fill="none" stroke="currentColor" stroke-width="1.6"/>'
             '<path d="M7.5 7.8a2.6 2.6 0 1 1 3.8 2.3c-.8.4-1.3.9-1.3 1.8" fill="none" stroke="currentColor" stroke-width="1.6" '
             'stroke-linecap="round"/><circle cx="10" cy="14.4" r="1" fill="currentColor"/></svg>판정 기준 보기</button>', "</div>",
             '<div class="hero-main">', '<div class="hero-text">']
    if latest:
        lines.append(f'<p class="edition"><span>{_e(week_label(latest["week"]))}</span>'
                     f'<span>{_e(week_span(latest["week"]))}</span></p>')
    lines += ['<p class="statement">' + " ".join(f"<span>{_e(part)}</span>" for part in STATEMENT) + "</p>",
              '<div class="start"><h2>처음이라면</h2><ol class="steps">'
              + "".join(f'<li><a href="{href}">{_e(step)}</a></li>' if href else f"<li><span data-step>{_e(step)}</span></li>"
                          for step, href in STEPS) + "</ol></div>",
              f'<p class="updated">화면 갱신 {today.isoformat()}</p>', "</div>",
              '<figure class="scope">', *_scope(groups, ids),
              '<ul class="scope-legend">'
              + "".join(f'<li><span class="dot v-{_e(v)}"></span>{_e(v)} <b>{counts.get(v, 0)}</b></li>' for v in VERDICTS)
              + "</ul>",
              f"<figcaption>{SCOPE_CAPTION}{crowded}</figcaption>",
              "</figure>", "</div>", "</div>", "</header>"]
    return lines


# -- help dialog -----------------------------------------------------------------


def _help_dialog() -> list[str]:
    lines = ['<dialog id="help" open aria-label="판정 기준">', '<div class="help">',
             '<div class="help-head"><h2>판정 기준</h2><button type="button" id="close-help">닫기</button></div>',
             '<div class="help-body">', "<h3>판정 다섯</h3>", '<dl class="legend">']
    for verdict, (meaning, action) in VERDICT_INFO.items():
        lines.append(f'<div class="legend-row"><dt>{_badge(verdict)}</dt>'
                     f'<dd><p>{_e(meaning)}</p><p class="do">할 일: {_e(action)}</p></dd></div>')
    lines += ["</dl>", "<h3>판정은 이렇게 정해진다</h3>", '<ol class="how">',
              "<li>AI가 여섯 질문에 근거를 대고 답한다. 답은 예, 아니오, 모름 가운데 하나이고, 확인하지 못하면 모름이다.</li>",
              "<li>판정은 정해진 규칙이 낸다. 아래 규칙을 위에서부터 보고 처음 맞는 것을 쓴다.</li>",
              "<li>사람은 필요할 때만 판정을 바꾼다. 그런 판정에는 사람 판정이라고 적는다.</li>",
              "</ol>", "<h3>여섯 질문</h3>"]
    for number, c in enumerate(CRITERIA, start=1):
        lines += [f"<h4>{number}. {_e(c['question'])}</h4>", '<dl class="meanings">',
                  *(f"<dt>{word}</dt><dd>{_e(c[key])}</dd>" for key, word in ANSWER_KEYS), "</dl>"]
    lines += ["<h3>규칙</h3>", "<p>위에서부터 보고 처음 맞는 규칙이 판정을 낸다.</p>", '<ol class="rules">',
              *(f'<li><span class="rule-no">규칙 {number}</span><span class="rule-when">{_e(RULE_CONDITIONS[number])}</span>'
                f'<span class="rule-then">{_badge(verdict)}<span>{_e(sentence)}</span></span></li>'
                for number, verdict, sentence in RULES), "</ol>",
              "<h3>낱말 풀이</h3>", '<dl class="words">',
              "<dt>관련도</dt><dd>눈여겨볼 소식이 우리 업무와 가까운 정도다. 0에서 5까지 적는다.</dd>",
              "<dt>설치 필요, 설치 없이 사용</dt><dd>내 PC나 서버에 설치해야 쓰는지, 접속만 하면 쓰는지를 적는다.</dd>",
              "<dt>공통</dt><dd>직군을 가리지 않고 쓸 만한 것이다. 어느 직군을 골라도 보인다.</dd>",
              "<dt>AI 판정, 사람 판정</dt><dd>AI 판정은 AI가 답한 여섯 질문에서 규칙이 낸 판정이다. "
              "사람 판정은 사람이 정하거나 바꾼 판정이다.</dd>",
              f"<dt>확인한 지 오래됨</dt><dd>내용을 마지막으로 확인한 지 {STALE_DAYS}일이 넘었다. 지금은 다를 수 있다.</dd>",
              "</dl>", "</div>", "</div>", "</dialog>"]
    return lines


# -- verdict list ------------------------------------------------------------------


def _answer(value: str) -> str:
    return _e(value) if value == "예" else f"<strong>{_e(value)}</strong>"


def _rule_detail(rule: int | None, rule_text: str, criteria: dict) -> list[str]:
    """The rule that decided, then the six numbered answers; answers other than 예 are bold."""
    lines = []
    if rule in RULE_CONDITIONS:
        lines.append(f'<p class="rule-line"><span class="rule-no">규칙 {rule}</span>'
                     f'<span class="rule-when">{_e(RULE_CONDITIONS[rule])}</span><span>{_e(rule_text)}</span></p>')
    lines.append('<dl class="answers">')
    lines += [f"<dt>{number}. {_e(c['question'])}</dt><dd>{_answer(str(criteria.get(c['id'], '')))}</dd>"
              for number, c in enumerate(CRITERIA, start=1)]
    return lines + ["</dl>"]


def _why(entry: dict) -> list[str]:
    lines = ['<details class="why">', "<summary>왜 이 판정인가</summary>", '<div class="why-body">']
    if entry["judged_by"] == "사람" or not entry["criteria"]:
        return lines + ["<p>사람이 정한 판정이다.</p>", "</div>", "</details>"]
    return lines + _rule_detail(entry["rule"], entry["rule_text"], entry["criteria"]) + ["</div>", "</details>"]


def _entry(entry: dict, number: int, today: date, try_id: str = "") -> list[str]:
    facts = [_e(INSTALL_TEXT.get(entry["install"], "")), f"{_e(entry['judged_by'])} 판정",
             f"확인 {entry['checked'].isoformat()}"]
    meta = "".join(f"<li>{value}</li>" for value in facts if value)
    if (today - entry["checked"]).days > STALE_DAYS:
        meta += '<li class="stale">확인한 지 오래됨</li>'
    meta += f"<li>들어온 때 {_e(_week_text(entry['week']))}</li>"
    return [f'<div class="item entry" id="v{number}" {_item_attrs("verdict", entry["tags"], entry["verdict"])}>',
            f'<div class="entry-head">{_badge(entry["verdict"])}'
            f'<h4 class="name">{link(entry["name"], entry["url"])}</h4>{_facts([_e(tag) for tag in entry["tags"]])}'
            f'{_try_button(try_id) if try_id else ""}</div>',
            f'<p class="what">{_e(entry["what"])}</p>', f'<p class="reason">{_e(entry["reason"])}</p>',
            f'<ul class="meta">{meta}</ul>', *_why(entry), "</div>"]


def _tile(value: str, count: int, action: str) -> str:
    mark = f'<span class="dot v-{_e(value)}"></span>' if value != "전체" else ""
    pressed = "true" if value == "전체" else "false"
    zero = " tile-zero" if count == 0 else ""
    return (f'<button type="button" class="tile{zero}" data-filter-verdict="{_e(value)}" aria-pressed="{pressed}" disabled>'
            f'<span class="tile-name">{mark}{_e(value)}</span>'
            f'<span class="tile-count"><b>{count}</b>건</span><span class="tile-do">{_e(action)}</span></button>')


def _radar_section(groups: list[tuple[str, list[dict]]], ids: dict[int, int], today: date,
                   tries: dict[str, str]) -> list[str]:
    total = sum(len(group) for _, group in groups)
    lines = ['<section id="radar">', '<div class="section-head"><h2>판정 목록</h2></div>']
    if not total:
        return lines + ['<p class="none">아직 판정이 없다.</p>', "</section>"]
    lines += ['<p class="lead">지금까지 살펴본 도구와 판정이다. 판정을 누르면 그 판정만 보인다.</p>',
              '<div class="tiles" role="group" aria-label="판정">', _tile("전체", total, "모두 본다"),
              *(_tile(verdict, len(group), VERDICT_SHORT.get(verdict, "")) for verdict, group in groups), "</div>",
              f'<p id="count">판정 목록 {total}건 가운데 {total}건이 보인다</p>']
    for verdict, group in groups:
        meaning = VERDICT_INFO.get(verdict)
        note = f"<p>{_e(meaning[0])}. {_e(meaning[1])}.</p>" if meaning else ""
        lines += [f'<div class="group group-{_e(verdict)}" data-group="{_e(verdict)}">',
                  f'<div class="group-head"><h3>{_badge(verdict)}<span class="group-count">{len(group)}건</span></h3>'
                  f"{note}</div>"]
        if group:
            lines.append('<div class="panel">')
            for entry in group:
                try_id = tries.get(entry["name"].casefold(), "") if entry["verdict"] in TRY_VERDICTS else ""
                lines += _entry(entry, ids[id(entry)], today, try_id)
            lines.append("</div>")
        else:
            lines.append(f'<p class="none">아직 {_e(verdict)} 판정을 받은 것이 없다.</p>')
        lines.append("</div>")
    return lines + [LIST_EMPTY_NOTE, "</section>"]


# -- weekly briefings ------------------------------------------------------------


def _shown_verdict(card: dict, overrides: dict[str, dict]) -> str:
    human = overrides.get(card["title"].casefold())
    return human["verdict"] if human else card["verdict"]


def _tryable(card: dict, overrides: dict[str, dict]) -> bool:
    return bool(card.get("trial")) and _shown_verdict(card, overrides) in TRY_VERDICTS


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
                  f'<p class="trial-result">{_e(trial["verified_result"])}</p>']
    else:
        lines.append("<p>우리는 아직 설치해 보지 않았다.</p>")
    lines.append("</section>")
    lines += _copy_step("내 PC에 설치하고 점검하기", agent_prompt(card, verdict, questions))
    lines += _copy_step("써 보기 예시", trial["prompt"])
    return lines + ["</div>", "</details>"]


def _card_text(body: str) -> list[str]:
    """The card body as labelled blocks: text before the first `## ` heading, then one block per section."""
    lead: list[str] = []
    chunks: list[tuple[str, list[str]]] = []
    for line in body.splitlines():
        if line.startswith("## "):
            chunks.append((line[3:].strip(), []))
        elif chunks:
            chunks[-1][1].append(line)
        else:
            lead.append(line)
    lines = [f'<section class="block">{md_to_html(chr(10).join(lead))}</section>'] if "".join(lead).strip() else []
    for name, text in chunks:
        lines.append(f'<section class="block"><h4>{_e(name)}</h4>{md_to_html(chr(10).join(text))}</section>')
    return lines


def _trial_dialog() -> list[str]:
    return ['<dialog id="trial" aria-label="바로 써 보기">', '<div class="help">',
            '<div class="help-head"><h2>바로 써 보기</h2><button type="button" id="close-trial">닫기</button></div>',
            '<div class="help-body trial-fill"></div>', "</div>", "</dialog>"]


def _card_id(week: str, card: dict) -> str:
    return f"c-{week}-{card.get('slug') or Path(card['file']).stem}"


def _card(card: dict, overrides: dict[str, dict], week: str) -> list[str]:
    human = overrides.get(card["title"].casefold())
    verdict, judged = (human["verdict"], "사람 판정") if human else (card["verdict"], "AI 판정")
    card_id = _card_id(week, card)
    tryable = _tryable(card, overrides)
    facts = [_e(INSTALL_TEXT.get(card["install"], "")), f"처음 써 보는 데 약 {_e(card['time'])}" if card["time"] else ""]
    where = _first_paragraph(card_sections(card["body"]).get("우리 일의 어디에", ""))
    excerpts = [("판정 이유", card["reason"]), ("우리 일의 어디에", where)]
    lines = [f'<details class="item card v-{_e(verdict)}" id="{_e(card_id)}" {_item_attrs("card", card["tags"], verdict)}>',
             "<summary>",
             f'<span class="card-verdict">{_badge(verdict)}'
             f'<span class="verdict-do">{_e(VERDICT_SHORT.get(verdict, ""))}</span>'
             f'<span class="judged">{judged}</span></span>',
             f'<strong class="card-title">{_e(card["title"])}</strong>',
             f'<span class="one-liner">{_e(card["one_liner"])}</span>', _facts(facts, inline=True),
             '<span class="excerpts">',
             *(f'<span class="excerpt"><span class="excerpt-name">{name}</span>'
               f'<span class="excerpt-text">{_e(text)}</span></span>' for name, text in excerpts if text),
             "</span>",
             f'<span class="card-foot">{_facts([_e(tag) for tag in card["tags"]], inline=True)}'
             f'{_try_button(card_id) if tryable else ""}<span class="more">'
             '<span class="when-closed">자세히 보기</span><span class="when-open">접기</span></span></span>',
             "</summary>", '<div class="card-body">', '<div class="card-text">', *_card_text(card["body"]),
             *(_trial_details(card, verdict) if tryable else []), "</div>",
             '<div class="card-facts">', '<dl class="facts">',
             f'<div><dt>판정</dt><dd>{_badge(verdict)}<span class="judged">{judged}</span></dd></div>',
             f'<div><dt>판정 이유</dt><dd>{_e(card["reason"])}</dd></div>']
    if card["url"]:
        lines.append(f"<div><dt>출처</dt><dd>{link(_host(card['url']), card['url'])}</dd></div>")
    if card["scan"]:
        lines.append(f"<div><dt>보안 검사</dt><dd>{_e(card['scan'])}</dd></div>")
    if card["checked"]:
        lines.append(f"<div><dt>확인</dt><dd>{_e(card['checked'])}</dd></div>")
    lines.append("</dl>")
    if not human:
        lines += ['<div class="card-why">', "<h4>왜 이 판정인가</h4>",
                  *_rule_detail(card["rule"], card["rule_text"], card["criteria"]), "</div>"]
    return [line for line in lines if line] + ["</div>", "</div>", "</details>"]


def _news(c: dict) -> list[str]:
    chips = [_e(c["kind"]), *(_e(tag) for tag in c["tags"]), "설치 필요" if c["installable"] else "설치 없이 사용"]
    try:
        level = max(0, min(5, int(c["relevance"])))
    except (TypeError, ValueError):
        level = 0
    bar = "".join('<i class="on"></i>' if step < level else "<i></i>" for step in range(5))
    return [f'<div class="item news" {_item_attrs("news", c["tags"], None)}>',
            f'<p class="news-title">{link(c["title"], c["url"])}</p>',
            f'<div class="news-meta">{_facts(chips)}'
            f'<span class="meter"><span class="meter-bar" aria-hidden="true">{bar}</span>'
            f'관련도 {_e(c["relevance"])}/5</span></div>',
            f'<dl class="news-lines"><dt>요약</dt><dd>{_e(c["summary_ko"])}</dd>'
            f'<dt>우리와의 관련</dt><dd>{_e(c["reason"])}</dd></dl>', "</div>"]


def _card_grid(cards: list[dict], overrides: dict[str, dict], week: str) -> list[str]:
    if not cards:
        return ['<p class="none">아직 소개 카드가 없다.</p>']
    lines = ['<div class="card-grid">']
    for card in cards:
        lines += _card(card, overrides, week)
    return lines + [EMPTY_NOTE, "</div>"]


def _news_grid(candidates: list[dict]) -> list[str]:
    if not candidates:
        return ['<p class="none">이 주에는 관련도 3 이상인 소식이 없다.</p>']
    lines = ['<div class="news-grid">']
    for c in candidates:
        lines += _news(c)
    return lines + [EMPTY_NOTE, "</div>"]


def _week_of(week: str, count: int) -> str:
    return (f'<p class="week-of"><b>{_e(week_label(week))}</b><span>({_e(week_span(week))})</span>'
            f"<span>{count}건</span></p>")


def _switch(attr: str, label: str, choices: list[tuple[str, str]]) -> str:
    """Buttons that pick one panel; hidden until the script can act on them."""
    buttons = "".join(f'<button type="button" class="control" {attr}="{_e(value)}" aria-pressed="{"true" if n == 0 else "false"}">'
                      f"{_e(text)}</button>" for n, (value, text) in enumerate(choices))
    return f'<div class="choices switch" role="group" aria-label="{label}" hidden>{buttons}</div>'


def _week_panel(issue: dict, overrides: dict[str, dict], today: date) -> list[str]:
    week = issue["week"]
    if issue["candidates"] or week == iso_week(today):
        news = _news_grid(issue["candidates"])
    else:
        news = [f'<p class="none">{NO_NEWS_YET}</p>']
    return [f'<div class="week-panel" data-week-panel="{_e(week)}">', _week_of(week, len(issue["cards"])),
            f"<h3>소개 카드 {len(issue['cards'])}건</h3>", *_card_grid(issue["cards"], overrides, week),
            f"<h3>눈여겨볼 소식 {len(issue['candidates'])}건</h3>", *news, "</div>"]


def _cards_section(issues: list[dict], overrides: dict[str, dict], today: date) -> list[str]:
    if not issues:
        return ['<section id="cards">', '<div class="section-head"><h2>이번 주 소개 카드</h2></div>',
                '<p class="none">아직 주간 브리핑이 없다.</p>', "</section>"]
    title, when = (("이번 주 소개 카드", "이번 주에") if issues[0]["week"] == iso_week(today)
                   else ("최근 소개 카드", "이 주에"))
    lines = ['<section id="cards">', f'<div class="section-head"><h2>{title}</h2></div>',
             '<p class="lead">주차를 고르면 그 주에 고른 도구와 눈여겨볼 소식이 보인다. '
             f'카드를 누르면 써 보는 방법과 판정 근거가 펼쳐진다. 기본은 가장 최근 주차({when} 고른 것)다.</p>',
             _switch("data-week", "주차", [(i["week"], week_label(i["week"])) for i in issues])]
    for issue in issues:
        lines += _week_panel(issue, overrides, today)
    return lines + ["</section>"]


def _month_rows(rows: list[dict]) -> list[str]:
    if not rows:
        return ['<p class="none">이 달에는 아직 없다.</p>']
    lines = ['<ul class="panel month-list">']
    for row in rows:
        card = row["card"]
        one = f'<span class="one-liner">{_e(card["one_liner"])}</span>' if row["full"] else ""
        lines.append(f'<li class="item month-row" {_item_attrs("month", card["tags"], row["verdict"])}>'
                     f'{_badge(row["verdict"])}<strong>{_e(card["title"])}</strong>{one}'
                     f'<span class="month-week">{_e(week_label(row["week"]))}</span>'
                     f'{_try_button(row["try"]) if row["try"] else ""}</li>')
    return lines + ["</ul>"]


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
            rows.append({"card": card, "verdict": verdict, "week": issue["week"],
                         "try": _card_id(issue["week"], card) if _tryable(card, overrides) else ""})
    ordered = sorted(months, reverse=True)
    lines += ['<p class="lead">달마다 그 달 주차의 카드를 판정 순으로 모았다. 기본은 가장 최근 달이다.</p>',
              _switch("data-month", "달", [(m, month_label(m)) for m in ordered])]
    for month in ordered:
        lines.append(f'<div class="month-panel" data-month-panel="{_e(month)}">')
        if not months[month]:
            lines += ['<p class="none">이 달에는 소개한 카드가 없다.</p>', "</div>"]
            continue
        for name, verdicts in MONTH_GROUPS:
            rows = sorted((r for r in months[month] if r["verdict"] in verdicts),
                          key=lambda r: verdicts.index(r["verdict"]))
            rows = [{**r, "full": verdicts[0] != "참고"} for r in rows]
            note = [EMPTY_NOTE] if rows else []              # the script shows it when the filters hide every row
            lines += ['<div class="month-group">', f'<h3>{name}<span class="group-n">{len(rows)}건</span></h3>',
                      *_month_rows(rows), *note, "</div>"]
        lines.append("</div>")
    return lines + ["</section>"]


# -- page ------------------------------------------------------------------------------


def _filters() -> list[str]:
    def button(value: str) -> str:
        pressed = "true" if value == "전체" else "false"
        return (f'<button type="button" class="control" data-filter-tag="{_e(value)}" aria-pressed="{pressed}">'
                f"{_e(value)}</button>")

    return ['<nav class="filters" id="filters" aria-label="걸러 보기" hidden>', '<div class="wrap filters-row">',
            '<div class="filter"><span class="filter-name">직군</span>'
            f'<div class="choices" role="group" aria-label="직군">{"".join(button(tag) for tag in ("전체", *FILTER_TAGS))}'
            "</div></div>",
            '<div class="filter"><label for="q" class="filter-name">찾기</label>'
            '<input type="search" id="q" placeholder="이름이나 낱말"></div>', "</div>", "</nav>"]


def render_site(entries: list[dict], issues: list[dict], today: date, contact: str = "") -> str:
    overrides = human_verdicts(entries)
    verdicts = [*VERDICTS, *sorted({e["verdict"] for e in entries} - set(VERDICTS))]
    groups = [(verdict, sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold()))
              for verdict in verdicts]
    ids = {id(entry): number for number, entry in
           enumerate((entry for _, group in groups for entry in group), start=1)}
    tries: dict[str, str] = {}                            # card name -> id of its newest card with a try button
    for issue in issues:
        for c in issue["cards"]:
            if _tryable(c, overrides):
                tries.setdefault(c["title"].casefold(), _card_id(issue["week"], c))
    latest = issues[0] if issues else None
    contact = contact.strip()
    lines = ["<!DOCTYPE html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">',
             f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
             '<meta name="referrer" content="no-referrer">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>AX 레이더</title>", "<style>", STYLE, "</style>", "</head>", "<body>",
             *_hero(groups, ids, latest, today), *_filters(), '<main class="wrap">',
             *_cards_section(issues, overrides, today), *_months_section(issues, entries, overrides),
             *_radar_section(groups, ids, today, tries)]
    lines += ['<section id="request" class="request">', "<h2>검토 요청</h2>",
              f"<p>보고 싶은 도구가 있다면 도구 이름과 주소를 {_e(contact) if contact else '운영자'}에게 보낸다.</p>",
              "</section>", *_help_dialog(), *(_trial_dialog() if tries else []), "</main>", "<script>", SCRIPT, "</script>", "</body>", "</html>"]
    return "\n".join(lines) + "\n"
