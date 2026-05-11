import json
import os
import re
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

try:
    from .category_localization import localize_category_path, localize_category_summary
except Exception:
    localize_category_path = None  # type: ignore
    localize_category_summary = None  # type: ignore

# 【核心突破】优先使用 curl_cffi 伪装浏览器 TLS 指纹和 HTTP/2 协议。
# 若本机尚未安装 curl_cffi，则回退到 requests，方便先把本地服务跑起来。
try:
    from curl_cffi import requests  # type: ignore
except Exception:
    import requests as _stdlib_requests

    class _RequestsCompat:
        @staticmethod
        def Session(*args, **kwargs):
            proxies = kwargs.pop("proxies", None)
            verify = kwargs.pop("verify", None)
            kwargs.pop("impersonate", None)
            session = _stdlib_requests.Session()
            if proxies:
                session.proxies.update(proxies)
            if verify is not None:
                session.verify = verify
            return session

    requests = _RequestsCompat()  # type: ignore

# Excel export
try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
except Exception:
    Workbook = None


# =========================

CATEGORY_MAP = {
    120: "全部 / 聚合入口（非内容类目）", 119: "唱歌 / 跳舞", 118: "科技 / 数码",
    117: "健身 / 健康", 116: "知识 / 教育", 115: "汽车", 114: "社会 / 观点 / 纪实",
    113: "宠物 / 动物", 112: "体育 / 运动", 111: "美食", 110: "对口型 / 模仿表演",
    109: "穿搭 / 服饰", 108: "剧情 / 短剧 / 演绎", 107: "情感 / 恋爱 / 两性关系",
    106: "家庭 / 亲子", 105: "日常 / 生活记录", 104: "搞笑 / 幽默", 103: "游戏",
    102: "美妆 / 护肤", 101: "综艺 / 剧集 / 节目剪辑", 100: "动漫 / 二次元",
}

DIVERSIFICATION_MAP = {
    120: "全部 / 聚合入口（非内容类目）", 119: "唱歌 / 跳舞", 118: "科技 / 数码",
    117: "健身 / 健康", 116: "知识 / 教育", 115: "汽车", 114: "社会 / 观点 / 纪实",
    113: "宠物 / 动物", 112: "体育 / 运动",
    111: "美食", 110: "对口型 / 模仿表演", 109: "穿搭 / 服饰", 108: "剧情 / 短剧 / 演绎",
    107: "情感 / 恋爱 / 两性关系", 106: "家庭 / 亲子", 105: "日常 / 生活记录", 104: "搞笑 / 幽默",
    103: "游戏", 102: "美妆 / 护肤", 101: "综艺 / 剧集 / 节目剪辑", 100: "动漫 / 二次元",
    10000: "剧情搞笑（剧本式喜剧表演）", 10001: "路人整蛊 / 恶作剧", 10002: "搞笑翻车 / 失败瞬间",
    10003: "搞笑内容（泛搞笑）", 10004: "剧情短剧 / 情景剧", 10005: "跳舞", 10006: "魔术",
    10008: "专业特效 / 高级视觉效果", 10009: "唱歌 / 乐器演奏", 10011: "才艺（未细分）",
    10012: "恋爱 / 情感", 10013: "励志 / 激励", 10014: "日记 / Vlog", 10015: "校园生活",
    10017: "婴儿 / 宝宝", 10018: "家庭", 10019: "宠物", 10020: "农场动物", 10021: "动物（泛）",
    10022: "环保", 10024: "社会新闻", 10025: "美发", 10026: "美妆", 10027: "美容护理（泛）",
    10028: "美甲", 10029: "穿搭", 10032: "美妆穿搭（泛）", 10033: "DIY / 手工", 10034: "生活技巧",
    10035: "平面设计 / 视觉艺术", 10036: "艺术创作", 10037: "解压 / 舒适视频", 10039: "食物展示",
    10040: "烹饪 / 做饭", 10041: "吃播 / 试吃", 10042: "饮品", 10043: "旅行", 10044: "家居 / 园艺",
    10045: "影视作品", 10046: "音乐", 10047: "戏剧 / 舞台", 10049: "娱乐新闻", 10050: "玩具 / 收藏",
    10051: "角色扮演", 10052: "漫画 / 动画 / 二次元", 10056: "电子游戏", 10057: "非电子游戏",
    10058: "极限运动", 10059: "传统体育", 10060: "体育新闻", 10061: "健身", 10062: "汽车 / 卡车 / 摩托",
    10063: "汽车（泛）", 10064: "钓鱼 / 狩猎 / 露营 / 风景 / 植物",
    10067: "科技产品 / 资讯", 10068: "学校教育", 10070: "工作 / 职业", 10071: "对口型",
    10073: "自拍", 10080: "手指舞 / 基础舞蹈", 10081: "街头采访 / 社会实验", 10082: "摄影",
    10085: "美食探店 / 推荐", 10086: "娱乐 / 休闲设施", 10087: "社会议题", 10088: "明星剪辑 / 综艺",
    10089: "灵异 / 恐怖", 10091: "职业 / 个人成长", 10092: "人文", 10093: "商业 / 金融",
    10094: "科学", 10095: "软件 / 应用", 10096: "健康 / 养生",
}

# 全局配置区
# =========================

# 你的 v2ray/xray 本地代理端口配置
# 这里恢复成和你原程序一致的默认值：如果你没有额外设置环境变量，
# 就默认走本机 127.0.0.1:10808。
PROXIES = {
    "http": "http://127.0.0.1:10808",
    "https": "http://127.0.0.1:10808",
}

