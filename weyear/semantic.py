"""本地语义分析，全程离线。

情绪用现成的开源分类模型 multilingual-emotions-small（Apache-2.0，裁剪方法见 tools/make_emotion_model.py）。
话题没有合适的现成模型：用 bge-small-zh-v1.5（MIT）把句子变成向量，和每个话题的例句比较，取最接近的一类。
两者都是拿不准就跳过。只输出统计，不保留原文。
"""
from __future__ import annotations

import os
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from importlib.util import find_spec
from pathlib import Path

from .words import clean_text

# 须在首次导入 numpy 前设置：矩阵很小，多线程反而会在 CPU 繁忙时互相空等
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

MODEL = Path(__file__).resolve().parent / "model"
MAX_TEXTS = 12000      # 超过时按时间均匀抽样
MAX_HEARD = 300       # 每位好友最多取这么多句，均匀抽样
MAX_TOKENS = 64
CONFIDENCE = .22     # 第一名领先第二名的分数差，低于它就不贴标签

TOPICS = {
    "吃喝": [
        "晚上吃什么", "这家火锅太好吃了", "帮我带杯奶茶", "点外卖吧", "我在做饭", "想喝咖啡", "中午去食堂吃饭", "这个菜有点辣",
        "周末去吃烤肉", "来份麻辣烫", "早餐吃了包子豆浆", "这个蛋糕太甜了", "冰箱里还有水果", "去喝一杯吗", "老板加个鸡腿",
        "这家日料人均多少", "泡面加个蛋", "肚子好饿", "夜宵整点烧烤", "给我留口饭", "好吃到停不下来", "这汤太咸了", "米饭煮多了",
        "来杯啤酒", "自助餐去不去", "甜品店新出的蛋糕", "早饭想吃油条", "厨房里炖着鸡", "辣得直冒汗", "点一份炸鸡", "这茶不错",
        "水饺包好了", "宵夜吃撑了", "调料放少了", "请你喝酸奶", "这家烤鸭要提前订", "牛肉炖了两小时", "奶油蘑菇汤", "来碗米线",
        "今天的菜偏咸", "少放点盐", "橙子好甜", "火候没掌握好", "喝点粥暖胃", "买杯豆浆", "吃饱了吃饱了", "卤味拼盘",
        "这个馅料好足", "一人一份套餐",
    ],
    "工作": [
        "明天要开会", "这个需求什么时候上线", "老板又改方案了", "今天加班到很晚", "把文件发给客户", "项目进度怎么样", "我在写周报",
        "面试通过了", "合同发你邮箱了", "客户那边催了", "合同和报价单你看一下", "周会改到三点", "绩效考核", "代码提交了麻烦测试一下",
        "这个问题线上修复了", "想跳槽", "领导找我谈话", "年终奖发了吗", "出差回来报销", "上线前再验收一遍", "bug 改完了",
        "方案第二版发群里了", "离职了", "KPI 又没完成", "今天上班好忙", "工资到账了", "项目延期了", "招聘的简历收到了",
        "采购要走审批", "财务催发票", "这周排班表出来了", "部门调整了", "供应商那边确认了", "述职准备好了吗", "转正申请通过",
        "竞品分析做完了", "会议纪要发群里", "和甲方对齐一下", "产品经理又改需求", "打卡忘了", "下班前交给我", "老板在群里点名",
        "报价单改好了", "这单谈下来了", "今天跑了三个客户", "辞职手续办完了", "调休用掉了", "同事请假我顶班", "试用期过了",
        "开会开到头大", "文件要盖章", "我在改表格", "绩效打分出来了", "出差报销还没批",
    ],
    "学习": [
        "明天要考试了", "论文还没写完", "在图书馆复习", "这道题怎么做", "老师布置了作业", "我报了一门课", "背单词", "选课选好了吗",
        "看完了这本书", "期末复习不完了", "成绩出来了吗", "导师催我交初稿", "四六级准考证打印了", "高数好难", "挂科要补考",
        "明天早上有课", "论文摘要要改", "老师点名了", "这节课讲到哪了", "作业几号交", "考研上岸了", "借我看看你的笔记",
        "实验报告写完了", "这个知识点不懂", "雅思考了七分", "科目二挂了", "听写错了一半", "开题报告", "选了这门选修课", "自习室满了",
        "刷了一套真题", "绩点出来了", "导师回邮件了", "这篇文献看不懂", "报名考证", "笔记整理好了", "知识点太多记不住", "毕业设计",
        "课件发我一份", "论文开题过了", "英语听力好难", "下节课在哪个教室", "选修没抢上", "期末周到了", "高考倒计时", "这章讲得太快",
        "实验报告要交", "作文写不出来", "去上晚自习", "研究生复试", "补课到九点", "托福考了一百", "教授好严格",
    ],
    "出行": [
        "我到地铁站了", "机票订好了", "堵车了晚点到", "酒店订在哪里", "周末去旅行吧", "几点的高铁", "打车过去", "我快到了你在哪",
        "开车去爬山", "飞机起飞了", "到站了告诉我", "我在出口等你", "导航说还有十分钟", "停车场满了", "行李收拾好了", "护照带了吗",
        "去海边玩几天", "攻略做好了", "地铁坐过站了", "在路上了", "你到哪了", "车票抢到了", "民宿订了两晚", "我在门口",
        "司机师傅马上到", "公交坐反了", "过安检了", "护照要续签", "租车自驾", "火车上没信号", "民宿老板来接我", "去机场的路上",
        "打车排队四十位", "高速出口下来", "行程改签了", "住的地方离景点很近", "下飞机了", "骑车过去十分钟", "飞机延误",
        "车停在地下二层", "加满油出发", "订了海景房", "在服务区休息", "打不到车", "去车站接你", "还有三站到", "骑共享单车",
        "换乘两次", "行李托运了", "到酒店办入住",
    ],
    "娱乐": [
        "晚上打游戏吗", "这部电影很好看", "在追剧", "这首歌好听", "演唱会门票抢到了", "昨天的球赛看了吗", "去唱歌吧",
        "刷到一个搞笑视频", "上号开黑", "今晚开黑吗", "动漫更新了", "综艺太好笑了", "周末看展去", "密室逃脱去不去", "剧本杀约吗",
        "新专辑听了吗", "这局赢了", "小说看到凌晨", "直播开始了", "电影票买好了", "番剧完结了", "打麻将三缺一", "桌游局",
        "新出的副本好难", "追完最后一集", "主唱嗓子真好", "桌游缺人", "综艺嘉宾好好笑", "这部剧反转太多", "单机游戏通关了", "去看话剧",
        "抢到前排票", "排位又掉分了", "歌单分享给你", "漫画连载断更了", "直播回放看了", "周末去音乐节", "这局躺赢", "昨天的比赛太精彩",
        "票抢到了内场", "剧透的人真讨厌", "去打台球", "新专辑循环中", "这综艺笑点好多", "周末剧本杀缺一个", "漫展去不去",
        "游戏更新要两个小时", "片尾彩蛋看了吗", "这歌好上头", "主角死了我不接受", "段位上去了",
    ],
    "情感": [
        "我想你了", "我喜欢你", "我们分手了", "有你真好", "和男朋友吵架了", "抱抱你", "谢谢你一直陪着我", "爱你",
        "他是不是不在乎我", "好想见你", "遇见你很幸运", "我心里有你", "他对我忽冷忽热", "周年快乐", "异地好辛苦", "他跟我表白了",
        "前任又联系我了", "你在意我吗", "好像喜欢上一个人", "我们和好了", "我们不太合适", "谢谢你懂我", "生日快乐要幸福",
        "他跟别人在一起了", "我们复合了", "第一次约会好紧张", "他送我花了", "她是不是生我气了", "单身挺好的", "想和你一直走下去",
        "被表白了怎么办", "婚期定了", "吵完架谁也不理谁", "他心里没有我", "谈恋爱好麻烦", "在一起一周年", "我舍不得你", "他好像喜欢你",
        "我被甩了", "分手一个月了", "想跟她表白", "他从来不主动", "我们谈了三年", "纪念日他忘了", "女朋友生气了怎么哄", "男朋友来接我",
        "暗恋好累", "他把我拉黑了", "要不要去见他父母", "吵架以后和好了", "感情淡了",
    ],
    "健康": [
        "我感冒了", "去医院看病", "记得吃药", "今天跑了五公里", "去健身房锻炼", "头疼", "体检报告出来了", "最近在减肥",
        "嗓子疼发烧了", "牙疼要去拔牙", "打了疫苗胳膊酸", "体温三十八度", "医生让我复查", "膝盖受伤了", "失眠好几天了", "瑜伽课约好了",
        "体重又涨了", "过敏了起疹子", "肚子疼拉肚子", "练完腿酸死了", "挂号排队", "多喝水多休息", "胃不舒服", "去拍了个片子",
        "腰椎间盘突出", "手术很顺利", "今天深蹲了", "复诊时间改了", "血糖偏高", "落枕了", "眼睛干涩", "戒糖第三天", "跳绳一千个",
        "护士说要空腹", "康复训练", "咳嗽一直不好", "发烧到三十九度", "肩颈僵硬", "去拔牙了", "过敏起疹子", "约了专家号",
        "吃了退烧药", "肚子疼", "每天做俯卧撑", "胆固醇偏高", "伤口发炎了", "该去复查了", "游泳课打卡", "失眠好几天",
    ],
    "购物": [
        "这件衣服好看吗", "快递到了", "多少钱买的", "双十一买了好多东西", "帮我看看哪个颜色好", "太贵了等打折", "我下单了", "退货了",
        "求个购买链接", "这双鞋打折", "尺码买大了要换", "购物车清空了", "包裹放驿站了", "这个牌子靠谱吗", "满减凑单", "直播间下单",
        "链接发我", "手机壳在哪买的", "想换个新手机", "给你带了礼物", "优惠券还有吗", "性价比很高", "这个色号适合我吗", "客服说补发",
        "到手价多少", "买了个二手相机", "秒杀没抢到", "包邮吗", "鞋子磨脚想退", "代金券要过期了", "质量一般别买", "种草了一个包",
        "收到货了和图片不一样", "比实体店便宜", "挑了半天没选好", "帮我砍一刀", "这件有别的颜色吗", "尺码偏大", "发票怎么开",
        "店家不给退", "领券下单更便宜", "买贵了", "到驿站取件", "预售要付尾款", "二手平台卖掉了", "下单了两件", "假货吧这个",
        "换货寄回去了", "这耳机值得买吗",
    ],
    "天气": [
        "今天好热", "外面下雨了", "记得带伞", "降温了多穿点", "太阳好大", "刮大风了", "下雪了", "空气不好有雾霾", "这几天好冷",
        "气温零下了", "暴雨红色预警", "三十多度晒死了", "终于放晴了", "雾好大", "台风要来了", "今天阴天", "外面风好大", "冰雹",
        "明天降温十度", "湿度好高好闷", "彩虹出来了", "冻得发抖", "天气预报说有雨", "下冰雹了", "今天多云", "台风登陆了",
        "桂花都被吹落了", "天黑得好早", "春天终于来了", "出门记得防晒", "雷阵雨", "空气好潮", "路面积水了", "冷空气来了",
        "今天天气真好", "彩虹好漂亮", "外面太阳好大", "气温骤降", "下了一整天的雨", "风大得站不住", "雪停了", "湿冷湿冷的",
        "要不要带伞", "热得睡不着", "今天空气不错", "起雾了看不清", "打雷了", "明天转晴", "秋高气爽", "今年冬天好冷",
    ],
    "家里": [
        "妈妈让你回个电话", "周末回家吗", "爸爸在修水管", "孩子放学了", "房租该交了", "在打扫卫生", "猫又把杯子打翻了",
        "奶奶身体怎么样", "家里停电了", "娃今天会走路了", "外公外婆来家里住", "爸妈身体都好", "过年回不回家", "物业说要停水",
        "洗衣机坏了找人修", "小狗生病了", "给宝宝换尿布", "家里来客人了", "我妈寄了东西", "孩子家长会", "搬家收拾东西", "弟弟结婚",
        "灯泡坏了换一个", "爷爷出院了", "弟弟考上大学了", "空调漏水找师傅", "狗狗要打疫苗", "孩子发成绩单了", "爸妈来看我", "家里装修",
        "姐姐生了个女儿", "给奶奶过寿", "幼儿园要交材料", "下水道堵了", "阳台的花开了", "亲戚来串门", "换个灯泡", "外公身体还好",
        "妹妹要结婚了", "我爸又在修东西", "孩子不肯睡觉", "晚上给爸妈打电话", "水龙头漏水", "猫咪绝育了", "带娃好累", "大扫除",
        "洗衣机坏了", "表哥来家里住", "我妈发来语音", "房租要涨了",
    ],
}
MOODS = {
    "开心": [
        "太开心了", "哈哈哈笑死我了", "好棒啊", "今天超级高兴", "太好玩了", "中奖了好幸运", "耶成功了", "哈哈哈哈哈", "笑不活了",
        "赢了赢了", "爽", "好幸运啊", "开心死了", "绝了太有意思", "今天心情特别好", "哈哈你太逗了", "好耶", "今天真是太顺利了",
        "好有意思啊", "乐死我了", "好喜欢这个礼物", "这也太棒了", "美滋滋", "赚到了", "真为你高兴", "好可爱啊", "完美",
        "成功了庆祝一下", "心情大好", "太幸福了", "笑出声", "今天过得真充实", "太爽了", "哈哈哈哈哈哈", "运气爆棚", "笑得停不下来",
        "今天是好日子", "这也太幸运了", "开心到转圈", "耶过了", "好满足", "高兴得睡不着", "棒呆了", "今天心情真好", "终于成功了",
        "惊喜到我了", "乐坏了", "这下舒服了", "好快乐", "满分的一天", "太惊喜了", "开心得飞起", "哇好美",
    ],
    "温柔": [
        "辛苦了早点休息", "谢谢你", "照顾好自己", "晚安好梦", "抱抱没事的", "我陪着你", "别担心有我在", "路上小心注意安全",
        "早点睡别熬夜了", "慢慢来不着急", "多喝热水注意保暖", "感谢帮忙", "麻烦你了谢谢", "到家说一声", "别太累了", "你已经很棒了",
        "生日快乐", "没关系的", "好好吃饭", "有需要就叫我", "注意休息", "到了报个平安", "天冷加衣服", "你已经做得很好了",
        "没事我等你", "想哭就哭吧", "我来帮你", "给你留了灯", "今天也要好好的", "别怕", "累了就歇会儿", "乖", "祝你一切顺利",
        "替你高兴", "多喝热水", "吃饭了没", "慢点走不着急", "要照顾好自己", "受委屈了吧", "抱抱你", "不怪你", "你值得最好的",
        "谢谢你陪我", "早点休息", "外面冷多穿点", "没事的都会过去", "到家告诉我", "想你了", "我来接你", "你先休息我来弄",
        "给你带了好吃的", "不用跟我客气", "难为你了", "心疼你", "别担心",
    ],
    "期待": [
        "好期待啊", "等不及了", "终于要见面了", "希望快点到周末", "想去看看", "盼着放假", "明天就要出发了好激动", "倒计时开始",
        "下周就能见面了", "好想去啊", "坐等更新", "快点放假吧", "期待你的好消息", "还有三天就到了", "迫不及待", "想早点见到你",
        "就快放假了", "盼着这一天", "下个月就能去了", "好想快点见面", "已经迫不及待", "这次一定要去", "想象一下就开心", "等你回来",
        "好想尝尝", "坐等开奖", "什么时候才到周五", "准备好出发了", "新年快点来", "希望能成", "就差几天了", "好期待周末",
        "快到了快到了", "好想去旅行", "明天就出发啦", "等这一天很久了", "下周见", "什么时候能放假", "盼着过年", "好想养一只猫",
        "马上就能拿到了", "还有三天", "真想现在就去", "希望能中", "期待你的作品", "等上映第一天就去看", "好想吃那个", "已经开始想象了",
        "倒计时", "就等你了", "以后一定要去", "想试试看", "快点来吧", "希望明天是晴天",
    ],
    "疲惫": [
        "好累啊", "困死了", "不想动了", "今天累趴了", "没力气了", "熬夜熬得头疼", "只想躺着", "累瘫了", "连续加班人麻了",
        "不想上班", "睁不开眼睛", "好困想睡觉", "身体被掏空", "撑不住了", "昨晚没睡好", "忙了一整天", "眼皮打架", "腰酸背痛",
        "上了一天课嗓子哑了", "睡了四个小时", "忙到现在才吃饭", "浑身没劲", "脑子不够用了", "今天不想说话", "走了两万步", "加完班好晚",
        "起不来床", "连轴转", "只想回家躺平", "昏昏沉沉", "熬不动了", "累死了", "好困啊", "今天太累了", "眼睛都睁不开",
        "想睡觉", "腿都走断了", "又加班", "一刻没停", "好想请假", "走不动了", "连续熬夜", "脑袋嗡嗡的", "晚上十二点才下班",
        "精疲力尽", "周一综合征", "让我睡会儿", "今天不想上班", "撑不下去了", "累到不想吃饭", "一沾枕头就睡着",
    ],
    "焦虑": [
        "怎么办来不及了", "好担心", "压力好大", "我好紧张", "急死了", "万一不行怎么办", "慌得睡不着", "完了要迟到了",
        "结果还没出来", "会不会出问题", "心里没底", "明天汇报好慌", "来得及吗", "好忐忑", "截止日期要到了", "怕考不过",
        "睡不着一直想这件事", "心慌", "不知道该怎么办", "怕来不及", "一想到就紧张", "等通知等得心焦", "出错了怎么办", "越想越担心",
        "坐立不安", "是不是得罪他了", "明天要面试了好怕", "钱快花完了", "万一没过呢", "压力太大喘不过气", "总觉得忘了什么", "怕搞错",
        "好紧张", "急死我了", "怎么还没消息", "担心得睡不着", "要迟到了", "会不会失败", "不知道能不能过", "万一来不及", "怕说错话",
        "好慌怎么办", "好怕挂科", "他怎么还不回我", "是不是出事了", "一直静不下来", "材料还没准备好完了", "我是不是搞错了",
        "明天就要交了还没写", "手心出汗", "纠结死了", "烦躁不安", "怕赶不上", "越急越乱",
    ],
    "生气": [
        "气死我了", "太过分了", "真的很烦", "无语了", "凭什么这样", "受不了他了", "什么破东西", "烦死了", "放我鸽子",
        "态度太差了", "离谱", "别来烦我", "太没素质了", "骗子", "我真的服了", "什么玩意", "又来这套", "太不讲理了",
        "气得不想说话", "凭什么让我背锅", "这人有毛病吧", "又骗我", "退钱", "什么态度", "忍不了了", "简直不可理喻",
        "再这样我翻脸了", "恶心", "说了多少遍了", "被坑了", "垃圾平台", "真想骂人", "真无语", "什么人啊", "有病吧",
        "太离谱了投诉他", "别惹我", "凭什么", "他太过分了", "受够了", "滚", "态度这么差", "又放我鸽子", "说话真难听", "火大",
        "居然骗我", "懒得理他", "这也太不公平了", "忍不下去", "排队还插队真没素质", "能不能别烦我", "一肚子火", "再也不来这家了",
        "拉黑了",
    ],
    "难过": [
        "好难过", "想哭", "心里很难受", "太可惜了", "失望", "有点孤单", "又失败了好沮丧", "眼泪止不住", "没考上", "他走了",
        "感觉没人懂我", "好委屈", "心碎了", "有点失落", "再也见不到了", "今天不太好", "舍不得", "鼻子一酸", "心里空落落的",
        "怎么努力都没用", "他不要我了", "以后见不到了", "好想回到从前", "一个人过节", "没人陪我", "今天哭了", "被拒绝了",
        "告别总是突然", "遗憾", "对自己好失望", "眼睛都哭肿了", "想他了但不能联系", "失去了才懂", "心里难受", "好孤单",
        "他真的走了", "一个人哭了好久", "很失望", "感觉没人在乎我", "心里酸酸的", "怎么会这样呢好伤心", "难受得吃不下",
        "梦到他了醒来好难过", "又失败了", "对不起是我不好", "好想他", "过去的回不来了",
    ],
}
# 没有明确话题 / 情绪的日常短句，作为单独一类参与分类
IDLE = [
    "好的", "嗯", "收到", "在吗", "可以", "行", "不知道", "是的", "对", "哦哦", "等下", "我看看", "发你了", "OK", "没事",
    "随便", "都行", "来了", "真的假的", "什么意思", "你说呢", "知道了", "稍等", "这样啊", "没有", "好", "啊这", "为什么",
    "明天再说", "几点", "谁啊", "不是吧", "就这样", "问一下", "确实", "加我", "你呢", "刚看到", "马上", "图发我", "懂了", "明白",
    "我也是", "我也觉得", "有道理", "真的吗", "是吗", "后来呢", "然后呢", "怎么了", "没问题", "当然", "必须的", "走吧", "来吧",
    "一起", "算了", "再看看", "我想想", "晚点说", "在忙", "回头聊", "哈哈哈", "笑死", "绝了", "离谱", "厉害啊", "羡慕", "太好了",
    "谢谢", "不客气", "没事的", "你说得对", "好像是", "不一定", "大概吧", "就是这个", "上面那条", "你先说", "说来话长", "刚忙完",
    "好久不见", "最近怎么样", "老样子", "随时", "到了叫我", "你定吧", "听你的", "别闹", "我错了", "对不起", "抱歉刚看到", "今天不行",
    "改天吧", "下次吧", "一定", "好呀", "来不及了", "完了", "怎么说", "没听懂", "再说一遍", "你猜", "秘密", "假的吧", "不会吧",
    "你想多了", "没想到", "无所谓", "那个人", "他也来", "就我们俩", "一共几个", "第一个", "都可以啊", "选左边", "这是谁", "你在哪",
    "我在这", "出来了", "进去了", "开始了", "结束了", "弄好了", "搞定", "试试看", "小心点", "加油", "晚安", "早",
]
CALM = [
    "好的", "收到", "在吗", "我到了", "几点开会", "发你邮箱了", "明天下午三点", "可以", "文件在群里", "这个多少钱", "我看一下",
    "他是哪个部门的", "嗯嗯", "行", "等会儿说", "今天周三", "地址发我", "已经付款了", "是的", "不清楚", "我在公司", "改好了", "先这样",
    "两个人", "晚上吃什么", "在做饭", "OK", "下雨了", "这个怎么用", "快递到了", "随便", "哪一个", "等一下", "在路上", "知道了",
    "米饭怎么样", "那家面馆怎么样", "这个牌子怎么样", "换成牛肉的吧", "吃面还是吃饭", "什么口味", "微辣就行", "不要葱", "订了七点的位子",
    "在哪家店", "这个电影你看了吗", "看了一半", "第几集了", "周末去公园吗", "周六还是周日", "下午两点集合", "我坐地铁去", "到哪一站了", "还有多远",
    "我带充电宝", "这件衬衫是什么料子", "有黑色吗", "多大码", "退货地址是哪里", "会议改到四点", "材料放你桌上了", "第二版在文件夹里", "表格填好了",
    "周报发了吗", "发票抬头是什么", "这个功能怎么开", "重启一下试试", "密码是多少", "我换了个手机", "声音听得到吗", "我也觉得", "有道理",
    "说得也是", "好像有点贵", "你说的那个", "他们几点到", "谁去接", "家里还有牛奶吗", "菜买回来了", "水烧开了", "猫在睡觉", "孩子上学去了",
    "我爸在看电视", "今天多少度", "外面在下雨", "明天降温", "空调开着", "灯没关", "门锁了", "下个月搬家", "合同签两年", "房租每月十号交",
    "上次那个地方", "你上次也这么说", "就是那个人", "我想想", "让我看看", "可以试试", "都行你定", "看情况吧", "有空再说", "哦原来是这样",
    "怪不得", "那算了", "也行", "照片发我", "链接打不开", "点右边那个按钮", "往下翻", "文件太大了", "今天周几", "生日是几号", "放几天假",
    "几号的票", "国庆去哪", "春节回不回家", "我下班了", "刚开完会", "正在吃饭", "准备出门", "在写作业", "在洗衣服", "九点睡", "早上跑步",
    "练了半小时", "挂了号", "药放在抽屉", "一天三次", "体温正常", "这本书讲什么", "看到第三章", "老师布置的作业", "考试范围是哪些", "他是我同事",
    "我们以前是同学", "群里说了", "你问问他", "我跟他说一声", "帮我拿一下", "放门口就行", "钱转你了", "一共多少", "各付各的", "找零二十",
    "三个人的份", "左边那个", "蓝色的", "小一点的", "前面右转", "到楼下了", "两杯美式", "加冰", "不加糖", "带走", "堂食", "就在旁边",
    "不远", "走过去五分钟", "昨天买的", "去年的", "第一次来", "之前用过", "没用过", "新的一年了", "什么时候的事", "几个小时", "怎么走",
    "为什么是这个", "谁写的", "在哪里买的", "有没有别的", "能不能便宜点", "什么意思啊", "你看这个", "转给你了", "我截图给你", "晚点回你",
    "在忙", "刚看到消息", "不好意思才看到", "没注意", "忘了", "想起来了", "应该是吧", "不一定", "大概吧", "换个话题", "说到哪了", "继续说",
    "然后呢", "后来呢", "真的吗", "是吗", "对吧", "懂了", "明白", "没问题", "来吧", "走吧", "叫上他", "带上我", "一起去",
    "算我一个", "你先去", "等我一下", "我先走了", "回头聊", "明天见", "周末见",
    "今天真热", "外面有点冷", "风挺大的", "雪还没停", "晚上可能有雨", "太阳出来了", "有点闷", "路上堵车", "人好多", "刚吃饱", "字好小",
]
WARMTH = {"开心": 1, "温柔": 1, "期待": 1, "疲惫": -1, "焦虑": -1, "生气": -1, "难过": -1}

