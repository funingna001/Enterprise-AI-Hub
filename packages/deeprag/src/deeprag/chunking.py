import re


class ChunkingError(ValueError):
    """文档内容无法生成可发布的片段。"""


def split_document(raw, filename, max_chars=1000):
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    pieces = []
    headings = []
    lines = []
    length = 0
    start = end = 1

    def flush():
        if lines:
            pieces.append(dict(body="\n".join(lines), line_start=start, line_end=end, section=" / ".join(headings)))
            lines.clear()
            if len(pieces) > 8192:
                raise ChunkingError("片段超过 8192 个，请拆分文档")

    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        line = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.+)$", line) if filename.lower().endswith(".md") else None
        if heading or not line:
            flush()
            length = 0
            if heading:
                depth = len(heading[1])
                headings[depth-1:] = []
                headings.extend([""] * (depth - 1 - len(headings)))
                headings.append(heading[2][:200])
        # 同一原文行切出的各段沿用 number，引用才能跳回原文。
        for offset in range(0, len(line), max_chars):
            part = line[offset:offset+max_chars]
            if length + len(part) + 1 > max_chars:
                flush()
                length = 0
            if not lines:
                start = number
            end = number
            lines.append(part)
            length += len(part) + 1
    flush()
    if not pieces:
        raise ChunkingError("文档没有可切分的文本")
    return pieces