# 你的全局真实 Cookie（可留空，优先读取环境变量 / .env / cookie.txt）
USER_COOKIE = 'tiktok_webapp_theme_source=auto; delay_guest_mode_vid=5; ttwid=1%7C6OEN_lQLX1ncq6-YfpGOiUJ5kxRhBacsWIh4NJMKEFc%7C1769591357%7C6eed73b1e2a66528b468bea7d5691608dd29399d657ecd96b729324f8eb2eaa0; tt_chain_token=UYIaOtHfEp6Fod7Q8TsPCQ==; d_ticket=a475002bcb1b37570b7f77fdf8b5ac3685a33; sid_guard=7f62e6a44ee57f3e59990d2e9bfeee92%7C1769603593%7C15552000%7CMon%2C+27-Jul-2026+12%3A33%3A13+GMT; uid_tt=4b45e33a084ff3f3cef98b7ec251499881084c7c337fb341bf992addce7860e9; uid_tt_ss=4b45e33a084ff3f3cef98b7ec251499881084c7c337fb341bf992addce7860e9; sid_tt=7f62e6a44ee57f3e59990d2e9bfeee92; sessionid=7f62e6a44ee57f3e59990d2e9bfeee92; sessionid_ss=7f62e6a44ee57f3e59990d2e9bfeee92; tt_session_tlb_tag=sttt%7C2%7Cf2LmpE7lfz5ZmQ0um_7ukv________-35C9GN7WpdnDWDK-f4pcCEL9apiLBpuFj4Sryl4TBwT4%3D; sid_ucp_v1=1.0.1-KDQ0N2JhZmE3Mjk5ZTQ1ZWRkM2RiMjRlYzc0Y2FmODYxNDU1ZDIxZDYKIgiriMKE_LD592YQiYToywYYswsgDDDvy7-3BjgEQOoHSAQQBBoHdXNlYXN0OCIgN2Y2MmU2YTQ0ZWU1N2YzZTU5OTkwZDJlOWJmZWVlOTIyTgoghchoGnTMigbVJAgVI9Uslk5mO63USoj79zndEkd6YOgSICdqtmKbaxUhaVg27Qf9I-YTh8upp3mDMJWG0ZIDOpNwGAEiBnRpa3Rvaw; ssid_ucp_v1=1.0.1-KDQ0N2JhZmE3Mjk5ZTQ1ZWRkM2RiMjRlYzc0Y2FmODYxNDU1ZDIxZDYKIgiriMKE_LD592YQiYToywYYswsgDDDvy7-3BjgEQOoHSAQQBBoHdXNlYXN0OCIgN2Y2MmU2YTQ0ZWU1N2YzZTU5OTkwZDJlOWJmZWVlOTIyTgoghchoGnTMigbVJAgVI9Uslk5mO63USoj79zndEkd6YOgSICdqtmKbaxUhaVg27Qf9I-YTh8upp3mDMJWG0ZIDOpNwGAEiBnRpa3Rvaw; store-idc=useast5; store-country-code=us; store-country-code-src=uid; tt-target-idc=useast5; tt-target-idc-sign=EzeifyR2Vx4KmQ3qFfZw4XV7MuGEqLeRXsa8TdDuduL_QRVlGJiLirNW2xvXXursKoST56mnEtwXEQqLOr_fTEs08zqkirXLXWqr2k9zhvgCZF_13vwlzWAJ3kopobXdJfiMteSGcZZ676REa0BStltTMg1LyhyhkOTDC0S_A3S-aI4gA-BRej7Q5VzIVsGpITtLYNA7BZe2ooT9F6Ni8GLeg3dcQNWgDY3eNIJ7XWaw3v5-yFmUdXB_9A323QNrsAGhp4MbLp7TXCIaQfC66k1tlvji3Gl-Qn1bWYHmvAB4RR_yphA8mJBVyqeQD3jeS4pNcdXfzm8HJ2GncYWHK5VTZvTOZnc3-llJLqaIIaJb5uXjtxEn3wHHl67eECfw4Mo14JPeO1QDGM-9XSQflsl8dcvnw9Wm2vTpptSzzuspiqbS4qIcGbdccDVwemInqZtcJGmKdmkHBi3MqcZzAPBqhXfVM_3wJPRLW6-k3QwXjARqdvim9lC0VWgz3ObQ; last_login_method=handle; tt_ticket_guard_client_web_domain=2; _tt_enable_cookie=1; _ga=GA1.1.357427991.1770275302; _fbp=fb.1.1770275302868.1859299899; _gtmeec=e30%3D; _fbp=fb.1.1770275302868.1859299899; sid_guard_tiktokseller=e10863fedbfc1de211bc9d677f1f1c79%7C1770275393%7C259196%7CSun%2C+08-Feb-2026+07%3A09%3A49+GMT; tt_ticket_guard_client_data=eyJ0dC10aWNrZXQtZ3VhcmQtdmVyc2lvbiI6MiwidHQtdGlja2V0LWd1YXJkLWl0ZXJhdGlvbi12ZXJzaW9uIjoxLCJ0dC10aWNrZXQtZ3VhcmQtc2NlbmUiOiJ0dF9zZWxsZXIiLCJ0dC10aWNrZXQtZ3VhcmQtb3JpZ2luLWNyeXB0Ijoie1wiZWNfcHJpdmF0ZUtleVwiOlwiLS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0tXFxyXFxuTUlHSEFnRUFNQk1HQnlxR1NNNDlBZ0VHQ0NxR1NNNDlBd0VIQkcwd2F3SUJBUVFnN21FaUg0bzk5Z0IzZVZUNVxcclxcbjRJM3QyRUNkdG5wSzdabTFZdGhrZndUVDIxdWhSQU5DQUFRaTBscGV5VG1WY1dZeWhRYjlNOC9yS2JxK0c5aFdcXHJcXG53Rm1HZmttRGlBMS8zR2hRZldWbW05TGlpbFp0TEl6N0h4Y0liRE1FajE2ZHNzN0pkaEl2UzFXb1xcclxcbi0tLS0tRU5EIFBSSVZBVEUgS0VZLS0tLS1cXHJcXG5cIixcImVjX3B1YmxpY0tleVwiOlwiLS0tLS1CRUdJTiBQVUJMSUMgS0VZLS0tLS1cXHJcXG5NRmt3RXdZSEtvWkl6ajBDQVFZSUtvWkl6ajBEQVFjRFFnQUVJdEphWHNrNWxYRm1Nb1VHL1RQUDZ5bTZ2aHZZXFxyXFxuVnNCWmhuNUpnNGdOZjl4b1VIMWxacHZTNG9wV2JTeU0reDhYQ0d3ekJJOWVuYkxPeVhZU0wwdFZxQT09XFxyXFxuLS0tLS1FTkQgUFVCTElDIEtFWS0tLS0tXFxyXFxuXCIsXCJlY19jc3JcIjpcIlwifSIsInR0LXRpY2tldC1ndWFyZC1wdWJsaWMta2V5IjoiQkNMU1dsN0pPWlZ4WmpLRkJ2MHp6K3NwdXI0YjJGYkFXWVorU1lPSURYL2NhRkI5WldhYjB1S0tWbTBzalBzZkZ3aHNNd1NQWHAyeXpzbDJFaTlMVmFnPSIsInR0LXRpY2tldC1ndWFyZC13ZWItdmVyc2lvbiI6MX0%3D; _ga_BZBQ2QHQSP=GS2.1.s1770275302$o1$g1$t1770275635$j56$l0$h2052795537; ttcsid_CMSS13RC77U1PJEFQUB0=1770275302406::hlMzyc5RFKWIHU8rPOkb.1.1770275654386.1; ttcsid=1770275302407::hJmHAIlToZMdGD1NgrGX.1.1770275654386.0::1.332020.161594::355112.35.1626.394::352714.8.0; _ttp=39F1h0jHYAsnPTzJyMt0qLFDK6H; living_user_id=955651339391; d_ticket_ads=9c001f10f55465d79f0755436093c39f85a33; sid_guard_ads=7a83f669bf3af2a97e90d2b1dbd716e7%7C1773031196%7C259199%7CThu%2C+12-Mar-2026+04%3A39%3A55+GMT; cookie-consent={%22optional%22:true%2C%22ga%22:true%2C%22af%22:true%2C%22fbp%22:true%2C%22lip%22:true%2C%22bing%22:true%2C%22ttads%22:true%2C%22reddit%22:true%2C%22hubspot%22:true%2C%22version%22:%22v10%22}; tt_csrf_token=RQgahhOL-Ys-DhLl6N3tF_0D_E1VCTXI_Q9Y; passport_fe_beating_status=true; s_v_web_id=verify_mnjx3wgg_0h32AG8v_Mvws_4t68_B1Cv_9OinnV7F6FuY; perf_feed_cache={%22expireTimestamp%22:1775462400000%2C%22itemIds%22:[%227616959884885560590%22]}; passport_csrf_token=88977f6871f18618972aa5d88ccc63d5; passport_csrf_token_default=88977f6871f18618972aa5d88ccc63d5; odin_tt=33fde70ea3d9cc4a1d58a605d3454b74c2a59478ac7b36e4af19178d5248d7afda7484912c7e36e78cf884cf4a9185e8bd03238c69eca8759ab40f69006367c37ff6c7effda40990b2d26cf1730eb99e; tiktok_webapp_theme=light; ttwid=1%7C6OEN_lQLX1ncq6-YfpGOiUJ5kxRhBacsWIh4NJMKEFc%7C1775364774%7C9e6c7e4b2e98a9ee5aeaad555a5e06c7a4bfbc503b6127fadada5a8ed04cd39d; store-country-sign=MEIEDIHuHqt0sKMHaVyLhAQgJBGIqbYhsC6cC_owmbhasPUXMtYi1vzAXKWBDIGY0ukEECdCXWCWkRTjoZM7DkXPgMQ; msToken=r9VmPxDh1h-ZPvT4MsN3VhFutx5WK4s93hzIl4ki5G_jRqiStvW1TVGny94aOGtFj8nEfkMwWF1c5Xf8FZgQ8XqP78kMsN7HWbJ8ZN9RKGUWzCEQl7ZXc0PkIaDmZ8ALbkjwT_03fqgYQOLgTtHKDClbGsA=; msToken=hebAIzW_DCw5dLJNYbaSiaZty_AFyuQDXy5eyMxRrWIyvlPbw5VyJGmc6XrCa4LGQR_NCpAlU_ZEzP4RjAt9DIUMp0qn1JWtsdtGdP2N2-l9Prptbql1QyCS1APgivXKmwdaVrtXpIEu39sxEc_DtLJbMw=='

# 保持与抓包一致的 User-Agent
TARGET_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0"
BASE_DIR = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
ROOT_DIR = BASE_DIR.parent

