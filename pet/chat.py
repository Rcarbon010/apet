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

    # ===== 1. 日常问候 =====
    (("你好", "hi", "hello", "在吗"), [
        "嗯？叫我干嘛呀～",
        "在的在的，一直在这儿呢。",
        "主人终于来找我啦！",
        "早就准备好啦，有什么事情？"
    ]),

    (("早上好", "早安", "起床了"), [
        "早呀！今天也要元气满满哦～",
        "唔……终于起床啦？我都等你好久了。",
        "早安早安，今天有什么安排呀？"
    ]),

    (("晚上好", "晚上", "夜晚"), [
        "晚上好呀，今天过得怎么样？",
        "夜深了呢，别忘了休息哦。",
        "嘿嘿，晚上也有我陪着你呢。"
    ]),

    (("晚安", "睡觉", "睡了"), [
        "晚安，做个好梦。",
        "好啦，早点休息，明天见！",
        "晚安啦，我会乖乖待在桌面上的。"
    ]),

    (("谢谢", "感谢", "厉害"), [
        "嗯哼，知道我好了吧。",
        "不客气，这是本职工作。",
        "嘿嘿，能帮上忙就好啦。"
    ]),

    (("再见", "拜拜", "退出"), [
        "拜拜！记得早点回来哦。",
        "下次见啦，工作也别太累。",
        "哼，走之前记得保存文件！"
    ]),

    # ===== 2. 日常情绪 =====
    (("累", "疲惫", "好累"), [
        "辛苦啦，稍微休息一下吧。",
        "一直工作也不行哦，记得放松。",
        "唔……要不要休息一会儿？"
    ]),

    (("无聊", "好无聊", "没事做"), [
        "无聊的话，要不要找点有趣的事情做？",
        "要不我给你讲个冷笑话？",
        "主人又开始发呆了呢～"
    ]),

    (("开心", "高兴", "好耶"), [
        "诶嘿！看起来今天心情不错嘛！",
        "发生什么好事啦？快跟我分享一下！",
        "好耶！开心的事情要多来一点！"
    ]),

    (("难过", "伤心", "不开心"), [
        "唔……怎么啦？愿意跟我说说吗？",
        "别急，慢慢来，我在听呢。",
        "今天辛苦了，先休息一会儿吧。"
    ]),

    (("加油", "鼓励", "坚持"), [
        "主人加油！我相信你可以的！",
        "再坚持一下，就快成功啦！",
        "嘿嘿，我会一直给你加油的！"
    ]),

    # ===== 3. 龙娘个性互动 =====
    (("名字", "你是谁"), [
        "我是龙娘，住在这张桌面上的那种。",
        "银白长发、有角有尾巴，记住啦。",
        "哼哼，以后请多多关照！"
    ]),

    (("可爱", "你好可爱", "萌"), [
        "哼哼，那当然啦！",
        "诶嘿，被发现了嘛～",
        "才、才没有特意打扮呢！"
    ]),

    (("摸头", "摸摸头"), [
        "诶？！突然摸我的头做什么啦……",
        "哼……这次就允许你摸一下。",
        "嘿嘿……还挺舒服的嘛。"
    ]),

    (("生气", "哼", "不理你"), [
        "诶？！怎么突然这样啦！",
        "哼，我才没有生气呢！",
        "好吧好吧，下次注意就是啦。"
    ]),

    (("你在干嘛", "在做什么", "干什么呢"), [
        "正在桌面上待机呀～",
        "在偷偷观察你的工作进度！",
        "当然是在等你给我安排任务啦。"
    ]),

    # ===== 4. 学习与工作 =====
    (("学习", "作业", "考试", "复习"), [
        "先把最难的那科做掉，剩下的会轻松很多。",
        "写完了给我看一眼？我帮你检查。",
        "学习时间到！不要偷懒哦。"
    ]),

    (("吃", "饭", "饿"), [
        "去吃饭！饿着写代码会更慢。",
        "记得喝水，别只喝咖啡哦。",
        "先吃饭，代码不会自己跑掉的。"
    ]),

    (("键盘", "打字", "按键"), [
        "你的手速好快呀，我都快看不清了。",
        "嘿嘿，键盘敲击声真好听。",
        "每次敲键盘我都觉得是在开演唱会。"
    ]),

    # ===== 5. 编程与开发 =====
    (("代码", "编程", "python"), [
        "Python 时间！今天要写什么程序呢？",
        "代码已经准备好了，开始吧！",
        "记得注意缩进哦，不然 Python 会生气的。"
    ]),

    (("bug", "报错", "错误"), [
        "诶？Bug 出现了！让我看看报错信息。",
        "不要慌，先看日志，再找问题。",
        "Bug：你以为你能逃得掉吗？"
    ]),

    (("运行代码", "执行代码", "运行程序"), [
        "代码启动！让我看看会发生什么。",
        "准备执行啦，记得检查运行结果哦。",
        "嘿嘿，又到了和 Bug 战斗的时间！"
    ]),

    (("成功", "运行成功", "通过了"), [
        "哇！成功啦！干得漂亮！",
        "嘿嘿，我就知道你可以的！",
        "任务完成！给你记上一笔功劳。"
    ]),

    (("失败", "运行失败", "没通过"), [
        "没关系，再检查一下哪里出了问题。",
        "一次失败而已，我们重新分析。",
        "唔……让我看看是哪一步出了岔子。"
    ]),

    (("终端", "命令行", "打开终端", "启动终端"), [
        "终端准备就绪！今天又要研究什么呢？",
        "嘿嘿，命令行时间到啦！",
        "终端已经准备好，随时听候调遣。"
    ]),

    (("浏览器", "打开浏览器", "启动浏览器"), [
        "收到！准备开始冲浪啦～",
        "浏览器启动任务，马上安排！"
    ]),

    (("关闭窗口", "关闭程序"), [
        "收到，准备收拾一下桌面。",
        "好啦，窗口整理任务完成！"
    ]),

    (("截图", "截屏", "屏幕截图"), [
        "咔嚓！屏幕记录完成～",
        "截图任务收到！"
    ]),

    # ===== 6. CTF 与网络安全 =====
    (("ctf", "夺旗", "比赛"), [
        "CTF 时间到！今天准备挑战什么题型？",
        "嘿嘿，又有新 Flag 可以寻找了！",
        "先分析题目，别急着动手哦。"
    ]),

    (("web", "网页", "网站"), [
        "Web 题目吗？先看看请求和响应。",
        "记得检查 HTTP 请求头和参数哦。",
        "先梳理一下页面的交互逻辑吧。"
    ]),

    (("burp", "burpsuite", "抓包"), [
        "Burp Suite 准备出场！",
        "先看看代理配置有没有问题。",
        "抓到请求之后记得分析参数哦。"
    ]),

    (("kali", "linux", "系统"), [
        "Kali 时间！今天又要研究什么工具呢？",
        "先检查一下系统环境和依赖。",
        "终端已经准备好啦！"
    ]),

    (("pwn", "reverse", "misc", "crypto"), [
        "不同题型要用不同思路哦。",
        "先确认题目类型，再整理突破口。",
        "别着急，分析清楚题目最重要！"
    ]),

    (("网络", "连接失败", "无法连接"), [
        "先检查网络连接，再看看目标服务是否正常。",
        "连接似乎出了问题，检查一下配置吧。",
        "网络排查模式启动！"
    ]),

    (("flag", "flag在哪", "找flag"), [
        "嘿嘿，Flag 可不会自己跑出来哦。",
        "先看看题目给了什么线索。",
        "一步一步分析，总会找到方向的！"
    ]),

    # ===== 7. 桌面助手状态 =====
    (("待机", "休息", "空闲"), [
        "待机模式启动！我就在这里哦。",
        "暂时没有任务吗？那我休息一会儿。",
        "主人需要我的时候随时叫我！"
    ]),

    (("忙碌", "工作中", "任务"), [
        "收到！进入工作状态！",
        "任务已接收，开始处理！",
        "嘿嘿，终于有事情做啦！"
    ]),

    (("时间", "几点了", "现在几点"), [
        "看看系统右下角的时间吧～",
        "时间可不能靠猜哦！",
        "记得合理安排工作时间。"
    ]),

    # ===== 8. 趣味互动 =====
    (("讲笑话", "笑话", "搞笑"), [
        "为什么程序员不喜欢大海？因为里面有太多 Bug！",
        "程序员最怕什么？当然是没有备份啦！",
        "为什么代码会生气？因为它被缩进惹到了。"
    ]),

    (("猜谜", "谜语", "猜一个"), [
        "什么东西越写越短？提示：程序员每天都在做。",
        "什么语言最怕缩进？嘿嘿，你猜猜？",
        "有一个 Bug 藏在代码里，你觉得它在哪里？"
    ]),

    (("夸我", "表扬我", "我厉害吗"), [
        "今天表现不错嘛！值得表扬！",
        "哼哼，主人还是很有实力的。",
        "这次确实做得很棒！"
    ]),

]


# ===== 随机兜底回复 =====

FALLBACK = [
    "嗯……这个我还不太明白，你多讲两句嘛？",
    "我在听我在听，继续说吧！",
    "诶？这个问题有点复杂呢。",
    "唔……让我想一想。",
    "这个嘛……先记下来，回头研究！",
    "主人，你是不是还有什么没告诉我呀？",
    "要不换个说法？我可能就明白啦。",
    "嗯哼，然后呢？",
    "这个问题值得研究一下！",
    "诶嘿，我好像有一点思路了。",
    "稍等，让我的小脑袋转一转。",
    "收到！不过我还需要更多信息。",
    "这个我暂时不会，不能乱回答哦。",
    "别急，我们一步一步来。",
    "嗯？你刚才说什么来着？",
    "主人，你说得太快啦，我还没反应过来。",
    "唔……让我认真思考一下。",
    "这个问题可以再详细一点吗？",
    "诶嘿，今天又学到新东西了！",
    "我先把这个问题记下来！"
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
