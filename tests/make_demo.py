"""生成一套虚构的聊天记录，用来测试和预览。所有人名和内容都是编造的。"""
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ME = "me"
FRIENDS = {"a": "周小满", "b": "妈妈", "c": "陈默", "d": "林一诺", "e": "健身教练阿凯",
           "f": "许知远", "g": "房东", "h": "Mia", "i": "大学室友老韩", "j": "顾言", "k": "赵医生"}
GROUPS = {"g1": "一家人", "g2": "周末爬山小队", "g3": "项目组", "g4": "读书会<b>测试</b>"}
LINES = ["今天晚上一起吃火锅吗", "哈哈哈哈哈笑死我了", "周末去爬山吧[捂脸]", "我刚下班，在地铁上", "好的收到[OK]",
         "项目进度怎么样了？", "明天开会记得带电脑", "火锅还是烤肉，你来定？", "太累了，想睡觉", "这个电影超级好看！",
         "帮我带杯咖啡，谢谢", "地铁好挤啊[裂开]", "周末天气不错，爬山走起", "咖啡喝多了睡不着😂", "deadline 又提前了",
         "电影几点开始？", "下班了吗[旺柴]", "吃火锅必须叫上我", "哈哈哈好的呀", "这个 bug 我来看看",
         "OK 那就这样定了", "真的假的？？", "太开心了！！！", "晚安好梦🌙", "周末有空吗一起玩"]
# 让关系有“升温/降温/深夜”的差异
WARM, COOL, NIGHT = "a", "i", "j"


SEASON = {1: ["年会抽奖中了吗", "年会穿什么", "今年年会在哪"], 2: ["春节几号回家", "祝春节快乐", "我家春节吃饺子"], 3: ["樱花开了", "去看樱花", "拍了好多樱花照片"],
          4: ["清明回来吗", "抢到清明车票", "聊聊清明安排"], 5: ["去海边吧", "想看海边日落", "周末到海边玩"], 6: ["毕业照好看", "拍毕业照去", "看我毕业照"],
          7: ["开空调了", "没空调活不了", "办公室空调太冷"], 8: ["台风来了", "又有台风", "因为台风停课"], 9: ["月饼好吃", "寄月饼给你", "公司发月饼了"],
          10: ["露营走起", "国庆露营吗", "买了露营椅"], 11: ["降温了", "明天降温多穿", "突然降温好冷"], 12: ["写总结中", "年终总结好难", "交总结了吗"]}
# 仅预览数据：Mia 年中才认识，赵医生中断数月后重逢


def build(out: Path, seed: int = 7, showcase: bool = False) -> None:
    """showcase=True 额外加入上一年、季节话题、新朋友和重逢，用来预览完整报告。"""
    rnd = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    names = {**FRIENDS, **GROUPS}
    chats: dict[str, list] = {}

    def add(chat, sender, t, kind="文字", content="", secs=None):
        row = {"timestamp": int(t.timestamp()), "senderId": sender, "sender": "我" if sender == ME else names[sender],
               "isMe": sender == ME, "type": kind, "content": content}
        chats.setdefault(chat, []).append(row | ({"duration": secs} if secs else {}))

    def emit(chat, sender, t, group):
        r, line = rnd.random(), rnd.choice(LINES)
        if showcase and rnd.random() < .12:
            line = rnd.choice(SEASON[t.month])
        if r < .72: add(chat, sender, t, "文字", line)
        elif r < .80: add(chat, sender, t, "表情")
        elif r < .87: add(chat, sender, t, "图片")
        elif r < .92: add(chat, sender, t, "语音", secs=rnd.randint(2, 40))
        elif r < .95: add(chat, sender, t, "引用", line)
        elif r < .965 and not group: add(chat, sender, t, "通话", secs=f"{rnd.randint(1, 40):02d}:{rnd.randint(0, 59):02d}")
        elif r < .975: add(chat, sender, t, "红包")
        elif r < .982: add(chat, sender, t, "转账")
        elif r < .988 and group: add(chat, sender, t, "戳一戳")
        elif r < .994 and sender == ME: add(chat, sender, t, "系统", "你撤回了一条消息")
        else: add(chat, sender, t, "链接", "一篇不错的文章")

    hours = [2, 1, .6, .2, .1, .1, .5, 2, 4, 5, 5, 6, 8, 6, 5, 5, 5, 6, 8, 9, 11, 13, 11, 6]
    weights = [40, 22, 15, 11, 8, 6, 2, 5, 4, 3, 1]
    for day in range(-365 if showcase else 0, 360):
        d = datetime(2026, 1, 1) + timedelta(day)
        half = day > 180
        if showcase and rnd.random() < (.35 if day < 0 else .06):
            continue
        for _ in range(rnd.randint(0, 6) + (2 if d.weekday() > 4 else 0)):
            group = rnd.random() < .3
            if group:
                chat = rnd.choice(list(GROUPS))
            else:
                w = list(weights)
                w[0] *= 1.8 if half else 0.5   # 周小满下半年升温
                w[8] *= 0.3 if half else 1.6    # 老韩下半年降温
                if showcase:
                    w[7] = 14 if day > 130 else 0
                    w[10] = 0 if 40 < day < 250 else 4
                chat = rnd.choices(list(FRIENDS), w)[0]
            base_h = rnd.randint(22, 27) % 24 if (not group and chat == NIGHT) else rnd.choices(range(24), hours)[0]
            t = d + timedelta(hours=base_h, minutes=rnd.randint(0, 59))
            for _ in range(int(rnd.paretovariate(1.1) * 5) % 160 + 2 if showcase else rnd.randint(2, 28)):
                t += timedelta(seconds=rnd.expovariate(1 / 70) + 2)
                sender = ME if rnd.random() < (.3 if group else .48) else (rnd.choice(list(FRIENDS)) if group else chat)
                emit(chat, sender, t, group)
    for chat, rows in chats.items():
        data = {"name": names[chat], "id": chat, "type": "group" if chat in GROUPS else "private", "messages": rows}
        (out / f"{chat}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]), showcase=True)
