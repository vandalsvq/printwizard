"""Резолвит Jekyll-ссылки в плейсхолдеры topic-keys.

Поддерживаемые формы:

* Markdown reference: `[текст][N]` + определение `[N]: ./path.html#anchor`
* Markdown inline: `[текст](./path.html#anchor)`
* HTML-ссылка: `<a href="./path.html#anchor">текст</a>`

Резолвер `(target_file, anchor) → topic_key | None` инъектируется снаружи.
`target_file` — относительный путь (как в href, например `./ch_02_05.html`)
или None для ссылок только с anchor (`#анкер`). Резолвер сам решает, как
сопоставить.

При успешном резолве: `текст (см. topic: <key>)`.
При неудаче: остаётся `текст`.
"""

import re
import os.path
from typing import Callable, Optional


LinkResolver = Callable[[Optional[str], Optional[str]], Optional[str]]


_REF_DEF_RE = re.compile(
    r"^\s*\[([^\]]+)\]:\s*(\S+)\s*$",
    re.MULTILINE,
)
_REF_USE_RE = re.compile(r"\[([^\[\]]+)\]\[([^\[\]]+)\]")
_INLINE_RE = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")
_HTML_LINK_RE = re.compile(
    r"<a\s+[^>]*?href\s*=\s*\"([^\"]+)\"[^>]*>(.*?)</a>",
    re.IGNORECASE | re.DOTALL,
)


def _split_url(url: str, current_file: str) -> tuple:
    """Разбивает url на (target_file_relative_to_docs, anchor).

    `current_file` — относительный путь обрабатываемого файла внутри /docs
    (например, "guide/ch_02_08.md"). Используется для резолва ссылок без
    file-части типа `#анкер`.
    """
    if "#" in url:
        path_part, anchor = url.split("#", 1)
    else:
        path_part, anchor = url, ""

    path_part = path_part.strip()
    anchor = anchor.strip() or None

    if not path_part:
        target_file = current_file
    else:
        path_part = path_part.replace(".html", ".md")
        if path_part.startswith("./") or path_part.startswith("../"):
            base_dir = os.path.dirname(current_file)
            target_file = os.path.normpath(os.path.join(base_dir, path_part))
        elif path_part.startswith("/"):
            target_file = path_part.lstrip("/")
        else:
            target_file = path_part

    target_file = target_file.replace(os.sep, "/").rstrip("/")
    # Starlight-ссылки — директорийные slug'и (`/guide/ch-01-01/`); приводим к .md.
    if target_file and not target_file.endswith(".md"):
        target_file += ".md"
    return target_file, anchor


_FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")


def _mask_fenced_blocks(
    text: str, placeholders: dict, sentinel: str
) -> str:
    """Выносит fenced code blocks в плейсхолдеры до разбора ссылок."""
    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    while i < len(lines):
        line_no_nl = lines[i].rstrip("\r\n")
        m = _FENCE_OPEN_RE.match(line_no_nl)
        if m:
            fence = m.group(1)
            info = m.group(2)
            # По CommonMark info string backtick-fence не содержит "`".
            if not (fence[0] == "`" and "`" in info):
                fence_char = fence[0]
                fence_len = len(fence)
                block = [lines[i]]
                j = i + 1
                while j < len(lines):
                    block.append(lines[j])
                    stripped = lines[j].strip(" \t\r\n")
                    if (
                        len(stripped) >= fence_len
                        and set(stripped) == {fence_char}
                    ):
                        j += 1
                        break
                    j += 1
                full_block = "".join(block)
                # Перенос строки после закрывающего fence остаётся снаружи,
                # чтобы следующая строка корректно матчилась с `^`.
                body = full_block.rstrip("\r\n")
                trailing = full_block[len(body):]
                key = f"{sentinel}F{len(placeholders)}\x00"
                placeholders[key] = body
                out.append(key + trailing)
                i = j
                continue
        out.append(lines[i])
        i += 1
    return "".join(out)


