#!/usr/bin/env python3
"""Per-card bundling of the Business Text afterRender code: keep only what one card needs.

Every card of the summary and section dashboards used to carry the whole renderer (router picture, common.js,
summary.js and, for sections, sections.js: 75-115 KB per card), whatever it draws. `bundle(src, card)`:

  1. splits the script into top-level statements (a small lexer that knows strings, template literals with
     ${...}, comments and regular expression literals, so CSS/HTML inside templates is never mistaken for code);
  2. replaces the card dispatcher by a direct call of the card's function and keeps, in their original order, only
     the declarations reachable from it plus every top-level statement with side effects;
  3. drops comments and the indentation of code lines (template literal text is left untouched).

Order and evaluation are unchanged: only unreachable declarations and comments are removed.
"""
import re

KEYWORDS_BEFORE_REGEX = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do"}
DECL = re.compile(r"^(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)|^(?:const|let|var|class)\s+([A-Za-z_$][\w$]*)")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")


def _lex(src):
    """Yield (kind, text, top) pieces: kind in code/str/tpl/comment/regex/ws; top = at statement level."""
    i, n = 0, len(src)
    stack = []          # 'tpl' or 'expr' (code inside ${...}) frames
    depth = [0]         # bracket depth per code frame
    prev = ""           # previous significant code token (for regex detection)
    while i < n:
        c = src[i]
        if stack and stack[-1] == "tpl":
            j = i
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "`":
                    break
                if src.startswith("${", j):
                    break
                j += 1
            if j > i:
                yield "tpl", src[i:j], False
            if j >= n:
                return
            if src[j] == "`":
                yield "tpl", "`", False
                stack.pop()
                i, prev = j + 1, "`"
            else:
                yield "tpl", "${", False
                stack.append("expr")
                depth.append(0)
                i, prev = j + 2, "("
            continue
        top = not stack and depth[-1] == 0
        if c in " \t\r\n":
            j = i
            while j < n and src[j] in " \t\r\n":
                j += 1
            yield "ws", src[i:j], top
            i = j
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            yield "comment", src[i:j], top
            i = j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            yield "comment", src[i:j], top
            i = j
            continue
        if c in "'\"":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            yield "str", src[i:j + 1], top
            i, prev = j + 1, "str"
            continue
        if c == "`":
            yield "tpl", "`", top
            stack.append("tpl")
            i, prev = i + 1, "`"
            continue
        if c == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^" or prev in KEYWORDS_BEFORE_REGEX):
            j, cls = i + 1, False
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "[":
                    cls = True
                elif src[j] == "]":
                    cls = False
                elif src[j] == "/" and not cls:
                    break
                j += 1
            j += 1
            while j < n and (src[j].isalnum()):
                j += 1
            yield "regex", src[i:j], top
            i, prev = j, "regex"
            continue
        m = IDENT.match(src, i)
        if m:
            yield "code", m.group(0), top
            i, prev = m.end(), m.group(0)
            continue
        if c in "([{":
            depth[-1] += 1
        elif c in ")]}":
            if stack and stack[-1] == "expr" and depth[-1] == 0 and c == "}":
                stack.pop()
                depth.pop()
                yield "tpl", "}", False
                i, prev = i + 1, ")"
                continue
            depth[-1] -= 1
        yield "code", c, top
        i, prev = i + 1, c
    return


def statements(src):
    """Top-level statements: a new one starts at a line that begins (column 0) in statement-level code."""
    out, cur, at_line_start = [], [], True
    for kind, text, top in _lex(src):
        if top and at_line_start and kind in ("code", "str", "tpl", "regex", "comment") and cur and \
                not text.startswith((".", ")", "]", "}", "+", "?", ":", "|", "&", ",")):
            out.append(cur)
            cur = []
        cur.append((kind, text))
        if kind == "ws":
            at_line_start = text.endswith("\n")      # column 0: an indented line continues
        else:
            at_line_start = False
    if cur:
        out.append(cur)
    return out


def _decl(stmt):
    head = "".join(t for k, t in stmt if k != "comment").lstrip()
    m = DECL.match(head)
    if not m:
        return set()
    names = {m.group(1) or m.group(2)}
    if head.startswith(("const", "let", "var")):        # `const a = 1, b = 2;` at the top of the statement
        depth = 0
        toks = [(k, t) for k, t in stmt if k == "code"]
        for idx, (k, t) in enumerate(toks):
            if t in "([{":
                depth += 1
            elif t in ")]}":
                depth -= 1
            elif t == "," and depth == 0 and idx + 1 < len(toks) and IDENT.fullmatch(toks[idx + 1][1]):
                names.add(toks[idx + 1][1])
    return names


def _refs(stmt):
    refs, prev = set(), ""
    for k, t in stmt:
        if k == "code":
            if IDENT.fullmatch(t) and prev != ".":
                refs.add(t)
            prev = t
        elif k != "ws":
            prev = ""
    return refs


def _text(stmt, minify=True):
    if not minify:
        return "".join(t for _, t in stmt)
    out = []
    for k, t in stmt:
        if k == "comment":
            continue
        if k == "ws":
            out.append("\n" if "\n" in t else " ")
        else:
            out.append(t)
    return "".join(out).strip()


def card_function(src, card):
    """Name of the function that draws `card`, from the dispatcher maps in summary.js / sections.js."""
    for m in re.finditer(r"\(\(\{([^}]*)\}\)\[CFG\.card\]|const XCARDS = \{([^}]*)\}", src):
        for part in (m.group(1) or m.group(2)).split(","):
            k, _, v = part.strip().partition(":")
            if k.strip() == card:
                return (v or k).strip()
    raise KeyError(f"card {card!r} not found in the dispatchers")


def bundle(src, card, minify=True):
    stmts = statements(src)
    entry = card_function(src, card)
    decls = [_decl(s) for s in stmts]
    refs = [_refs(s) for s in stmts]
    owner = {}
    for idx, names in enumerate(decls):
        for nm in names:
            owner.setdefault(nm, []).append(idx)
    keep = set()
    is_dispatch = ["[CFG.card]" in "".join(t for _, t in s) for s in stmts]
    todo = [idx for idx, d in enumerate(decls) if not d and not is_dispatch[idx]
            and any(k != "comment" and k != "ws" for k, _ in stmts[idx])]
    todo += owner.get(entry, []) + owner.get("CFG", [])   # CFG names the card: kept for tools and tests
    keep.update(todo)
    while todo:
        idx = todo.pop()
        for r in refs[idx]:
            for j in owner.get(r, []):
                if j not in keep:
                    keep.add(j)
                    todo.append(j)
    body = [_text(s, minify) for idx, s in enumerate(stmts) if idx in keep]
    return "\n".join(b for b in body if b) + f"\n{entry}();\n"
