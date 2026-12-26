"""生成一套拟真聊天记录（全部虚构），供演示、截图和录制视频使用。

用法：python tools/make_demo_chats.py [输出文件夹]
每个会话一个 CSV，把文件夹放到 WeYear 旁边即可走完整的生成流程。
"""
from __future__ import annotations

import csv
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 对话片段：A 是开启话题的人。{x} 会替换成下面词表里的随机词
WORDS = {
    "food": "火锅 烤肉 寿司 小龙虾 酸菜鱼 螺蛳粉 粤菜 披萨 砂锅粥 麻辣烫".split(),
    "drink": "拿铁 美式 柠檬茶 奶茶 燕麦奶咖啡".split(),
    "place": "江边 美术馆 植物园 老城区 湖边 书店 创意园".split(),
    "show": "那部悬疑剧 新出的科幻片 那个纪录片 那部动画 周末的脱口秀".split(),
    "time": "六点 六点半 七点 七点半 八点".split(),
    "city": "大理 杭州 成都 厦门 青岛 西安".split(),
    "song": "那首慢歌 新专辑 现场版 那张老唱片".split(),
}
TALK = {
    "food": ["晚上吃什么|{food}怎么样|好啊，我正想吃{food}|那我订{time}的位子|太好了[耶]", "帮我带杯{drink}|少糖吗|对，少糖去冰|好嘞，十分钟到",
             "这家{food}真的好吃|发个定位|在{place}旁边|周末去！|叫上我", "我在做饭|做了什么|番茄炒蛋和排骨汤|好香，隔着屏幕都闻到了|下次来我家吃", "中午点外卖吗|点吧，{food}？|吃腻了|那换{food}|可以"],
    "work": ["方案第三版发你了|我看一下|客户明天上午要|好的，我今晚改完|辛苦了", "明天几点开会|十点，三号会议室|要准备什么材料吗|带上数据就行|收到[OK]", "今天又加班|我也刚开完会|项目上线前都这样|撑住，周五就好了|好累啊",
             "这个 bug 复现了吗|复现了，是缓存的问题|能赶上今晚发版吗|可以，我在改 PR|太靠谱了", "周报写了吗|还没，deadline 是几点|六点|完了完了来得及吗|快去写", "客户说很满意|真的吗！|说这版数据很清楚|太好了，没白熬夜|晚上庆祝一下"],
    "play": ["{show}看了吗|看了两集，太上头了|别剧透！|哈哈哈哈好|今晚一口气看完", "周末去{place}吗|去！几点|下午两点|我带相机|好期待", "推荐你听{song}|在听了，好好听|单曲循环一整天了|哈哈哈我也是", "今晚上号吗|来，{time}|叫上他们|今天必赢|哈哈哈哈你上次也这么说"],
    "love": ["到家了吗|刚到，你呢|我也到了|早点休息|晚安🌙", "今天有点想你|我也是|周末见|好，我去接你|等你", "你今天是不是不开心|有一点，工作不太顺|抱抱，跟我说说|谢谢你一直都在|别担心，有我在", "睡了吗|还没，睡不着|那陪你聊会儿|你真好|晚安好梦"],
    "family": ["吃饭了吗|吃了，你们呢|刚吃完，你爸炖了汤|好想喝|周末回家吃", "降温了多穿点|知道啦|别老熬夜|好，你们也注意身体|嗯，照顾好自己", "妈，手机怎么投屏|点右上角那个图标|找到了|真棒[强]|你爸非说是他找到的，哈哈哈", "家里的猫又把杯子打翻了|哈哈哈哈抓现行了吗|它还装无辜|拍给我看|发你了"],
    "health": ["去跑步吗|今天跑五公里|这么拼|最近在减肥|带我一个", "感冒了，头好疼|吃药了吗|刚吃|多喝热水早点睡|好的谢谢你", "今天练腿|明天别想下楼了|哈哈哈哈别咒我|记得拉伸|收到教练"],
    "buy": ["这件外套好看吗|好看，蓝色更适合你|有点贵|等打折吧|有道理", "快递到了吗|到了，尺码刚好|我就说吧|下次还找你参谋", "帮我看看哪个颜色|左边那个|你确定？|非常确定|下单了！"],
    "study": ["那本书你看完了吗|看到最后一章了|怎么样|结尾很震撼|那我也要看", "报了门摄影课|厉害啊|第一节讲构图|学会了给我拍照|没问题"],
    "chat": ["在吗|在，怎么了|没事，就想聊聊|哈哈哈好啊|最近怎么样", "笑死，你看这个|哈哈哈哈哈哈|太离谱了|我要转给别人看", "刚下班|我也是|地铁好挤啊|辛苦啦|到家说一声"],
}
SEASON = {
    1: ["年会抽奖中了吗|中了个空气炸锅|哈哈哈哈实用|你呢|年会阳光普照奖", "新的一年有什么计划|想换个工作，再去一次{city}|今年一定|一定！"],
    2: ["春节几号回家|二十六就走|抢到票了？|抢到了，太不容易|春节见！", "新年快乐！🎉|新年快乐，万事顺意|红包拿来|发了发了|谢谢老板[旺柴]"],
    3: ["樱花开了|哪里的|{place}那边，整条路都是樱花|周末去拍照|走！", "我拿到新 offer 了|恭喜！！|下个月入职|太厉害了|请你吃饭"],
    4: ["清明怎么安排|想去徒步|带上我|山里可能下雨，清明都这样|带好雨衣", "认识了几个徒步的朋友|好玩吗|特别好玩，走了十五公里徒步路线|羡慕"],
    5: ["搬家公司订好了吗|订好了，周六搬家|我来帮忙|太感动了|请我吃{food}就行", "新家收拾得怎么样|搬家搬到怀疑人生|哈哈哈哈|等你来暖房"],
    6: ["毕业季又到了|五年了吧|时间好快，毕业照还在墙上|找个时间聚聚|必须聚", "今天的晚霞看了吗|看了，太美了|整个天都是粉色的晚霞|拍到了发你"],
    7: ["台风要来了|别出门|公司通知台风天在家办公|太好了|囤点吃的", "空调坏了|这么热怎么活|师傅说空调明天才能修|来我家|出发了"],
    8: ["生日快乐！🎂|谢谢！！|今年许了什么愿|说出来就不灵了|生日礼物看到了吗|太喜欢了", "去海边吗|去，看日出|海边酒店我来订|好激动|倒计时三天"],
    9: ["中秋回家吗|回，买了月饼|什么馅|五仁|哈哈哈哈月饼界的勇士", "公司发月饼了|好看吗|礼盒很好看，月饼一般|给我留一个"],
    10: ["新疆太美了|发照片！|刚到喀纳斯|像油画一样|明年一起来新疆", "国庆堵在路上了|哈哈哈哈堵多久了|三个小时|我在家躺着真好"],
    11: ["猫生病了|怎么了，严重吗|不吃东西，刚从宠物医院回来|别担心，会好的|谢谢你陪我", "降温了|今天零下了|秋裤安排上|哈哈哈哈降温使人清醒"],
    12: ["年终总结写了吗|一个字没动|我也是|那今晚一起写总结|一起一起", "今年过得好快|是啊，发生了好多事|年终了，辛苦了|明年也要一起|一定"],
}
LONG = ["今天路过以前上学的那条街，好多店都换了，只有那家书店还在。老板居然还认得我，聊了好一会儿。突然觉得时间过得真快，但有些东西一直没变，挺感动的。",
        "跟你说件事，我想了很久还是决定换工作了。不是因为现在不好，是想趁还有力气的时候，去做一点自己真正喜欢的事。可能会辛苦一阵子，但我觉得值得。",
        "这一年真的发生了好多事，搬了家，换了工作，认识了新朋友，也和一些人慢慢走散了。谢谢你一直都在，明年我们也要好好的，多见面，少熬夜，一起去看更大的世界。"]
