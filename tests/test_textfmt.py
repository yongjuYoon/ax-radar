import pytest

from ax_radar.textfmt import COPY_CSS, COPY_SCRIPT, render_text

A = 'target="_blank" rel="noopener noreferrer"'


def test_prose_becomes_one_item_per_sentence():
    assert render_text("가는 하다. 나는 한다.") == "<ul>\n<li>가는 하다.</li>\n<li>나는 한다.</li>\n</ul>"


def test_single_sentence_is_still_a_list_and_lines_join():
    assert render_text("문단 한\n줄") == "<ul>\n<li>문단 한 줄</li>\n</ul>"


def test_existing_list_lines_stay_one_list():
    assert render_text("- a\n- b") == "<ul>\n<li>a</li>\n<li>b</li>\n</ul>"


def test_heading_and_blocks_keep_order():
    out = render_text("## 제목\n\n- 가\n\n끝이다. 정말이다.")
    assert out.startswith("<h4>제목</h4>\n<ul>\n<li>가</li>") and out.count("<ul>") == 2 and out.count("<li>") == 3


def test_bare_url_is_a_link_without_trailing_punctuation():
    out = render_text("보라 (https://x.com/a).")
    assert f'<a href="https://x.com/a" {A}>https://x.com/a</a>).' in out


def test_url_with_balanced_parens_and_ampersand():
    out = render_text("https://x.com/a_(b)?q=1&r=2 끝")
    assert f'<a href="https://x.com/a_(b)?q=1&amp;r=2" {A}>' in out


def test_markdown_link_and_unsafe_forms():
    assert f'<a href="https://x.example/p" {A}>글</a>' in render_text("[글](https://x.example/p)")
    for text in ["![x](https://x.example/i.png)", "[글](javascript:alert(1))", "<img src=x onerror=alert(1)>"]:
        out = render_text(text)
        assert "<a" not in out and "<img" not in out


def test_inline_code():
    assert "<li><code>pip install x</code>로 깐다.</li>" in render_text("`pip install x`로 깐다.")


def test_code_span_with_period_space_is_not_split():
    assert render_text("`a. b` 쓴다.").count("<li>") == 1


def test_fenced_block_has_copy_button():
    out = render_text("```\npip install x\nx --version\n```")
    assert out == ('<div class="code"><pre><code>pip install x\nx --version</code></pre>'
                   '<button type="button" class="copy" hidden>복사</button></div>')


def test_fenced_block_is_escaped_and_not_formatted():
    out = render_text("```\n<b>a. b</b> https://x.com\n```")
    assert "&lt;b&gt;a. b&lt;/b&gt; https://x.com" in out and "<a" not in out and "<li>" not in out


def test_version_number_is_not_split():
    assert render_text("v0.1.10은 된다.").count("<li>") == 1


def test_html_is_escaped():
    out = render_text("<script>alert(1)</script>")
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_shared_assets_are_self_contained_strings():
    assert "clipboard.writeText" in COPY_SCRIPT and "복사됨" in COPY_SCRIPT and "1500" in COPY_SCRIPT
    assert ".code" in COPY_CSS and ".copy" in COPY_CSS and ":focus-within" in COPY_CSS
    for asset in (COPY_SCRIPT, COPY_CSS):
        assert "http://" not in asset and "https://" not in asset


def test_copy_button_is_always_visible_on_touch_screens():
    assert "@media (hover: none) { .copy { opacity: 1; } }" in COPY_CSS


@pytest.mark.parametrize("text", ["", "\n\n"])
def test_empty_text(text):
    assert render_text(text) == ""


def test_url_stops_before_korean_particle_and_fullwidth_punctuation():
    out = render_text("https://github.com/a/b에서 본다.")
    assert f'<a href="https://github.com/a/b" {A}>https://github.com/a/b</a>에서 본다.' in out
    out = render_text("https://x.com/a。")
    assert f'<a href="https://x.com/a" {A}>https://x.com/a</a>。' in out


def test_sentences_split_only_at_endings():
    assert render_text("e.g. 보자").count("<li>") == 1
    assert render_text("1. 항목 2. 항목").count("<li>") == 1
    assert render_text("v0.1.10은 된다. 다음이다.").count("<li>") == 2
    assert render_text("되나? 된다! 좋다.").count("<li>") == 3


def test_xss_strings_stay_inert():
    assert " onmouseover=" not in render_text('https://x.com/"onmouseover=alert(1)')
    assert "<script>" not in render_text("`</code><script>`")
    assert "&lt;script&gt;" in render_text("`</code><script>`")
    assert 'href="javascript:' not in render_text("[a](javascript:alert(1))")


def test_bold_lead_word():
    out = render_text("- **SW:** 코드를 고친다.")
    assert out == "<ul>\n<li><strong>SW:</strong> 코드를 고친다.</li>\n</ul>"
    assert "<strong>" not in render_text("`**a**`") and "**" in render_text("한 쪽만 **열림")


def test_numbered_steps_are_an_ordered_list():
    out = render_text("1. 설치한다.\n2. 연결한다.\n\n끝이다.")
    assert out.startswith("<ol>\n<li>설치한다.</li>\n<li>연결한다.</li>\n</ol>") and out.count("<ul>") == 1


def test_numbered_list_then_bullets_are_two_lists():
    out = render_text("1. 하나\n- 둘")
    assert out == "<ol>\n<li>하나</li>\n</ol>\n<ul>\n<li>둘</li>\n</ul>"


def test_indented_line_continues_the_list_item():
    out = render_text("- 색인을 만든다.\n  예: `init`을 하면 → 색인이 생긴다.\n- 다음")
    assert out == ('<ul>\n<li>색인을 만든다.<span class="more">예: <code>init</code>을 하면 → 색인이 생긴다.</span></li>\n'
                   "<li>다음</li>\n</ul>")
    assert render_text("  들여 쓴 글이다.") == "<ul>\n<li>들여 쓴 글이다.</li>\n</ul>"
