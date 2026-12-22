#!/usr/bin/env python3
"""把 knowledge-base/articles/*.md 合并生成一个可离线双击打开的 HTML 文件。

用法: build_offline.py
输出: knowledge-base/offline/知识库.html （单文件，自带样式，不依赖网络）
"""
import html
import os
import re
import sys
import base64

# Bundle helper: knowledge-base root is passed as argv[1], defaulting to
# DSH_PROFILE_DIR/knowledge-base so the script also works when run by hand.
ROOT = (sys.argv[1] if len(sys.argv) > 1 else
        os.path.join(os.environ.get("DSH_PROFILE_DIR",
                                    os.path.join(os.path.expanduser("~"), ".dsh", "profiles", "desktop")),
                     "knowledge-base"))
ART_DIR = os.path.join(ROOT, "articles")
OUT_DIR = os.path.join(ROOT, "offline")
OUT_FILE = os.path.join(OUT_DIR, "知识库.html")


def data_uri(rel_path):
    """把知识库内的图片转成 base64 data URI，保持离线单文件可读。"""
    p = os.path.join(ROOT, rel_path)
    if not os.path.exists(p):
        return ""
    ext = os.path.splitext(p)[1].lower()
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".gif": "image/gif", ".webp": "image/webp"}.get(ext, "image/jpeg")
    try:
        with open(p, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""
    return f"data:{mime};base64,{b64}"


def inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # 图片：![说明](assets/...) -> 内嵌 base64 <img>
    def _img(m):
        alt, src = m.group(1), m.group(2).replace("&amp;", "&")
        uri = data_uri(src)
        if not uri:
            return ""
        return (f'<figure><img src="{uri}" alt="{html.escape(alt, quote=True)}" '
                f'loading="lazy"><figcaption>{html.escape(alt)}</figcaption></figure>')
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _img, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                  r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    text = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', text)
    return text


def md_to_html(md):
    out = []
    in_list = None  # "ul" | "ol"
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            if in_list:
                out.append(f"</{in_list}>")
                in_list = None
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            if in_list:
                out.append(f"</{in_list}>")
                in_list = None
            level = min(len(m.group(1)) + 1, 6)
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            continue
        m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if m:
            if in_list != "ul":
                if in_list:
                    out.append(f"</{in_list}>")
                out.append("<ul>")
                in_list = "ul"
            out.append(f"<li>{inline(m.group(2))}</li>")
            continue
        m = re.match(r"^(\s*)\d+[.、)]\s+(.*)$", line)
        if m:
            if in_list != "ol":
                if in_list:
                    out.append(f"</{in_list}>")
                out.append("<ol>")
                in_list = "ol"
            out.append(f"<li>{inline(m.group(2))}</li>")
            continue
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None
        if re.match(r"^(---+|\*\*\*+)$", line.strip()):
            out.append("<hr>")
        else:
            out.append(f"<p>{inline(line)}</p>")
    if in_list:
        out.append(f"</{in_list}>")
    return "\n".join(out)


CSS = """
:root{color-scheme:light dark}
*{box-sizing:border-box}
body{margin:0;font:16px/1.75 -apple-system,"PingFang SC","Hiragino Sans GB",sans-serif;
     background:#f6f7f9;color:#1c1e21}
.wrap{display:flex;max-width:1200px;margin:0 auto;min-height:100vh}
nav{width:290px;flex:none;padding:22px 16px;background:#fff;border-right:1px solid #e5e7eb;
    position:sticky;top:0;height:100vh;overflow:auto}
nav h1{font-size:17px;margin:0 0 4px}
nav .sub{font-size:12px;color:#888;margin-bottom:14px}
nav a{display:block;padding:7px 9px;border-radius:8px;color:#1c1e21;text-decoration:none;
       font-size:14px;line-height:1.45;margin-bottom:3px}
nav a:hover{background:#eef3ff;color:#1a56db}
nav a .d{display:block;font-size:11px;color:#999}
main{flex:1;padding:26px 34px;min-width:0}
article{background:#fff;border:1px solid #e5e7eb;border-radius:14px;padding:26px 30px;
        margin-bottom:26px;box-shadow:0 1px 2px rgba(0,0,0,.03)}
article h1{font-size:24px;margin:0 0 12px;line-height:1.35}
article h2{font-size:20px;margin:22px 0 8px;padding-top:6px;border-top:1px solid #eef0f2}
article h3{font-size:17px;margin:16px 0 6px}
article p{margin:8px 0}
article ul,article ol{padding-left:22px;margin:8px 0}
article li{margin:4px 0}
article code{background:#f1f3f5;border-radius:5px;padding:1px 5px;font-size:14px}
article a{color:#1a56db;word-break:break-all}
article hr{border:none;border-top:1px solid #eef0f2;margin:18px 0}
article figure{margin:16px 0;text-align:center}
article figure img{max-width:100%;height:auto;border-radius:10px;box-shadow:0 1px 6px rgba(0,0,0,.12)}
article figcaption{font-size:12px;color:#999;margin-top:6px}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.gallery figure{margin:0}
.top{font-size:13px;color:#888;margin-bottom:8px}
#to-top{position:fixed;right:22px;bottom:22px;background:#1a56db;color:#fff;border:none;
        border-radius:24px;padding:9px 15px;font-size:13px;cursor:pointer;display:none;
        box-shadow:0 2px 8px rgba(0,0,0,.18)}
@media (prefers-color-scheme:dark){body{background:#16181c;color:#e6e8eb}
  nav,article{background:#1e2126;border-color:#2c3138}
  nav a{color:#e6e8eb}nav a:hover{background:#232b38}nav a .d,.top,.sub{color:#8b93a1}
  article h2,article hr{border-color:#2c3138}article code{background:#2a2f37}
  article a,nav a:hover{color:#7aa7ff}}
@media (max-width:760px){.wrap{flex-direction:column}nav{width:100%;height:auto;
  position:static;border-right:none;border-bottom:1px solid #e5e7eb}
  main{padding:14px}article{padding:18px 16px}}
"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = sorted(f for f in os.listdir(ART_DIR) if f.endswith(".md")) if os.path.isdir(ART_DIR) else []
    articles = []
    for f in files:
        p = os.path.join(ART_DIR, f)
        md = open(p, encoding="utf-8").read()
        # 标题在「标题：」行；正文首行只是「【知识重点一页纸】」标记。
        title = ""
        for line in md.splitlines():
            m_t = re.match(r"^标题[:：]\s*(.+)$", line.strip())
            if m_t:
                title = m_t.group(1).strip()
                break
        if not title:
            first = next((l.strip() for l in md.splitlines() if l.strip()), f)
            title = re.sub(r"^【知识重点一页纸】\s*", "", first).strip() or f[:-3]
        m = re.search(r"发布日期[:：]\s*([^\n]+)", md)
        date = m.group(1).strip() if m else ""
        m = re.search(r"<!--assetKey:([0-9a-fA-F]+)-->", md)
        asset_key = m.group(1).strip() if m else ""
        body_html = md_to_html(md)
        # 图廊兜底：正文里没插入的配图，统一列在文末
        if asset_key:
            used = set(re.findall(r"!\[[^\]]*\]\((assets/[^)]+)\)", md))
            asset_dir = os.path.join(ROOT, "assets", asset_key)
            gallery = []
            if os.path.isdir(asset_dir):
                for name in sorted(os.listdir(asset_dir)):
                    rel = f"assets/{asset_key}/{name}"
                    if rel in used or not re.search(r"\.(jpg|jpeg|png|gif|webp)$", name, re.I):
                        continue
                    uri = data_uri(rel)
                    if uri:
                        gallery.append(f'<figure><img src="{uri}" alt="{html.escape(name)}" loading="lazy">'
                                       f'<figcaption>{html.escape(name)}</figcaption></figure>')
            if gallery:
                body_html += ('<h2>原文配图</h2><div class="gallery">'
                              + "".join(gallery) + "</div>")
        anchor = "a-" + re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", os.path.splitext(f)[0])
        articles.append({"file": f, "title": title, "date": date, "anchor": anchor,
                         "html": body_html})

    nav = "\n".join(
        f'<a href="#{a["anchor"]}">{html.escape(a["title"])}'
        f'<span class="d">{html.escape(a["date"])}</span></a>' for a in articles)
    body = "\n".join(
        f'<article id="{a["anchor"]}"><div class="top">{html.escape(a["file"])}'
        f'{" · " + html.escape(a["date"]) if a["date"] else ""}</div>{a["html"]}</article>'
        for a in articles)
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>知识重点一页纸 · 离线阅读</title>
<style>{CSS}</style></head><body>
<div class="wrap">
<nav><h1>知识重点一页纸</h1><div class="sub">共 {len(articles)} 篇 · 离线可读</div>{nav}</nav>
<main>{body}
<button id="to-top" onclick="window.scrollTo({{top:0,behavior:'smooth'}})">↑ 回到顶部</button>
</main></div>
<script>window.addEventListener('scroll',()=>{{
document.getElementById('to-top').style.display=window.scrollY>400?'block':'none'}});</script>
</body></html>"""
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"generated {OUT_FILE} ({len(articles)} articles, {len(page)} chars)")


if __name__ == "__main__":
    main()
