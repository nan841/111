from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
CATEGORY_TRANSLATION_CACHE_FILE = BACKEND_ROOT / "service" / "category_translation_cache.json"
CATEGORY_TRANSLATION_RECORD_FILE = BACKEND_ROOT / "service" / "category_translation_records.jsonl"

LEGACY_CATEGORY_TRANSLATIONS = {'Beauty & Personal Care': '美妆个护',
 'Bikinis': '比基尼',
 "Boys' Clothes": '男童服装',
 'Bras': '文胸',
 "Girls' Clothes": '女童服装',
 'Home Supplies': '家居日用',
 "Kids' Fashion": '童装',
 "Men's Bottoms": '男士下装',
 "Men's Clothing": '男装',
 "Men's Clothing Sets": '男士服装套装',
 "Men's Shoes": '男士鞋靴',
 "Men's Suits & Sets": '男士套装',
 "Men's Tanks & Undershirts": '男士背心与打底衫',
 "Men's Tops": '男士上装',
 "Men's Underwear & Socks": '男士内衣与袜子',
 'Menswear & Underwear': '男装与内衣',
 'Pajamas & Loungewear': '睡衣与家居服',
 'Sandals & Flip Flops': '凉鞋与人字拖',
 'Sports & Outdoor': '运动与户外',
 'Sports Tops': '运动上装',
 'Suits & Sets': '套装',
 'Swimwear, Surfwear & Wetsuits': '泳装、冲浪服与潜水服',
 'Underwear Sets': '内衣套装',
 "Women's Bottoms": '女士下装',
 "Women's Clothing Sets": '女士服装套装',
 "Women's Dresses": '女士连衣裙',
 "Women's Shoes": '女士鞋靴',
 "Women's Sleepwear & Loungewear": '女士睡衣与家居服',
 "Women's Suits & Sets": '女士套装',
 "Women's Tops": '女士上装',
 "Women's Underwear": '女士内衣',
 'Womenswear & Underwear': '女装与内衣'}
LEGACY_TOKEN_TRANSLATIONS = {'&': '与',
 'Beauty': '美妆',
 'Bikinis': '比基尼',
 'Boots': '靴子',
 'Bottoms': '下装',
 "Boys'": '男童',
 'Bras': '文胸',
 'Clothing': '服装',
 'Dresses': '连衣裙',
 'Flats': '平底鞋',
 'Flip Flops': '人字拖',
 "Girls'": '女童',
 'Heels': '高跟鞋',
 'Home Supplies': '家居日用',
 "Kids'": '儿童',
 'Loungewear': '家居服',
 "Men's": '男士',
 'Menswear': '男装',
 'Outdoor': '户外',
 'Pajamas': '睡衣',
 'Personal Care': '个护',
 'Sandals': '凉鞋',
 'Sets': '套装',
 'Shoes': '鞋靴',
 'Sleepwear': '睡衣',
 'Slippers': '拖鞋',
 'Sneakers': '运动鞋',
 'Socks': '袜子',
 'Sports': '运动',
 'Suits': '套装',
 'Surfwear': '冲浪服',
 'Swimwear': '泳装',
 'T-shirts': '短袖上衣',
 'Tanks': '背心',
 'Tops': '上装',
 'Undershirts': '打底衫',
 'Underwear': '内衣',
 'Wetsuits': '潜水服',
 "Women's": '女士',
 'Womenswear': '女装'}