REACT = "哈哈哈|好的|嗯嗯|真的吗|可以啊|没问题|太好了|笑死|懂了|哈哈哈哈哈|我也觉得|好耶|[捂脸]|[裂开]|[旺柴]|😂|OK|也行|收到|是吗|绝了".split("|")
PERSONA = ("我列个清单|先定下来吧|按计划来就好|都准备好了|提前十分钟到|放在门口了|在二楼靠窗|带了两把伞|一共四十五|我十点出门|"
           "你别难过呀|抱抱|谢谢你呀|辛苦你啦|喜欢这个|有我呢|怕你累着|你开心就好|好感动|替你高兴|给你留了一份|慢慢来不着急").split("|")
# 名称, 热度, 话题偏好, 时段偏好, 对方回复中位秒, 我主动概率, 每月热度
FRIENDS = {
    "沈知意": (30, "love food play chat", (19, 20, 21, 22, 23), 28, .52, [4, 5, 7, 9, 11, 12, 13, 15, 14, 17, 14, 16]),
    "妈妈": (13, "family family health", (7, 12, 18, 19, 20), 95, .34, [9, 14, 8, 9, 10, 8, 9, 10, 12, 9, 11, 11]),
    "陆川": (15, "work work food chat", (10, 11, 14, 15, 16, 17, 18), 45, .47, [16, 11, 15, 4, 4, 3, 3, 3, 2, 3, 2, 3]),
    "程亦然": (16, "work work buy food", (9, 10, 11, 14, 16, 17), 38, .5, [0, 0, 0, 9, 14, 15, 14, 12, 13, 11, 15, 14]),
    "唐果": (14, "play buy food chat", (12, 13, 18, 21, 22), 22, .44, [12, 10, 11, 10, 9, 12, 13, 14, 10, 11, 14, 12]),
    "老周": (8, "play play chat", (20, 21, 22, 23, 0, 1), 60, .4, [10, 9, 9, 8, 7, 7, 9, 8, 7, 8, 9, 10]),
    "江晚": (9, "love study chat", (23, 0, 1, 2), 40, .46, [3, 4, 6, 7, 9, 8, 9, 7, 8, 7, 10, 9]),
    "爸爸": (4, "family", (12, 19, 20), 260, .3, [4, 6, 3, 3, 4, 5, 3, 4, 6, 4, 4, 5]),
    "徒步搭子阿岳": (7, "health play", (8, 12, 20, 21), 90, .55, [0, 0, 0, 8, 10, 9, 5, 7, 10, 13, 6, 4]),
    "宋老师": (4, "study", (10, 15, 20), 420, .72, [2, 3, 4, 3, 3, 2, 1, 1, 4, 3, 3, 3]),
    "大学室友小北": (6, "chat play food", (21, 22, 23), 130, .38, [9, 8, 6, 5, 4, 9, 2, 1, 1, 1, 0, 0]),
    "Leo": (5, "work play", (10, 15, 22), 75, .6, [5, 4, 5, 4, 5, 4, 5, 6, 5, 4, 5, 5]),
    "表妹": (4, "study buy chat", (17, 20, 21), 35, .25, [3, 7, 2, 2, 3, 6, 6, 5, 3, 4, 2, 3]),
    "房东刘姐": (2, "chat", (10, 19), 900, .8, [2, 1, 1, 3, 6, 1, 1, 1, 1, 1, 1, 1]),
    "宠物医院小林": (3, "health", (11, 16, 18), 300, .75, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 16, 5]),
    "高中同桌": (4, "chat love", (21, 22), 200, .5, [6, 8, 0, 0, 0, 0, 0, 0, 0, 7, 5, 6]),
}
GROUPS = {"相亲相爱一家人": ("family family", 7, .22), "周末去哪儿": ("play food health", 9, .3), "产品设计组": ("work work food", 10, .24),
          "404 宿舍": ("chat play", 6, .27), "猫猫交流会": ("family chat", 5, .12)}