# 四种倾向里，靠“说什么”能看出来的三对。每一极的例句尽量覆盖不同场合
TRAITS = {
    ("N", "S"): (
        [
            "如果可以重来你会怎么选", "我在想未来会变成什么样", "这部电影其实在讲自由", "总觉得一切都有联系", "突然有个大胆的想法",
            "想象一下住在月球上", "人生的意义到底是什么", "这两件事背后是同一个道理", "说不定以后机器会做梦", "感觉像一个寓言",
            "我脑子里有个新故事", "万一时间是假的呢", "从更大的角度看", "这句话很有深意", "也许我们活在别人的梦里", "好奇宇宙的尽头",
            "灵感来了", "总是忍不住胡思乱想", "这个概念很有意思", "未来的城市会是什么样子", "好像看见了另一种可能", "直觉告诉我不是这样",
        ],
        [
            "一斤多少钱", "我在门口等你", "左转就到了", "蓝色的那把伞", "地址发你了", "早上八点出门", "带上身份证", "放在桌子上了",
            "三点四十的车", "买了两箱牛奶", "钥匙在抽屉里", "一共五个人", "快递放门卫了", "开车半小时", "穿那双黑色的鞋",
            "第三个路口", "手机还剩二十格电", "下午两点取", "冰箱里还有鸡蛋", "座位在十二排", "付了三百块", "把灯关一下",
        ]),
    ("F", "T"): (
        [
            "他一定很难过吧", "希望大家都开心", "我怕伤到他", "好感动", "谢谢你一直在", "心疼你", "你的感受最重要",
            "看到你笑我就放心了", "不想让她失望", "抱抱你", "我特别理解你", "能认识你真好", "他也不容易", "别难为自己",
            "听着好让人难受", "大家和和气气的多好", "我好在乎你", "想到这个就想哭", "你已经很棒了", "舍不得让他一个人", "真心替你高兴",
            "不忍心说重话",
        ],
        [
            "原因是什么", "先看数据再决定", "这样做效率更高", "逻辑上说不通", "对比一下两种做法", "证据不够", "按规则来",
            "分析一下问题出在哪", "这个假设是错的", "性价比不高", "结论先说", "一码归一码", "从结果来看没有用", "应该先验证",
            "风险和收益不匹配", "这不是情绪问题是方法问题", "列个表算一下", "就事论事", "前提就不对", "哪个更合理选哪个", "成本太高了",
            "说重点",
        ]),
    ("J", "P"): (
        [
            "我列了个清单", "计划表发你了", "提前半小时到", "都安排好了", "按时间表来", "先把正事做完", "周末的行程定了",
            "下周的任务排完了", "今天必须做完", "提前准备好", "说好了就别改", "我已经订好位子了", "每天固定七点起", "早点定下来我安心",
            "一步一步来", "截止前两天就交了", "按计划进行", "东西都收拾好了", "日程排满了", "先写大纲", "约好时间不要迟到",
            "做完一项划掉一项",
        ],
        [
            "随便都行", "看情况再说", "到时候再决定", "临时决定去的", "走一步看一步", "不着急慢慢来", "想去就去", "没计划",
            "突然想出门", "先不管了", "随缘吧", "到了再找地方吃", "明天的事明天说", "懒得安排", "说走就走", "玩到哪天算哪天",
            "改天吧", "先放着", "还没想好", "无所谓怎么都行", "兴致来了就做", "最后一刻才赶出来",
        ]),
}
FLAT = [
    "好的", "嗯嗯", "哈哈哈", "在吗", "收到", "到了", "真的吗", "吃了吗", "是啊", "没有", "晚安", "你呢", "可以",
    "对", "太好了", "我看看", "下班了", "多少", "谢谢", "不知道", "明天见", "怎么了", "刚到家", "好看吗", "辛苦了",
    "行", "我也是", "周末见", "好好听", "在听了",
]

