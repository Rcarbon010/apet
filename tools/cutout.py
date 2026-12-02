# -*- coding: utf-8 -*-
"""用 rembg 的 anime 模型抠出角色/键盘，生成透明素材。

网络环境有 TLS 拦截，证书校验会失败，这里对 requests 关闭校验再下载模型。
"""
import os
import sys
import time

import requests

# 关闭证书校验（本机代理环境）
_orig_get = requests.get


def _get(*a, **kw):
    kw.setdefault("verify", False)
    return _orig_get(*a, **kw)


requests.get = _get

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
SCENE = os.path.join(ASSETS, "scene.png")


def cut(src, out, model="isnet-anime", box=None):
    from PIL import Image
    from rembg import new_session, remove
    t0 = time.time()
    sess = new_session(model)
    print("session", model, round(time.time() - t0, 1), "s")
    im = Image.open(src).convert("RGB")
    if box:
        im = im.crop(box)
    res = remove(im, session=sess, post_process_mask=True)
    res.save(out)
    print("saved", out, res.mode, res.size, round(time.time() - t0, 1), "s")
    return res


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "char"
    if which == "char":
        # 角色：裁掉右侧键盘区域再抠，减少误判
        cut(SCENE, os.path.join(ASSETS, "character.png"), box=(180, 40, 960, 941))
    else:
        cut(SCENE, os.path.join(ASSETS, "keyboard.png"), model="isnet-general-use",
            box=(760, 430, 1672, 900))