FEASTS = {(1, 1): 1.6, (2, 16): 4.2, (2, 17): 3.4, (8, 8): 4.8, (9, 25): 2.2, (10, 1): 1.8, (12, 24): 2.1, (12, 25): 1.6}
WEEK = [1, .95, 1, 1.05, 1.15, 1.3, 1.2]


class Writer:
    def __init__(self, rnd: random.Random):
        self.rnd, self.rows = rnd, {}

    def fill(self, line: str) -> str:
        for k, words in WORDS.items():
            while "{" + k + "}" in line:
                line = line.replace("{" + k + "}", self.rnd.choice(words), 1)
        return line

    def put(self, chat, me, t, text, kind="文字", secs=""):
        self.rows.setdefault(chat, []).append((t, kind, secs, me, text))

    def extra(self, chat, me, t, group):
        """文字之外的消息。"""
        r = self.rnd.random()
        if r < .47:
            self.put(chat, me, t, "", "表情")
        elif r < .80:
            self.put(chat, me, t, "", "图片")
        elif r < .93:
            self.put(chat, me, t, "", "语音", round(self.rnd.lognormvariate(8.8, .6) / 1000, 1))
        elif r < .97:
            self.put(chat, me, t, "", "链接")
        elif r < .985 and not group:
            self.put(chat, me, t, "", "戳一戳")
        else:
            self.put(chat, True, t, "你撤回了一条消息", "系统")

    def scene(self, chat, topics, t, gap, my_open, month, rounds, group=False, slot=0):
        """连着聊几个片段。返回结束时间。"""
        rnd = self.rnd
        starter = rnd.random() < my_open
        for _ in range(rounds):
            pool = SEASON[month] if rnd.random() < .2 else TALK[rnd.choice(topics.split())]
            for i, line in enumerate(self.fill(rnd.choice(pool)).split("|")):
                me = starter == (i % 2 == 0)
                if group and me and rnd.random() > slot * 2:
                    me = False
                wait = rnd.lognormvariate(0, .9) * ((26 if me else gap) if i else 6)
                t += timedelta(seconds=min(2400, wait) + 1.5)
                self.put(chat, me, t, line)
                if rnd.random() < .0012 and not group:
                    self.put(chat, True, t + timedelta(seconds=40), rnd.choice(LONG))
                if rnd.random() < .16:
                    t += timedelta(seconds=rnd.uniform(2, 12))
                    self.put(chat, me if rnd.random() < .5 else not me and not group, t, rnd.choice(REACT))
                if rnd.random() < .17:
                    t += timedelta(seconds=rnd.uniform(3, 25))
                    self.extra(chat, me, t, group)
            t += timedelta(seconds=rnd.uniform(10, 240))
            starter = rnd.random() < my_open
        return t