# 只有表情、没有文字时，也能看出心情的那些。含义两可的（捂脸、微笑、裂开）不算
FACES = {
    "开心": "呲牙 愉快 偷笑 憨笑 大笑 转圈 跳跳 耶 庆祝 烟花 鼓掌 笑脸 嘿哈 机智 好的呀 😄 😁 😆 😊 🥳 🎉 😍".split(),
    "温柔": "拥抱 爱心 玫瑰 亲亲 嘴唇 抱拳 月亮 🤗 ❤ 🥰 😘 🌹 🌙".split(),
    "疲惫": "困 晕 衰 😴 🥱 😪".split(),
    "焦虑": "恐惧 流汗 冷汗 擦汗 惊恐 😰 😨 😱".split(),
    "生气": "发怒 咒骂 抓狂 鄙视 哼 左哼哼 右哼哼 😡 🤬 😠".split(),
    "难过": "流泪 难过 心碎 委屈 快哭了 失望 😢 💔 😞".split(),
}
FACE_OF = {face: mood for mood, faces in FACES.items() for face in faces}
FACE = re.compile(r"\[([\u4e00-\u9fff]{1,4})\]|([\U0001F300-\U0001FAFF\u2764])")
LAUGH = re.compile(r"哈{4,}|笑死|hhh+|233+", re.I)


