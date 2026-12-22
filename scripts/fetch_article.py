#!/usr/bin/env python3
"""抓取微信公众号文章并提取纯文本，同时下载正文配图到知识库 assets 目录。

用法: fetch_article.py <url> [输出文件]
默认输出 /tmp/wx_article.txt，并在 stdout 打印标题/公众号/字数/前 200 字。
配图下载到 <知识库根目录>/assets/<assetKey>/img_NN.<ext>，并写出同目录的
article.images.json 清单，供插件读取后返回给模型。

兼容两种微信文章页面结构：
  1. 旧版：正文在 id="js_content" 的 HTML 里；元信息在 activity-name / nickname / var ct。
  2. 新版：正文在 <script> 中 window.cgiDataNew 的 content_noencode（纯文本），
     元信息在 title / nick_name / create_time / ori_create_time。
两种结构里的配图都是 mmbiz.qpic.cn 的图片链接，统一用正则提取。
"""
import re, sys, html, subprocess, os, json, hashlib

UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36 "
      "MicroMessenger/8.0.50.2701 WeChat/arm64 NetType=WIFI Language/zh_CN")

MAX_IMAGES = 12          # 每篇最多存多少张配图
MIN_IMAGE_BYTES = 12000  # 小于此尺寸的通常是头像/二维码/装饰图，跳过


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
    j = m.end()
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
    s = re.sub(r"\\x([0-9a-fA-F]{2})", lambda mm: chr(int(mm.group(1), 16)), s)
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda mm: chr(int(mm.group(1), 16)), s)
    s = s.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
    s = s.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return s


def parse_old(raw):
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
    if "cgiDataNew" not in raw:
        return "", "", "", ""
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
    body = "\n".join(l.rstrip() for l in body.split("\n"))
    return title, account, pub, body


def extract_image_urls(raw):
    """从整页 HTML 提取微信图片链接（新旧结构通用），按出现顺序去重并清洗。"""
    found = re.findall(r"https?://mmbiz\.qpic\.cn/[^\s\"'<>\\]+", raw)
    urls = []
    seen = set()
    for u in found:
        u = u.replace("\\x26amp;", "&").replace("&amp;", "&").rstrip("\\")
        # 用主路径去重（忽略 wx_fmt / from 等查询参数）
        key = u.split("?")[0]
        if key in seen:
            continue
        seen.add(key)
        urls.append(u)
    return urls


def sniff_ext(path):
    with open(path, "rb") as f:
        head = f.read(16)
    if head[:3] == b"\xff\xd8\xff":
        return "jpg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return ""


def download_images(raw, kb_dir, asset_key):
    """下载正文配图，返回清单 [{path, index, size}]。path 相对知识库根目录。"""
    urls = extract_image_urls(raw)
    if not urls:
        return []
    out_dir = os.path.join(kb_dir, "assets", asset_key)
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_dl.bin")
    manifest = []
    for u in urls:
        if len(manifest) >= MAX_IMAGES:
            break
        r = subprocess.run(["curl", "-sL", "--max-time", "30", "-A", UA, u, "-o", tmp,
                            "-w", "%{http_code}"], capture_output=True, text=True)
        if r.stdout.strip() != "200" or not os.path.exists(tmp):
            continue
        size = os.path.getsize(tmp)
        ext = sniff_ext(tmp)
        if not ext or size < MIN_IMAGE_BYTES:
            continue
        idx = len(manifest) + 1
        name = f"img_{idx:02d}.{ext}"
        os.replace(tmp, os.path.join(out_dir, name))
        manifest.append({"path": f"assets/{asset_key}/{name}", "index": idx, "size": size})
    if os.path.exists(tmp):
        os.remove(tmp)
    return manifest


def main():
    if len(sys.argv) < 2:
        print("usage: fetch_article.py <url> [outfile]"); sys.exit(2)
    url = sys.argv[1].strip()
    out_txt = sys.argv[2] if len(sys.argv) > 2 else "/tmp/wx_article.txt"
    tmpdir = os.path.dirname(os.path.abspath(out_txt))
    os.makedirs(tmpdir, exist_ok=True)
    out_html = os.path.join(tmpdir, "article.html")
    code, size = fetch(url, out_html)
    raw = open(out_html, encoding="utf-8", errors="ignore").read()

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

    # 下载配图：知识库根目录 = tmpdir 的上一级；assetKey 由原始 url 决定，fetch/save 一致
    kb_dir = os.path.dirname(tmpdir)
    asset_key = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
    images = download_images(raw, kb_dir, asset_key)
    with open(os.path.join(tmpdir, "article.images.json"), "w", encoding="utf-8") as f:
        json.dump({"assetKey": asset_key, "images": images}, f, ensure_ascii=False)

    print(f"http={code} size={size}")
    print(f"标题: {title}")
    print(f"公众号: {account}  发布时间: {pub}")
    print(f"正文字数: {len(body)}  已写入: {out_txt}")
    print(f"配图: {len(images)} 张 -> assets/{asset_key}/")
    print("--- 开头 ---")
    print(body[:600])


if __name__ == "__main__":
    main()