def build(out: Path, seed: int = 2026) -> int:
    rnd = random.Random(seed)
    w = Writer(rnd)
    day, end = datetime(2025, 1, 1), datetime(2026, 12, 26)
    while day < end:
        last_year = day.year == 2025
        mood = FEASTS.get((day.month, day.day), 1) * WEEK[day.weekday()] * rnd.lognormvariate(-.08, .4) * (.72 if last_year else 1)
        for name, (heat, topics, hours, gap, opens, curve) in FRIENDS.items():
            level = curve[day.month - 1]
            if last_year:
                level = 0 if name in ("程亦然", "徒步搭子阿岳", "宠物医院小林", "沈知意") else sum(curve) / 12
            for _ in range(min(5, int(rnd.expovariate(1) * mood * heat ** .55 * level / 38))):
                hour = rnd.choice(hours)
                t = day + timedelta(days=hour < 5, hours=hour, minutes=rnd.uniform(0, 59))
                size = 1 + min(9, int(rnd.expovariate(1 / (.7 + heat / 22))))
                t = w.scene(name, topics, t, gap, opens, day.month, size)
                if rnd.random() < .05 + (.05 if name in ("沈知意", "妈妈") else 0):
                    s = int(rnd.lognormvariate(6.4, 1))
                    w.put(name, rnd.random() < .5, t + timedelta(seconds=s + 20), "", "通话", f"{min(s, 9000) // 3600:02d}:{min(s, 9000) // 60 % 60:02d}:{s % 60:02d}")
            if (day.month, day.day) in ((2, 16), (2, 17), (8, 8)) and level and rnd.random() < .6:
                me = rnd.random() < (.35 if day.month == 2 else .1)
                w.put(name, me, day + timedelta(hours=rnd.uniform(9, 23)), "", "红包")
        for name, (topics, heat, mine) in GROUPS.items():
            for _ in range(int(rnd.expovariate(1) * mood * heat / 11)):
                t = day + timedelta(hours=rnd.choice((9, 11, 12, 13, 17, 18, 20, 21, 22)), minutes=rnd.uniform(0, 59))
                w.scene(name, topics, t, 20, .3, day.month, rnd.randint(1, 4), True, mine)
        day += timedelta(1)

    # 给主角一点性格：把自己的部分随口应答换成更有个人特点的话。用单独的随机数，不影响其余内容
    own = random.Random(seed + 1)
    for rows in w.rows.values():
        for i, (t, kind, secs, me, text) in enumerate(rows):
            if me and kind == "文字" and text in REACT and own.random() < .5:
                rows[i] = (t, kind, secs, me, own.choice(PERSONA))

    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, rows in sorted(w.rows.items()):
        rows = sorted((r for r in rows if r[0] < end), key=lambda r: r[0])
        total += len(rows)
        group = "是" if name in GROUPS else "否"
        with open(out / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as f:
            c = csv.writer(f)
            c.writerow(["时间", "会话", "群聊", "本人", "类型", "内容", "时长"])
            c.writerows((t.strftime("%Y-%m-%d %H:%M:%S"), name, group, "是" if me else "否", kind, text, secs)
                        for t, kind, secs, me, text in rows)
    return total


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "examples" / "chats"
    print(f"已生成 {build(target):,} 条虚构消息：{target}")