MANUAL_CATEGORY_OVERRIDES = {'Accesorios de moda': '时尚配饰',
 'Alimentos y bebidas': '食品饮料',
 'Artículos coleccionables': '收藏品',
 'Artículos para el hogar': '家居用品',
 'Automotive与Motorcycle': '汽车与摩托车',
 'Automóviles y motocicletas': '汽车与摩托车',
 'Baby与Maternity': '母婴',
 'Bebés y maternidad': '母婴',
 'Books, Magazines与Audio': '图书杂志与音频内容',
 'Calzado': '鞋靴',
 'Computadoras y equipo de oficina': '电脑与办公设备',
 'Computers与Office Equipment': '电脑与办公设备',
 'Electrodomésticos': '家用电器',
 'Equipaje y bolsos': '箱包',
 'Fashion Accessories': '时尚配饰',
 'Health': '健康',
 'Herramientas': '工具',
 'Home Improvement': '家装建材',
 'Household Appliances': '家用电器',
 'Juguetes y pasatiempos': '玩具与爱好',
 'Kitchenware': '厨房用品',
 'Libros, revistas y contenido de audio': '图书杂志与音频内容',
 'Luggage与Bags': '箱包',
 'Mejoras en el hogar': '家装建材',
 'Muebles': '家具',
 'One-Pieces': '连体泳衣',
 'Phones与Electronics': '手机与电子产品',
 'Productos para mascotas': '宠物用品',
 'Salud': '健康',
 'Sport & Outdoor Clothing': '运动与户外服装',
 'Sports & Outdoor Clothing': '运动与户外服装',
 'Telas y textiles para el hogar': '家纺',
 'Teléfonos y electrónica': '手机与电子产品',
 'Textiles与Soft Furnishings': '家纺软饰',
 'Tools与Hardware': '工具与五金',
 'Toys与Hobbies': '玩具与爱好',
 'Utensilios de cocina': '厨房用品',
 "Women's T-Shirts": '女士短袖上衣',
 "Women's T-shirts": '女士短袖上衣',
 "Women's Tanks & Camis": '女士背心与吊带',
 '女装 y 服装 内衣': '女装与内衣',
 '服装 内衣 y de 男士': '男装与内衣',
 '运动 y actividades al 户外': '运动与户外'}
SPANISH_CATEGORY_TRANSLATIONS = {'Belleza y cuidado personal': '美妆个护',
 'Bikinis': '比基尼',
 'Camisetas interiores y de tirantes para hombre': '男士背心与打底衫',
 'Conjuntos de ropa de hombre': '男士服装套装',
 'Conjuntos de ropa de mujer': '女士服装套装',
 'Conjuntos de ropa interior': '内衣套装',
 'Deportes y aire libre': '运动与户外',
 'Moda infantil': '童装',
 'Pijamas y ropa de estar por casa': '睡衣与家居服',
 'Prendas inferiores de hombre': '男士下装',
 'Prendas inferiores de mujer': '女士下装',
 'Productos para el hogar': '家居日用',
 'Ropa de dormir y ropa para estar en casa de mujer': '女士睡衣与家居服',
 'Ropa de hombre': '男装',
 'Ropa de mujer': '女装',
 'Ropa interior de mujer': '女士内衣',
 'Ropa interior y calcetines de hombre': '男士内衣与袜子',
 'Ropa para niñas': '女童服装',
 'Ropa para niños': '男童服装',
 'Sandalias y chanclas': '凉鞋与人字拖',
 'Sujetadores': '文胸',
 'Tops de hombre': '男士上装',
 'Tops de mujer': '女士上装',
 'Tops deportivos': '运动上装',
 'Trajes de baño, ropa de surf y trajes de neopreno': '泳装、冲浪服与潜水服',
 'Trajes y conjuntos': '套装',
 'Trajes y conjuntos de hombre': '男士套装',
 'Trajes y conjuntos de mujer': '女士套装',
 'Vestidos de mujer': '女士连衣裙',
 'Zapatos de hombre': '男士鞋靴',
 'Zapatos de mujer': '女士鞋靴'}
SPANISH_TOKEN_TRANSLATIONS = {'aire libre': '户外',
 'belleza': '美妆',
 'bikinis': '比基尼',
 'calcetines': '袜子',
 'chanclas': '人字拖',
 'conjuntos': '套装',
 'cuidado personal': '个护',
 'deportes': '运动',
 'hombre': '男士',
 'interior': '内衣',
 'mujer': '女士',
 'niñas': '女童',
 'niños': '男童',
 'pijamas': '睡衣',
 'productos para el hogar': '家居日用',
 'ropa': '服装',
 'sandalias': '凉鞋',
 'sujetadores': '文胸',
 'tops': '上装',
 'vestidos': '连衣裙',
 'zapatos': '鞋靴'}
