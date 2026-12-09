# -*- coding: utf-8 -*-
"""
preview.py —— 给成品页起一个本地小服务，让「复制正文」按钮百分百可用。

成品（<日期夹>/<标题>.html）双击也能开，页面自带选区复制的兼容模式；
但 file:// 下剪贴板 API 可能被挡，起个 http 服务最稳。

用法：
    python preview.py "<成品>.html"            # 起服务并打印地址（默认 8765）
    python preview.py "<成品所在目录>"          # 目录里只有一个 html 时也认
    python preview.py "<成品>.html" --port 8800
    python preview.py "<成品>.html" --open     # 顺手用默认浏览器打开
"""

import argparse
import os
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()

    if not a.slug:
        print("用法：python preview.py \"<成品>.html\"   # 指向普瑞稿件/<日期>/ 下那一个 .html")
        return

    t = a.slug
    if os.path.isfile(t):
        d, name = os.path.dirname(os.path.abspath(t)), os.path.basename(t)
    elif os.path.isdir(t):
        cands = sorted(f for f in os.listdir(t) if f.lower().endswith(".html"))
        if not cands:
            sys.exit(f"[x] {t} 里没有 .html——先用 make_paste.py 出成品")
        if len(cands) > 1:
            sys.exit("[x] 目录里有多个 html，请直接指到文件：python preview.py \"<成品>.html\"")
        d, name = os.path.abspath(t), cands[0]
    else:
        sys.exit(f"[x] 找不到 {t}")

    os.chdir(d)
    url = f"http://127.0.0.1:{a.port}/{name}"
    print(f"预览：{url}\n（Ctrl+C 结束）")
    if a.open:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", a.port), SimpleHTTPRequestHandler).serve_forever()


if __name__ == "__main__":
    main()