DEFAULT_ACCEPT_LANGUAGE = os.getenv("TIKTOK_ACCEPT_LANGUAGE", "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7,es-MX;q=0.6,es;q=0.5")
DEFAULT_WEB_LANGUAGE = os.getenv("TIKTOK_WEB_LANGUAGE", "en")
DEFAULT_BROWSER_LANGUAGE = os.getenv("TIKTOK_BROWSER_LANGUAGE", "en-US")
DEFAULT_LANGUAGE = os.getenv("TIKTOK_LANGUAGE", "zh-Hans")
DEFAULT_REGION = os.getenv("TIKTOK_REGION", "").strip().upper()
DEFAULT_PRIORITY_REGION = os.getenv("TIKTOK_PRIORITY_REGION", "").strip().upper()
DEFAULT_TZ_NAME = os.getenv("TIKTOK_TZ_NAME", "America/Mexico_City")
CATEGORY_TRANSLATION_CACHE_FILE = BASE_DIR / "category_translation_cache.json"
CATEGORY_TRANSLATION_RECORD_FILE = BASE_DIR / "category_translation_records.jsonl"
ARGOS_RUNTIME_DIR = BASE_DIR / ".argos_runtime"
TRANSLATION_CACHE: Optional[Dict[str, str]] = None
TRANSLATION_CACHE_DIRTY = False
TRANSLATION_RECORD_KEYS: Optional[set[str]] = None
ARGOS_TRANSLATOR_BUNDLE: Optional[Dict[str, Any]] = None
ARGOS_TRANSLATOR_INIT_ATTEMPTED = False
ARGOS_TRANSLATOR_ERROR = ""

CATEGORY_TRANSLATIONS = {
    "Womenswear & Underwear": "女装与内衣",
    "Menswear & Underwear": "男装与内衣",
    "Kids' Fashion": "童装",
    "Girls' Clothes": "女童服装",
    "Boys' Clothes": "男童服装",
    "Women's Underwear": "女士内衣",
    "Men's Underwear & Socks": "男士内衣与袜子",
    "Men's Tanks & Undershirts": "男士背心与打底衫",
    "Bras": "文胸",
    "Underwear Sets": "内衣套装",
    "Sports & Outdoor": "运动与户外",
    "Swimwear, Surfwear & Wetsuits": "泳装、冲浪服与潜水服",
    "Bikinis": "比基尼",
    "Women's Suits & Sets": "女士套装",
    "Women's Clothing Sets": "女士服装套装",
    "Women's Tops": "女士上装",
    "Women's Dresses": "女士连衣裙",
    "Women's Bottoms": "女士下装",
    "Women's Shoes": "女士鞋靴",
    "Women's Sleepwear & Loungewear": "女士睡衣与家居服",
    "Men's Clothing": "男装",
    "Men's Clothing Sets": "男士服装套装",
    "Men's Suits & Sets": "男士套装",
    "Men's Tops": "男士上装",
    "Men's Bottoms": "男士下装",
    "Men's Shoes": "男士鞋靴",
    "Pajamas & Loungewear": "睡衣与家居服",
    "Sandals & Flip Flops": "凉鞋与人字拖",
    "Sports Tops": "运动上装",
    "Suits & Sets": "套装",
    "Beauty & Personal Care": "美妆个护",
    "Home Supplies": "家居日用",
}

TOKEN_TRANSLATIONS = {
    "Womenswear": "女装",
    "Menswear": "男装",
    "Kids'": "儿童",
    "Girls'": "女童",
    "Boys'": "男童",
    "Women's": "女士",
    "Men's": "男士",
    "Underwear": "内衣",
    "Socks": "袜子",
    "Tanks": "背心",
    "Undershirts": "打底衫",
    "T-shirts": "短袖上衣",
    "Sleepwear": "睡衣",
    "Loungewear": "家居服",
    "Pajamas": "睡衣",
    "Sandals": "凉鞋",
    "Flip Flops": "人字拖",
    "Sneakers": "运动鞋",
    "Boots": "靴子",
    "Slippers": "拖鞋",
    "Flats": "平底鞋",
    "Heels": "高跟鞋",
    "Bras": "文胸",
    "Sports": "运动",
    "Outdoor": "户外",
    "Swimwear": "泳装",
    "Surfwear": "冲浪服",
    "Wetsuits": "潜水服",
    "Bikinis": "比基尼",
    "Suits": "套装",
    "Sets": "套装",
    "Clothing": "服装",
    "Tops": "上装",
    "Dresses": "连衣裙",
    "Bottoms": "下装",
    "Shoes": "鞋靴",
    "Beauty": "美妆",
    "Personal Care": "个护",
    "Home Supplies": "家居日用",
    "&": "与",
}


# =========================
# 基础清洗和解析工具
# =========================
def clean_input(s: str) -> str:
    s = (s or "").strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    return s

def normalize_handle(s: str) -> str:
    s = clean_input(s)
    if not s:
        return ""
    s = s.rstrip("/")
    m = re.search(r"tiktok\.com/@([^/?#]+)", s, flags=re.IGNORECASE)
    if m:
        s = m.group(1)
    elif s.startswith("@"):
        s = s[1:]

    s = s.strip()
    if not s:
        return ""

    # TikTok handle 只接受常见安全字符，避免把 \、/、Windows 路径等误识别成账号。
    if not re.fullmatch(r"[A-Za-z0-9._-]+", s):
        return ""
    return s

def parse_handles_text(text: str) -> List[str]:
    raw_parts = re.split(r"[\n\r,;\t ]+", text or "")
    handles: List[str] = []
    seen = set()
    for part in raw_parts:
        handle = normalize_handle(part)
        if handle and handle not in seen:
            seen.add(handle)
            handles.append(handle)
    return handles

def load_handles_interactive() -> List[str]:
    print("\n请输入多个账号 (直接粘贴 handle 或主页链接)，输入完成后直接回车两次结束：")
    lines: List[str] = []
    while True:
        line = input()
        if not line.strip():
            break
        lines.append(line)
    return parse_handles_text("\n".join(lines))


def ask_int(prompt: str, default: int, min_value: int, max_value: int) -> int:
    raw = clean_input(input(f"{prompt} [默认{default}]："))
    if not raw:
        return default
    try:
        value = int(raw)
    except Exception:
        return default
    return max(min_value, min(max_value, value))


def try_json_load(s: Any) -> Optional[Any]:
    if not isinstance(s, str):
        return None
    t = s.strip()
    if not t:
        return None
    if not ((t.startswith("{") and t.endswith("}")) or (t.startswith("[") and t.endswith("]"))):
        return None
    try:
        return json.loads(t)
    except Exception:
        pass
    return None

def ts_to_str(v: Any) -> str:
    try:
        if v in (None, ""):
            return "未知时间"
        return datetime.fromtimestamp(int(v)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(v)

def safe_int(v: Any) -> Any:
    try:
        if v in (None, ""):
            return ""
        return int(v)
    except Exception:
        return v


def safe_metric_int(v: Any) -> int:
    """数值型视频指标统一转 int；空值/异常统一返回 0。"""
    try:
        if v in (None, ""):
            return 0
        return int(v)
    except Exception:
        try:
            return int(float(v))
        except Exception:
            return 0


def get_first_existing(d: Any, *keys: str) -> Any:
    if not isinstance(d, dict):
        return None
    for key in keys:
        if key in d and d.get(key) is not None:
            return d.get(key)
    return None


def safe_metric_float(v: Any, digits: int = 2) -> float:
    try:
        if v in (None, ""):
            return 0.0
        return round(float(v), digits)
    except Exception:
        return 0.0


def bool_to_zh_yes_no(v: Any) -> str:
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, (int, float)):
        return "是" if int(v) != 0 else "否"
    s = str(v).strip().lower()
    if s in {"true", "1", "yes", "y", "on"}:
        return "是"
    if s in {"false", "0", "no", "n", "off", "", "none", "null"}:
        return "否"
    return "是" if s else "否"


def map_category_name(value: Any, mapping: dict[int, str]) -> str:
    try:
        key = int(str(value).strip())
    except Exception:
        return ""
    return mapping.get(key, str(key))


def make_safe_filename(stem: Any, fallback: str = "output") -> str:
    s = "" if stem is None else str(stem).strip()
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', s)
    s = s.strip('. ')
    return s or fallback


def estimate_register_time_from_uid(uid: Any) -> str:
    try:
        uid_int = int(str(uid).strip())
    except Exception:
        return ""

    now_ts = datetime.now(timezone.utc).timestamp()
    min_ts = datetime(2016, 1, 1, tzinfo=timezone.utc).timestamp()
    max_ts = now_ts + 86400

    try:
        ts_ms = uid_int >> 22
        ts = ts_ms / 1000
        if min_ts <= ts <= max_ts:
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass

    try:
        ts = uid_int >> 32
        if min_ts <= ts <= max_ts:
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass

    return ""


def normalize_category_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").replace("＆", "&")).strip(" /")


