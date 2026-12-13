"""Text to HTML for every page: sentence lists, numbered steps, bold lead words, links, inline code and copyable
code blocks. An indented line right after a list item continues that item (a `<span class="more">` line in it).

Shared by the reader page and the operator page; standard library only, no external resources.
"""

import html
import re

_ENTITY_STOP = r"(?!&(?:quot|lt|gt|#x27);)"
_INLINE = re.compile(
    r"`([^`]+)`"
    r"|(!\[[^\]]*\]\(https?://[^)\s]*\))"
    r"|\[([^\]]*)\]\((https?://[^)\s]*)\)"
    r"|(https?://(?:" + _ENTITY_STOP + r"(?![<>\"'`])[\x21-\x7e])+)"
    r"|\*\*([^*\s](?:[^*]*[^*\s])?)\*\*")
_ORDERED = re.compile(r"\d{1,2}\. (.*)")
_SENTENCE_END = re.compile(r"(?<=[다요음함]\.)\s+|(?<=[?!])\s+")
_TRAILING = ".,:!?)]};"
COPY_LABEL = "복사"


def _anchor(label: str, url: str) -> str:
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{label}</a>'


def _trim_url(url: str) -> tuple[str, str]:
    """Split a bare address from the punctuation that follows it in the sentence."""
    tail = ""
    while url and url[-1] in _TRAILING:
        if url[-1] == ";" and re.search(r"&#?\w+;$", url):
            break
        if url[-1] == ")" and url.count(")") <= url.count("("):
            break
        tail = url[-1] + tail
        url = url[:-1]
    return url, tail


def _inline(escaped: str) -> str:
    def replace(match: re.Match) -> str:
        if match.group(1) is not None:
            return f"<code>{match.group(1)}</code>"
        if match.group(2) is not None:
            return match.group(2)
        if match.group(4) is not None:
            return _anchor(match.group(3), match.group(4))
        if match.group(6) is not None:
            return f"<strong>{match.group(6)}</strong>"
        url, tail = _trim_url(match.group(5))
        return _anchor(url, url) + tail
    return _INLINE.sub(replace, escaped)


def _sentences(text: str) -> list[str]:
    """Cut after a full stop followed by a space, but never inside a code span."""
    parts, start = [], 0
    for match in _SENTENCE_END.finditer(text):
        if text.count("`", start, match.start()) % 2 == 0:
            parts.append(text[start:match.start()])
            start = match.end()
    parts.append(text[start:])
    return [part for part in parts if part.strip()]


def _code_block(lines: list[str]) -> str:
    return (f'<div class="code"><pre><code>{html.escape(chr(10).join(lines))}</code></pre>'
            f'<button type="button" class="copy" hidden>{COPY_LABEL}</button></div>')


def render_text(md: str) -> str:
    out: list[str] = []
    items: list[str] = []
    prose: list[str] = []
    fence: list[str] | None = None
    state = {"tag": "ul", "item": False}  # the open list's tag; whether its last entry is a written list item

    def add(tag: str, entries: list[str], item: bool) -> None:
        if items and state["tag"] != tag:
            close()
        state["tag"] = tag
        items.extend(entries)
        state["item"] = item

    def flush_prose() -> None:
        if prose:
            add("ul", [f"<li>{_inline(html.escape(s))}</li>" for s in _sentences(" ".join(prose))], False)
            prose.clear()

    def close() -> None:
        tag = state["tag"]
        out.append(f"<{tag}>\n" + "\n".join(items) + f"\n</{tag}>")
        items.clear()
        state["item"] = False

    def flush() -> None:
        flush_prose()
        if items:
            close()

    for line in md.splitlines():
        text = line.strip()
        ordered = _ORDERED.fullmatch(text)
        if fence is not None:
            if text.startswith("```"):
                out.append(_code_block(fence))
                fence = None
            else:
                fence.append(line.rstrip())
        elif text.startswith("```"):
            flush()
            fence = []
        elif not text:
            flush()
        elif text.startswith("## "):
            flush()
            out.append(f"<h4>{_inline(html.escape(text[3:]))}</h4>")
        elif text.startswith("- "):
            flush_prose()
            add("ul", [f"<li>{_inline(html.escape(text[2:]))}</li>"], True)
        elif ordered:
            flush_prose()
            add("ol", [f"<li>{_inline(html.escape(ordered.group(1)))}</li>"], True)
        elif line[:1].isspace() and state["item"] and not prose:
            items[-1] = items[-1][:-len("</li>")] + f'<span class="more">{_inline(html.escape(text))}</span></li>'
        else:
            prose.append(text)
    if fence is not None:
        out.append(_code_block(fence))
    flush()
    return "\n".join(out)

COPY_CSS = """\
code { padding: 0.0625rem 0.3125rem; border-radius: 6px; background: var(--chip, #eef1f5); }
.code { position: relative; margin: 0.5rem 0; }
.more { display: block; margin-top: 0.125rem; }
.code pre { margin: 0; padding: 0.75rem 1rem; border-radius: 12px; background: var(--page, #f2f4f7); font-size: 0.875rem; white-space: pre-wrap; overflow-wrap: anywhere; }
.code code { padding: 0; background: none; font-size: inherit; }
.copy { position: absolute; top: 0.375rem; right: 0.375rem; min-height: 1.75rem; padding: 0 0.625rem; border: 1px solid var(--line-strong, #cbd3de); border-radius: 8px; background: var(--surface, #fff); color: var(--ink, #17202e); font-size: 0.8125rem; cursor: pointer; opacity: 0; }
.code:hover .copy, .code:focus-within .copy, .copy:focus-visible { opacity: 1; }
@media (hover: none) { .copy { opacity: 1; } }"""

COPY_SCRIPT = """\
(function () {
  var buttons = document.querySelectorAll(".code .copy");
  for (var i = 0; i < buttons.length; i++) {
    buttons[i].hidden = false;
  }
  document.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest(".code .copy") : null;
    if (!button) {
      return;
    }
    var pre = button.parentNode.querySelector("pre");
    var done = function (text) {
      button.textContent = text;
      setTimeout(function () {
        button.textContent = "복사";
      }, 1500);
    };
    var select = function () {
      var range = document.createRange();
      range.selectNodeContents(pre);
      var selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      done("글을 골랐다");
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(pre.textContent).then(function () {
        done("복사됨");
      }, select);
    } else {
      select();
    }
  });
})();"""
