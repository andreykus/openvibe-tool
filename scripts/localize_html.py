#!/usr/bin/env python3
"""One-off: replace Chinese text/attributes in web/index.html with catalog keys."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
zh = json.loads((ROOT / "locales" / "zh.json").read_text(encoding="utf-8"))
REV = {v: k for k, v in zh.items()}
VOID = {"meta", "link", "br", "img", "input", "hr"}
SKIP_TEXT_PARENTS = {"title", "option", "textarea"}
CJK = re.compile(r"[\u4e00-\u9fff]")


def transform(text):
    # attributes first
    def attr(match):
        name, value = match.group(1), match.group(2)
        key = REV.get(value)
        if not key:
            return match.group(0)
        return 'data-i18n-%s="%s" %s=""' % (name, key, name)

    text = re.sub(r'(placeholder|aria-label|title)="([^"]*)"', attr, text)

    parts = re.split(r'(<[^>]+>)', text)
    out = []
    stack = []
    for part in parts:
        if part.startswith("<"):
            tag = re.match(r"</?\s*([a-zA-Z0-9]+)", part)
            name = tag.group(1).lower() if tag else ""
            if part.startswith("</"):
                if stack and stack[-1] == name:
                    stack.pop()
            elif not part.endswith("/>") and name not in VOID:
                stack.append(name)
            out.append(part)
            continue
        stripped = part.strip()
        key = REV.get(stripped)
        if not key or not CJK.search(part):
            out.append(part)
            continue
        parent = stack[-1] if stack else ""
        if parent in SKIP_TEXT_PARENTS:
            # put the key on the element itself (span is invalid inside title/option/textarea)
            out.append("")  # text is dropped; attribute is added in a second pass
        else:
            out.append('<span data-i18n="%s"></span>' % key)
    return "".join(out)


def add_parent_attrs(html):
    """For title/option/textarea, attach data-i18n to the opening tag instead of wrapping."""
    def repl(match):
        tag, attrs, content = match.group(1), match.group(2), match.group(3)
        stripped = content.strip()
        key = REV.get(stripped)
        if not key or not CJK.search(content):
            return match.group(0)
        if "data-i18n=" in attrs:
            return match.group(0)
        return "<%s%s data-i18n=\"%s\"></%s>" % (tag, attrs, key, tag)

    return re.sub(r"<(title|option|textarea)([^>]*)>([^<]*)</\1>", repl, html)


def main():
    path = ROOT / "web" / "index.html"
    html = path.read_text(encoding="utf-8")
    html = add_parent_attrs(html)
    html = transform(html)
    path.write_text(html, encoding="utf-8")
    print("remaining CJK:", len(CJK.findall(html)))


if __name__ == "__main__":
    main()