ADDITIONAL_CATEGORY_TRANSLATIONS = {'Accesorios deportivos y para actividades al 户外': '运动户外配件',
 'Accesorios exteriores para automóviles': '汽车外饰配件',
 'Accesorios interiores para automóviles': '汽车内饰配件',
 'Accesorios para computadoras': '电脑配件',
 'Accesorios para el cabello': '头发配饰',
 'Accesorios para motocicletas': '摩托车配件',
 'Accesorios para teléfonos móviles': '手机配件',
 'Acondicionamiento físico': '健身训练',
 'Artículos de 个护': '个护用品',
 'Artículos para bebidas': '饮品用具',
 'Aseo de perros y gatos': '猫狗清洁',
 'Audio & Video': '音视频',
 'Audio y video': '音视频',
 'Bedding and Linens': '床品布艺',
 'Bolsas funcionales': '功能包袋',
 'Cameras & Photography': '相机与摄影',
 'Campismo y senderismo': '露营与徒步',
 'Car Electronics': '汽车电子',
 'Car Interior Accessories': '汽车内饰配件',
 'Casual Trainers': '休闲运动鞋',
 'Classic & Novelty Toys': '经典与趣味玩具',
 'Clothes Accessories': '服饰配件',
 'Costume Jewelry & Accessories': '时尚饰品与配件',
 'Cubiertos y vajillas': '餐具',
 'Cuidado corporal': '身体护理',
 'Cuidado de Manos y Pies': '手足护理',
 'Cuidado de la piel': '护肤',
 'Cuidado de uñas': '美甲护理',
 'Cuidado del cabello y peinado': '护发与造型',
 'Cuidado masculino': '男士护理',
 'Cuidado nasal y oral': '口鼻护理',
 'Cámaras y fotografía': '相机与摄影',
 'DIY': '手工DIY',
 'Decoración del hogar': '家居装饰',
 'Desktop & Laptop Components': '台式机与笔记本配件',
 'Dispositivos inteligentes y wearables': '智能穿戴设备',
 'Dolls & Stuffed Toys': '玩偶与毛绒玩具',
 'Drinkware': '饮具',
 'Dulces y botanas': '糖果零食',
 'Educational Toys': '教育玩具',
 'Electrónica automotriz': '汽车电子',
 'Equipo recreativo de ocio y para actividades al 户外': '休闲户外娱乐设备',
 'Extensiones de cabello y pelucas': '假发与接发',
 'Festive & Party Supplies': '节庆派对用品',
 'Games & Puzzles': '游戏与拼图',
 'Gaming & Consoles': '游戏与主机',
 'Hand Tools': '手动工具',
 'Hardware': '五金',
 'Herrajes y ferretería': '五金配件',
 'Home Appliances': '家用电器',
 'Home Care Supplies': '家居护理用品',
 'Home Decor': '家居装饰',
 'Home Organizers': '家居收纳',
 'Household Textiles': '家纺',
 'Iluminación': '照明',
 'Jackets & Coats': '夹克与外套',
 'Joyería y accesorios para disfraces': '饰品与装扮配件',
 'Kitchen Utensils & Gadgets': '厨房用具与小工具',
 'Lavado y mantenimiento de automóviles': '汽车清洗与养护',
 'Lights & Lighting': '灯具照明',
 'Makeup': '彩妆',
 'Manualidades': '手工DIY',
 'Maquillaje': '彩妆',
 'Mobile Phone Accessories': '手机配件',
 'Muñecas y muñecos de peluche': '玩偶与毛绒玩具',
 'Network Components': '网络组件',
 'Office Stationery & Supplies': '办公文具与用品',
 'Organizadores para el hogar': '家居收纳',
 'Papelería y artículos de oficina': '办公文具',
 'Peces y artículos acuáticos': '水族用品',
 'Phones & Tablets': '手机与平板',
 'Power Banks': '充电宝',
 'Power Tools': '电动工具',
 'Smart & Wearable Devices': '智能与可穿戴设备',
 'Soldering Equipment': '焊接设备',
 'Suministros de construcción': '建筑用品',
 'Suministros de cuidado para el hogar': '家居护理用品',
 'Suministros de jardín': '园艺用品',
 'Suministros para baños': '卫浴用品',
 'Suministros para fiestas': '派对用品',
 'Telas y suministros de costura': '面料与缝纫用品',
 'Textiles para el hogar': '家纺',
 'Universal Accessories': '通用配件',
 'Utensilios para hornear': '烘焙用具',
 'Utensilios y accesorios de cocina': '厨房用具与配件',
 '家用电器 - Cocina': '厨房电器',
 '服装 deportiva y para actividades al 户外': '运动户外服装'}