def available() -> bool:
    # 只查有没有，不真的导入：启动时不必等它们加载
    if not (find_spec("numpy") and find_spec("onnxruntime") and find_spec("tokenizers")):
        return False
    return all((MODEL / f).is_file() for f in ("bge-small-zh-int8.onnx", "vocab.txt", "emotion.onnx", "emotion-tokens.json"))


class Tokenizer:
    """BERT 中文分词：汉字逐字切分，英文数字走 WordPiece。"""

    def __init__(self, path: Path):
        self.vocab = {w: i for i, w in enumerate(path.read_text(encoding="utf-8").split("\n")) if w}
        self.unk, self.cls, self.sep = (self.vocab[t] for t in ("[UNK]", "[CLS]", "[SEP]"))

    def __call__(self, text: str) -> list[int]:
        text = unicodedata.normalize("NFD", text.lower())
        out = [self.cls]
        for word in re.findall(r"[\u3400-\u9fff]|[^\W\u3400-\u9fff_]+|[^\w\s]", text):
            start = 0
            pieces: list[int] = []
            while start < len(word):
                for end in range(len(word), start, -1):
                    token = self.vocab.get(("##" if start else "") + word[start:end])
                    if token is not None:
                        pieces.append(token)
                        start = end
                        break
                else:
                    pieces = [self.unk]
                    break
            out += pieces
        return out[:MAX_TOKENS - 1] + [self.sep]