def _mask_inline_code(
    text: str, placeholders: dict, sentinel: str
) -> str:
    """Выносит inline code spans (`...`) в плейсхолдеры без пересечения абзацев."""
    runs = list(re.finditer(r"`+", text))
    if not runs:
        return text

    out = []
    cursor = 0
    idx = 0
    while idx < len(runs):
        m_open = runs[idx]
        if m_open.start() < cursor:
            idx += 1
            continue
        # Экранированный обратным слэшем `` \` `` не открывает code span.
        bs = 0
        pos = m_open.start() - 1
        while pos >= 0 and text[pos] == "\\":
            bs += 1
            pos -= 1
        if bs % 2 == 1:
            idx += 1
            continue

        open_len = len(m_open.group(0))
        close_idx = None
        for cand in range(idx + 1, len(runs)):
            m_close = runs[cand]
            if _BLANK_LINE_RE.search(text, m_open.end(), m_close.start()):
                break
            if len(m_close.group(0)) == open_len:
                close_idx = cand
                break

        if close_idx is None:
            idx += 1
            continue

        m_close = runs[close_idx]
        key = f"{sentinel}I{len(placeholders)}\x00"
        placeholders[key] = text[m_open.start():m_close.end()]
        out.append(text[cursor:m_open.start()])
        out.append(key)
        cursor = m_close.end()
        idx = close_idx + 1

    out.append(text[cursor:])
    return "".join(out)


def _mask_code(text: str) -> tuple:
    """Заменяет code blocks и inline code на плейсхолдеры."""
    sentinel = "\x00PWCODE_"
    while sentinel in text:
        sentinel = "_" + sentinel
    placeholders: dict = {}
    masked = _mask_fenced_blocks(text, placeholders, sentinel)
    masked = _mask_inline_code(masked, placeholders, sentinel)
    return masked, placeholders


def _unmask_code(text: str, placeholders: dict) -> str:
    """Восстанавливает исходные фрагменты кода из плейсхолдеров."""
    for key, value in placeholders.items():
        text = text.replace(key, value)
    return text


def inline_references(text: str) -> str:
    """Заинлайнивает Markdown reference-ссылки до разбивки на секции.

    Находит все определения `[N]: url` (могут быть в конце файла),
    заменяет inline-использования `[text][N]` на `[text](url)`. Сами
    определения удаляет.

    Запускается до `split_h2_sections`, чтобы ссылки не терялись когда
    определения попадают в одну секцию, а использования — в другую.
    """
    text, placeholders = _mask_code(text)
    refs = {}
    for match in _REF_DEF_RE.finditer(text):
        refs[match.group(1)] = match.group(2)
    if not refs:
        return _unmask_code(text, placeholders)

    text = _REF_DEF_RE.sub("", text)

    def expand(match: re.Match) -> str:
        link_text = match.group(1)
        ref_id = match.group(2)
        url = refs.get(ref_id)
        if url is None:
            return match.group(0)
        return f"[{link_text}]({url})"

    text = _REF_USE_RE.sub(expand, text)
    return _unmask_code(text, placeholders)


def apply(text: str, current_file: str, resolver: LinkResolver) -> str:
    """Резолвит все ссылки в тексте через resolver."""
    text, placeholders = _mask_code(text)

    refs = {}
    for match in _REF_DEF_RE.finditer(text):
        refs[match.group(1)] = match.group(2)
    text = _REF_DEF_RE.sub("", text)

    def replace_ref(match: re.Match) -> str:
        link_text = match.group(1)
        ref_id = match.group(2)
        url = refs.get(ref_id)
        if not url:
            return match.group(0)
        target_file, anchor = _split_url(url, current_file)
        topic = resolver(target_file, anchor)
        if topic:
            return f"{link_text} (см. topic: {topic})"
        return link_text

    def replace_inline(match: re.Match) -> str:
        link_text = match.group(1)
        url = match.group(2)
        target_file, anchor = _split_url(url, current_file)
        if target_file == current_file and anchor is None and not url.startswith("#"):
            return link_text
        topic = resolver(target_file, anchor)
        if topic:
            return f"{link_text} (см. topic: {topic})"
        return link_text

    def replace_html(match: re.Match) -> str:
        url = match.group(1)
        link_text = match.group(2).strip()
        target_file, anchor = _split_url(url, current_file)
        topic = resolver(target_file, anchor)
        if topic:
            return f"{link_text} (см. topic: {topic})"
        return link_text

    text = _REF_USE_RE.sub(replace_ref, text)
    text = _INLINE_RE.sub(replace_inline, text)
    text = _HTML_LINK_RE.sub(replace_html, text)

    return _unmask_code(text, placeholders)
