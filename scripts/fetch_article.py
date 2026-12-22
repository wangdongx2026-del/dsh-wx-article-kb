#!/usr/bin/env python3
"""抓取微信公众号文章并提取纯文本。

用法: fetch_article.py <url> [输出文件]
默认输出 /tmp/wx_article.txt，并在 stdout 打印标题/公众号/字数/前 200 字。

兼容两种微信文章页面结构：
  1. 旧版：正文在 id="js_content" 的 HTML 里；元信息在 activity-name / nickname / var ct。
  2. 新版：正文在 <script> 中 window.cgiDataNew 的 content_noencode（纯文本），
     元信息在 title / nick_name / create_time / ori_create_time。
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


def js_string(raw, field):
    """从类 JS 对象字面量里取一个单引号字符串字段的值，并解码 JS 转义。"""
    m = re.search(r"\b" + re.escape(field) + r"\s*:\s*'", raw)
    if not m:
        return None
    j = m.end()  # 位置在起始引号之后
    out = []
    while j < len(raw):
        c = raw[j]
        if c == "\\" and j + 1 < len(raw):
            out.append(c)
            out.append(raw[j + 1])
            j += 2
            continue
        if c == "'":
            break
        out.append(c)
        j += 1
    s = "".join(out)
    # 解码 JS 转义：\xNN、\uNNNN、常见控制字符、引号与反斜杠
    s = re.sub(r"\\x([0-9a-fA-F]{2})", lambda mm: chr(int(mm.group(1), 16)), s)
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda mm: chr(int(mm.group(1), 16)), s)
    s = s.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
    s = s.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return s


def parse_old(raw):
    """旧版结构：正文在 id="js_content"。"""
    body = ""
    m = re.search(r'id="js_content"[^>]*>([\s\S]*?)<script', raw) or \
        re.search(r'id="js_content"[^>]*>([\s\S]*)', raw)
    if m:
        body = text_of(m.group(1))
    title = ""
    m = re.search(r'<h1[^>]*id="activity-name"[^>]*>([\s\S]*?)</h1>', raw)
    if m:
        title = text_of(m.group(1)).strip()
    account = ""
    m = re.search(r'var\s+nickname\s*=\s*htmlDecode\("([^"]*)"\)', raw)
    if m:
        account = html.unescape(m.group(1)).strip()
    if not account:
        m = re.search(r'id="js_name"[^>]*>([\s\S]*?)</a>', raw)
        if m:
            account = text_of(m.group(1)).strip()
    pub = ""
    m = re.search(r'var\s+ct\s*=\s*"(\d+)"', raw)
    if m:
        import datetime
        pub = datetime.datetime.fromtimestamp(int(m.group(1))).strftime("%Y-%m-%d")
    return title, account, pub, body


def parse_new(raw):
    """新版结构：正文在 window.cgiDataNew.content_noencode（纯文本）。"""
    if "cgiDataNew" not in raw:
        return "", "", "", ""
    # 截取 cgiDataNew 起始后的一段，避免误匹配页面其它 script 里的同名字段
    start = raw.find("cgiDataNew")
    seg = raw[start:start + 200000]
    title = js_string(seg, "title") or ""
    account = js_string(seg, "nick_name") or ""
    body = js_string(seg, "content_noencode") or js_string(seg, "desc") or ""
    pub = ""
    ct = js_string(seg, "create_time") or ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})", ct)
    if m:
        pub = m.group(1)
    else:
        ori = js_string(seg, "ori_create_time") or ""
        m = re.match(r"(\d{10})", ori)
        if m:
            import datetime
            pub = datetime.datetime.fromtimestamp(int(m.group(1))).strftime("%Y-%m-%d")
    # 纯文本按 \n 规范化，去掉空行里残留的空白
    body = "\n".join(l.rstrip() for l in body.split("\n"))
    return title, account, pub, body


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

    # 先试旧结构；正文过短则回退到新版 cgiDataNew 结构
    title, account, pub, body = parse_old(raw)
    if len(body) < 200:
        ntitle, naccount, npub, nbody = parse_new(raw)
        if len(nbody) > len(body):
            title = title or ntitle
            account = account or naccount
            pub = pub or npub
            body = nbody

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