def _session(name: str):
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.log_severity_level = 3
    # 只用一部分核心，等待时让出 CPU：生成年报时电脑仍然顺畅
    options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return onnxruntime.InferenceSession(str(MODEL / name), options, providers=["CPUExecutionProvider"])


def _run(session, ids: list[list[int]], progress: Callable[[float], None], batch: int = 64):
    """分批推理。长度相近的放一批，少补零；结果按原来的顺序返回。"""
    import numpy as np
    inputs = {i.name for i in session.get_inputs()}
    order = sorted(range(len(ids)), key=lambda i: len(ids[i]))
    out = None
    for start in range(0, len(order), batch):
        part = order[start:start + batch]
        feed = np.zeros((len(part), len(ids[part[-1]])), np.int64)
        mask = np.zeros_like(feed)
        for row, i in enumerate(part):
            feed[row, :len(ids[i])] = ids[i]
            mask[row, :len(ids[i])] = 1
        data = {"input_ids": feed, "attention_mask": mask, "token_type_ids": np.zeros_like(feed)}
        got = session.run(None, {k: v for k, v in data.items() if k in inputs})[0]
        got = got[:, 0] if got.ndim == 3 else got
        if out is None:
            out = np.zeros((len(ids), got.shape[1]), np.float32)
        out[part] = got
        progress(min(1, (start + batch) / len(order)))
    return out


