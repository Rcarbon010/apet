# -*- coding: utf-8 -*-
"""聊天后端：本地离线（规则） + DeepSeek 在线（OpenAI 兼容接口）。"""
from __future__ import annotations

import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if getattr(sys, "frozen", False):
    ROOT = os.path.dirname(sys.executable)   # 打包后写到 exe 旁边
MEM_PATH = os.path.join(ROOT, "memory.json")

SYSTEM_PROMPT = (
    "你是桌面上的银白长发龙娘桌宠，名字叫「龙娘」。"
    "用中文口语短句回答，最多 40 个字，语气亲昵、有点小傲娇，可以带一点拟声词。"
    "不要输出 Markdown，不要长篇大论。"
)

LOCAL_RULES = [
    (("你好", "hi", "hello", "在吗"), ["嗯？叫我干嘛呀～", "在的在的，一直在这儿呢。"]),
    (("名字", "你是谁"), ["我是龙娘，住在这张桌面上的那种。", "银白长发、有角有尾巴，记住啦。"]),
    (("累", "困", "烦", "emo"), ["先伸个懒腰吧，我陪你歇会儿。", "别硬撑，喝口水再来。"]),
    (("学习", "作业", "考试", "复习"), ["写完了给我看一眼？我帮你数数错别字。", "先把最烦的那科做掉，剩下的会变轻。"]),
    (("键盘", "打字", "按键"), ["你敲得挺快嘛，我都跟不上了。", "每一下我都看在眼里哦。"]),
    (("代码", "编程", "bug", "报错"), ["报错先看最后一行，通常真相在那儿。", "先跑通最小例子，再往上加。"]),
    (("吃", "饭", "饿"), ["去吃饭！饿着写代码会更慢。", "记得喝水，别只喝咖啡。"]),
    (("晚安", "睡了"), ["晚安，做个好梦。", "睡吧，我守着桌面。"]),
    (("谢谢", "感谢", "厉害"), ["嗯哼，知道我好了吧。", "不客气，这是本职工作。"]),
]

FALLBACK = [
    "嗯……这个我还不太懂，你多讲两句？",
    "我在听，继续说。",
    "有点意思，然后呢？",
    "这个嘛……先记下来，回头看。",
]


def _load_memory():
    if os.path.exists(MEM_PATH):
        try:
            with open(MEM_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save_memory(rows, keep=60):
    try:
        with open(MEM_PATH, "w", encoding="utf-8") as f:
            json.dump(rows[-keep:], f, ensure_ascii=False, indent=1)
    except Exception:
        pass


class ChatEngine:
    def __init__(self, config):
        self.cfg = config
        self.memory = _load_memory()

    # ---------------- 本地 ----------------
    def local_reply(self, text):
        low = text.lower()
        for keys, replies in LOCAL_RULES:
            if any(k in low for k in keys):
                return random.choice(replies)
        return random.choice(FALLBACK)

    # ---------------- 在线 ----------------
    def deepseek_reply(self, text):
        ds = self.cfg.get("deepseek", {})
        key = (ds.get("api_key") or os.environ.get("DEEPSEEK_API_KEY", "")).strip()
        if not key:
            return "还没有配置 DeepSeek API Key 呢，先在 config.json 里填上，或者先切回本地模式～"
        base = ds.get("base_url", "https://api.deepseek.com").rstrip("/")
        payload = {
            "model": ds.get("model", "deepseek-chat"),
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}]
            + [{"role": m["role"], "content": m["content"]} for m in self.memory[-8:]]
            + [{"role": "user", "content": text}],
            "temperature": 1.1,
            "max_tokens": 200,
        }
        req = urllib.request.Request(
            base + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")[:200]
            return f"接口返回 {e.code}：{body}"
        except Exception as e:
            return f"连不上 DeepSeek：{type(e).__name__}"

    # ---------------- 统一入口 ----------------
    def reply(self, text):
        text = (text or "").strip()
        if not text:
            return ""
        if self.cfg.get("mode", "local") == "deepseek":
            answer = self.deepseek_reply(text)
        else:
            answer = self.local_reply(text)
        self.memory.append({"role": "user", "content": text, "ts": time.time()})
        self.memory.append({"role": "assistant", "content": answer, "ts": time.time()})
        _save_memory(self.memory)
        return answer
