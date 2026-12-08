from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import escape

from django.utils.safestring import SafeString, mark_safe

TOKEN_RE = re.compile(r"`(?P<code>[^`\n]+)`|(?P<url>\bhttps?://[^\s<>\"'`]+)")
BOLD_RE = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
STAR_RE = re.compile(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])")
UNDERSCORE_RE = re.compile(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])")
STRIKE_RE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
BULLET_RE = re.compile(r"^\s*[-*•]\s+(?P<text>.*)$")
NUMBER_RE = re.compile(r"^\s*(?P<number>\d{1,6})[.)]\s+(?P<text>.*)$")
QUOTE_RE = re.compile(r"^\s*>\s?(?P<text>.*)$")
RULE_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
TASK_RE = re.compile(r"^\[(?P<mark>[ xX])\]\s+(?P<text>.*)$")
TRAILING = ".,;:!?"


@dataclass
class Block:
    kind: str
    lines: list[str] = field(default_factory=list)
    start: int = 1


def classify(line: str) -> tuple[str, str, int]:
    if not line.strip():
        return "blank", "", 0
    if RULE_RE.match(line):
        return "rule", "", 0
    match = BULLET_RE.match(line)
    if match:
        return "bullet", match.group("text"), 0
    match = NUMBER_RE.match(line)
    if match:
        return "number", match.group("text"), int(match.group("number"))
    match = QUOTE_RE.match(line)
    if match:
        return "quote", match.group("text"), 0
    return "text", line.strip(), 0


def split_blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    current: Block | None = None
    for raw in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        kind, content, number = classify(raw)
        if kind == "blank":
            current = None
            continue
        if kind == "rule":
            blocks.append(Block("rule"))
            current = None
            continue
        if current is None or current.kind != kind:
            current = Block(kind, start=number or 1)
            blocks.append(current)
        current.lines.append(content)
    return blocks


def trim_url(url: str) -> tuple[str, str]:
    tail = ""
    while url:
        last = url[-1]
        if last in TRAILING:
            tail = last + tail
            url = url[:-1]
        elif last == ")" and url.count("(") < url.count(")"):
            tail = last + tail
            url = url[:-1]
        else:
            break
    return url, tail


def emphasize(escaped: str) -> str:
    escaped = BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    escaped = STRIKE_RE.sub(r"<del>\1</del>", escaped)
    escaped = STAR_RE.sub(r"<em>\1</em>", escaped)
    return UNDERSCORE_RE.sub(r"<em>\1</em>", escaped)


def render_inline(raw: str) -> str:
    parts: list[str] = []
    position = 0
    pending = ""
    for match in TOKEN_RE.finditer(raw):
        pending += raw[position : match.start()]
        position = match.end()
        if match.group("code") is not None:
            parts.append(emphasize(escape(pending)))
            pending = ""
            parts.append(f"<code>{escape(match.group('code'))}</code>")
            continue
        url, tail = trim_url(match.group("url"))
        if len(url) <= len("https://"):
            pending += match.group("url")
            continue
        parts.append(emphasize(escape(pending)))
        pending = tail
        safe = escape(url)
        parts.append(f'<a href="{safe}" rel="nofollow noopener noreferrer">{safe}</a>')
    pending += raw[position:]
    parts.append(emphasize(escape(pending)))
    return "".join(parts)


def render_item(content: str) -> str:
    match = TASK_RE.match(content)
    if not match:
        return f"<li>{render_inline(content)}</li>"
    done = match.group("mark") in "xX"
    state = " checked" if done else ""
    css = "task done" if done else "task"
    return (
        f'<li class="{css}"><input type="checkbox" disabled{state}> {render_inline(match.group("text"))}</li>'
    )


def render_block(block: Block) -> str:
    if block.kind == "rule":
        return "<hr>"
    if block.kind == "bullet":
        items = "".join(render_item(line) for line in block.lines)
        return f"<ul>{items}</ul>"
    if block.kind == "number":
        items = "".join(render_item(line) for line in block.lines)
        start = f' start="{block.start}"' if block.start != 1 else ""
        return f"<ol{start}>{items}</ol>"
    body = "<br>\n".join(render_inline(line) for line in block.lines)
    if block.kind == "quote":
        return f"<blockquote><p>{body}</p></blockquote>"
    return f"<p>{body}</p>"


def render(text: str) -> SafeString:
    return mark_safe("\n".join(render_block(block) for block in split_blocks(text)))


def plain_line(line: str) -> str:
    task = TASK_RE.match(line)
    if task:
        line = task.group("text")
    line = TOKEN_RE.sub(lambda m: m.group("code") or m.group("url"), line)
    line = BOLD_RE.sub(r"\1", line)
    line = STRIKE_RE.sub(r"\1", line)
    line = STAR_RE.sub(r"\1", line)
    return UNDERSCORE_RE.sub(r"\1", line)


def plain(text: str) -> str:
    pieces = []
    for block in split_blocks(text):
        lines = [plain_line(line) for line in block.lines]
        if block.kind in {"bullet", "number"}:
            pieces.append("; ".join(lines))
        elif lines:
            pieces.append(" ".join(lines))
    return " ".join(pieces)