class Encoder:
    """bge-small-zh：句子 -> 512 维向量。"""

    def __init__(self):
        self._tokens = Tokenizer(MODEL / "vocab.txt")
        self._session = _session("bge-small-zh-int8.onnx")

    def __call__(self, texts: list[str], progress: Callable[[float], None] = lambda _f: None):
        import numpy as np
        vectors = _run(self._session, [self._tokens(t) for t in texts], progress)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


# 模型的 28 种情绪里，和我们六类对应的；“赞同、不赞同、惊讶、好奇”等不算明确的情绪
EMOTIONS = """admiration amusement anger annoyance approval caring confusion curiosity desire disappointment disapproval
disgust embarrassment excitement fear gratitude grief joy love nervousness optimism pride realization relief remorse
sadness surprise neutral""".split()
FEELINGS = {
    "开心": "amusement excitement joy admiration", "温柔": "caring gratitude love", "期待": "desire optimism",
    "焦虑": "fear nervousness", "生气": "anger annoyance disgust", "难过": "sadness grief disappointment remorse",
}
FELT = .3        # 概率低于它，或不如“中性”，就算拿不准
HINT = .1        # 拿不准时，例句分类器也给出同一答案，才降到这个标准


class Feelings:
    """每句话是什么情绪；没有明显情绪时为 None。"""

    def __init__(self):
        from tokenizers import Tokenizer as Fast
        self._tokens = Fast.from_file(str(MODEL / "emotion-tokens.json")).compile()
        self._session = _session("emotion.onnx")

    def __call__(self, texts: list[str], hints: list[str | None],
                 progress: Callable[[float], None] = lambda _f: None) -> list[str | None]:
        """hints 是例句分类器的判断：用来互相印证，以及认出情绪模型没有的“疲惫”。"""
        import numpy as np
        if not texts:
            return []
        odds = 1 / (1 + np.exp(-_run(self._session, [list(self._tokens.encode(t).ids)[:MAX_TOKENS] for t in texts], progress)))
        names = list(FEELINGS)
        best = np.stack([odds[:, [EMOTIONS.index(e) for e in FEELINGS[n].split()]].max(1) for n in names], 1)
        top, neutral = best.max(1), odds[:, EMOTIONS.index("neutral")]
        out = []
        for i, p, n, hint in zip(best.argmax(1), top, neutral, hints):
            sure = p >= FELT and p >= n or p >= HINT and hint == names[i]
            out.append(names[i] if sure else "疲惫" if hint == "疲惫" else None)
        return out