ADDITIONAL_TOKEN_TRANSLATIONS = {'accesorios': '配件',
 'accessories': '配件',
 'accessory': '配件',
 'al': '',
 'and': '与',
 'artículos': '用品',
 'aseo': '清洁',
 'audio': '音频',
 'automóviles': '汽车',
 'bag': '包袋',
 'bags': '包袋',
 'baños': '卫浴',
 'cabello': '头发',
 'camera': '相机',
 'cameras': '相机',
 'campismo': '露营',
 'classic': '经典',
 'coat': '外套',
 'coats': '外套',
 'cocina': '厨房',
 'components': '组件',
 'computadoras': '电脑',
 'console': '主机',
 'consoles': '主机',
 'costura': '缝纫',
 'cubiertos': '餐具',
 'cuidado': '护理',
 'cámaras': '相机',
 'de': '',
 'decor': '装饰',
 'decoración': '装饰',
 'del': '',
 'desktop': '台式机',
 'diy': '手工DIY',
 'dolls': '玩偶',
 'drinkware': '饮具',
 'educational': '教育',
 'electrónica': '电子',
 'electrónicas': '电子',
 'ferretería': '配件',
 'festive': '节庆',
 'fotografía': '摄影',
 'gadgets': '小工具',
 'games': '游戏',
 'gaming': '游戏',
 'hardware': '五金',
 'herrajes': '五金',
 'hogar': '家居',
 'home': '家居',
 'hoodies': '连帽衫',
 'hornear': '烘焙',
 'household': '家用',
 'iluminación': '照明',
 'interiores': '内饰',
 'jacket': '夹克',
 'jackets': '夹克',
 'jardinería': '园艺',
 'jardín': '园艺',
 'jeans': '牛仔裤',
 'kitchen': '厨房',
 'knitwear': '针织衫',
 'laptop': '笔记本',
 'lavado': '清洗',
 'lighting': '照明',
 'lights': '灯具',
 'makeup': '彩妆',
 'manos': '手部',
 'mantenimiento': '养护',
 'maquillaje': '彩妆',
 'mobile': '移动',
 'mobile phone': '手机',
 'motocicletas': '摩托车',
 'network': '网络',
 'novelty': '趣味',
 'office': '办公',
 'pants': '长裤',
 'papelería': '文具',
 'para': '',
 'party': '派对',
 'peces': '水族',
 'peinado': '造型',
 'phone': '手机',
 'phones': '手机',
 'photography': '摄影',
 'piel': '皮肤',
 'pies': '足部',
 'power': '电动',
 'puzzles': '拼图',
 'senderismo': '徒步',
 'shirt': '衬衫',
 'shirts': '衬衫',
 'shorts': '短裤',
 'smart': '智能',
 'stationery': '文具',
 'stuffed': '毛绒',
 'suministros': '用品',
 'supplies': '用品',
 'supply': '用品',
 'sweatshirts': '卫衣',
 'tablet': '平板',
 'tablets': '平板',
 'textiles': '纺织品',
 'tool': '工具',
 'tools': '工具',
 'toy': '玩具',
 'toys': '玩具',
 'universal': '通用',
 'utensilios': '用具',
 'utensils': '用具',
 'uñas': '美甲',
 'vajillas': '餐具',
 'vest': '背心',
 'vests': '背心',
 'video': '视频',
 'wearable': '可穿戴',
 'wearables': '可穿戴',
 'y': '与'}

def _cleanup_category_text(value: str | None) -> str:
    text = str(value or "").replace("\\", "/")
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" /")

def _key(value: str | None) -> str:
    return _cleanup_category_text(value).casefold()

def _contains_chinese(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))

def _contains_latin(text: str) -> bool:
    return bool(re.search(r"[A-Za-zÀ-ÿ]", text or ""))

def _lookup(mapping: dict[str, str], value: str) -> str:
    return mapping.get(_key(value), "")

def _replace_case_insensitive(text: str, replacements: dict[str, str]) -> str:
    localized = text
    for source, target in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
        localized = re.sub(
            rf"(?<![A-Za-zÀ-ɏ]){re.escape(source)}(?![A-Za-zÀ-ɏ])",
            target,
            localized,
            flags=re.IGNORECASE,
        )
    return _cleanup_category_text(localized)

def _load_cache_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        _cleanup_category_text(str(key)): _cleanup_category_text(str(value))
        for key, value in raw.items()
        if _cleanup_category_text(str(key)) and _cleanup_category_text(str(value))
    }

def _load_record_pairs(path: Path) -> list[tuple[str, str]]:
    if not path.exists():
        return []
    pairs: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except Exception:
            continue
        original = _cleanup_category_text(str(record.get("原文", "")))
        translated = _cleanup_category_text(str(record.get("译文", "")))
        if original and translated:
            pairs.append((original, translated))
    return pairs

