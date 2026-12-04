# -*- coding: utf-8 -*-
"""
preview.py —— 起一个本地小服务，用「站点真实 CSS」预览文章，并支持一键复制正文。

用法：
    python preview.py                     # 列 output/ 下所有稿件
    python preview.py <slug>              # 起服务并打印地址（默认 8765）
    python preview.py <slug> --port 8800
    python preview.py <slug> --open       # 顺手用默认浏览器打开

为什么要起服务而不是直接双击 html：
    浏览器剪贴板 API 在 file:// 下被禁用，「一键复制正文」按钮会失效。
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
        if not os.path.isdir(OUT):
            sys.exit("还没有任何稿件，先跑 build.py")
        items = sorted(os.listdir(OUT))
        print("已有稿件：")
        for it in items:
            if os.path.isfile(os.path.join(OUT, it, "preview.html")):
                print("  ", it)
        print("\n用法：python preview.py <slug>")
        return

    d = os.path.join(OUT, a.slug)
    if not os.path.isfile(os.path.join(d, "preview.html")):
        sys.exit(f"[x] 找不到 {d}/preview.html，先跑 build.py")

    os.chdir(d)
    url = f"http://127.0.0.1:{a.port}/preview.html"
    print(f"预览：{url}\n（Ctrl+C 结束）")
    if a.open:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", a.port), SimpleHTTPRequestHandler).serve_forever()


if __name__ == "__main__":
    main()