class Classifier:
    """在例句向量上拟合的核岭回归：训练只需几毫秒，不额外携带权重。"""

    def __init__(self, encoder: Encoder, classes: dict[str, list[str]], other: list[str], margin: float = CONFIDENCE):
        import numpy as np
        self.names: list[str | None] = [*classes, None]
        self.margin, self._np = margin, np
        groups = [*classes.values(), other]
        self._x = x = encoder([t for g in groups for t in g])
        label = np.repeat(np.arange(len(groups)), [len(g) for g in groups])
        y = np.eye(len(groups), dtype=np.float32)[label]
        # 各类例句数量不同，按类别加权，避免偏向例句多的一类
        ease = np.bincount(label)[label] / len(label) * len(groups)
        self._bias = y.mean(0)
        self._w = np.linalg.solve(self._near(x) + .1 * np.diag(ease), y - self._bias).astype(np.float32)

    def _near(self, vectors):
        return self._np.exp(2 * (vectors @ self._x.T) - 2)

    def scores(self, vectors):
        np = self._np
        parts = [self._near(vectors[i:i + 4096]) @ self._w for i in range(0, len(vectors), 4096)]
        return np.concatenate(parts) + self._bias if parts else np.zeros((0, len(self.names)), np.float32)

    def decide(self, scores, margin: float | None = None) -> list[str | None]:
        np = self._np
        top = np.sort(scores, axis=1)
        sure = top[:, -1] - top[:, -2] >= (self.margin if margin is None else margin)
        return [self.names[i] if ok else None for i, ok in zip(scores.argmax(1), sure)]

    def __call__(self, vectors) -> list[str | None]:
        return self.decide(self.scores(vectors))


POLITE_MOODS = {"开心", "温柔", "期待"}
COURTESY = re.compile("您|收到|麻烦|请问|打扰")


def tidy(text: str) -> str:
    return clean_text(text).strip()


def in_context(rows, classifier: Classifier, scores) -> list[str | None]:
    """给每句话定话题。单看一句拿不准时，参考同一会话里前后五分钟内的另外几句。

    只在上下文足够明确、这句话本身也不像闲话时才采用，所以不会把“好的”算进某个话题。"""
    import numpy as np
    labels = classifier.decide(scores)
    idle = len(classifier.names) - 1
    chats: dict[str, list[int]] = defaultdict(list)
    for i, (m, *_rest) in enumerate(rows):
        chats[m.chat].append(i)
    out = list(labels)
    for line in chats.values():
        for at, i in enumerate(line):
            if labels[i] or len(rows[i][2]) < 5:
                continue
            near = [j for j in line[max(0, at - 4):at + 5]
                    if j != i and abs((rows[j][1] - rows[i][1]).total_seconds()) <= 300]
            votes = Counter(labels[j] for j in near if labels[j])
            if not votes:
                continue
            (name, n), = votes.most_common(1)
            k = classifier.names.index(name)
            # 前后都在聊同一件事，而且这句话离它不比最像的那类差太多
            if n / sum(votes.values()) >= .75 and scores[i, k] >= scores[i].max() - (.12 + .06 * min(n, 3)) \
                    and scores[i, idle] - np.delete(scores[i], idle).max() < .12:
                out[i] = name
    return out


