# -*- coding: utf-8 -*-
import os
import json
import argparse
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


def find_json_files(root_dir: Path) -> List[Path]:
    """Recursively find all .json files under the given root directory."""
    if not root_dir.exists():
        return []
    # 排除目录索引或聚合文件，例如 index.json
    return [
        p for p in root_dir.rglob("*.json")
        if p.is_file() and p.name.lower() != "index.json"
    ]


def load_json_file(path: Path) -> List[Dict[str, Any]]:
    """Load a JSON file robustly.

    Supports three formats:
    1) A single JSON object
    2) A JSON array of objects
    3) JSON Lines, one object per line
    """
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="ignore")

    text_stripped = text.strip()
    if not text_stripped:
        return []

    # Try array or single object first
    try:
        parsed = json.loads(text_stripped)
        if isinstance(parsed, dict):
            return [parsed]
        if isinstance(parsed, list):
            return [x for x in parsed if isinstance(x, dict)]
    except json.JSONDecodeError:
        pass

    # Fallback to JSON Lines
    records: List[Dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                records.append(obj)
        except json.JSONDecodeError:
            continue
    return records


def coalesce(d: Dict[str, Any], keys: List[str]) -> Optional[Any]:
    """Return the first non-empty value found for any of the given keys."""
    for key in keys:
        if key in d and d[key] not in (None, ""):
            return d[key]
    return None


def normalize_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a raw record to a standard schema suitable for analysis."""
    # Common alternative keys for each field
    date_keys = [
        "date", "时间", "发布日期", "发布日", "发布时间", "发文日期", "公示日期", "创建时间", "crawler_date",
        "publish_time", "original_publish_date",
    ]
    unit_keys = [
        "单位", "单位名称", "发布单位", "主办单位", "单位简称", "unit",
        "gongzhonghao", "source", "author",
    ]
    agency_keys = [
        "发文机关", "发布机构", "主管部门", "部门", "机构", "agency", "发布者",
        "gongzhonghao", "source", "author",
    ]
    title_keys = [
        "标题", "题目", "title", "文章标题",
    ]
    content_keys = [
        "内容", "正文", "文本", "article", "body", "context", "content",
    ]

    normalized: Dict[str, Any] = {}
    # 原始日期
    normalized["date_raw"] = coalesce(raw, date_keys)
    normalized["unit"] = coalesce(raw, unit_keys)
    normalized["agency"] = coalesce(raw, agency_keys)
    normalized["title"] = coalesce(raw, title_keys)
    normalized["content"] = coalesce(raw, content_keys)
    # 更细来源单位：优先 source，其次 gongzhonghao，再次 author
    normalized["source_unit"] = coalesce(raw, [
        "source", "gongzhonghao", "author", "来源", "公众号", "作者",
    ])

    # 记录来源路径，便于缺失日期时从路径中推断
    normalized["_source_path"] = raw.get("_source_path")

    return normalized


def compute_lengths(df: pd.DataFrame) -> pd.DataFrame:
    """Derive text length features for title and content."""
    df = df.copy()
    for col in ["title", "content"]:
        series = df[col].fillna("").astype(str)
        df[f"{col}_length_chars"] = series.str.len()
    return df


def classify_policy_content(df: pd.DataFrame) -> pd.DataFrame:
    """Classify policy content into meaningful categories."""
    df = df.copy()
    
    # 内容类型分类 - 基于标题和内容的更精确规则
    def classify_content_type(title: str, content: str) -> str:
        title_lower = title.lower()
        content_lower = content.lower()
        
        # 招聘信息类 - 优先级最高
        if any(kw in title_lower for kw in ["招聘", "招人", "人才", "岗位", "职位", "应聘", "求职", "招贤", "纳士"]):
            return "招聘信息"
        
        # 政策解读类
        elif any(kw in title_lower for kw in ["政策", "办法", "规定", "通知", "意见", "决定", "通告", "公示", "方案", "指南", "细则", "条例", "规章", "制度"]):
            return "政策解读"
        
        # 数据统计类
        elif any(kw in title_lower for kw in ["数据", "统计", "报告", "榜单", "排名", "指数", "指标", "分析", "调研", "调查"]):
            return "数据统计"
        
        # 专家观点类
        elif any(kw in title_lower for kw in ["专家", "论坛", "观点", "访谈", "对话", "解读", "分析", "评论", "看法", "见解", "思考"]):
            return "专家观点"
        
        # 案例分析类
        elif any(kw in title_lower for kw in ["案例", "精选", "实践", "经验", "做法", "典型", "示范", "样板", "成功", "创新"]):
            return "案例分析"
        
        # 行业动态类
        elif any(kw in title_lower for kw in ["动态", "新闻", "资讯", "报道", "消息", "快讯", "要闻", "热点", "最新", "发布", "出台"]):
            return "行业动态"
        
        # 历史回顾类
        elif any(kw in title_lower for kw in ["回眸", "回顾", "历史", "发展", "历程", "总结", "盘点", "梳理", "过去", "十年", "五年"]):
            return "历史回顾"
        
        # 基金相关类
        elif any(kw in title_lower for kw in ["基金", "引导基金", "股权投资", "投资", "融资", "资金", "资本", "金融"]):
            return "基金投资"
        
        # 产业政策类
        elif any(kw in title_lower for kw in ["产业", "行业", "企业", "发展", "制造", "服务", "农业", "工业", "商业", "振兴", "升级"]):
            return "产业政策"
        
        # 区域发展类
        elif any(kw in title_lower for kw in ["区域", "地方", "城市", "建设", "规划", "协调", "一体化", "都市圈", "城市群"]):
            return "区域发展"
        
        else:
            return "其他"
    
    # 主题领域分类 - 更精确的领域识别
    def classify_topic_area(title: str, content: str) -> str:
        text = (title + " " + content[:800]).lower()
        
        # 金融投资类
        if any(kw in text for kw in ["金融", "基金", "投资", "银行", "证券", "保险", "理财", "融资", "信贷", "股权", "债券", "期货", "信托", "引导基金", "创投", "风投"]):
            return "金融投资"
        
        # 科技创新类
        elif any(kw in text for kw in ["科技", "创新", "技术", "数字化", "人工智能", "互联网", "大数据", "云计算", "区块链", "5g", "物联网", "智能制造", "数字经济"]):
            return "科技创新"
        
        # 教育培训类
        elif any(kw in text for kw in ["教育", "培训", "人才", "高校", "学院", "学校", "学习", "知识", "技能", "培养", "在线教育", "职业教育"]):
            return "教育培训"
        
        # 环保生态类
        elif any(kw in text for kw in ["环保", "生态", "绿色", "可持续发展", "环境", "节能", "减排", "低碳", "清洁", "碳中和", "碳达峰"]):
            return "环保生态"
        
        # 区域发展类
        elif any(kw in text for kw in ["区域", "地方", "城市", "发展", "建设", "规划", "振兴", "协调", "一体化", "都市圈", "城市群", "京津冀", "长三角", "珠三角"]):
            return "区域发展"
        
        # 产业发展类
        elif any(kw in text for kw in ["产业", "行业", "企业", "经济", "发展", "制造", "服务", "农业", "工业", "商业", "新兴产业", "传统产业", "转型升级"]):
            return "产业发展"
        
        # 政府管理类
        elif any(kw in text for kw in ["政府", "政策", "管理", "服务", "改革", "制度", "机制", "体制", "治理", "监管", "审批", "简政放权"]):
            return "政府管理"
        
        # 社会民生类
        elif any(kw in text for kw in ["社会", "民生", "就业", "医疗", "养老", "住房", "交通", "文化", "体育", "健康", "社会保障", "公共服务"]):
            return "社会民生"
        
        # 基础设施建设类
        elif any(kw in text for kw in ["基建", "基础设施", "交通", "能源", "水利", "通信", "新基建", "重大项目", "工程建设"]):
            return "基础设施"
        
        else:
            return "其他领域"
    
    # 政策层级分类
    def classify_policy_level(title: str, content: str) -> str:
        text = (title + " " + content[:300]).lower()
        
        if any(kw in text for kw in ["国务院", "国家", "中央", "全国", "部委"]):
            return "国家级"
        elif any(kw in text for kw in ["省政府", "省级", "省", "自治区"]):
            return "省级"
        elif any(kw in text for kw in ["市政府", "市级", "市", "地区"]):
            return "市级"
        elif any(kw in text for kw in ["区政府", "区级", "区", "县", "县级"]):
            return "区县级"
        else:
            return "未明确"
    
    # 政策效力层级分类 - 基于政策类型和效力
    def classify_policy_effectiveness(title: str, content: str) -> str:
        text = (title + " " + content[:300]).lower()
        
        # 法律法规类 - 最高效力
        if any(kw in text for kw in ["法律", "法规", "条例", "规章", "规定", "办法", "细则", "决定", "命令"]):
            return "法律法规"
        
        # 政策文件类 - 中等效力
        elif any(kw in text for kw in ["政策", "意见", "通知", "公告", "通告", "公示", "方案", "计划", "规划", "纲要"]):
            return "政策文件"
        
        # 指导性文件类 - 较低效力
        elif any(kw in text for kw in ["指南", "指引", "建议", "倡议", "倡议书", "倡议函", "倡议信", "倡议书", "倡议函", "倡议信"]):
            return "指导性文件"
        
        # 解读说明类 - 解释性内容
        elif any(kw in text for kw in ["解读", "说明", "解释", "释义", "注释", "注解", "备注", "说明", "解释", "释义", "注释", "注解", "备注"]):
            return "解读说明"
        
        # 实施配套类 - 执行性内容
        elif any(kw in text for kw in ["实施", "执行", "落实", "贯彻", "推进", "推动", "促进", "支持", "鼓励", "引导", "配套", "措施", "举措"]):
            return "实施配套"
        
        else:
            return "其他类型"
    
    titles = df["title"].fillna("").astype(str)
    contents = df["content"].fillna("").astype(str)
    
    df["content_type"] = [classify_content_type(t, c) for t, c in zip(titles, contents)]
    df["topic_area"] = [classify_topic_area(t, c) for t, c in zip(titles, contents)]
    df["policy_level"] = [classify_policy_level(t, c) for t, c in zip(titles, contents)]
    df["policy_effectiveness"] = [classify_policy_effectiveness(t, c) for t, c in zip(titles, contents)]
    
    return df
    
    return df


def classify_agency_category(agency: str) -> str:
    """对提取到的发文机关进行分类"""
    if not agency or agency.strip() == "":
        return "未提取到"
    
    agency_lower = agency.lower()
    
    # 国家级机构分类 - 优先检查具体的国家级机构名称
    if any(kw in agency_lower for kw in ["国务院", "国家发改委", "国家财政部", "国家教育部", "国家科技部", "国家工信部", 
                                        "国家人社部", "国家自然资源部", "国家生态环境部", "国家住建部", "国家交通运输部",
                                        "国家水利部", "国家农业农村部", "国家商务部", "国家文旅部", "国家卫健委", 
                                        "国家应急管理部", "国家审计署", "国家税务总局", "国家市场监管总局",
                                        "国家海关总署", "中国人民银行", "中国银保监会", "中国证监会", "国家网信办", 
                                        "国家统计局", "国家金融监管局", "国家发展改革委"]):
        if any(kw in agency_lower for kw in ["发改委", "发展改革委", "发展改革部"]):
            return "国家级-发展改革"
        elif any(kw in agency_lower for kw in ["财政部", "财政"]):
            return "国家级-财政"
        elif any(kw in agency_lower for kw in ["教育部", "教育"]):
            return "国家级-教育"
        elif any(kw in agency_lower for kw in ["科技部", "科技"]):
            return "国家级-科技"
        elif any(kw in agency_lower for kw in ["工信部", "工信", "工业信息化"]):
            return "国家级-工信"
        elif any(kw in agency_lower for kw in ["人社部", "人社", "人力资源和社会保障"]):
            return "国家级-人社"
        elif any(kw in agency_lower for kw in ["自然资源部", "自然资源"]):
            return "国家级-自然资源"
        elif any(kw in agency_lower for kw in ["生态环境部", "生态环境", "环保"]):
            return "国家级-生态环境"
        elif any(kw in agency_lower for kw in ["住建部", "住建", "住房城乡建设"]):
            return "国家级-住建"
        elif any(kw in agency_lower for kw in ["交通运输部", "交通运输", "交通"]):
            return "国家级-交通运输"
        elif any(kw in agency_lower for kw in ["水利部", "水利"]):
            return "国家级-水利"
        elif any(kw in agency_lower for kw in ["农业农村部", "农业农村", "农业"]):
            return "国家级-农业农村"
        elif any(kw in agency_lower for kw in ["商务部", "商务"]):
            return "国家级-商务"
        elif any(kw in agency_lower for kw in ["文旅部", "文旅", "文化旅游"]):
            return "国家级-文化旅游"
        elif any(kw in agency_lower for kw in ["卫健委", "卫生健康", "卫生"]):
            return "国家级-卫生健康"
        elif any(kw in agency_lower for kw in ["应急管理部", "应急管理", "应急"]):
            return "国家级-应急管理"
        elif any(kw in agency_lower for kw in ["审计署", "审计"]):
            return "国家级-审计"
        elif any(kw in agency_lower for kw in ["税务总局", "税务", "国税"]):
            return "国家级-税务"
        elif any(kw in agency_lower for kw in ["市场监管总局", "市场监管", "市场"]):
            return "国家级-市场监管"
        elif any(kw in agency_lower for kw in ["海关总署", "海关"]):
            return "国家级-海关"
        elif any(kw in agency_lower for kw in ["人民银行", "央行", "银行"]):
            return "国家级-金融"
        elif any(kw in agency_lower for kw in ["银保监会", "证监会", "金融监管"]):
            return "国家级-金融监管"
        elif any(kw in agency_lower for kw in ["网信办", "网信"]):
            return "国家级-网信"
        elif any(kw in agency_lower for kw in ["统计局", "统计"]):
            return "国家级-统计"
        else:
            return "国家级-其他"
    
    # 检查单独的"财政部"、"中国人民银行"等国家级机构
    elif any(kw in agency_lower for kw in ["财政部", "教育部", "科技部", "工信部", "人社部", "自然资源部",
                                          "生态环境部", "住建部", "交通运输部", "水利部", "农业农村部", "商务部",
                                          "文旅部", "卫健委", "应急管理部", "审计署", "税务总局",
                                          "市场监管总局", "海关总署", "人民银行", "银保监会", "证监会", "网信办",
                                          "统计局", "金融监管局"]):
        if any(kw in agency_lower for kw in ["发改委", "发展改革委", "发展改革部"]):
            return "国家级-发展改革"
        elif any(kw in agency_lower for kw in ["财政部", "财政"]):
            return "国家级-财政"
        elif any(kw in agency_lower for kw in ["教育部", "教育"]):
            return "国家级-教育"
        elif any(kw in agency_lower for kw in ["科技部", "科技"]):
            return "国家级-科技"
        elif any(kw in agency_lower for kw in ["工信部", "工信", "工业信息化"]):
            return "国家级-工信"
        elif any(kw in agency_lower for kw in ["人社部", "人社", "人力资源和社会保障"]):
            return "国家级-人社"
        elif any(kw in agency_lower for kw in ["自然资源部", "自然资源"]):
            return "国家级-自然资源"
        elif any(kw in agency_lower for kw in ["生态环境部", "生态环境", "环保"]):
            return "国家级-生态环境"
        elif any(kw in agency_lower for kw in ["住建部", "住建", "住房城乡建设"]):
            return "国家级-住建"
        elif any(kw in agency_lower for kw in ["交通运输部", "交通运输", "交通"]):
            return "国家级-交通运输"
        elif any(kw in agency_lower for kw in ["水利部", "水利"]):
            return "国家级-水利"
        elif any(kw in agency_lower for kw in ["农业农村部", "农业农村", "农业"]):
            return "国家级-农业农村"
        elif any(kw in agency_lower for kw in ["商务部", "商务"]):
            return "国家级-商务"
        elif any(kw in agency_lower for kw in ["文旅部", "文旅", "文化旅游"]):
            return "国家级-文化旅游"
        elif any(kw in agency_lower for kw in ["卫健委", "卫生健康", "卫生"]):
            return "国家级-卫生健康"
        elif any(kw in agency_lower for kw in ["应急管理部", "应急管理", "应急"]):
            return "国家级-应急管理"
        elif any(kw in agency_lower for kw in ["审计署", "审计"]):
            return "国家级-审计"
        elif any(kw in agency_lower for kw in ["税务总局", "税务", "国税"]):
            return "国家级-税务"
        elif any(kw in agency_lower for kw in ["市场监管总局", "市场监管", "市场"]):
            return "国家级-市场监管"
        elif any(kw in agency_lower for kw in ["海关总署", "海关"]):
            return "国家级-海关"
        elif any(kw in agency_lower for kw in ["人民银行", "央行", "银行"]):
            return "国家级-金融"
        elif any(kw in agency_lower for kw in ["银保监会", "证监会", "金融监管"]):
            return "国家级-金融监管"
        elif any(kw in agency_lower for kw in ["网信办", "网信"]):
            return "国家级-网信"
        elif any(kw in agency_lower for kw in ["统计局", "统计"]):
            return "国家级-统计"
        else:
            return "国家级-其他"
    
    # 检查包含"国家"、"中央"、"全国"的机构
    elif any(kw in agency_lower for kw in ["国务院", "国家", "中央", "全国"]):
        return "国家级-其他"
    
    # 省级机构分类
    elif any(kw in agency_lower for kw in ["省政府", "省委", "省级", "省", "自治区"]):
        if any(kw in agency_lower for kw in ["发改委", "发展改革委", "发展改革"]):
            return "省级-发展改革"
        elif any(kw in agency_lower for kw in ["财政厅", "财政"]):
            return "省级-财政"
        elif any(kw in agency_lower for kw in ["教育厅", "教育"]):
            return "省级-教育"
        elif any(kw in agency_lower for kw in ["科技厅", "科技"]):
            return "省级-科技"
        elif any(kw in agency_lower for kw in ["工信厅", "工信", "工业信息化"]):
            return "省级-工信"
        elif any(kw in agency_lower for kw in ["人社厅", "人社", "人力资源和社会保障"]):
            return "省级-人社"
        elif any(kw in agency_lower for kw in ["自然资源厅", "自然资源"]):
            return "省级-自然资源"
        elif any(kw in agency_lower for kw in ["生态环境厅", "生态环境", "环保"]):
            return "省级-生态环境"
        elif any(kw in agency_lower for kw in ["住建厅", "住建", "住房城乡建设"]):
            return "省级-住建"
        elif any(kw in agency_lower for kw in ["交通运输厅", "交通运输", "交通"]):
            return "省级-交通运输"
        elif any(kw in agency_lower for kw in ["水利厅", "水利"]):
            return "省级-水利"
        elif any(kw in agency_lower for kw in ["农业农村厅", "农业农村", "农业"]):
            return "省级-农业农村"
        elif any(kw in agency_lower for kw in ["商务厅", "商务"]):
            return "省级-商务"
        elif any(kw in agency_lower for kw in ["文旅厅", "文旅", "文化旅游"]):
            return "省级-文化旅游"
        elif any(kw in agency_lower for kw in ["卫健委", "卫生健康", "卫生"]):
            return "省级-卫生健康"
        elif any(kw in agency_lower for kw in ["应急管理厅", "应急管理", "应急"]):
            return "省级-应急管理"
        elif any(kw in agency_lower for kw in ["审计厅", "审计"]):
            return "省级-审计"
        elif any(kw in agency_lower for kw in ["国资委", "国资", "国有资产"]):
            return "省级-国资"
        elif any(kw in agency_lower for kw in ["税务局", "税务", "地税"]):
            return "省级-税务"
        elif any(kw in agency_lower for kw in ["市场监管局", "市场监管", "市场"]):
            return "省级-市场监管"
        elif any(kw in agency_lower for kw in ["金融监管局", "金融监管", "金融"]):
            return "省级-金融监管"
        else:
            return "省级-其他"
    
    # 市级机构分类
    elif any(kw in agency_lower for kw in ["市政府", "市委", "市级", "市", "地区"]):
        if any(kw in agency_lower for kw in ["发改委", "发展改革委", "发展改革"]):
            return "市级-发展改革"
        elif any(kw in agency_lower for kw in ["财政局", "财政"]):
            return "市级-财政"
        elif any(kw in agency_lower for kw in ["教育局", "教育"]):
            return "市级-教育"
        elif any(kw in agency_lower for kw in ["科技局", "科技"]):
            return "市级-科技"
        elif any(kw in agency_lower for kw in ["工信局", "工信", "工业信息化"]):
            return "市级-工信"
        elif any(kw in agency_lower for kw in ["人社局", "人社", "人力资源和社会保障"]):
            return "市级-人社"
        elif any(kw in agency_lower for kw in ["自然资源局", "自然资源"]):
            return "市级-自然资源"
        elif any(kw in agency_lower for kw in ["生态环境局", "生态环境", "环保"]):
            return "市级-生态环境"
        elif any(kw in agency_lower for kw in ["住建局", "住建", "住房城乡建设"]):
            return "市级-住建"
        elif any(kw in agency_lower for kw in ["交通运输局", "交通运输", "交通"]):
            return "市级-交通运输"
        elif any(kw in agency_lower for kw in ["水利局", "水利"]):
            return "市级-水利"
        elif any(kw in agency_lower for kw in ["农业农村局", "农业农村", "农业"]):
            return "市级-农业农村"
        elif any(kw in agency_lower for kw in ["商务局", "商务"]):
            return "市级-商务"
        elif any(kw in agency_lower for kw in ["文旅局", "文旅", "文化旅游"]):
            return "市级-文化旅游"
        elif any(kw in agency_lower for kw in ["卫健委", "卫生健康", "卫生"]):
            return "市级-卫生健康"
        elif any(kw in agency_lower for kw in ["应急管理局", "应急管理", "应急"]):
            return "市级-应急管理"
        elif any(kw in agency_lower for kw in ["审计局", "审计"]):
            return "市级-审计"
        elif any(kw in agency_lower for kw in ["国资委", "国资", "国有资产"]):
            return "市级-国资"
        elif any(kw in agency_lower for kw in ["税务局", "税务", "地税"]):
            return "市级-税务"
        elif any(kw in agency_lower for kw in ["市场监管局", "市场监管", "市场"]):
            return "市级-市场监管"
        elif any(kw in agency_lower for kw in ["金融监管局", "金融监管", "金融"]):
            return "市级-金融监管"
        else:
            return "市级-其他"
    
    # 开发区/园区分类 - 需要放在区县级之前，避免被误分类
    elif any(kw in agency_lower for kw in ["开发区", "高新区", "经开区", "园区", "新区", "自贸区", "保税区", "示范区", "试验区", "管委会"]):
        if any(kw in agency_lower for kw in ["高新区", "高新"]):
            return "开发区-高新区"
        elif any(kw in agency_lower for kw in ["经开区", "经济开发区"]):
            return "开发区-经开区"
        elif any(kw in agency_lower for kw in ["自贸区", "自贸"]):
            return "开发区-自贸区"
        elif any(kw in agency_lower for kw in ["保税区", "保税"]):
            return "开发区-保税区"
        elif any(kw in agency_lower for kw in ["示范区", "示范"]):
            return "开发区-示范区"
        elif any(kw in agency_lower for kw in ["试验区", "试验"]):
            return "开发区-试验区"
        else:
            return "开发区-其他"
    
    # 区县级机构分类
    elif any(kw in agency_lower for kw in ["区政府", "区委", "区级", "区", "县政府", "县委", "县级", "县"]):
        if any(kw in agency_lower for kw in ["发改委", "发展改革委", "发展改革"]):
            return "区县级-发展改革"
        elif any(kw in agency_lower for kw in ["财政局", "财政"]):
            return "区县级-财政"
        elif any(kw in agency_lower for kw in ["教育局", "教育"]):
            return "区县级-教育"
        elif any(kw in agency_lower for kw in ["科技局", "科技"]):
            return "区县级-科技"
        elif any(kw in agency_lower for kw in ["工信局", "工信", "工业信息化"]):
            return "区县级-工信"
        elif any(kw in agency_lower for kw in ["人社局", "人社", "人力资源和社会保障"]):
            return "区县级-人社"
        elif any(kw in agency_lower for kw in ["自然资源局", "自然资源"]):
            return "区县级-自然资源"
        elif any(kw in agency_lower for kw in ["生态环境局", "生态环境", "环保"]):
            return "区县级-生态环境"
        elif any(kw in agency_lower for kw in ["住建局", "住建", "住房城乡建设"]):
            return "区县级-住建"
        elif any(kw in agency_lower for kw in ["交通运输局", "交通运输", "交通"]):
            return "区县级-交通运输"
        elif any(kw in agency_lower for kw in ["水利局", "水利"]):
            return "区县级-水利"
        elif any(kw in agency_lower for kw in ["农业农村局", "农业农村", "农业"]):
            return "区县级-农业农村"
        elif any(kw in agency_lower for kw in ["商务局", "商务"]):
            return "区县级-商务"
        elif any(kw in agency_lower for kw in ["文旅局", "文旅", "文化旅游"]):
            return "区县级-文化旅游"
        elif any(kw in agency_lower for kw in ["卫健委", "卫生健康", "卫生"]):
            return "区县级-卫生健康"
        elif any(kw in agency_lower for kw in ["应急管理局", "应急管理", "应急"]):
            return "区县级-应急管理"
        elif any(kw in agency_lower for kw in ["审计局", "审计"]):
            return "区县级-审计"
        elif any(kw in agency_lower for kw in ["国资委", "国资", "国有资产"]):
            return "区县级-国资"
        elif any(kw in agency_lower for kw in ["税务局", "税务", "地税"]):
            return "区县级-税务"
        elif any(kw in agency_lower for kw in ["市场监管局", "市场监管", "市场"]):
            return "区县级-市场监管"
        elif any(kw in agency_lower for kw in ["金融监管局", "金融监管", "金融"]):
            return "区县级-金融监管"
        else:
            return "区县级-其他"
    
    # 其他特殊机构分类（更精准的分类）
    elif any(kw in agency_lower for kw in ["协会", "学会", "商会", "联合会", "促进会", "研究会", "基金会", "慈善"]):
        return "社会组织"
    elif any(kw in agency_lower for kw in ["大学", "学院", "学校", "高校", "研究所", "研究院", "实验室", "智库"]):
        return "教育科研"
    elif any(kw in agency_lower for kw in ["企业", "公司", "集团", "股份", "有限", "责任", "合伙", "独资", "私营", "民营", "外资", "合资"]):
        return "企业机构"
    elif any(kw in agency_lower for kw in ["媒体", "报社", "电视台", "广播", "网站", "平台", "网络", "新媒体", "自媒体"]):
        return "媒体机构"
    elif any(kw in agency_lower for kw in ["银行", "证券", "保险", "基金", "投资", "信托", "租赁", "理财", "财富管理", "私募", "公募", "创投", "风投"]):
        return "金融机构"
    elif any(kw in agency_lower for kw in ["医院", "诊所", "药房", "药店", "医疗", "卫生", "健康"]):
        return "医疗卫生"
    elif any(kw in agency_lower for kw in ["图书馆", "博物馆", "展览馆", "美术馆", "剧院", "电影院", "文化", "体育"]):
        return "文化体育"
    elif any(kw in agency_lower for kw in ["公园", "景区", "旅游区", "度假村", "旅游", "酒店", "餐饮", "娱乐"]):
        return "旅游服务"
    elif any(kw in agency_lower for kw in ["交易所", "交易中心", "拍卖行", "公证处", "律师事务所", "会计师事务所", "评估机构", "认证机构", "检测机构"]):
        return "中介服务"
    elif any(kw in agency_lower for kw in ["咨询", "顾问", "代理", "经纪", "中介", "服务", "外包"]):
        return "咨询服务"
    elif any(kw in agency_lower for kw in ["技术", "研发", "设计", "制造", "生产", "加工", "软件", "硬件", "系统", "平台", "应用"]):
        return "技术研发"
    elif any(kw in agency_lower for kw in ["商业", "贸易", "进出口", "物流", "快递", "运输", "仓储", "配送", "零售", "批发", "连锁"]):
        return "商业贸易"
    elif any(kw in agency_lower for kw in ["房地产", "建筑", "装修", "装饰", "家具", "家电", "汽车", "交通"]):
        return "房地产建筑"
    elif any(kw in agency_lower for kw in ["新能源", "新材料", "生物", "医药", "环保", "生态", "绿色", "节能", "减排"]):
        return "新兴产业"
    elif any(kw in agency_lower for kw in ["创业", "创新", "孵化", "加速", "众创", "众包", "众筹", "众扶", "产业园区", "科技园区", "创业园区"]):
        return "创业创新"
    
    # 如果还是无法分类，尝试模糊匹配
    else:
        # 检查是否包含机构类型关键词
        if any(kw in agency_lower for kw in ["政府", "部", "委", "厅", "局", "办", "署", "会", "社", "院", "中心", "管委会"]):
            return "其他政府机构"
        elif any(kw in agency_lower for kw in ["企业", "公司", "集团", "股份", "有限", "责任", "合伙", "独资", "私营", "民营", "外资", "合资"]):
            return "其他企业机构"
        elif any(kw in agency_lower for kw in ["银行", "证券", "保险", "基金", "投资", "信托", "租赁"]):
            return "其他金融机构"
        elif any(kw in agency_lower for kw in ["大学", "学院", "学校", "高校", "研究所", "研究院", "实验室"]):
            return "其他教育科研"
        elif any(kw in agency_lower for kw in ["媒体", "报社", "电视台", "广播", "网站", "平台"]):
            return "其他媒体机构"
        elif any(kw in agency_lower for kw in ["协会", "学会", "商会", "联合会", "促进会", "研究会"]):
            return "其他社会组织"
        else:
            return "其他机构"


def classify_unit_nature(agency: str) -> str:
    """分类单位性质：政府单位 vs 市场单位 - 精准优化版"""
    if not agency or agency.strip() == "":
        return "未提供"
    
    agency_lower = agency.lower()
    
    # 如果机构名称太短（少于2个字符），尝试从其他信息推断
    if len(agency.strip()) < 2:
        return "未提供"
    
    # 政府单位关键词（精准分类）
    government_keywords = [
        # 核心政府机构（最高优先级）
        "政府", "国务院", "部", "委", "厅", "局", "办", "署", "会", "社", "院",
        "发改委", "发展改革", "财政", "教育", "科技", "工信", "人社", "自然资源", 
        "生态环境", "住建", "交通运输", "水利", "农业农村", "商务", "文旅", "卫健委",
        "应急管理", "审计", "税务", "市场监管", "海关", "人民银行", "银保监会", 
        "证监会", "网信办", "统计局", "金融监管", "国资委", "国资", "国有资产",
        
        # 党委系统
        "党委", "省委", "市委", "区委", "县委", "组织部", "宣传部", "统战部", "政法委",
        
        # 人大政协
        "人大", "政协", "人大常委会", "政协委员会",
        
        # 司法机关
        "法院", "检察院", "公安", "司法", "监狱", "看守所",
        
        # 事业单位（政府性质）
        "事业单位", "公立", "公办", "官方", "行政", "管理", "监督", "执法",
        
        # 开发区管委会
        "管委会", "开发区", "高新区", "经开区", "新区", "自贸区", "保税区", "示范区", "试验区",
        
        # 政府服务机构
        "办公室", "办公厅", "管理局", "管理处", "管理委员会", "领导小组", "工作小组",
        "指挥部", "指挥部办公室", "协调小组", "联席会议", "议事协调机构",
        "直属机构", "派出机构", "派驻机构", "派出单位", "派驻单位",
        "公共机构", "公共服务", "公共管理", "公共服务机构",
        "行政服务中心", "政务服务中心", "便民服务中心", "市民服务中心",
        
        # 政府专业中心
        "信息中心", "数据中心", "技术中心", "服务中心", "管理中心", "监督中心",
        "检测中心", "认证中心", "评估中心", "研究中心", "培训中心", "教育中心",
        "医疗中心", "卫生中心", "疾控中心", "妇幼中心", "计生中心",
        "文化中心", "体育中心", "科技中心", "创新中心", "创业中心",
        "人才中心", "就业中心", "社保中心", "医保中心", "公积金中心",
        "交易中心", "采购中心", "招标中心", "拍卖中心", "产权中心",
        "登记中心", "注册中心", "备案中心", "审批中心", "许可中心",
        
        # 政府执法机构
        "执法大队", "执法支队", "执法中队", "执法分队", "执法站", "执法所",
        "监督所", "监督站", "监督大队", "监督支队", "监督中队",
        "检查站", "检查所", "检查大队", "检查支队", "检查中队",
        "管理站", "管理所", "管理大队", "管理支队", "管理中队",
        "服务站", "服务所", "服务大队", "服务支队", "服务中队",
        "工作站", "工作所", "工作大队", "工作支队", "工作中队",
        
        # 政府派出机构
        "办事处", "代表处", "联络处", "联络站", "联络所",
        "分站", "分所", "分中心", "分处", "分局", "分厅", "分办",
        "总站", "总所", "总中心", "总处", "总局", "总厅", "总办",
        "直属站", "直属所", "直属中心", "直属处", "直属局", "直属厅", "直属办",
        "派出站", "派出所", "派出中心", "派出处", "派出局", "派出厅", "派出办",
        "派驻站", "派驻所", "派驻中心", "派驻处", "派驻局", "派驻厅", "派驻办"
    ]
    
    # 市场单位关键词（精准分类）
    market_keywords = [
        # 企业机构（最高优先级）
        "企业", "公司", "集团", "股份", "有限", "责任", "合伙", "独资", "私营", "民营",
        "外资", "合资", "上市公司", "控股", "投资", "资本", "基金", "资产管理",
        
        # 金融机构（市场化）
        "银行", "证券", "保险", "信托", "租赁", "期货", "期权", "理财", "财富管理",
        "私募", "公募", "创投", "风投", "天使投资", "股权投资", "债权投资",
        
        # 中介服务机构
        "咨询", "顾问", "评估", "审计", "会计", "律师", "公证", "认证", "检测",
        "代理", "经纪", "中介", "服务", "外包",
        
        # 媒体机构
        "媒体", "报社", "电视台", "广播", "网站", "平台", "网络", "新媒体", "自媒体",
        
        # 社会组织（市场化运作）
        "协会", "学会", "商会", "联合会", "促进会", "研究会", "基金会", "慈善",
        
        # 教育科研（市场化）
        "私立", "民办", "培训", "教育机构", "研究机构", "实验室", "智库", "研究院",
        
        # 商业贸易
        "商业", "贸易", "进出口", "物流", "快递", "运输", "仓储", "配送",
        "零售", "批发", "连锁", "加盟", "特许", "品牌", "商标", "专利",
        
        # 技术研发
        "技术", "研发", "设计", "制造", "生产", "加工", "装配", "组装",
        "软件", "硬件", "系统", "平台", "应用", "程序", "网站", "网页",
        "网络", "互联网", "移动", "智能", "数字", "信息", "数据", "云计算",
        "人工智能", "机器学习", "深度学习", "区块链", "物联网", "5g", "6g",
        
        # 新兴产业
        "新能源", "新材料", "生物", "医药", "医疗", "健康", "养老", "康复",
        "旅游", "酒店", "餐饮", "娱乐", "文化", "体育", "健身", "美容",
        "房地产", "建筑", "装修", "装饰", "家具", "家电", "汽车", "交通",
        
        # 新金融业态
        "金融科技", "互联网金融", "移动支付", "数字货币", "虚拟货币",
        
        # 新经济模式
        "共享经济", "平台经济", "数字经济", "新经济", "新业态", "新模式",
        "创业", "创新", "孵化", "加速", "众创", "众包", "众筹", "众扶",
        
        # 产业园区（市场化）
        "产业园区", "科技园区", "创业园区", "孵化园区", "加速园区",
        "产业基地", "科技基地", "创业基地", "孵化基地", "加速基地",
        "产业联盟", "科技联盟", "创业联盟", "孵化联盟", "加速联盟",
        "产业基金", "科技基金", "创业基金", "孵化基金", "加速基金",
        "产业投资", "科技投资", "创业投资", "孵化投资", "加速投资",
        "产业服务", "科技服务", "创业服务", "孵化服务", "加速服务",
        "产业平台", "科技平台", "创业平台", "孵化平台", "加速平台",
        "产业生态", "科技生态", "创业生态", "孵化生态", "加速生态",
        
        # 营销推广
        "销售", "营销", "推广", "广告", "宣传", "策划", "创意", "设计"
    ]
    
    # 混合性质关键词（需要特殊处理）
    mixed_keywords = [
        # 可能既是政府又是市场的机构
        "大学", "学院", "学校", "高校", "研究所", "研究院", "实验室",
        "医院", "诊所", "药房", "药店",
        "图书馆", "博物馆", "展览馆", "美术馆", "剧院", "电影院",
        "公园", "景区", "旅游区", "度假村",
        "银行", "信用社", "农村信用社", "城市信用社",
        "保险公司", "证券公司", "基金公司",
        "交易所", "交易中心", "拍卖行",
        "公证处", "律师事务所", "会计师事务所",
        "评估机构", "认证机构", "检测机构",
        "媒体", "报社", "电视台", "广播台", "网站", "平台"
    ]
    
    # 优先检查混合性质
    if any(kw in agency_lower for kw in mixed_keywords):
        # 进一步判断：如果包含政府关键词，则为政府单位；否则为市场单位
        if any(kw in agency_lower for kw in ["政府", "公立", "公办", "官方", "行政", "部", "委", "厅", "局", "办", "署", "会", "社", "院"]):
            return "政府单位"
        else:
            return "市场单位"
    
    # 判断是否为政府单位
    if any(kw in agency_lower for kw in government_keywords):
        return "政府单位"
    
    # 判断是否为市场单位
    elif any(kw in agency_lower for kw in market_keywords):
        return "市场单位"
    
    # 如果还是无法判断，尝试模糊匹配
    else:
        # 检查是否包含机构类型关键词
        if any(kw in agency_lower for kw in ["政府", "部", "委", "厅", "局", "办", "署", "会", "社", "院", "中心", "管委会", "办公室", "管理局", "管理处"]):
            return "政府单位"
        elif any(kw in agency_lower for kw in ["企业", "公司", "集团", "股份", "有限", "责任", "合伙", "独资", "私营", "民营", "外资", "合资", "银行", "证券", "保险", "基金", "投资", "信托", "租赁"]):
            return "市场单位"
        elif any(kw in agency_lower for kw in ["大学", "学院", "学校", "高校", "研究所", "研究院", "实验室", "智库", "医院", "诊所", "药房", "药店", "媒体", "报社", "电视台", "广播", "网站", "平台", "协会", "学会", "商会", "联合会", "促进会", "研究会", "基金会", "慈善"]):
            return "市场单位"
        elif any(kw in agency_lower for kw in ["技术", "研发", "设计", "制造", "生产", "加工", "软件", "硬件", "系统", "平台", "应用", "商业", "贸易", "进出口", "物流", "快递", "运输", "仓储", "配送", "零售", "批发", "连锁", "房地产", "建筑", "装修", "装饰", "家具", "家电", "汽车", "交通", "新能源", "新材料", "生物", "医药", "环保", "生态", "绿色", "节能", "减排", "创业", "创新", "孵化", "加速", "众创", "众包", "众筹", "众扶", "产业园区", "科技园区", "创业园区"]):
            return "市场单位"
        else:
            return "其他机构"


def derive_additional_fields(df: pd.DataFrame) -> pd.DataFrame:
    """Derive additional fields from existing data."""
    df = df.copy()
    
    def normalize_agency_name(agency: str) -> str:
        """标准化机构名称"""
        if not agency:
            return ""
        
        # 清理名称
        agency = agency.strip()
        agency = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', '', agency)  # 只保留中文、英文、数字
        
        # 去除常见的后缀词
        agency = re.sub(r'(关于|印发|发布|出台|实施|通知|意见|办法|规定|决定|公告|通告|公示|的|等)$', '', agency)
        
        # 限制长度
        if len(agency) > 25:
            agency = agency[:25]
        
        return agency
    
    def extract_agency(title: str, content: str) -> str:
        """从标题和内容中提取发文机关 - 金融学优化版"""
        text = title + " " + content[:5000]  # 扩大搜索范围
        
        # 金融学角度的机构关键词列表 - 按重要性和频率排序
        agency_keywords = [
            # 金融监管机构（最高优先级）
            "中国人民银行", "央行", "银保监会", "中国银保监会", "证监会", "中国证监会", 
            "国家金融监管局", "金融监管局", "外汇管理局", "国家外汇管理局",
            
            # 财政金融部门（高优先级）
            "财政部", "国家财政部", "省财政厅", "市财政局", "区财政局", "县财政局",
            "国资委", "国家国资委", "省国资委", "市国资委", "区国资委",
            "税务总局", "国家税务总局", "省税务局", "市税务局", "区税务局",
            
            # 发展改革部门（高优先级）
            "发改委", "国家发改委", "国家发展改革委", "省发改委", "市发改委", "区发改委",
            "发展改革委", "发展改革局",
            
            # 国务院及各部委（高优先级）
            "国务院", "国家发改委", "国家财政部", "国家教育部", "国家科技部", "国家工信部", 
            "国家人社部", "国家自然资源部", "国家生态环境部", "国家住建部", "国家交通运输部",
            "国家水利部", "国家农业农村部", "国家商务部", "国家文旅部", "国家卫健委", 
            "国家应急管理部", "国家审计署", "国家国资委", "国家税务总局", "国家市场监管总局",
            "国家海关总署", "国家网信办", "国家统计局", "国家金融监管局",
            
            # 省级机构
            "省政府", "省委", "省发改委", "省财政厅", "省教育厅", "省科技厅", "省工信厅",
            "省人社厅", "省自然资源厅", "省生态环境厅", "省住建厅", "省交通运输厅",
            "省水利厅", "省农业农村厅", "省商务厅", "省文旅厅", "省卫健委", "省应急管理厅",
            "省审计厅", "省国资委", "省税务局", "省市场监管局", "省金融监管局", "省发展改革委",
            
            # 市级机构
            "市政府", "市委", "市发改委", "市财政局", "市教育局", "市科技局", "市工信局",
            "市人社局", "市自然资源局", "市生态环境局", "市住建局", "市交通运输局",
            "市水利局", "市农业农村局", "市商务局", "市文旅局", "市卫健委", "市应急管理局",
            "市审计局", "市国资委", "市税务局", "市市场监管局", "市金融监管局", "市发展改革委",
            
            # 区县级机构
            "区政府", "区委", "县政府", "县委", "区发改委", "区财政局", "区教育局",
            "区科技局", "区工信局", "区人社局", "区自然资源局", "区生态环境局",
            "区住建局", "区交通运输局", "区水利局", "区农业农村局", "区商务局",
            "区文旅局", "区卫健委", "区应急管理局", "区审计局", "区国资委",
            "区税务局", "区市场监管局", "区金融监管局", "区发展改革委",
            
            # 开发区和特殊区域
            "开发区管委会", "高新区管委会", "经开区管委会", "园区管委会", "新区管委会",
            "自贸区管委会", "保税区管委会", "示范区管委会", "试验区管委会",
            "高新区", "经开区", "自贸区", "保税区", "示范区", "试验区",
            
            # 通用机构类型
            "发改委", "财政部", "教育部", "科技部", "工信部", "人社部", "自然资源部",
            "生态环境部", "住建部", "交通运输部", "水利部", "农业农村部", "商务部",
            "文旅部", "卫健委", "应急管理部", "审计署", "国资委", "税务总局",
            "市场监管总局", "海关总署", "网信办", "统计局", "金融监管局",
            "财政厅", "教育厅", "科技厅", "工信厅", "人社厅", "自然资源厅", "生态环境厅", 
            "住建厅", "交通运输厅", "水利厅", "农业农村厅", "商务厅", "文旅厅", "卫健委", 
            "应急管理厅", "审计厅", "国资委", "税务局", "市场监管局", "金融监管局",
            "发展改革委", "发展改革厅"
        ]
        
        # 金融学优化的匹配模式 - 按优先级排序（新增更强的"来源/发布单位/文号/括注"模式）
        patterns = [
            # 金融监管机构专用
            r"(中国人民银行|央行|银保监会|中国银保监会|证监会|中国证监会|国家金融监管局|金融监管局|外汇管理局|国家外汇管理局)",
            # 财政/国资/税务
            r"(财政部|国家财政部|省财政厅|市财政局|区财政局|县财政局|国资委|国家国资委|省国资委|市国资委|区国资委|税务总局|国家税务总局|省税务局|市税务局|区税务局)",
            # 常见"来源/发布单位/发文机关/主办/承办/协办"声明
            r"(?:来源|发布|发文|发布机关|发文机关|发布单位|发文单位|主办单位|承办单位|协办单位)[：:]\s*([^，。；！？\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))",
            # 文号常与机关并列出现：XX机关〔YYYY〕XX号
            r"([^，。；！？\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))[^\n]{0,15}[〔\[]?20\d{2}(?:\]|〕)[^\n]{0,10}号",
            # 括注出现机关：标题或正文出现（XX机关）
            r"[（(]([^（()）\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))[)）]",
            # "XX机关关于……的通知/意见/办法/规定/公告/通告/公示"
            r"([^，。；！？\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))[^，。；！？\n]{0,20}(?:关于|有关)[^，。；！？\n]{0,40}(?:通知|意见|办法|规定|公告|通告|公示)",
            # 通用直接匹配 + 发布动作词
            r"([^，。；！？\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))[^，。；！？\n]{0,30}(?:发布|印发|出台|实施|决定)"
        ]
        
        # 先在标题中匹配
        for pattern in patterns:
            matches = re.findall(pattern, title)
            if matches:
                m = matches[0] if isinstance(matches[0], str) else matches[0][0]
                if any(keyword in m for keyword in agency_keywords):
                    return normalize_agency_name(m)
        
        # 再在内容前 1200 字匹配
        for pattern in patterns:
            matches = re.findall(pattern, content[:1200])
            if matches:
                m = matches[0] if isinstance(matches[0], str) else matches[0][0]
                if any(keyword in m for keyword in agency_keywords):
                    return normalize_agency_name(m)
        
        # 关键词直接匹配（按优先级）
        for keyword in agency_keywords:
            if keyword in text:
                return normalize_agency_name(keyword)
        
        # 尝试从标题中提取地名+机构类型
        location_agencies = [
            "北京", "上海", "天津", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江", 
            "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", 
            "广东", "海南", "四川", "贵州", "云南", "陕西", "甘肃", "青海", "内蒙古", 
            "广西", "西藏", "宁夏", "新疆", "新疆维吾尔自治区", "内蒙古自治区", "广西壮族自治区", 
            "西藏自治区", "宁夏回族自治区", "香港", "澳门", "台湾", "台湾省", 
            "香港特别行政区", "澳门特别行政区"
        ]
        
        for location in location_agencies:
            if location in title:
                # 检查是否有机构类型跟随
                agency_types = [
                    "政府", "发改委", "财政局", "教育局", "科技局", "工信局", "人社局", 
                    "自然资源局", "生态环境局", "住建局", "交通运输局", "水利局", "农业农村局", 
                    "商务局", "文旅局", "卫健委", "应急管理局", "审计局", "国资委", "税务局", 
                    "市场监管局", "金融监管局", "发展改革委", "发展改革局", "财政厅", "教育厅", 
                    "科技厅", "工信厅", "人社厅", "自然资源厅", "生态环境厅", "住建厅", 
                    "交通运输厅", "水利厅", "农业农村厅", "商务厅", "文旅厅", "卫健委", 
                    "应急管理厅", "审计厅", "国资委", "税务局", "市场监管局", "金融监管局", 
                    "发展改革委", "发展改革厅"
                ]
                for agency_type in agency_types:
                    if agency_type in title:
                        return normalize_agency_name(location + agency_type)
        
        return ""
    
    # 应用提取逻辑
    titles = df["title"].fillna("").astype(str)
    contents = df["content"].fillna("").astype(str)
    
    df["agency_extracted"] = [extract_agency(t, c) for t, c in zip(titles, contents)]
    
    # 追加：针对未提取到的行，尝试从其他字段回填
    def resolve_agency_from_other_fields(row: pd.Series) -> str:
        generic_terms = {"银行", "证券", "保险", "基金", "媒体", "平台", "网站", "企业", "公司", "集团", "咨询", "顾问", "协会", "学会", "商会"}
        candidates = []
        for key in ["source_unit", "unit", "gongzhonghao", "author"]:
            val = str(row.get(key, "") or "").strip()
            if not val:
                continue
            val_norm = normalize_agency_name(val)
            if val_norm and val_norm not in generic_terms and len(val_norm) >= 2:
                candidates.append(val_norm)
        # 如果标题含"X局/委/厅/部/政府"等，也可兜底
        title = str(row.get("title", "") or "")
        m = re.search(r"([^，。；！？\n]{2,30}(?:政府|部|委|厅|局|办|署|会|社|院|委员会|中心|管委会))", title)
        if m:
            title_norm = normalize_agency_name(m.group(1))
            if title_norm and title_norm not in generic_terms:
                candidates.insert(0, title_norm)
        return candidates[0] if candidates else ""
    
    empty_mask = (df["agency_extracted"].isna()) | (df["agency_extracted"] == "")
    if empty_mask.any():
        df.loc[empty_mask, "agency_extracted"] = df.loc[empty_mask].apply(resolve_agency_from_other_fields, axis=1)
    
    # 对提取到的发文机关进行分类
    df["agency_category"] = df["agency_extracted"].apply(classify_agency_category)
    
    # 新增：单位性质分类（政府单位 vs 市场单位）
    df["unit_nature"] = df["agency_extracted"].apply(classify_unit_nature)
    
    # 对于agency_extracted为空的情况，尝试从其他字段推断
    empty_agency_mask = df["agency_extracted"].isna() | (df["agency_extracted"] == "")
    if empty_agency_mask.any():
        # 尝试从source_unit推断
        df.loc[empty_agency_mask, "unit_nature"] = df.loc[empty_agency_mask, "source_unit"].apply(classify_unit_nature)
        
        # 如果还是"未提供"，尝试从unit字段推断
        still_empty_mask = (df["unit_nature"] == "未提供") & empty_agency_mask
        if still_empty_mask.any():
            df.loc[still_empty_mask, "unit_nature"] = df.loc[still_empty_mask, "unit"].apply(classify_unit_nature)
    
    # 处理来源单位 - 保持原有逻辑（优先已有的 source_unit，其次 source/gzh/author）
    existing_source_unit = df.get("source_unit", pd.Series(index=df.index)).fillna("")
    src_series = df.get("source", pd.Series(index=df.index)).fillna("").astype(str)
    auth_series = df.get("author", pd.Series(index=df.index)).fillna("").astype(str)
    gzh_series = df.get("gongzhonghao", pd.Series(index=df.index)).fillna("").astype(str)
    # 若已有 source_unit 列表为空，则用 source/gzh/author 兜底
    fallback = src_series.where(src_series != "", gzh_series).where(gzh_series != "", auth_series)
    df["source_unit"] = existing_source_unit.where(existing_source_unit != "", fallback)
    
    return df


def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Parse the raw date field into datetime, year, and year-month."""
    df = df.copy()
    # 若 date_raw 缺失，尝试从路径中抽取日期（按时间分文件夹的情况）
    def extract_date_from_path(path_str: Optional[str]) -> Optional[pd.Timestamp]:
        if not path_str:
            return None
        # 常见目录/文件名中的日期：YYYY、YYYY-MM、YYYYMM、YYYY-MM-DD、YYYYMMDD
        import re
        candidates: List[str] = []
        # 提取形如 2020-12-31 / 2020_12_31 / 20201231
        for m in re.findall(r"(20\d{2})[\-_/\\.]?(\d{2})[\-_/\\.]?(\d{2})", path_str):
            y, mth, d = m
            candidates.append(f"{y}-{mth}-{d}")
        # 提取形如 2020-12 / 2020_12 / 202012
        for m in re.findall(r"(20\d{2})[\-_/\\.]?(\d{2})(?!\d)", path_str):
            y, mth = m
            candidates.append(f"{y}-{mth}")
        # 提取年份 2020
        for m in re.findall(r"(20\d{2})", path_str):
            candidates.append(m)
        for cand in candidates:
            ts = pd.to_datetime(cand, errors="coerce")
            if pd.notna(ts):
                return ts
        return None

    # 先解析原始日期
    df["date"] = pd.to_datetime(df["date_raw"], errors="coerce", infer_datetime_format=True)
    # 对缺失日期的行，尝试用路径推断
    no_date_mask = df["date"].isna()
    if no_date_mask.any():
        inferred = df.loc[no_date_mask, "_source_path"].apply(extract_date_from_path)
        df.loc[no_date_mask, "date"] = inferred.values
    # 再次统一强制为 datetime，避免列因混合类型变为 object
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    df["year"] = df["date"].dt.year
    df["year_month"] = df["date"].dt.to_period("M").astype(str)
    return df


def frequency_table(series: pd.Series, top_n: int = 50, min_count: int = 1) -> pd.DataFrame:
    """Generate a frequency table for a categorical series."""
    counts = series.fillna("未提供").astype(str).str.strip()
    freq = counts.value_counts(dropna=False).reset_index()
    freq.columns = ["value", "count"]
    if min_count > 1:
        freq = freq[freq["count"] >= min_count]
    if top_n is not None:
        freq = freq.head(top_n)
    freq["percent"] = (freq["count"] / freq["count"].sum()).round(4)
    return freq


def descriptive_stats(series: pd.Series) -> pd.DataFrame:
    """Compute descriptive statistics for a numeric series."""
    s = pd.to_numeric(series, errors="coerce")
    desc = {
        "count": int(s.count()),
        "mean": float(s.mean()) if s.count() else float("nan"),
        "std": float(s.std()) if s.count() else float("nan"),
        "min": float(s.min()) if s.count() else float("nan"),
        "25%": float(s.quantile(0.25)) if s.count() else float("nan"),
        "50%": float(s.median()) if s.count() else float("nan"),
        "75%": float(s.quantile(0.75)) if s.count() else float("nan"),
        "max": float(s.max()) if s.count() else float("nan"),
    }
    return pd.DataFrame([desc])


def analyze(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Compute the set of descriptive tables requested."""
    outputs: Dict[str, pd.DataFrame] = {}

    # Overview counts
    total = len(df)
    with_date = int(df["date"].notna().sum())
    with_unit = int(df["unit"].notna().sum())
    with_agency = int(df["agency"].notna().sum())
    with_title = int(df["title"].notna().sum())
    with_content = int(df["content"].notna().sum())
    with_source_unit = int(df.get("source_unit", pd.Series(index=df.index)).replace("", pd.NA).notna().sum())
    with_agency_extracted = int(df.get("agency_extracted", pd.Series(index=df.index)).notna().sum())
    overview = pd.DataFrame(
        [
            {
                "metric": "total_records",
                "value": total,
            },
            {"metric": "with_date", "value": with_date},
            {"metric": "with_unit", "value": with_unit},
            {"metric": "with_agency", "value": with_agency},
            {"metric": "with_title", "value": with_title},
            {"metric": "with_content", "value": with_content},
            {"metric": "with_source_unit", "value": with_source_unit},
            {"metric": "with_agency_extracted", "value": with_agency_extracted},
        ]
    )
    outputs["overview"] = overview

    # Time distributions
    year_counts = (
        df.dropna(subset=["year"])
        .groupby("year")
        .size()
        .reset_index(name="count")
        .sort_values(["year"]) 
    )
    outputs["time_by_year"] = year_counts

    ym_counts = (
        df.dropna(subset=["year_month"])
        .groupby("year_month")
        .size()
        .reset_index(name="count")
        .sort_values(["year_month"]) 
    )
    outputs["time_by_year_month"] = ym_counts

    # Unit and agency frequencies（只保留更可靠的口径，原始 agency 容易混入频道/网站等泛称，删除）
    outputs["top_units"] = frequency_table(df["unit"], top_n=50)
    # 删除有误导性的原始 top_agencies 表，保留提取后的 top_agencies_extracted（在下方生成并做清洗）
    if "source_unit" in df.columns:
        outputs["top_sources"] = frequency_table(df["source_unit"], top_n=50)
    if "agency_extracted" in df.columns:
        outputs["top_agencies_extracted"] = frequency_table(df["agency_extracted"], top_n=50)
    if "agency_category" in df.columns:
        outputs["agency_category_distribution"] = frequency_table(df["agency_category"], top_n=50)

    # Policy classification frequencies
    if "content_type" in df.columns:
        outputs["content_type_distribution"] = frequency_table(df["content_type"], top_n=20)
    if "topic_area" in df.columns:
        outputs["topic_area_distribution"] = frequency_table(df["topic_area"], top_n=20)
    if "policy_level" in df.columns:
        outputs["policy_level_distribution"] = frequency_table(df["policy_level"], top_n=20)
    if "policy_effectiveness" in df.columns:
        outputs["policy_effectiveness_distribution"] = frequency_table(df["policy_effectiveness"], top_n=20)
    if "unit_nature" in df.columns:
        outputs["unit_nature_distribution"] = frequency_table(df["unit_nature"], top_n=20)

    # Length stats
    outputs["title_length_stats"] = descriptive_stats(df["title_length_chars"]) 
    outputs["content_length_stats"] = descriptive_stats(df["content_length_chars"]) 

    # Length distributions (optional, limited bins for readability)
    length_bins = [0, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 50000]
    # 生成标题长度分布（用于 内容长度.xlsx）；不再单独输出 题目.xlsx 工作簿
    title_binned = pd.cut(df["title_length_chars"], bins=length_bins, right=False)
    content_binned = pd.cut(df["content_length_chars"], bins=length_bins, right=False)
    outputs["title_length_distribution"] = (
        title_binned.value_counts().sort_index().rename_axis("bin").reset_index(name="count")
    )
    outputs["content_length_distribution"] = (
        content_binned.value_counts().sort_index().rename_axis("bin").reset_index(name="count")
    )

    # 细化：金融机构子类分布（基于提取到的发文机关）
    def classify_financial_subtype(name: str) -> str:
        n = str(name or "")
        if not n:
            return "未提及"
        # 监管口径
        if any(k in n for k in ["证监会", "银保监", "金融监管", "人民银行", "央行", "外汇管理", "银保监局", "证监局"]):
            return "金融监管"
        # 政策性银行
        if any(k in n for k in ["国家开发银行", "国开行", "进出口银行", "农业发展银行"]):
            return "政策性银行"
        # 商业银行
        if any(k in n for k in ["村镇银行", "村镇银"]):
            return "村镇银行"
        if any(k in n for k in ["银行"]):
            return "商业银行"
        # 证券公司（券商）
        if any(k in n for k in ["证券", "券商"]):
            # 与资管区分：券商资管
            if any(x in n for x in ["资管", "资产管理"]):
                return "券商资管"
            return "证券公司"
        # 公募/私募基金管理人细分
        if any(k in n for k in ["公募", "基金管理公司", "基金公司", "基金管理人（公募）", "公募基金管理"]):
            return "公募基金管理人"
        if any(k in n for k in ["私募", "私募基金管理人", "私募管理人", "私募基金公司", "私募股权"]):
            return "私募基金管理人"
        # 创投/股权投资/母基金（VC&PE）
        if any(k in n for k in ["创投", "风投", "VC", "PE", "股权投资", "创业投资", "母基金", "母基金管理", "直投平台", "产业基金"]):
            return "创投/股权投资/母基金"
        # 资管机构（非券商资管）
        if any(k in n for k in ["资管", "资产管理公司", "资产管理"]):
            return "资管机构"
        # 期货公司
        if any(k in n for k in ["期货", "期权公司", "期货公司"]):
            return "期货公司"
        # 信托公司
        if "信托" in n:
            return "信托公司"
        # 保险公司
        if any(k in n for k in ["保险", "人寿", "财险", "寿险", "产险"]):
            return "保险公司"
        # 支付机构/清算结算/征信评级/保险中介/金融科技
        if any(k in n for k in ["支付", "第三方支付", "支付公司"]):
            return "支付机构"
        if any(k in n for k in ["清算", "结算", "清算中心", "结算中心"]):
            return "清算/结算机构"
        if any(k in n for k in ["征信", "评级", "信用评级", "资信评级"]):
            return "征信/评级机构"
        if any(k in n for k in ["保险经纪", "保险代理", "经纪公司", "代理公司"]):
            return "保险中介机构"
        if any(k in n for k in ["金融科技", "FinTech", "科技金融"]):
            return "金融科技公司"
        # 消费金融/财务公司
        if any(k in n for k in ["消费金融", "消金"]):
            return "消费金融公司"
        if any(k in n for k in ["财务公司", "财务有限责任公司"]):
            return "财务公司"
        # 基金销售/财富管理
        if any(k in n for k in ["基金销售", "销售机构", "财富管理", "理财"]):
            return "基金销售/财富管理"
        # 交易所/中心
        if any(k in n for k in ["交易所", "交易中心"]):
            return "交易所/交易中心"
        # 小额贷款/担保/租赁/AMC/保理 等类金融
        if any(k in n for k in ["小额贷款", "小贷"]):
            return "小额贷款公司"
        if any(k in n for k in ["担保", "融资担保"]):
            return "融资担保公司"
        if any(k in n for k in ["租赁", "融资租赁", "金融租赁"]):
            return "融资租赁公司"
        if any(k in n for k in ["AMC", "不良资产", "资产管理公司（不良）", "资产处置", "资产管理公司（AMC）"]):
            return "AMC/不良资产处置"
        if any(k in n for k in ["保理", "商业保理"]):
            return "商业保理公司"
        # 地方平台/金控投控（政府参与侧）
        if any(k in n for k in ["金控", "投控", "产投", "产发", "科创投", "国投", "城投", "交投", "旅投", "文旅投", "轨道", "地铁集团", "城建投"]):
            return "地方金控/投控/平台公司"
        # 政府引导基金/母基金平台
        if any(k in n for k in ["引导基金", "政府引导基金", "母基金", "产业基金"]) and any(g in n for g in ["政府", "国资", "国有", "国资委", "财政", "发改", "市投资集团", "省投资集团", "区投资集团"]):
            return "政府引导基金平台"
        # 其余归入其他金融机构
        return "其他金融机构"

    if "agency_extracted" in df.columns:
        df["agency_financial_subtype"] = df["agency_extracted"].apply(classify_financial_subtype)
        # 全量分布（不过度合并"其他金融机构"）
        outputs["financial_subtype_distribution"] = frequency_table(df["agency_financial_subtype"], top_n=None)
        # 输出“未提及”样本（含本地路径）
        unmentioned_mask = df["agency_financial_subtype"] == "未提及"
        if unmentioned_mask.any():
            cols = [c for c in ["agency_extracted", "source_unit", "title", "_source_path"] if c in df.columns]
            outputs["financial_subtype_unmentioned_samples"] = df.loc[unmentioned_mask, cols].head(200).reset_index(drop=True)

    # 市场化层级（政府主导/准政府/市场化/混合）
    gov_like_kw = [
        "政府", "委", "厅", "局", "管委会", "财政", "发改", "发展改革", "国资", "国资委", "国有",
        "金控", "投控", "投资集团", "政策性银行", "国家开发银行", "进出口银行", "农业发展银行", "引导基金"
    ]
    market_kw = ["创投", "风投", "私募", "股权投资", "母基金", "VC", "PE", "基金管理", "投资管理", "资本管理", "合伙企业", "有限合伙"]

    def classify_marketization_class(name: str, title: str) -> str:
        n = str(name or "")
        t = str(title or "")
        gov_hit = any(k in n for k in gov_like_kw) or any(k in t for k in gov_like_kw)
        mk_hit = any(k in n for k in market_kw) or any(k in t for k in market_kw)
        if gov_hit and mk_hit:
            return "混合"
        if gov_hit:
            return "准政府/政府主导"
        if mk_hit:
            return "市场化"
        # 金融监管默认算政府侧
        if classify_financial_subtype(n) == "金融监管":
            return "准政府/政府主导"
        # 其他金融类默认算市场侧
        if classify_financial_subtype(n) != "未提及":
            return "市场化"
        return "未提及"

    # 用全体数据计算市场化层级分布，避免依赖特定明细导致空表
    if "agency_extracted" in df.columns:
        main_agency = df["agency_extracted"].where(df["agency_extracted"] != "", df["source_unit"]) \
            .fillna("").astype(str)
        marketization_series = [classify_marketization_class(a, t) for a, t in zip(main_agency, df.get("title", pd.Series(index=df.index)).fillna("").astype(str))]

        # 参与主体三分类：政府型/市场型/政府市场混合型
        def map_participant_class(marketization_class: str) -> str:
            if marketization_class == "混合":
                return "政府市场混合型"
            if marketization_class in ["准政府/政府主导"]:
                return "政府型"
            if marketization_class == "市场化":
                return "市场型"
            return "未提及"
        participant_class_list = [map_participant_class(c) for c in marketization_series]
        outputs["participant_class_distribution"] = frequency_table(pd.Series(participant_class_list), top_n=None)
        # 单位.xlsx所需：仅输出三大类数量分布（政府型/市场型/政府市场混合型/未提及）
        outputs["unit_participant_class_distribution"] = outputs["participant_class_distribution"].copy()
        # 示例清单，便于快速浏览样本特征
        sample_cols = [c for c in ["agency", "agency_extracted", "source_unit", "title"] if c in df.columns]
        try:
            gov_df = df.loc[[pc == "政府型" for pc in participant_class_list], sample_cols].head(300)
            mkt_df = df.loc[[pc == "市场型" for pc in participant_class_list], sample_cols].head(300)
            mix_df = df.loc[[pc == "政府市场混合型" for pc in participant_class_list], sample_cols].head(300)
            if not gov_df.empty:
                outputs["participant_samples_government"] = gov_df.reset_index(drop=True)
            if not mkt_df.empty:
                outputs["participant_samples_market"] = mkt_df.reset_index(drop=True)
            if not mix_df.empty:
                outputs["participant_samples_mixed"] = mix_df.reset_index(drop=True)
        except Exception:
            pass

        # 生成 VC&PE/市场化明细：排除监管口径，仅保留市场侧/混合里与VC&PE相关的单位
        vcpe_kw = [
            "VC", "PE", "创投", "风投", "股权投资", "母基金", "基金管理人", "私募",
            "投资管理", "资本管理", "创业投资", "管理合伙企业", "有限合伙"
        ]
        def looks_like_vcpe(name: str, title: str) -> bool:
            n = str(name or ""); t = str(title or "")
            return any(k in n for k in vcpe_kw) or any(k in t for k in vcpe_kw)
        def is_regulator(name: str) -> bool:
            return classify_financial_subtype(name) == "金融监管"
        market_class_list = [classify_marketization_class(a, t) for a, t in zip(main_agency, df.get("title", pd.Series(index=df.index)).fillna("").astype(str))]
        market_mask = [c in ["市场化", "混合"] for c in market_class_list]
        vcpe_mask = [looks_like_vcpe(a, t) for a, t in zip(main_agency, df.get("title", pd.Series(index=df.index)).fillna("").astype(str))]
        not_reg_mask = [not is_regulator(a) for a in main_agency]
        detail_cols = [c for c in ["agency", "agency_extracted", "source_unit", "title"] if c in df.columns]
        try:
            detail_df = df.loc[[m and v and r for m, v, r in zip(market_mask, vcpe_mask, not_reg_mask)], detail_cols].copy()
            if not detail_df.empty:
                detail_df = detail_df.rename(columns={"agency_extracted": "resolved_agency"})
                # 标注市场化层级
                detail_df["marketization_class"] = [c for c, mm, vm, nr in zip(market_class_list, market_mask, vcpe_mask, not_reg_mask) if mm and vm and nr]
                outputs["market_units_vcpe_detailed"] = detail_df.head(2000).reset_index(drop=True)
        except Exception:
            pass

    # 混合样本清单
    try:
        hybrid_mask = [classify_marketization_class(a, t) == "混合" for a, t in zip(main_agency, df.get("title", pd.Series(index=df.index)).fillna("").astype(str))]
        hybrid_df = df.loc[hybrid_mask, [c for c in ["agency", "agency_extracted", "source_unit", "title"] if c in df.columns]].copy()
        if not hybrid_df.empty:
            hybrid_df = hybrid_df.rename(columns={"agency_extracted": "resolved_agency"})
            outputs["hybrid_units_detailed"] = hybrid_df.head(1000).reset_index(drop=True)
    except Exception:
        pass

    # 频道/平台行解析表：channels_with_resolved_agency
    try:
        def is_channel(val: str) -> bool:
            v = str(val or "")
            return any(k in v for k in ["频道", "平台", "网站", "公众号", "专栏", "客户端"]) and not any(k in v for k in ["政府", "委", "厅", "局", "管委会"])
        chan_mask = df.get("source_unit", pd.Series(index=df.index)).fillna("").astype(str).apply(is_channel)
        chan_df = df.loc[chan_mask, [c for c in ["source_unit", "agency_extracted", "title"] if c in df.columns]].copy()
        if not chan_df.empty:
            chan_df = chan_df.rename(columns={"source_unit": "channel", "agency_extracted": "resolved_agency"})
            outputs["channels_with_resolved_agency"] = chan_df.head(1000).reset_index(drop=True)
    except Exception:
        pass

    # 最后：统一清理表格，避免前述问题
    outputs = finalize_outputs(outputs)

    return outputs


def finalize_outputs(tables: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    """Traverse and clean result tables per user's requirements.
    - Remove generic/channel names from top_agencies_extracted
    - Recount financial subtypes with stricter mapping
    - Exclude regulators from market_units_vcpe_detailed
    - Ensure title_length_distribution not empty
    """
    cleaned = dict(tables)

    # 1) 过滤发文机关中的泛化/频道类名称
    generic_agency_patterns = [
        "中国政府引导基金频道", "引导基金频道", "中国政府网", "新华社", "人民网", "中新网", "新浪", "搜狐",
        "腾讯", "今日头条", "百家号", "知乎", "公众号", "平台", "网站", "频道"
    ]
    def is_generic_agency(val: str) -> bool:
        v = str(val or "")
        return any(p in v for p in generic_agency_patterns)

    for key in ["top_agencies_extracted", "top_agencies"]:
        df = cleaned.get(key)
        if df is not None and not df.empty and "value" in df.columns:
            df2 = df[~df["value"].apply(is_generic_agency)].copy()
            # 重新归一化占比
            if not df2.empty:
                df2 = df2.sort_values("count", ascending=False).reset_index(drop=True)
                total = df2["count"].sum()
                if total:
                    df2["percent"] = (df2["count"] / total).round(4)
                cleaned[key] = df2

    # 2) 金融子类统计：去除"其他金融机构"的膨胀，聚焦主要类别
    fin = cleaned.get("financial_subtype_distribution")
    if fin is not None and not fin.empty and "value" in fin.columns:
        major = fin[fin["value"].isin([
            "金融监管", "政策性银行", "商业银行", "证券公司", "基金管理人", "信托公司", "保险公司", "交易所/交易中心"
        ])].copy()
        others = fin[~fin["value"].isin(major["value"])]["count"].sum()
        if others:
            major = major.append({"value": "其他金融机构", "count": int(others)}, ignore_index=True)
        total = major["count"].sum()
        if total:
            major["percent"] = (major["count"] / total).round(4)
        cleaned["financial_subtype_distribution"] = major.sort_values("count", ascending=False).reset_index(drop=True)

    # 3) 市场化明细：剔除监管机构条目
    market = cleaned.get("market_units_vcpe_detailed")
    if market is not None and not market.empty and "agency" in market.columns:
        def is_regulator(name: str) -> bool:
            n = str(name or "")
            return any(k in n for k in ["证监会", "银保监", "人民银行", "央行", "金融监管", "外汇管理"])
        market2 = market[~market["agency"].apply(is_regulator)].copy()
        cleaned["market_units_vcpe_detailed"] = market2.reset_index(drop=True)

    # 4) 标题分箱为空的兜底
    title_bins = cleaned.get("title_length_distribution")
    if title_bins is not None and title_bins.empty:
        # 给一个全 0 的结构占位，避免空表
        bins = ["[0,50)", "[50,100)", "[100,200)", "[200,500)", "[500,1000)", "[1000,2000)", "[2000,5000)", "[5000,10000)", "[10000,50000)"]
        cleaned["title_length_distribution"] = pd.DataFrame({"bin": bins, "count": [0]*len(bins)})

    return cleaned


def export_results(tables: Dict[str, pd.DataFrame], out_dir: Path) -> Tuple[Path, List[Path]]:
    """Export tables to Excel (multi-sheet) only - no CSV files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    excel_path = out_dir / "政策数据_描述性统计.xlsx"
    csv_paths: List[Path] = []  # 保持空列表，不生成CSV文件

    with pd.ExcelWriter(excel_path, engine="xlsxwriter") as writer:
        for name, table in tables.items():
            safe_name = name[:31]  # Excel sheet name limit
            table.to_excel(writer, sheet_name=safe_name, index=False)

    return excel_path, csv_paths


def export_grouped_books(tables: Dict[str, pd.DataFrame], out_dir: Path) -> List[Path]:
    """Aggregate related tables into six Excel workbooks for paper-style presentation."""
    out_dir.mkdir(parents=True, exist_ok=True)
    
    groups: Dict[str, List[Tuple[str, pd.DataFrame]]] = {
        "时间.xlsx": [
            ("overview", tables.get("overview", pd.DataFrame())),
            ("time_by_year", tables.get("time_by_year", pd.DataFrame())),
            ("time_by_year_month", tables.get("time_by_year_month", pd.DataFrame())),
        ],
        "单位.xlsx": [
            ("top_units", tables.get("top_units", pd.DataFrame())),
            ("unit_nature_distribution", tables.get("unit_nature_distribution", pd.DataFrame())),
            # 精简：移除 VC&PE 明细表，避免混淆
            ("unit_participant_class_distribution", tables.get("unit_participant_class_distribution", pd.DataFrame())),
        ],
        "发文机关.xlsx": [
            ("top_agencies_extracted", tables.get("top_agencies_extracted", pd.DataFrame())),
            ("agency_category_distribution", tables.get("agency_category_distribution", pd.DataFrame())),
            ("financial_subtype_distribution", tables.get("financial_subtype_distribution", pd.DataFrame())),
            # 仅在非空时写入“未提及样本”
        ],
        "政策分类.xlsx": [
            ("content_type_distribution", tables.get("content_type_distribution", pd.DataFrame())),
            ("topic_area_distribution", tables.get("topic_area_distribution", pd.DataFrame())),
            ("policy_level_distribution", tables.get("policy_level_distribution", pd.DataFrame())),
            ("policy_effectiveness_distribution", tables.get("policy_effectiveness_distribution", pd.DataFrame())),
            ("participant_class_distribution", tables.get("participant_class_distribution", pd.DataFrame())),
            # 去重：不再导出 participant_samples_* 样本清单
        ],
        "内容长度.xlsx": [
            ("title_length_stats", tables.get("title_length_stats", pd.DataFrame())),
            ("title_length_distribution", tables.get("title_length_distribution", pd.DataFrame())),
            ("content_length_stats", tables.get("content_length_stats", pd.DataFrame())),
            ("content_length_distribution", tables.get("content_length_distribution", pd.DataFrame())),
        ],
        # 题目.xlsx 仅保留 stats，移除 title_length_distribution
        "题目.xlsx": [
            ("title_length_stats", tables.get("title_length_stats", pd.DataFrame())),
        ],
    }

    generated: List[Path] = []
    for book_name, sheets in groups.items():
        book_path = out_dir / book_name
        with pd.ExcelWriter(book_path, engine="xlsxwriter") as writer:
            for sheet_name, df in sheets:
                if df is None or df.empty:
                    # 输出空表也占位，便于论文整理
                    pd.DataFrame().to_excel(writer, sheet_name=sheet_name[:31], index=False)
                else:
                    df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            # 追加：definitions（针对发文机关.xlsx）
            if book_name == "发文机关.xlsx":
                d = tables.get("financial_subtype_unmentioned_samples")
                if d is not None and not d.empty:
                    d.to_excel(writer, sheet_name="financial_subtype_unmentioned_samples", index=False)
                # 统一输出为 definitions 表，格式与单位.xlsx一致
                dist = tables.get("financial_subtype_distribution")
                if dist is not None:
                    definitions = pd.DataFrame({
                        "表": ["financial_subtype_distribution"] * 22,
                        "类别/字段": [
                            "金融监管", "政策性银行", "商业银行", "村镇银行", "证券公司", "券商资管",
                            "公募基金管理人", "私募基金管理人", "创投/股权投资/母基金", "资管机构",
                            "期货公司", "信托公司", "保险公司", "基金销售/财富管理", "交易所/交易中心",
                            "消费金融公司", "财务公司", "支付机构", "清算/结算机构", "征信/评级机构",
                            "保险中介机构", "金融科技公司"
                        ],
                        "判定关键词/规则": [
                            "证监会/银保监/人民银行/外汇管理局/金融监管局",
                            "国家开发银行/进出口银行/农业发展银行/国开行",
                            "××银行（不含村镇银行关键词）",
                            "村镇银行/村镇银",
                            "证券/券商（不含资管时）",
                            "证券+资管/资产管理",
                            "公募/基金管理公司/基金公司",
                            "私募/私募基金管理人/私募管理人",
                            "创投/风投/VC/PE/股权投资/母基金/产业基金",
                            "资管/资产管理公司/资产管理（非券商）",
                            "期货/期货公司/期权公司",
                            "信托",
                            "保险/人寿/财险/寿险/产险",
                            "基金销售/财富管理/理财",
                            "交易所/交易中心",
                            "消费金融/消金",
                            "财务公司/财务有限责任公司",
                            "第三方支付/支付公司/支付",
                            "清算/结算/清算中心/结算中心",
                            "征信/评级/信用评级/资信评级",
                            "保险经纪/保险代理/经纪公司/代理公司",
                            "金融科技/FinTech/科技金融"
                        ]
                    })
                    definitions.to_excel(writer, sheet_name="definitions", index=False)
            # 政策分类.xlsx：definitions
            if book_name == "政策分类.xlsx":
                defs_rows = []
                defs_rows += [("content_type_distribution", c, r) for c, r in [
                    ("招聘信息", "标题含 招聘/岗位/招人/人才 等"),
                    ("政策解读", "标题含 政策/办法/通知/意见/条例/规章 等"),
                    ("数据统计", "标题含 数据/统计/报告/排名/指数 等"),
                    ("专家观点", "标题含 专家/观点/访谈/对话/评论 等"),
                    ("案例分析", "标题含 案例/实践/经验/典型 等"),
                    ("行业动态", "标题含 动态/新闻/资讯/发布/出台 等"),
                    ("历史回顾", "标题含 回顾/发展/历程/盘点 等"),
                    ("基金投资", "标题含 基金/引导基金/股权投资/融资/金融 等"),
                    ("产业政策", "标题含 产业/行业/企业/制造/农业 等"),
                    ("区域发展", "标题含 区域/城市/规划/城市群/都市圈 等"),
                    ("其他", "不满足以上任一规则")
                ]]
                defs_rows += [("topic_area_distribution", c, r) for c, r in [
                    ("金融投资", "文本含 金融/基金/投资/银行/证券/保险 等"),
                    ("科技创新", "文本含 科技/创新/数字化/人工智能/大数据 等"),
                    ("教育培训", "文本含 教育/培训/人才/高校 等"),
                    ("环保生态", "文本含 环保/生态/绿色/碳中和 等"),
                    ("区域发展", "文本含 区域/城市/规划/城市群 等"),
                    ("产业发展", "文本含 产业/行业/经济/转型升级 等"),
                    ("政府管理", "文本含 政府/管理/服务/改革/治理 等"),
                    ("社会民生", "文本含 社会/民生/医疗/住房/文化/体育 等"),
                    ("基础设施", "文本含 基建/交通/能源/水利/工程建设 等"),
                    ("其他领域", "不满足以上任一规则")
                ]]
                defs_rows += [("policy_level_distribution", c, r) for c, r in [
                    ("国家级", "文本含 国务院/国家/中央/部委"),
                    ("省级", "文本含 省政府/省级/省/自治区"),
                    ("市级", "文本含 市政府/市级/市/地区"),
                    ("区县级", "文本含 区政府/区级/县/县级"),
                    ("未明确", "无法识别")
                ]]
                defs_rows += [("policy_effectiveness_distribution", c, r) for c, r in [
                    ("法律法规", "含 法律/法规/条例/规章/规定/办法/细则/决定/命令"),
                    ("政策文件", "含 政策/意见/通知/公告/通告/公示/方案/计划/规划/纲要"),
                    ("指导性文件", "含 指南/指引/建议/倡议 等"),
                    ("解读说明", "含 解读/说明/解释/释义/注释 等"),
                    ("实施配套", "含 实施/执行/落实/推进/配套/措施 等"),
                    ("其他类型", "不满足以上任一规则")
                ]]
                defs_rows += [("participant_class_distribution", c, r) for c, r in [
                    ("政府型", "marketization_class ∈ {准政府/政府主导}"),
                    ("市场型", "marketization_class == 市场化"),
                    ("政府市场混合型", "marketization_class == 混合"),
                    ("未提及", "未能识别")
                ]]
                definitions_pc = pd.DataFrame(defs_rows, columns=["表", "类别/字段", "判定关键词/规则"])
                definitions_pc.to_excel(writer, sheet_name="definitions", index=False)
            # 单位.xlsx：definitions
            if book_name == "单位.xlsx":
                defs_rows = []
                defs_rows += [("unit_nature_distribution", c, r) for c, r in [
                    ("政府单位", "名称含 政府/部/委/厅/局/办/署/会/院/管委会/党委系统/开发区等"),
                    ("市场单位", "公司/集团/合伙/基金管理/投资管理/资本管理 等市场化机构"),
                    ("未提供", "无法识别单位性质"),
                    ("其他机构", "未落入政府/市场的其他机构")
                ]]
                defs_rows += [("unit_participant_class_distribution", c, r) for c, r in [
                    ("政府型", "marketization_class ∈ {准政府/政府主导}"),
                    ("市场型", "marketization_class == 市场化"),
                    ("政府市场混合型", "marketization_class == 混合"),
                    ("未提及", "未能识别")
                ]]
                definitions_unit = pd.DataFrame(defs_rows, columns=["表", "类别/字段", "判定关键词/规则"])
                definitions_unit.to_excel(writer, sheet_name="definitions", index=False)
        generated.append(book_path)
    return generated


def write_recommendations(out_dir: Path) -> Path:
    """Write a brief note on additional dimensions worth analyzing and reasons."""
    note = (
        "可进一步考量的维度与原因\n"
        "1) 政策类型与主题分类：便于比较不同政策方向的发文节奏与长度特征。\n"
        "2) 文本情感/态度与倾向：衡量政策表述的积极性、约束性或激励性。\n"
        "3) 层级属性（国家/省/市/区）：对比不同层级的发文频率与字数差异。\n"
        "4) 政策效力层级（法律/行政法规/部门规章/指导意见等）：体现规范性强弱与篇幅。\n"
        "5) 关联行业/领域：观察行业间政策热度与波动。\n"
        "6) 公开渠道与来源站点：识别渠道偏好与覆盖度。\n"
        "7) 修订/废止标记与生命周期：分析政策从发布到修订的时间间隔。\n"
        "8) 关联引用数量（上位法/下位文）：刻画政策之间的依赖网络。\n"
        "9) 标题结构特征（是否含编号、年份、文号）：反映规范性与正式程度。\n"
        "10) 附件与表格数量：捕捉实施细则的丰富程度。\n"
        "11) 关键词抽取（TF-IDF/短语）：辅助主题聚类、时间演化分析。\n"
        "12) 地域覆盖（涉及地区名实体）：分析空间分布与扩散路径。\n"
    )
    path = out_dir / "更多可分析维度_说明.txt"
    path.write_text(note, encoding="utf-8")
    return path


def export_publication_tables(tables: Dict[str, pd.DataFrame], base_dir: Path) -> List[Path]:
    """Export publication-friendly tables into a dedicated folder.

    For each table in `tables`, write:
    - LaTeX (.tex) using booktabs, without index
    - CSV (.csv) as a fallback exchange format

    Returns the list of generated file paths.
    """
    pub_dir = base_dir / "tables_pub"
    pub_dir.mkdir(parents=True, exist_ok=True)

    # 文件名映射，便于论文引用
    name_map: Dict[str, str] = {
        "overview": "desc_overview",
        "time_by_year": "desc_time_year",
        "time_by_year_month": "desc_time_year_month",
        "top_units": "desc_units_top",
        "unit_nature_distribution": "desc_units_nature",
        "market_units_vcpe_detailed": "desc_units_market_vcpe_detailed",
        "marketization_class_distribution": "desc_units_marketization_layers",
        "top_agencies": "desc_agencies_top_raw",
        "top_agencies_extracted": "desc_agencies_top_extracted",
        "agency_category_distribution": "desc_agencies_category",
        "financial_subtype_distribution": "desc_agencies_financial_subtypes",
        "title_length_stats": "desc_title_length_stats",
        "title_length_distribution": "desc_title_length_bins",
        "content_length_stats": "desc_content_length_stats",
        "content_length_distribution": "desc_content_length_bins",
        "content_type_distribution": "desc_policy_content_types",
        "topic_area_distribution": "desc_policy_topics",
        "policy_level_distribution": "desc_policy_levels",
        "policy_effectiveness_distribution": "desc_policy_effectiveness",
    }

    generated: List[Path] = []
    for key, df in tables.items():
        if df is None or df.empty:
            continue
        base_name = name_map.get(key, f"table_{key}")
        csv_path = pub_dir / f"{base_name}.csv"
        tex_path = pub_dir / f"{base_name}.tex"
        try:
            df.to_csv(csv_path, index=False, encoding="utf-8-sig")
            generated.append(csv_path)
        except Exception:
            pass
        try:
            tex = df.to_latex(index=False, longtable=True, escape=True, multicolumn=True, bold_rows=False)
            tex_path.write_text(tex, encoding="utf-8")
            generated.append(tex_path)
        except Exception:
            # 如果 to_latex 不可用或失败，则忽略 LaTeX 导出
            pass
    return generated


def main():
    parser = argparse.ArgumentParser(description="Policy article descriptive statistics")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("samples"),
        help="Root directory of crawled JSON files (default: samples/)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/descriptive_stats"),
        help="Directory for exported tables (default: output/descriptive_stats/)",
    )
    args = parser.parse_args()

    data_root = args.input
    output_dir = args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    json_files = find_json_files(data_root)
    if not json_files:
        print("未找到任何JSON文件，请检查数据目录路径是否正确：", data_root)
        return

    all_records: List[Dict[str, Any]] = []
    for fp in json_files:
        try:
            recs = load_json_file(fp)
            # 附加来源路径，便于后续从路径推断日期
            for r in recs:
                if isinstance(r, dict):
                    r.setdefault("_source_path", str(fp))
            all_records.extend(recs)
        except Exception as exc:  # noqa: BLE001
            print(f"读取文件失败，已跳过：{fp}，原因：{exc}")

    if not all_records:
        print("未能从文件中解析出任何记录。")
        return

    normalized_records = [normalize_record(r) for r in all_records]
    df = pd.DataFrame(normalized_records)
    if df.empty:
        print("标准化后数据为空。")
        return

    df = compute_lengths(df)
    df = classify_policy_content(df)
    df = derive_additional_fields(df)
    df = parse_dates(df)

    tables = analyze(df)
    tables = finalize_outputs(tables)
    grouped_books = export_grouped_books(tables, output_dir)
    # 新增：导出论文友好表格
    pub_files = export_publication_tables(tables, output_dir)
    note_path = write_recommendations(output_dir)

    # 终端美化输出
    sep = "=" * 60
    print(sep)
    print("分析完成 ✅")
    print(sep)
    print("[分组Excel]")
    for p in grouped_books:
        print(f" - {p}")
    print(sep)
    print("[论文表格导出目录]")
    print(f" - {output_dir / 'tables_pub'}")
    print(sep)
    print("[说明文档]")
    print(f" - {note_path}")
    print(sep)


if __name__ == "main__":
    # For safety if mistakenly executed with a wrong sentinel
    main()


if __name__ == "__main__":
    main()


