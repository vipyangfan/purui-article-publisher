# -*- coding: utf-8 -*-
"""
preview.py —— 起一个本地小服务，看 make_paste.py 生成的预览页，并支持一键复制正文。

用法：
    python preview.py <make_paste 输出目录>     # 起服务并打印地址（默认 8765）
    python preview.py <make_paste 输出目录> --port 8800
    python preview.py <make_paste 输出目录> --open   # 顺手用默认浏览器打开

没有 preview.html 时先跑：
    python scripts/make_paste.py <稿件目录>

为什么必须起服务而不是双击 html：
    浏览器剪贴板 API 在 file:// 下被禁用，「一键复制」按钮会失效。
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
        if os.path.isdir(OUT):
            items = [it for it in sorted(os.listdir(OUT))
                     if os.path.isfile(os.path.join(OUT, it, "preview.html"))]
            if items:
                print("旧版 output/ 里可预览的稿件：")
                for it in items:
                    print("  ", it)
        print("\n用法：python preview.py <稿件目录>   # 指向你存放稿件的那个文件夹")
        return

    d = a.slug if os.path.isdir(a.slug) else os.path.join(OUT, a.slug)
    if not os.path.isfile(os.path.join(d, "preview.html")):
        sys.exit(f"[x] 找不到 {d}/preview.html——先跑 python scripts/make_paste.py <稿件目录>，"
                 "它会生成 preview.html（含精简/标准两份粘贴件与复制按钮）")

    os.chdir(d)
    url = f"http://127.0.0.1:{a.port}/preview.html"
    print(f"预览：{url}\n（Ctrl+C 结束）")
    if a.open:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", a.port), SimpleHTTPRequestHandler).serve_forever()


if __name__ == "__main__":
    main()