def label_topics(rows) -> list[str | None]:
    """rows 为 (Msg, 时间)。返回每句话的话题，供测试使用。"""
    rows = [(m, t, tidy(m.text)) for m, t in rows]
    encoder = Encoder()
    topic_of = Classifier(encoder, TOPICS, IDLE)
    return in_context(rows, topic_of, topic_of.scores(encoder([r[2] for r in rows])))


def face_mood(text: str) -> str | None:
    """文字本身看不出心情时，看表情和笑声。"""
    found = Counter(FACE_OF[f] for pair in FACE.findall(text) if (f := pair[0] or pair[1]) in FACE_OF)
    if found:
        return found.most_common(1)[0][0]
    return "开心" if LAUGH.search(text) else None


def _marks(encoder: Encoder, vectors, topics: list[str | None], moods: list[str | None]) -> list[tuple[bool, str, bool]]:
    """每句话的标记：是不是在谈工作学习，偏向哪几极，有没有流露情绪。"""
    found = [""] * len(vectors)
    for (a, b), (left, right) in TRAITS.items():
        if a == "F":  # 实测会把聊技术当成讲道理，不用
            continue
        # 平淡的日常话两边都不算；但“几点、哪里”本身就是务实的说法，所以那一对不拿它当中性
        flat = [*FLAT, *IDLE] if b == "S" else [*FLAT, *IDLE, *CALM]
        for i, x in enumerate(Classifier(encoder, {a: left, b: right}, flat, .12)(vectors)):
            found[i] += x or ""
    return [(t in ("工作", "学习"), f, m is not None) for t, f, m in zip(topics, found, moods)]


def understand(rows, label: Callable[[str], str], progress: Callable[[float], None] = lambda _f: None,
               others: dict[str, list[str]] | None = None) -> dict | None:
    """rows 为 (Msg, 时间)，只传本人发出的文字；others 是每个私聊里对方发来的文字，
    只用来和我作对照：算 MBTI，以及和谁聊得开心。

    返回话题、心情的统计；marks 与 mood 是给后续计算用的，不写进报告。"""
    rows = [(m, t, tidy(m.text)) for m, t in rows]
    if sum(len(r[2]) >= 2 for r in rows) < 100:
        return None
    # 抽样时按整段对话取，保留上下文
    step = max(1, -(-len(rows) // MAX_TEXTS))
    if step > 1:
        rows = [r for i, r in enumerate(rows) if i // 24 % step == 0]
    heard = [t for lines in (others or {}).values() for t in map(tidy, lines) if len(t) >= 2]
    unique = {t: i for i, t in enumerate(dict.fromkeys([r[2] for r in rows if len(r[2]) >= 2] + heard))}
    encoder = Encoder()
    topic_of = Classifier(encoder, TOPICS, IDLE)
    lines = list(unique)
    vectors = encoder(lines, lambda f: progress(f * .5))
    felt = Feelings()(lines, Classifier(encoder, MOODS, CALM)(vectors), lambda f: progress(.5 + f * .5))
    spoken = [r for r in rows if r[2] in unique]
    at = [unique[r[2]] for r in spoken]
    scores = topic_of.scores(vectors)
    topics = in_context(spoken, topic_of, scores[at])
    moods = dict(zip(lines, felt))
    marks = dict(zip(unique, _marks(encoder, vectors, topic_of.decide(scores), list(moods.values())))) if others else {}

    def feel(text: str) -> str | None:
        """这句话的情绪。客套话里的“正面”不算数。"""
        mood = moods.get(tidy(text)) or face_mood(text)
        return None if mood in POLITE_MOODS and COURTESY.search(text) and not LAUGH.search(text) else mood

    topic_months = [Counter() for _ in range(12)]
    mood_months = [Counter() for _ in range(12)]
    mood_hours = [Counter() for _ in range(24)]
    friends: dict[str, Counter] = defaultdict(Counter)
    for (m, t, _text), topic in zip(spoken, topics):
        if topic:
            topic_months[t.month - 1][topic] += 1
            if not m.group:
                friends[m.chat][topic] += 1
    for m, t, _text in rows:
        mood = feel(m.text)
        if mood:
            mood_months[t.month - 1][mood] += 1
            mood_hours[t.hour][mood] += 1

    def bright(c: Counter, least: int) -> int | None:
        """明亮情绪（开心、温柔、期待）在有情绪的话里占多少。"""
        n = sum(v for k, v in c.items() if k)
        return round(sum(v for k, v in c.items() if k and WARMTH[k] > 0) / n * 100) if n >= least else None

    def ranking(c: Counter) -> list[list]:
        n = sum(c.values()) or 1
        return [[k, v, round(v / n * 100, 1)] for k, v in c.most_common()]
    all_topics, all_moods = sum(topic_months, Counter()), sum(mood_months, Counter())
    by_topic = []
    for chat, tc in sorted(friends.items(), key=lambda x: -sum(x[1].values())):
        if (n := sum(tc.values())) >= 15:
            k, v = tc.most_common(1)[0]
            by_topic.append({"name": label(chat), "topic": k, "share": round(v / n * 100)})
    return {
        "topics": {"rank": ranking(all_topics), "months": [dict(c) for c in topic_months], "friends": by_topic[:8]}
        if sum(all_topics.values()) >= 50 else None,
        "moods": {"rank": ranking(all_moods), "bright": bright(all_moods, 1),
                  "months": [bright(c, 15) for c in mood_months], "hours": [bright(c, 15) for c in mood_hours]}
        if sum(all_moods.values()) >= 50 else None,
        "marks": marks, "feel": feel,
    }
