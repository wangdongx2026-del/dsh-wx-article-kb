#!/usr/bin/env python3
"""抓取微信公众号文章并提取纯文本。

用法: fetch_article.py <url> [输出文件]
默认输出 /tmp/wx_article.txt，并在 stdout 打印标题/公众号/字数/前 200 字。
"""
import re, sys, html, subprocess, os

UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36 "
      "MicroMessenger/8.0.50.2701 WeChat/arm64 NetType=WIFI Language/zh_CN")

def fetch(url, out_html):
    u = url + ("&" if "?" in url else "?") + "nwr_flag=1"
    last = ("000", 0)
    for attempt in (1, 2):
        r = subprocess.run(["curl", "-sL", "--max-time", "150", "-A", UA, u, "-o", out_html,
                            "-w", "%{http_code}"], capture_output=True, text=True)
        code = r.stdout.strip()
        size = os.path.getsize(out_html) if os.path.exists(out_html) else 0
        last = (code, size)
        if code == "200" and size > 100000:
            return last
        # 失败或内容过小时再试一次
    return last

def text_of(fragment):
    fragment = re.sub(r"<(script|style)[\s\S]*?</\1>", "", fragment, flags=re.I)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"</(p|div|section|h[1-6]|li|blockquote)>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = html.unescape(fragment)
    lines = [re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in fragment.splitlines()]
    return "\n".join(l for l in lines if l)

def main():
    if len(sys.argv) < 2:
        print("usage: fetch_article.py <url> [outfile]"); sys.exit(2)
    url = sys.argv[1].strip()
    out_txt = sys.argv[2] if len(sys.argv) > 2 else "/tmp/wx_article.txt"
    tmpdir = os.path.join(os.path.dirname(os.path.abspath(out_txt)))
    os.makedirs(tmpdir, exist_ok=True)
    out_html = os.path.join(tmpdir, "article.html")
    code, size = fetch(url, out_html)
    raw = open(out_html, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<h1[^>]*id="activity-name"[^>]*>([\s\S]*?)</h1>', raw)
    title = text_of(m.group(1)).strip() if m else ""
    m = re.search(r'var\s+nickname\s*=\s*htmlDecode\("([^"]*)"\)', raw)
    account = html.unescape(m.group(1)).strip() if m else ""
    if not account:
        m = re.search(r'id="js_name"[^>]*>([\s\S]*?)</a>', raw)
        account = text_of(m.group(1)).strip() if m else ""
    m = re.search(r'var\s+ct\s*=\s*"(\d+)"', raw)
    pub = ""
    if m:
        import datetime
        pub = datetime.datetime.fromtimestamp(int(m.group(1))).strftime("%Y-%m-%d")
    m = re.search(r'id="js_content"[^>]*>([\s\S]*?)<script', raw) or re.search(r'id="js_content"[^>]*>([\s\S]*)', raw)
    body = text_of(m.group(1)) if m else ""
    if len(body) < 200:
        print(f"ERR: 抓取失败 http={code} size={size} len={len(body)}；可能被风控拦截或链接失效", file=sys.stderr)
        sys.exit(1)
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(f"标题: {title}\n公众号: {account}\n发布时间: {pub}\n链接: {url}\n\n{body}\n")
    print(f"http={code} size={size}")
    print(f"标题: {title}")
    print(f"公众号: {account}  发布时间: {pub}")
    print(f"正文字数: {len(body)}  已写入: {out_txt}")
    print("--- 开头 ---")
    print(body[:600])

if __name__ == "__main__":
    main()