def _normalize_to_englishish(text: str) -> str:
    value = _cleanup_category_text(text)
    value = value.replace("＆", "&").replace("与", "&").replace(" y ", " & ").replace(" and ", " & ")
    value = re.sub(r"\s*&\s*", " & ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" /")

@lru_cache(maxsize=1)
def _translation_resources() -> dict[str, Any]:
    exact_map: dict[str, str] = {}
    segment_map: dict[str, str] = {}

    def remember_pair(source: str, target: str) -> None:
        normalized_source = _cleanup_category_text(source)
        normalized_target = _cleanup_category_text(target)
        if not normalized_source or not normalized_target:
            return
        exact_map[_key(normalized_source)] = normalized_target
        source_parts = [part.strip() for part in normalized_source.split("/") if part.strip()]
        target_parts = [part.strip() for part in normalized_target.split("/") if part.strip()]
        if len(source_parts) == len(target_parts):
            for source_part, target_part in zip(source_parts, target_parts):
                segment_map.setdefault(_key(source_part), target_part)

    for source, target in _load_cache_file(CATEGORY_TRANSLATION_CACHE_FILE).items():
        remember_pair(source, target)
    for source, target in _load_record_pairs(CATEGORY_TRANSLATION_RECORD_FILE):
        remember_pair(source, target)

    for mapping in (
        LEGACY_CATEGORY_TRANSLATIONS,
        SPANISH_CATEGORY_TRANSLATIONS,
        ADDITIONAL_CATEGORY_TRANSLATIONS,
        MANUAL_CATEGORY_OVERRIDES,
    ):
        for source, target in mapping.items():
            remember_pair(source, target)

    phrase_replacements = {
        **LEGACY_CATEGORY_TRANSLATIONS,
        **SPANISH_CATEGORY_TRANSLATIONS,
        **ADDITIONAL_CATEGORY_TRANSLATIONS,
        **MANUAL_CATEGORY_OVERRIDES,
    }
    token_replacements = {
        **LEGACY_TOKEN_TRANSLATIONS,
        **SPANISH_TOKEN_TRANSLATIONS,
        **ADDITIONAL_TOKEN_TRANSLATIONS,
    }

    return {
        "exact_map": exact_map,
        "segment_map": segment_map,
        "phrase_replacements": phrase_replacements,
        "token_replacements": token_replacements,
    }

def _candidate_texts(text: str) -> list[str]:
    candidates: list[str] = []
    def add_candidate(value: str) -> None:
        normalized = _cleanup_category_text(value)
        if normalized and normalized not in candidates:
            candidates.append(normalized)

    add_candidate(text)
    add_candidate(_normalize_to_englishish(text))

    # 同时尝试把路径分隔、连接词混写的情况归一化，尽量吃掉 “Phones与Electronics” 这类混合文本
    normalized = _cleanup_category_text(text).replace("与", " & ").replace("和", " & ").replace(" y ", " & ").replace(" and ", " & ")
    normalized = re.sub(r"\s*&\s*", " & ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip(" /")
    add_candidate(normalized)
    return candidates

def _localize_segment(segment: str) -> str:
    clean_segment = _cleanup_category_text(segment)
    if not clean_segment:
        return ""
    if _contains_chinese(clean_segment) and not _contains_latin(clean_segment):
        return clean_segment

    resources = _translation_resources()
    for candidate in _candidate_texts(clean_segment):
        exact = _lookup(resources["exact_map"], candidate)
        if exact:
            return exact
        exact_segment = _lookup(resources["segment_map"], candidate)
        if exact_segment:
            return exact_segment

        localized = _replace_case_insensitive(candidate, resources["phrase_replacements"])
        localized = _replace_case_insensitive(localized, resources["token_replacements"])
        if localized and localized != candidate:
            return localized

    return clean_segment

@lru_cache(maxsize=4096)
def localize_category_path(value: str | None) -> str:
    text = _cleanup_category_text(value)
    if not text:
        return ""
    if _contains_chinese(text) and not _contains_latin(text):
        return text

    resources = _translation_resources()
    for candidate in _candidate_texts(text):
        exact = _lookup(resources["exact_map"], candidate)
        if exact:
            return exact

    parts = [part.strip() for part in text.split("/") if part.strip()]
    if len(parts) <= 1:
        return _localize_segment(text)

    localized_parts = [_localize_segment(part) for part in parts]
    return _cleanup_category_text("/".join(localized_parts))

def localize_category_summary(value: str | None) -> str:
    items: list[str] = []
    seen: set[str] = set()
    for part in str(value or "").split("|"):
        localized = localize_category_path(part)
        if not localized or localized in seen:
            continue
        seen.add(localized)
        items.append(localized)
    return " | ".join(items)