def _load_translation_cache() -> Dict[str, str]:
    global TRANSLATION_CACHE
    if TRANSLATION_CACHE is not None:
        return TRANSLATION_CACHE
    data: Dict[str, str] = {}
    try:
        if CATEGORY_TRANSLATION_CACHE_FILE.exists():
            raw = json.loads(CATEGORY_TRANSLATION_CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = {normalize_category_name(str(k)): str(v).strip() for k, v in raw.items() if str(v).strip()}
    except Exception:
        data = {}
    TRANSLATION_CACHE = data
    return TRANSLATION_CACHE


def _load_translation_record_keys() -> set[str]:
    global TRANSLATION_RECORD_KEYS
    if TRANSLATION_RECORD_KEYS is not None:
        return TRANSLATION_RECORD_KEYS
    keys: set[str] = set()
    try:
        if CATEGORY_TRANSLATION_RECORD_FILE.exists():
            for line in CATEGORY_TRANSLATION_RECORD_FILE.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                original = normalize_category_name(str(record.get("原文", "")))
                translated = _cleanup_translated_category_name(str(record.get("译文", "")))
                if original and translated:
                    keys.add(f"{original}\t{translated}")
    except Exception:
        keys = set()
    TRANSLATION_RECORD_KEYS = keys
    return TRANSLATION_RECORD_KEYS


def _record_translation_success(original: str, translated: str, source: str) -> None:
    original = normalize_category_name(original)
    translated = _cleanup_translated_category_name(translated)
    if not original or not translated or _contains_english(translated):
        return

    record_key = f"{original}\t{translated}"
    keys = _load_translation_record_keys()
    if record_key in keys:
        return

    try:
        payload = {
            "时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "原文": original,
            "译文": translated,
            "来源": source,
        }
        with CATEGORY_TRANSLATION_RECORD_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        keys.add(record_key)
    except Exception:
        pass


def _remember_translation(original: str, translated: str, source: str) -> str:
    global TRANSLATION_CACHE_DIRTY

    original = normalize_category_name(original)
    translated = _cleanup_translated_category_name(translated)
    if not original or not translated or _contains_english(translated):
        return translated

    cache = _load_translation_cache()
    if cache.get(original) != translated:
        cache[original] = translated
        TRANSLATION_CACHE_DIRTY = True
    _record_translation_success(original, translated, source)
    return translated


def _save_translation_cache_if_needed() -> None:
    global TRANSLATION_CACHE_DIRTY
    if not TRANSLATION_CACHE_DIRTY:
        return
    try:
        CATEGORY_TRANSLATION_CACHE_FILE.write_text(
            json.dumps(dict(sorted(_load_translation_cache().items())), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        TRANSLATION_CACHE_DIRTY = False
    except Exception:
        pass


def _contains_english(text: str) -> bool:
    return bool(re.search(r"[A-Za-z]", text or ""))


def _cleanup_translated_category_name(name: str) -> str:
    name = re.sub(r"\s+/\s+", "/", name or "")
    name = re.sub(r"\s*&\s*", "与", name)
    name = re.sub(r"\s*与\s*", "与", name)
    name = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", name)
    return re.sub(r"\s+", " ", name).strip(" /")


def _fallback_phrase_translate(name: str) -> str:
    translated = name
    for en, zh in sorted(CATEGORY_TRANSLATIONS.items(), key=lambda x: len(x[0]), reverse=True):
        translated = re.sub(rf"(?<!\w){re.escape(en)}(?!\w)", zh, translated, flags=re.IGNORECASE)
    for en, zh in sorted(TOKEN_TRANSLATIONS.items(), key=lambda x: len(x[0]), reverse=True):
        translated = re.sub(rf"(?<!\w){re.escape(en)}(?!\w)", zh, translated, flags=re.IGNORECASE)
    return _cleanup_translated_category_name(translated)


def _translate_category_segment(segment: str) -> str:
    segment = normalize_category_name(segment)
    if not segment:
        return ""
    if segment in CATEGORY_TRANSLATIONS:
        return CATEGORY_TRANSLATIONS[segment]
    return _fallback_phrase_translate(segment)


def _translate_category_path(name: str) -> str:
    parts = [part.strip() for part in normalize_category_name(name).split("/") if part.strip()]
    if len(parts) <= 1:
        return _translate_category_segment(name)
    translated_parts = [_translate_category_segment(part) for part in parts]
    return _cleanup_translated_category_name("/".join(translated_parts))


def _ensure_argos_runtime() -> Path:
    runtime_dir = ARGOS_RUNTIME_DIR.resolve()
    config_home = runtime_dir / "config"
    data_home = runtime_dir / "data"
    cache_home = runtime_dir / "cache"
    for path in (config_home, data_home, cache_home):
        path.mkdir(parents=True, exist_ok=True)

    runtime_packages_dir = data_home / "argos-translate" / "packages"
    runtime_packages_dir.mkdir(parents=True, exist_ok=True)

    default_packages_dir = Path.home() / ".local" / "share" / "argos-translate" / "packages"
    package_dir = runtime_packages_dir

    env_package_dir = clean_input(os.getenv("ARGOS_PACKAGES_DIR", ""))
    if env_package_dir:
        package_dir = Path(env_package_dir)
    elif any(runtime_packages_dir.glob("translate-en_zh*")):
        package_dir = runtime_packages_dir
    elif default_packages_dir.exists() and any(default_packages_dir.glob("translate-en_zh*")):
        package_dir = default_packages_dir

    package_dir.mkdir(parents=True, exist_ok=True)

    os.environ["XDG_CONFIG_HOME"] = str(config_home)
    os.environ["XDG_DATA_HOME"] = str(data_home)
    os.environ["XDG_CACHE_HOME"] = str(cache_home)
    os.environ["ARGOS_PACKAGES_DIR"] = str(package_dir)
    os.environ.setdefault("ARGOS_DEVICE_TYPE", "cpu")
    return package_dir


def _bootstrap_argos_model(argos_package_module: Any) -> None:
    installed = [pkg for pkg in argos_package_module.get_installed_packages() if pkg.from_code == "en" and pkg.to_code == "zh"]
    if installed:
        return
    argos_package_module.update_package_index()
    available = argos_package_module.get_available_packages()
    match = next((pkg for pkg in available if pkg.from_code == "en" and pkg.to_code == "zh"), None)
    if match is None:
        raise RuntimeError("未找到英译中离线模型")
    download_path = match.download()
    argos_package_module.install_from_path(download_path)


def _load_argos_translator() -> Optional[Dict[str, Any]]:
    global ARGOS_TRANSLATOR_BUNDLE, ARGOS_TRANSLATOR_INIT_ATTEMPTED, ARGOS_TRANSLATOR_ERROR

    if ARGOS_TRANSLATOR_BUNDLE is not None:
        return ARGOS_TRANSLATOR_BUNDLE
    if ARGOS_TRANSLATOR_INIT_ATTEMPTED:
        return None

    ARGOS_TRANSLATOR_INIT_ATTEMPTED = True
    try:
        _ensure_argos_runtime()

        import ctranslate2  # type: ignore
        from argostranslate import package as argos_package  # type: ignore
        from argostranslate import settings as argos_settings  # type: ignore

        installed = [pkg for pkg in argos_package.get_installed_packages() if pkg.from_code == "en" and pkg.to_code == "zh"]
        if not installed:
            _bootstrap_argos_model(argos_package)
            installed = [pkg for pkg in argos_package.get_installed_packages() if pkg.from_code == "en" and pkg.to_code == "zh"]
        if not installed:
            raise RuntimeError("未安装英译中离线模型")

        pkg = sorted(installed, key=lambda x: str(x.package_version), reverse=True)[0]
        translator = ctranslate2.Translator(
            str(pkg.package_path / "model"),
            device=argos_settings.device,
            inter_threads=argos_settings.inter_threads,
            intra_threads=argos_settings.intra_threads,
            compute_type=argos_settings.compute_type,
        )
        ARGOS_TRANSLATOR_BUNDLE = {
            "package": pkg,
            "translator": translator,
            "settings": argos_settings,
        }
        return ARGOS_TRANSLATOR_BUNDLE
    except Exception as e:
        ARGOS_TRANSLATOR_ERROR = f"{type(e).__name__}: {e}"
        return None


def _translate_with_offline_model(text: str) -> str:
    global ARGOS_TRANSLATOR_ERROR

    text = normalize_category_name(text)
    if not text or not _contains_english(text):
        return text

    bundle = _load_argos_translator()
    if bundle is None:
        return ""

    pkg = bundle["package"]
    translator = bundle["translator"]
    settings = bundle["settings"]

    try:
        tokenized = [pkg.tokenizer.encode(text)]
        target_prefix = [[pkg.target_prefix]] if getattr(pkg, "target_prefix", "") else None
        translated_batches = translator.translate_batch(
            tokenized,
            target_prefix=target_prefix,
            replace_unknowns=True,
            max_batch_size=1,
            batch_type="tokens",
            beam_size=max(4, settings.beam_size),
            num_hypotheses=1,
            length_penalty=0.2,
            return_scores=False,
        )
        translated_tokens = translated_batches[0].hypotheses[0]
        value = pkg.tokenizer.decode(translated_tokens)
        if getattr(pkg, "target_prefix", "") and value.startswith(pkg.target_prefix):
            value = value[len(pkg.target_prefix):]
        return _cleanup_translated_category_name(value.lstrip())
    except Exception as e:
        ARGOS_TRANSLATOR_ERROR = f"{type(e).__name__}: {e}"
        return ""


def _translate_category_path_with_offline_model(name: str) -> str:
    parts = [part.strip() for part in normalize_category_name(name).split("/") if part.strip()]
    if not parts:
        return ""

    translated_parts: List[str] = []
    for part in parts:
        translated_part = _translate_category_segment(part)
        if _contains_english(translated_part):
            offline_translated = _translate_with_offline_model(part)
            if offline_translated and not _contains_english(offline_translated):
                translated_part = offline_translated
            else:
                offline_translated = _translate_with_offline_model(translated_part)
                if offline_translated and not _contains_english(offline_translated):
                    translated_part = offline_translated
        translated_parts.append(translated_part)
    return _cleanup_translated_category_name("/".join(translated_parts))


def _auto_translate_category_online(name: str) -> str:
    if clean_input(os.getenv("ENABLE_ONLINE_CATEGORY_TRANSLATION", "")) not in {"1", "true", "yes", "y"}:
        return ""
    try:
        from deep_translator import GoogleTranslator  # type: ignore

        translated = GoogleTranslator(source="en", target="zh-CN").translate(name)
        translated = _cleanup_translated_category_name(translated or "")
        if translated:
            return translated
    except Exception:
        pass
    return ""


def translate_category_name(name: str) -> str:
    name = normalize_category_name(name)
    if not name:
        return ""

    if name in CATEGORY_TRANSLATIONS:
        return CATEGORY_TRANSLATIONS[name]

    cache = _load_translation_cache()
    cached = cache.get(name, "").strip()
    if cached and not _contains_english(cached):
        return cached

    local_translated = _translate_category_path(name)
    if local_translated and not _contains_english(local_translated):
        return _remember_translation(name, local_translated, "内置规则")

    offline_translated = _translate_category_path_with_offline_model(name)
    if offline_translated and not _contains_english(offline_translated):
        return _remember_translation(name, offline_translated, "离线翻译器")

    online_translated = _auto_translate_category_online(name)
    if online_translated:
        return _remember_translation(name, online_translated, "在线翻译兜底")

    return local_translated or name


# =========================
# 提取和解析
# =========================
def extract_embedded_json_candidates(html: str) -> Iterable[str]:
    for m in re.finditer(r'<script[^>]*\bid=["\'](SIGI_STATE|__UNIVERSAL_DATA_FOR_REHYDRATION__)["\'][^>]*>(.*?)</script>', html, flags=re.DOTALL | re.IGNORECASE):
        content = (m.group(2) or "").strip()
        if content:
            yield content

def find_author_info_in_page(parsed: Any) -> Optional[Dict[str, Any]]:
    if isinstance(parsed, dict):
        scope = parsed.get("__DEFAULT_SCOPE__")
        if isinstance(scope, dict):
            candidate = scope.get("webapp.user-detail")
            if isinstance(candidate, dict):
                user_info = candidate.get("userInfo")
                if isinstance(user_info, dict):
                    user = user_info.get("user") or {}
                    stats = user_info.get("stats") or user_info.get("statsV2") or {}
                    if isinstance(user, dict):
                        return {"user": user, "stats": stats}
        for v in parsed.values():
            found = find_author_info_in_page(v)
            if found:
                return found
    elif isinstance(parsed, list):
        for v in parsed:
            found = find_author_info_in_page(v)
            if found:
                return found
    return None

def parse_author_info_from_html(html: str) -> Dict[str, Any]:
    for cand in extract_embedded_json_candidates(html):
        parsed = try_json_load(cand)
        if parsed is None:
            continue
        found = find_author_info_in_page(parsed)
        if found:
            return found
    # fallback regex: 某些地区/语言版本页面可能不包含 SIGI_STATE/__UNIVERSAL_DATA_FOR_REHYDRATION__，
    # 但 HTML 中仍会出现 secUid 等字段。此处兜底提取最关键的 user/stats，避免“抓不到”。
    m_sec = re.search(r'"secUid"\s*:\s*"([^"]+)"', html)
    if m_sec:
        user: Dict[str, Any] = {"secUid": m_sec.group(1)}
        m_unique = re.search(r'"uniqueId"\s*:\s*"([^"]+)"', html)
        if m_unique:
            user["uniqueId"] = m_unique.group(1)
        m_uid = re.search(r'"id"\s*:\s*"([0-9]{5,})"', html)
        if m_uid:
            user["id"] = m_uid.group(1)
        stats: Dict[str, Any] = {}
        for key in ("followerCount", "videoCount"):
            m_num = re.search(rf'"{key}"\s*:\s*(\d+)', html)
            if m_num:
                try:
                    stats[key] = int(m_num.group(1))
                except Exception:
                    pass
        return {"user": user, "stats": stats}

    return {"user": {}, "stats": {}}


def _normalize_categories(categories: Any) -> List[dict]:
    if not isinstance(categories, list):
        return []
    out: List[dict] = []
    for c in categories:
        if isinstance(c, dict) and c.get("category_name"):
            out.append(c)
    out.sort(key=lambda x: int(x.get("level") or 0))
    return out


def _localize_category_value(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if callable(localize_category_path):
        try:
            localized = localize_category_path(raw)
            if localized:
                return localized
        except Exception:
            pass
    return translate_category_name(raw)


def _localize_category_summary_value(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if callable(localize_category_summary):
        try:
            localized = localize_category_summary(raw)
            if localized:
                return localized
        except Exception:
            pass
    parts = []
    seen = set()
    for piece in raw.split("|"):
        localized = _localize_category_value(piece)
        if localized and localized not in seen:
            seen.add(localized)
            parts.append(localized)
    return " | ".join(parts)


def _build_category_struct(categories: List[dict]) -> Dict[str, Any]:
    names = [_localize_category_value(c.get("category_name")) for c in categories if c.get("category_name")]
    info: Dict[str, Any] = {}
    for idx, name in enumerate(names, start=1):
        info[f"商品类目{idx}"] = name
    info["细分类目"] = names[-1] if names else ""
    info["类目路径"] = "/".join(names)
    return info


def merge_product_info(base: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    if not base:
        base = {}
    for k, v in new.items():
        if k not in base or base.get(k) in (None, "", 0, "0"):
            base[k] = v
    return base


def collect_product_infos(obj: Any, out: Dict[str, Dict[str, Any]]) -> None:
    if isinstance(obj, dict):
        if "product_id" in obj:
            pid = obj.get("product_id")
            if pid is not None:
                pid_str = str(pid)
                categories = _normalize_categories(obj.get("categories"))
                info = {
                    "商品编号": pid_str,
                    **_build_category_struct(categories),
                }
                out[pid_str] = merge_product_info(out.get(pid_str, {}), info)

        for v in obj.values():
            collect_product_infos(v, out)
        return

    if isinstance(obj, list):
        for v in obj:
            collect_product_infos(v, out)
        return

    if isinstance(obj, str):
        maybe = try_json_load(obj)
        if maybe is not None:
            collect_product_infos(maybe, out)


def extract_pid_from_item(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    pid_info_map: Dict[str, Dict[str, Any]] = {}
    collect_product_infos(item.get("anchors") or [], pid_info_map)
    items = list(pid_info_map.values())
    items.sort(key=lambda x: (x.get("类目路径", ""), x.get("商品编号", "")))
    return items


def build_pid_summary(pid_items: List[Dict[str, Any]]) -> Dict[str, str]:
    pids: List[str] = []
    top_level_categories: List[str] = []
    category_paths: List[str] = []

    for pid in pid_items:
        product_id = _safe_str(pid.get("商品编号"))
        top_category = _localize_category_value(pid.get("商品类目1"))
        category_path = _localize_category_value(pid.get("类目路径"))
        if product_id and product_id not in pids:
            pids.append(product_id)
        if top_category and top_category not in top_level_categories:
            top_level_categories.append(top_category)
        if category_path and category_path not in category_paths:
            category_paths.append(category_path)

    return {
        "带货商品编号": " | ".join(pids),
        "商品类目汇总": _localize_category_summary_value(" | ".join(top_level_categories)),
        "商品类目路径汇总": _localize_category_summary_value(" | ".join(category_paths)),
    }


def extract_cookie_value(cookie: str, key: str) -> str:
    if not cookie:
        return ""
    m = re.search(rf"(?:^|;\s*){re.escape(key)}=([^;]+)", cookie)
    if not m:
        return ""
    return urllib.parse.unquote(m.group(1))


def _normalize_region(region: str) -> str:
    return clean_input(region).upper()


def _cookie_region(cookie: str) -> str:
    return _normalize_region(extract_cookie_value(cookie, "store-country-code"))


def _load_cookie_values_from_file(path: Path) -> Dict[str, str]:
    if not path.exists() or not path.is_file():
        return {}
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return {}

    if path.name.lower() == ".env":
        values: Dict[str, str] = {}
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key in {"TIKTOK_COOKIE", "TIKTOK_COOKIE_MX", "TIKTOK_COOKIE_US"}:
                cleaned = clean_input(value)
                if cleaned:
                    values[key] = cleaned
        return values

    raw_cookie = clean_input(content)
    return {"TIKTOK_COOKIE": raw_cookie} if raw_cookie else {}


def _resolve_cookie_sources() -> Dict[str, str]:
    values: Dict[str, str] = {}

    for key in ("TIKTOK_COOKIE", "TIKTOK_COOKIE_MX", "TIKTOK_COOKIE_US"):
        value = clean_input(os.getenv(key, ""))
        if value:
            values[key] = value

    for candidate in [
        ROOT_DIR / ".env",
        ROOT_DIR / "cookie.txt",
        ROOT_DIR / "tiktok_cookie.txt",
        ROOT_DIR / ".cookie.txt",
    ]:
        for key, value in _load_cookie_values_from_file(candidate).items():
            if value and key not in values:
                values[key] = value

    fallback_cookie = clean_input(USER_COOKIE)
    if fallback_cookie and "TIKTOK_COOKIE" not in values:
        values["TIKTOK_COOKIE"] = fallback_cookie

    return values


def resolve_cookie(region: Optional[str] = None) -> str:
    values = _resolve_cookie_sources()

    if region is None:
        return (
            values.get("TIKTOK_COOKIE")
            or values.get("TIKTOK_COOKIE_MX")
            or values.get("TIKTOK_COOKIE_US")
            or ""
        )

    target_region = _normalize_region(region)
    if target_region in {"MX", "US"}:
        exact_cookie = values.get(f"TIKTOK_COOKIE_{target_region}", "")
        if exact_cookie:
            return exact_cookie

    generic_cookie = values.get("TIKTOK_COOKIE", "")
    if not generic_cookie:
        return ""

    cookie_region = _cookie_region(generic_cookie)
    if not target_region:
        return "" if cookie_region else generic_cookie

    if cookie_region and cookie_region != target_region:
        return ""
    return generic_cookie


def get_session_cookie_value(session: Any, key: str) -> str:
    if not key:
        return ""

    cookie_jar = getattr(session, "cookies", None)
    if not cookie_jar:
        return ""

    try:
        value = cookie_jar.get(key)
    except Exception:
        value = None

    if value:
        return urllib.parse.unquote(str(value))

    try:
        for cookie in cookie_jar:
            if getattr(cookie, "name", "") == key:
                return urllib.parse.unquote(str(getattr(cookie, "value", "")))
    except Exception:
        return ""

    return ""


def create_tiktok_session(proxies: Optional[Dict[str, str]]) -> Any:
    return requests.Session(
        impersonate="chrome120",
        proxies=proxies,
        verify=False,
    )


def request_profile_region(request_profile: Dict[str, str]) -> str:
    return _normalize_region(
        request_profile.get("priority_region")
        or request_profile.get("region")
        or ""
    )


def _normalize_proxy_value(proxy: str) -> str:
    proxy = clean_input(proxy)
    if not proxy:
        return ""
    if proxy.lower() in {"direct", "none", "off", "0", "false", "no"}:
        return ""
    if "://" not in proxy:
        proxy = f"http://{proxy}"
    return proxy


def resolve_proxies() -> Optional[Dict[str, str]]:
    # 优先级：TIKTOK_PROXY > 系统代理环境变量 > 代码默认代理。
    candidates = [
        os.getenv("TIKTOK_PROXY", ""),
        os.getenv("https_proxy", ""),
        os.getenv("HTTPS_PROXY", ""),
        os.getenv("http_proxy", ""),
        os.getenv("HTTP_PROXY", ""),
    ]

    for raw in candidates:
        proxy = _normalize_proxy_value(raw)
        if proxy:
            return {"http": proxy, "https": proxy}

    if PROXIES:
        http_proxy = _normalize_proxy_value(PROXIES.get("http", ""))
        https_proxy = _normalize_proxy_value(PROXIES.get("https", "") or http_proxy)
        if http_proxy or https_proxy:
            return {
                "http": http_proxy or https_proxy,
                "https": https_proxy or http_proxy,
            }

    return None


def build_profile_headers(cookie: str, accept_language: str = DEFAULT_ACCEPT_LANGUAGE) -> Dict[str, str]:
    headers = {
        "User-Agent": TARGET_UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": accept_language,
        "sec-ch-ua": '"Not(A:Brand";v="99", "Microsoft Edge";v="146", "Chromium";v="146"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    if cookie:
        headers["Cookie"] = cookie
    return headers


def build_creator_item_list_params(
    sec_uid: str,
    count: int = 15,
    cursor: Optional[int] = None,
    verify_fp: str = "",
    *,
    app_language: str = DEFAULT_WEB_LANGUAGE,
    browser_language: str = DEFAULT_BROWSER_LANGUAGE,
    language: str = DEFAULT_LANGUAGE,
    priority_region: str = DEFAULT_PRIORITY_REGION,
    region: str = DEFAULT_REGION,
    tz_name: str = DEFAULT_TZ_NAME,
    webcast_language: str = DEFAULT_LANGUAGE,
) -> Dict[str, str]:
    return {
        "aid": "1988",
        "app_language": app_language,
        "app_name": "tiktok_web",
        "browser_language": browser_language,
        "browser_name": "Mozilla",
        "browser_online": "true",
        "browser_platform": "Win32",
        "browser_version": "5.0 (Windows)",
        "channel": "tiktok_web",
        "cookie_enabled": "true",
        "count": str(max(1, min(15, count))),
        "cursor": str(cursor if cursor is not None else int(time.time() * 1e3)),
        "device_id": "7600336971252516382",
        "device_platform": "web_pc",
        "focus_state": "true",
        "from_page": "user",
        "history_len": "2",
        "is_fullscreen": "false",
        "is_page_visible": "true",
        "language": language,
        "os": "windows",
        "priority_region": priority_region,
        "referer": "",
        "region": region,
        "screen_height": "1080",
        "screen_width": "1920",
        "secUid": sec_uid,
        "type": "1",
        "tz_name": tz_name,
        "verifyFp": verify_fp,
        "webcast_language": webcast_language,
    }


def build_request_profiles() -> List[Dict[str, str]]:
    profiles: List[Dict[str, str]] = []

    def add_profile(name: str, *, app_language: str, browser_language: str, language: str, region: str, priority_region: str, tz_name: str, webcast_language: str, accept_language: str) -> None:
        profile = {
            "profile_name": name,
            "app_language": app_language,
            "browser_language": browser_language,
            "language": language,
            "region": region,
            "priority_region": priority_region,
            "tz_name": tz_name,
            "webcast_language": webcast_language,
            "accept_language": accept_language,
        }
        if all(existing != profile for existing in profiles):
            profiles.append(profile)

    add_profile(
        "neutral",
        app_language=DEFAULT_WEB_LANGUAGE or "en",
        browser_language=DEFAULT_BROWSER_LANGUAGE or "en-US",
        language=DEFAULT_LANGUAGE or "en",
        region=DEFAULT_REGION,
        priority_region=DEFAULT_PRIORITY_REGION,
        tz_name=DEFAULT_TZ_NAME or "America/Mexico_City",
        webcast_language=DEFAULT_LANGUAGE or "en",
        accept_language=DEFAULT_ACCEPT_LANGUAGE,
    )
    add_profile(
        "mx_es",
        app_language="es",
        browser_language="es-MX",
        language="es",
        region="MX",
        priority_region="MX",
        tz_name="America/Mexico_City",
        webcast_language="es",
        accept_language="es-MX,es;q=0.9,en-US;q=0.8,en;q=0.7",
    )
    add_profile(
        "us_en",
        app_language="en",
        browser_language="en-US",
        language="en",
        region="US",
        priority_region="US",
        tz_name="America/Los_Angeles",
        webcast_language="en",
        accept_language="en-US,en;q=0.9,es-MX;q=0.8,es;q=0.7",
    )
    add_profile(
        "legacy_zh",
        app_language="en",
        browser_language="en-US",
        language="zh-Hans",
        region="US",
        priority_region="",
        tz_name="Asia/Shanghai",
        webcast_language="zh-Hans",
        accept_language="zh-CN,zh;q=0.9,en-US;q=0.8",
    )
    return profiles


def _fetch_creator_items(
    *,
    session: Any,
    profile_url: str,
    cookie: str,
    sec_uid: str,
    video_limit: int,
    verify_fp: str,
    request_profile: Dict[str, str],
    handle: str,
) -> Dict[str, Any]:
    merged_items: List[Dict[str, Any]] = []
    error_message = ""
    api_status_code = None
    cursor: Optional[int] = None
    page_num = 0
    has_more_previous = True
    seen_ids = set()

    api_headers = {
        "User-Agent": TARGET_UA,
        "Accept": "*/*",
        "Accept-Language": request_profile["accept_language"],
        "Referer": profile_url,
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "sec-ch-ua": '"Not(A:Brand";v="99", "Microsoft Edge";v="146", "Chromium";v="146"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    if cookie:
        api_headers["Cookie"] = cookie

    while len(merged_items) < video_limit and has_more_previous:
        page_num += 1
        page_size = min(15, max(1, video_limit - len(merged_items)))
        params = build_creator_item_list_params(
            sec_uid=sec_uid,
            count=page_size,
            cursor=cursor,
            verify_fp=verify_fp,
            app_language=request_profile["app_language"],
            browser_language=request_profile["browser_language"],
            language=request_profile["language"],
            priority_region=request_profile["priority_region"],
            region=request_profile["region"],
            tz_name=request_profile["tz_name"],
            webcast_language=request_profile["webcast_language"],
        )
        current_cursor = int(params["cursor"])
        api_url = "https://www.tiktok.com/api/creator/item_list/?" + urllib.parse.urlencode(params)

        try:
            api_resp = session.get(api_url, headers=api_headers, timeout=30)
            api_status_code = api_resp.status_code

            if not api_resp.text.strip():
                error_message = (
                    f"creator/item_list 第 {page_num} 页返回空响应。status={api_resp.status_code}，"
                    f"content-length={api_resp.headers.get('content-length', '')}"
                )
                break

            try:
                data = api_resp.json()
            except Exception:
                error_message = f"第 {page_num} 页返回的不是 JSON，内容片段: {api_resp.text[:300]}"
                break

            if data.get("statusCode") != 0 or not isinstance(data.get("itemList"), list):
                error_message = (
                    f"第 {page_num} 页业务状态异常。statusCode={data.get('statusCode')} "
                    f"status_msg={data.get('status_msg')} keys={list(data.keys())[:8]}"
                )
                break

            page_items = [item for item in data.get("itemList", []) if isinstance(item, dict)]
            if not page_items:
                break

            added = 0
            for item in page_items:
                item_id = str(item.get("id") or item.get("itemId") or "")
                if not item_id or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                merged_items.append(item)
                added += 1
                if len(merged_items) >= video_limit:
                    break

            print(f"[{handle}] 参数方案 {request_profile['profile_name']} 第 {page_num} 页抓到 {added} 条，累计 {len(merged_items)} 条。")

            has_more_previous = bool(data.get("hasMorePrevious"))
            if len(merged_items) >= video_limit or not has_more_previous:
                break

            next_cursor = None
            if page_items:
                try:
                    next_cursor = int(float(page_items[-1].get("createTime")) * 1000)
                except Exception:
                    next_cursor = None

            if not next_cursor or next_cursor == current_cursor:
                cursor = current_cursor - 7 * 86_400_000
            else:
                cursor = next_cursor

        except Exception as e:
            error_message = f"第 {page_num} 页网络请求异常: {e}"
            break

    return {
        "items": merged_items,
        "error_message": error_message,
        "api_status_code": api_status_code,
        "request_profile": request_profile,
    }


# =========================
# API 核心请求逻辑 (curl_cffi + creator/item_list)
# =========================
def scrape_profile(handle: str, video_limit: int = 20) -> Dict[str, Any]:
    profile_url = f"https://www.tiktok.com/@{handle}"
    proxies = resolve_proxies()
    request_profiles = build_request_profiles()
    print(f"[{handle}] 正在获取主页初始化参数...")

    html = ""
    last_profile_error = ""
    selected_profile_session: Any = None
    selected_profile_cookie = ""
    profile_sessions: Dict[str, Any] = {}
    profile_cookies: Dict[str, str] = {}

    for header_profile in request_profiles:
        current_cookie = resolve_cookie(request_profile_region(header_profile))
        profile_cookies[header_profile["profile_name"]] = current_cookie
        session = create_tiktok_session(proxies)
        profile_sessions[header_profile["profile_name"]] = session
        headers = build_profile_headers(current_cookie, accept_language=header_profile["accept_language"])
        try:
            resp = session.get(profile_url, headers=headers, timeout=30)
            html = resp.text
        except Exception as e:
            last_profile_error = f"请求主页异常: {e}"
            continue

        author_info = parse_author_info_from_html(html)
        user_probe = (author_info or {}).get("user") or {}
        if user_probe.get("secUid"):
            selected_profile_session = session
            selected_profile_cookie = current_cookie
            break
    else:
        if not html:
            raise RuntimeError(
                f"{last_profile_error or '请求主页失败'} | 当前代理: {proxies or '直连'}"
            )

    author_info = parse_author_info_from_html(html)
    user = author_info.get("user") or {}
    stats = author_info.get("stats") or {}
    uid = user.get("id", "")
    sec_uid = user.get("secUid", "")

    author = {
        "作者账号": user.get("uniqueId") or handle,
        "作者主页链接": profile_url,
        "作者唯一编号": uid,
        "注册时间(编号推算)": estimate_register_time_from_uid(uid),
        "作者粉丝数": safe_int(stats.get("followerCount")),
        "作者总视频数": safe_int(stats.get("videoCount")),
    }

    if not sec_uid:
        return {
            "主页链接": profile_url,
            "作者信息": author,
            "抓取视频数": 0,
            "视频列表": [],
            "错误信息": "无法从主页提取 secUid。请检查 Cookie 是否有效，或主页是否触发了挑战页。",
        }

    print(f"[{handle}] 成功获取 secUid，准备抓取最多 {video_limit} 条视频...")

    merged_items: List[Dict[str, Any]] = []
    error_message = ""
    api_status_code = None
    used_request_profile = request_profiles[0]

    last_attempt: Dict[str, Any] = {}
    for request_profile in request_profiles:
        profile_name = request_profile["profile_name"]
        current_cookie = profile_cookies.get(profile_name, "")
        session = profile_sessions.get(profile_name)
        if session is None:
            current_cookie = resolve_cookie(request_profile_region(request_profile))
            session = create_tiktok_session(proxies)
            profile_cookies[profile_name] = current_cookie
            profile_sessions[profile_name] = session
            try:
                bootstrap_headers = build_profile_headers(current_cookie, accept_language=request_profile["accept_language"])
                session.get(profile_url, headers=bootstrap_headers, timeout=30)
            except Exception:
                pass

        verify_fp = (
            extract_cookie_value(current_cookie, "s_v_web_id")
            or get_session_cookie_value(session, "s_v_web_id")
            or get_session_cookie_value(selected_profile_session, "s_v_web_id")
            or extract_cookie_value(selected_profile_cookie, "s_v_web_id")
        )
        attempt = _fetch_creator_items(
            session=session,
            profile_url=profile_url,
            cookie=current_cookie,
            sec_uid=sec_uid,
            video_limit=video_limit,
            verify_fp=verify_fp,
            request_profile=request_profile,
            handle=handle,
        )
        last_attempt = attempt
        api_status_code = attempt.get("api_status_code")
        if attempt.get("items"):
            merged_items = attempt["items"]
            error_message = attempt.get("error_message", "")
            used_request_profile = request_profile
            break

        used_request_profile = request_profile
        error_message = attempt.get("error_message", "")
        # 不要因为主页未返回 videoCount 就提前停止；部分地区/语言方案下 stats 可能缺失，但接口仍可正常返回视频列表。
        print(f"[{handle}] 参数方案 {request_profile['profile_name']} 未取到视频，继续尝试下一个地区方案...")

    if not merged_items and last_attempt:
        error_message = last_attempt.get("error_message", error_message)

    videos = []
    author_handle = author.get("作者账号") or handle
    for idx, item in enumerate(merged_items, start=1):
        item_id = str(item.get("id") or item.get("itemId") or "")
        item_stats = item.get("stats") or {}
        video_info = item.get("video") or {}
        pid_items = extract_pid_from_item(item)
        pid_summary = build_pid_summary(pid_items)
        is_ad_raw = get_first_existing(item, "isAd", "is_ad")
        vq_score_raw = get_first_existing(video_info, "VQScore", "vqScore", "vq_score")
        category_type_raw = get_first_existing(item, "CategoryType", "categoryType", "category_type")
        diversification_id_raw = get_first_existing(item, "diversificationId", "diversification_id")
        videos.append({
            "序号": idx,
            "视频编号": item_id,
            "视频链接": f"https://www.tiktok.com/@{author_handle}/video/{item_id}",
            "发布日期": ts_to_str(item.get("createTime") or item.get("create_time")),
            "播放量": safe_metric_int(get_first_existing(item_stats, "playCount", "play_count")),
            "点赞量": safe_metric_int(get_first_existing(item_stats, "diggCount", "digg_count")),
            "评论数": safe_metric_int(get_first_existing(item_stats, "commentCount", "comment_count")),
            "分享数": safe_metric_int(get_first_existing(item_stats, "shareCount", "share_count")),
            "收藏数": safe_metric_int(get_first_existing(item_stats, "collectCount", "collect_count", "collectCnt", "collect_cnt")),
            "是否投流": bool_to_zh_yes_no(is_ad_raw),
            "视频质量得分": safe_metric_float(vq_score_raw),
            "视频大类目": map_category_name(category_type_raw, CATEGORY_MAP),
            "视频小类目": map_category_name(diversification_id_raw, DIVERSIFICATION_MAP),
            "带货商品编号": pid_summary["带货商品编号"],
            "商品类目汇总": pid_summary["商品类目汇总"],
            "商品类目路径汇总": pid_summary["商品类目路径汇总"],
            "商品明细": pid_items,
        })

    used_profile_cookie = profile_cookies.get(used_request_profile.get("profile_name", ""), "")
    result = {
        "主页链接": profile_url,
        "作者信息": author,
        "抓取视频数": len(videos),
        "视频列表": videos,
        "调试信息": {
            "接口名称": "创作者视频列表接口",
            "接口状态码": api_status_code,
            "已启用代理": "是" if proxies else "否",
            "实际代理": proxies or "直连",
            "Cookie已配置": "是" if bool(used_profile_cookie) else "否",
            "本次命中的参数方案": used_request_profile.get("profile_name"),
            "本次region": used_request_profile.get("region"),
            "本次language": used_request_profile.get("language"),
            "本次browser_language": used_request_profile.get("browser_language"),
            "本次tz_name": used_request_profile.get("tz_name"),
            "离线类目翻译器": "可用" if ARGOS_TRANSLATOR_BUNDLE else ("不可用" if ARGOS_TRANSLATOR_INIT_ATTEMPTED else "未调用"),
            "类目翻译缓存文件": str(CATEGORY_TRANSLATION_CACHE_FILE),
            "类目翻译记录文件": str(CATEGORY_TRANSLATION_RECORD_FILE),
        },
    }
    if error_message:
        result["错误信息"] = error_message
        print(f"[{handle}] 请求未成功: {error_message}")
    if ARGOS_TRANSLATOR_ERROR:
        result["调试信息"]["离线翻译器错误"] = ARGOS_TRANSLATOR_ERROR
    return result

def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def _safe_str(v: Any) -> str:
    if v is None: return ""
    return str(v)

def export_summary_to_excel(results: List[Dict[str, Any]], output_path: Path) -> Optional[Path]:
    if Workbook is None or not results:
        return None

    wb = Workbook()
    ws = wb.active
    ws.title = "视频数据"

    headers = [
        "作者账号",
        "作者唯一编号",
        "注册时间(编号推算)",
        "作者粉丝数",
        "作者总视频数",
        "视频链接",
        "发布日期",
        "播放量",
        "点赞量",
        "评论数",
        "分享数",
        "收藏数",
        "是否投流",
        "视频质量得分",
        "视频大类目",
        "视频小类目",
        "带货商品编号",
        "商品类目汇总",
        "商品类目路径汇总",
    ]
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for r in results:
        author = r.get("作者信息", {})
        a_handle = _safe_str(author.get("作者账号"))
        a_uid = _safe_str(author.get("作者唯一编号"))
        a_register_time = _safe_str(author.get("注册时间(编号推算)"))
        a_followers = author.get("作者粉丝数")
        a_video_count = author.get("作者总视频数")

        for v in r.get("视频列表", []):
            ws.append([
                a_handle,
                a_uid,
                a_register_time,
                a_followers,
                a_video_count,
                _safe_str(v.get("视频链接")),
                _safe_str(v.get("发布日期")),
                safe_metric_int(v.get("播放量")),
                safe_metric_int(v.get("点赞量")),
                safe_metric_int(v.get("评论数")),
                safe_metric_int(v.get("分享数")),
                safe_metric_int(v.get("收藏数")),
                _safe_str(v.get("是否投流")),
                safe_metric_float(v.get("视频质量得分")),
                _safe_str(v.get("视频大类目")),
                _safe_str(v.get("视频小类目")),
                _safe_str(v.get("带货商品编号")),
                _safe_str(v.get("商品类目汇总")),
                _safe_str(v.get("商品类目路径汇总")),
            ])

    for col_idx in range(1, ws.max_column + 1):
        letter = get_column_letter(col_idx)
        ws.column_dimensions[letter].width = 24

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


def main() -> None:
    print("=" * 80)
    print("短视频账号数据抓取")
    print("=" * 80)

    handles = load_handles_interactive()
    if not handles:
        return
    video_limit = ask_int("每个账号要抓取多少条视频", default=20, min_value=1, max_value=500)

    output_dir = Path(f"tiktok_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for handle in handles:
        result = scrape_profile(handle, video_limit=video_limit)
        results.append(result)
        save_json(output_dir / f"{handle}.json", result)
        
        print("\n" + "-" * 50)
        print(f"【{handle}】 作者唯一编号: {result.get('作者信息', {}).get('作者唯一编号')}")
        print(f"【{handle}】 注册时间(编号推算): {result.get('作者信息', {}).get('注册时间(编号推算)')}")
        print(f"【{handle}】 作者粉丝数: {result.get('作者信息', {}).get('作者粉丝数')}")
        print(f"【{handle}】 抓取视频数: {result.get('抓取视频数', 0)}")
        if result.get("错误信息"):
            print(f"【{handle}】 错误: {result.get('错误信息')}")
        for v in result.get("视频列表", [])[:3]:
            print(
                f"   - 播放量: {v.get('播放量')} | 链接: {v.get('视频链接')} | "
                f"商品编号: {v.get('带货商品编号')} | 类目: {v.get('商品类目汇总')}"
            )
        print("-" * 50 + "\n")

    save_json(output_dir / "summary.json", {"结果列表": results})
    _save_translation_cache_if_needed()
    
    excel_path = export_summary_to_excel(results, output_dir / "export.xlsx")
    if excel_path:
        print(f"Excel 数据已导出至: {excel_path.resolve()}")

    print(f"运行结束。数据保存在: {output_dir.resolve()}")


if __name__ == "__main__":
    main()
