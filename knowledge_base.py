"""ReguFlow 法规知识库

模拟的实时监管知识库，包含中国金融监管核心法规。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from models import Regulation


# ==============================================================
# 金融监管法规数据集（核心法规 + 最新解释）
# 数据来源：中国人民银行、国家金融监督管理总局、证监会
# ==============================================================

REGULATIONS: list[Regulation] = [
    # ── 商业银行 / 理财 ──
    Regulation(
        reg_id="CBIRC-2022-001",
        title="商业银行理财业务监督管理办法",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2022-08-22",
        effective_date="2022-10-01",
        category="理财业务",
        clauses=[
            "商业银行开展理财业务，应当诚实守信、勤勉尽责，严格遵守投资者适当性管理要求，充分披露信息和风险。",
            "商业银行不得承诺保本保收益，不得以任何形式宣传或暗示保本保收益。",
            "商业银行应当对理财产品进行风险评级，并向投资者充分披露产品风险等级。",
            "理财产品销售文本应当全面、客观、准确地反映产品特征，不得使用可能误导投资者的表述。",
            "商业银行应当建立理财产品风险准备金制度，按照管理费收入的10%计提风险准备金。",
            "商业银行不得以理财资金违规投资于本行信贷资产或不良资产。",
        ],
    ),
    Regulation(
        reg_id="CBIRC-2021-005",
        title="理财公司理财产品销售管理暂行办法",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2021-05-11",
        effective_date="2021-06-27",
        category="理财销售",
        clauses=[
            "理财产品销售机构不得误导投资者购买与其风险承受能力不匹配的产品。",
            "理财产品销售文本不得包含虚假、误导性或者具有诱惑力的表述。",
            "理财产品销售机构应当对投资者的风险承受能力进行评估，并根据评估结果推荐相适应的产品。",
            "理财产品销售机构应当在销售前对理财产品进行风险评级，评级结果应当向投资者披露。",
            "禁止销售人员擅自更改理财产品名称、产品期限、收费方式等产品要素。",
        ],
    ),
    # ── 资产管理 ──
    Regulation(
        reg_id="PBOC-2018-010",
        title="关于规范金融机构资产管理业务的指导意见（资管新规）",
        issuing_body="中国人民银行",
        publish_date="2018-04-27",
        effective_date="2018-04-27",
        category="资产管理",
        clauses=[
            "金融机构应当加强投资者教育，不断提高投资者的金融知识水平和风险意识，向投资者传递'卖者尽责、买者自负'的理念。",
            "资产管理业务不得承诺保本保收益，不得以任何方式垫资兑付。",
            "金融机构应当对资产管理产品实行净值化管理，净值生成应当符合公允价值原则。",
            "金融机构不得开展表内资产管理业务，不得将资产管理产品与其他产品进行捆绑销售。",
            "禁止资产管理产品直接或者间接投资于本机构发行的信贷资产。",
            "同一金融机构发行的多只资产管理产品投资同一资产的资金规模不得超过该资产的30%。",
            "金融机构对资产管理产品应当实行产品投向与投资者风险偏好相匹配的销售管理。",
            "金融机构应当对资产管理产品进行风险分级，并向投资者充分披露产品风险特征。",
        ],
    ),
    Regulation(
        reg_id="PBOC-2020-007",
        title="中国人民银行金融消费者权益保护实施办法",
        issuing_body="中国人民银行",
        publish_date="2020-09-15",
        effective_date="2020-11-01",
        category="消费者保护",
        clauses=[
            "金融机构不得以虚假宣传、夸大收益、隐瞒风险等方式误导金融消费者。",
            "金融机构应当以显著方式向金融消费者披露产品的性质、费用、收益率及风险等信息。",
            "金融机构向金融消费者提供金融产品或者服务，应当使用通俗易懂的语言。",
            "金融机构不得设置违反公平原则的交易条件，不得限制金融消费者依法寻求救济的权利。",
            "金融机构应当建立消费者金融信息保护制度，采取有效措施防止信息泄露和滥用。",
            "金融机构向金融消费者推介产品时，应当了解消费者的风险偏好、风险承受能力等。",
        ],
    ),
    # ── 数据与隐私 ──
    Regulation(
        reg_id="NPC-2021-006",
        title="中华人民共和国个人信息保护法",
        issuing_body="全国人民代表大会常务委员会",
        publish_date="2021-08-20",
        effective_date="2021-11-01",
        category="数据保护",
        clauses=[
            "处理个人信息应当遵循合法、正当、必要和诚信原则，不得通过误导、欺诈、胁迫等方式处理个人信息。",
            "个人信息处理者应当公开个人信息处理规则，明示处理的目的、方式、范围。",
            "向第三方提供个人信息的，应当向个人告知接收方的名称或者姓名、联系方式、处理目的、处理方式和个人信息的种类，并取得个人的单独同意。",
            "个人信息处理者应当对其个人信息处理活动负责，并采取必要措施保障所处理的个人信息的安全。",
            "在中华人民共和国境内处理自然人个人信息的活动，适用本法。",
            "个人信息处理者不得以个人不同意处理其个人信息或者撤回同意为由，拒绝提供产品或者服务。",
        ],
    ),
    Regulation(
        reg_id="NPC-2016-012",
        title="中华人民共和国网络安全法",
        issuing_body="全国人民代表大会常务委员会",
        publish_date="2016-11-07",
        effective_date="2017-06-01",
        category="网络安全",
        clauses=[
            "网络运营者收集、使用个人信息，应当遵循合法、正当、必要的原则，公开收集、使用规则。",
            "网络运营者不得泄露、篡改、毁损其收集的个人信息；未经被收集者同意，不得向他人提供个人信息。",
            "关键信息基础设施的运营者在中华人民共和国境内运营中收集和产生的个人信息和重要数据应当在境内存储。",
        ],
    ),
    # ── 反洗钱 ──
    Regulation(
        reg_id="PBOC-2022-015",
        title="金融机构客户尽职调查和客户身份资料及交易记录保存管理办法",
        issuing_body="中国人民银行",
        publish_date="2022-01-19",
        effective_date="2022-03-01",
        category="反洗钱",
        clauses=[
            "金融机构应当采取合理方式确认客户身份，了解客户的职业或经营状况、资金来源与用途。",
            "金融机构不得为身份不明的客户提供服务或者与其进行交易，不得为客户开立匿名账户或者假名账户。",
            "金融机构应当对高风险客户采取强化的尽职调查措施，对低风险客户采取简化的尽职调查措施。",
            "金融机构应当妥善保存客户身份资料和交易记录，保存期限不得少于五年。",
        ],
    ),
    Regulation(
        reg_id="PBOC-2016-003",
        title="中国人民银行关于防范和打击电信网络新型违法犯罪的通知",
        issuing_body="中国人民银行",
        publish_date="2016-09-23",
        effective_date="2016-12-01",
        category="反洗钱",
        clauses=[
            "同一人在同一商业银行开立的借记卡数量原则上不得超过4张。",
            "金融机构应当加强对异常开户行为的审核，发现冒用他人身份开立账户的应当及时报告。",
        ],
    ),
    # ── 利率与费率 ──
    Regulation(
        reg_id="PBOC-2019-008",
        title="中国人民银行关于贷款利率市场化改革的公告",
        issuing_body="中国人民银行",
        publish_date="2019-08-16",
        effective_date="2019-08-20",
        category="利率管理",
        clauses=[
            "各金融机构应参考贷款市场报价利率（LPR）合理确定贷款利率。",
            "金融机构不得以任何形式变相提高贷款利率，禁止'砍头息'等违规收费行为。",
            "所有贷款产品应当明确展示年化利率，不得仅展示日利率、月利率等其他形式。",
            "禁止金融机构以手续费、管理费、咨询费等名义变相收取利息。",
        ],
    ),
    Regulation(
        reg_id="CBIRC-2020-003",
        title="关于进一步规范信贷融资收费的通知",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2020-05-18",
        effective_date="2020-06-01",
        category="收费管理",
        clauses=[
            "银行不得在信贷审批前后，向客户收取信贷资金受托支付划拨费等不合理费用。",
            "银行应当严格区分收费性质，不得将本应由银行承担的费用转嫁给客户。",
            "银行应当清晰、准确、完整地披露各项收费项目、标准、计算方式。",
            "银行不得以'咨询服务'、'财务顾问'等名义向客户收取与信贷挂钩的无实质性服务费用。",
            "对于小微企业信贷融资，银行不得收取贷款承诺费、资金管理费等明显不合理费用。",
        ],
    ),
    # ── 保险 ──
    Regulation(
        reg_id="CBIRC-2021-012",
        title="互联网保险业务监管办法",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2021-02-01",
        effective_date="2021-02-01",
        category="保险业务",
        clauses=[
            "互联网保险业务应当由依法设立的保险机构开展，其他机构和个人不得开展互联网保险业务。",
            "保险机构应当在其官方网站上充分披露保险产品信息，包括保险责任、责任免除、费用扣除等。",
            "互联网保险产品的销售页面应当清楚列明保险条款，以显著方式提示免除责任条款。",
            "保险机构不得通过误导、欺骗、隐瞒等手段诱导消费者购买保险产品。",
        ],
    ),
    # ── 证券与基金 ──
    Regulation(
        reg_id="CSRC-2020-004",
        title="证券基金投资咨询业务管理办法",
        issuing_body="中国证券监督管理委员会",
        publish_date="2020-04-17",
        effective_date="2020-06-01",
        category="投资咨询",
        clauses=[
            "从事证券基金投资咨询业务，应当取得相应业务资格。",
            "投资咨询机构及其从业人员不得对投资收益作出确定性承诺或者保证。",
            "投资咨询机构应当建立健全信息隔离机制，防止利益冲突。",
            "投资咨询机构应当以显著方式向客户揭示投资风险。",
        ],
    ),
    Regulation(
        reg_id="CSRC-2022-008",
        title="公开募集证券投资基金销售机构监督管理办法",
        issuing_body="中国证券监督管理委员会",
        publish_date="2022-02-18",
        effective_date="2022-04-01",
        category="基金销售",
        clauses=[
            "基金销售机构不得以任何形式承诺收益或者承担损失。",
            "基金销售机构应当对基金产品的风险等级进行评价，并向投资者充分揭示风险。",
            "基金宣传推介材料应当真实、准确，不得使用可能误导投资者的表述。",
            "基金销售机构应当建立投资者适当性管理制度，将合适的产品销售给合适的投资者。",
        ],
    ),
    # ── 绿色金融 ──
    Regulation(
        reg_id="PBOC-2021-009",
        title="银行业金融机构绿色金融评价方案",
        issuing_body="中国人民银行",
        publish_date="2021-05-27",
        effective_date="2021-07-01",
        category="绿色金融",
        clauses=[
            "银行业金融机构应当建立绿色金融业务管理体系，将环境风险纳入全面风险管理体系。",
            "银行业金融机构应当对绿色金融业务开展专项统计和评估。",
        ],
    ),
    # ── 新市民 / 普惠金融 ──
    Regulation(
        reg_id="CBIRC-2022-006",
        title="关于加强新市民金融服务工作的通知",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2022-03-04",
        effective_date="2022-03-04",
        category="普惠金融",
        clauses=[
            "银行保险机构应当提高新市民金融服务的可得性和便利性，合理降低新市民金融服务成本。",
            "银行保险机构不得因新市民群体特征而设置歧视性、排斥性的服务门槛。",
        ],
    ),
    # ── 关联交易 ──
    Regulation(
        reg_id="CBIRC-2022-002",
        title="银行保险机构关联交易管理办法",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2022-01-10",
        effective_date="2022-03-01",
        category="公司治理",
        clauses=[
            "银行保险机构应当按照穿透原则识别关联方，不得通过各种方式规避关联交易认定。",
            "重大关联交易应当经董事会审批，并按规定进行信息披露。",
            "银行保险机构不得以任何方式为关联方融资提供优于非关联方的条件。",
        ],
    ),
    # ── 催收合规 ──
    Regulation(
        reg_id="CBIRC-2022-009",
        title="关于进一步规范信用卡业务的通知",
        issuing_body="中国银行保险监督管理委员会",
        publish_date="2022-07-07",
        effective_date="2022-07-07",
        category="信用卡业务",
        clauses=[
            "银行应当严格规范信用卡催收行为，不得对与债务无关的第三人进行催收。",
            "信用卡分期业务应当清晰展示分期资金用途、期数、每期还款额及年化综合资金成本。",
            "银行不得以默认勾选、强制捆绑等方式诱导客户办理信用卡分期业务。",
            "信用卡息费收取应当以明显方式展示年化利率，确保客户充分知情。",
        ],
    ),
]

# ==============================================================
# 法规索引构建（支持语义检索）
# ==============================================================

def _build_index(regs: list[Regulation]) -> dict[str, Regulation]:
    return {r.reg_id: r for r in regs}


def _preprocess_text(text: str) -> str:
    """简单中文文本预处理"""
    text = re.sub(r"\s+", "", text)
    return text.lower()


def _compute_text_similarity(text_a: str, text_b: str) -> float:
    """
    基于多策略的中文语义相似度计算（无需外部模型）。

    策略:
    1. 金融关键词重叠率（权重最高）
    2. 字符级 n-gram 重叠
    3. 中文词对重叠
    """
    a_norm = _preprocess_text(text_a)
    b_norm = _preprocess_text(text_b)

    # ── 策略1: 金融关键词重叠 ──
    FINANCE_KEYWORDS = [
        "保本", "收益", "风险", "利率", "费率", "收费", "费用", "利息",
        "理财", "贷款", "存款", "保险", "基金", "证券", "投资",
        "产品", "销售", "管理", "托管", "赎回", "申购", "认购",
        "披露", "信息", "信用", "违约", "终止", "提前", "期限",
        "年化", "预期", "承诺", "保证", "保障", "损失", "亏损",
        "合规", "监管", "央行", "银行", "保险", "证监会",
        "消费者", "投资者", "客户", "授权", "同意", "隐私",
        "适当性", "评级", "评估", "风险承受", "禁止", "不得",
        "服务费", "手续费", "管理费", "砍头息", "转嫁", "捆绑",
        "误导", "虚假", "夸大", "隐瞒", "回扣", "返佣", "激励",
        "本金", "浮动", "固定", "净值", "赎回", "转让", "解释",
        "单方面", "调整", "变更", "修改", "免责", "不承担",
        "资金", "募集", "发行", "规模", "到期", "存续",
    ]

    def matched_keywords(text: str, other: str) -> list[str]:
        return [kw for kw in FINANCE_KEYWORDS if kw in text and kw in other]

    def count_kw(text: str) -> int:
        return sum(1 for kw in FINANCE_KEYWORDS if kw in text)

    keywords_a = {kw for kw in FINANCE_KEYWORDS if kw in a_norm}
    keywords_b = {kw for kw in FINANCE_KEYWORDS if kw in b_norm}
    matched_kw = keywords_a & keywords_b

    # 重叠度: 用几何平均同时考量覆盖率和精确率
    kw_precision = len(matched_kw) / max(len(keywords_a), 1)
    kw_recall = len(matched_kw) / max(len(keywords_b), 1)
    kw_f1 = 2 * kw_precision * kw_recall / (kw_precision + kw_recall) if (kw_precision + kw_recall) > 0 else 0.0
    kw_score = kw_f1

    # ── 策略2: n-gram 重叠 ──
    def ngrams(s: str, n: int = 2) -> set[str]:
        return {s[i:i+n] for i in range(len(s) - n + 1)} if len(s) >= n else {s}

    bigrams_a, bigrams_b = ngrams(a_norm, 2), ngrams(b_norm, 2)
    trigrams_a = ngrams(a_norm, 3) if len(a_norm) >= 3 else set()
    trigrams_b = ngrams(b_norm, 3) if len(b_norm) >= 3 else set()

    all_a = bigrams_a | trigrams_a
    all_b = bigrams_b | trigrams_b

    ngram_score = 0.0
    if all_a and all_b:
        jaccard = len(all_a & all_b) / len(all_a | all_b)
        ngram_score = jaccard

    # ── 策略3: 中文词对重叠（2字词 + 3字词，使用滑动窗口防止贪婪匹配） ──
    def get_cjk_shingles(text: str) -> set[str]:
        chars = re.findall(r"[一-鿿]", text)
        result = set()
        for i in range(len(chars)):
            if i + 1 < len(chars):
                result.add(chars[i] + chars[i+1])
            if i + 2 < len(chars):
                result.add(chars[i] + chars[i+1] + chars[i+2])
        return result
    cjk_a = get_cjk_shingles(a_norm)
    cjk_b = get_cjk_shingles(b_norm)

    cjk_score = 0.0
    if cjk_a and cjk_b:
        cjk_score = len(cjk_a & cjk_b) / max(len(cjk_a | cjk_b), 1)

    # ── 策略4: 概念组匹配 ──
    # 定义语义相关的概念组（同义词/近义词集群）
    CONCEPT_GROUPS = [
        {"保本", "保证", "保障", "承诺", "安全", "全额"},
        {"收益", "利息", "回报", "盈利", "收益率"},
        {"费用", "收费", "费率", "管理费", "手续费", "服务费", "托管费"},
        {"风险", "损失", "亏损", "免责", "不承担", "除外"},
        {"利率", "年化", "日利率", "月利率", "LPR"},
        {"披露", "信息", "公开", "透明", "说明"},
        {"终止", "提前", "解除", "违约", "撤销", "赎回"},
        {"调整", "变更", "修改", "更改", "单方面", "有权"},
        {"违反", "不得", "禁止", "合规", "违规"},
        {"消费者", "投资者", "客户", "用户"},
        {"授权", "同意", "许可", "自愿"},
        {"转嫁", "承担", "分摊", "支付"},
        {"误导", "虚假", "夸大", "隐瞒", "欺骗", "欺诈"},
        {"捆绑", "强制", "默认", "搭售"},
        {"个人", "隐私", "信息", "数据", "收集"},
    ]

    concept_score = 0.0
    # 使用滑动窗口双字词和三字词
    a_shingles = get_cjk_shingles(a_norm)
    b_shingles = get_cjk_shingles(b_norm)
    group_hits = 0
    group_total = 0
    for group in CONCEPT_GROUPS:
        a_has = bool(a_shingles & group)
        b_has = bool(b_shingles & group)
        if a_has or b_has:
            group_total += 1
            if a_has and b_has:
                group_hits += 1
    if group_total > 0:
        concept_score = group_hits / group_total

    # 混合加权
    final = 0.35 * kw_score + 0.15 * ngram_score + 0.15 * cjk_score + 0.35 * concept_score
    # 相同关键词数量产生的额外加分
    bonus = 0.05 * min(len(matched_kw), 6) / 6.0

    return round(min(1.0, final + bonus), 4)


def _compute_authority_score(reg: Regulation) -> float:
    """
    根据发布机构与时效性计算权威性评分。
    """
    # 发布机构权重
    issuer_weight = {
        "全国人民代表大会常务委员会": 1.0,
        "中国人民银行": 0.95,
        "中国银行保险监督管理委员会": 0.90,
        "国家金融监督管理总局": 0.90,
        "中国证券监督管理委员会": 0.85,
    }
    base = issuer_weight.get(reg.issuing_body, 0.7)

    # 时效性衰减（5年以上每年衰减 0.02）
    from datetime import datetime
    try:
        pub_year = int(reg.publish_date[:4])
        current_year = datetime.now().year
        years_old = current_year - pub_year
        timeline_factor = max(0.85, 1.0 - years_old * 0.02)
    except (ValueError, IndexError):
        timeline_factor = 0.9

    return round(base * timeline_factor, 3)


class RegulationKnowledgeBase:
    """法规知识库：支持语义检索、权威性评分、增量更新。"""

    def __init__(self, regulations: Optional[list[Regulation]] = None):
        self._regulations = regulations or REGULATIONS
        self._index = _build_index(self._regulations)
        self._authority_cache: dict[str, float] = {}

        # 构建法条级检索缓存
        self._all_clauses: list[tuple[str, str, str]] = []  # (reg_id, clause_text, clause_index)
        for reg in self._regulations:
            for idx, clause in enumerate(reg.clauses):
                self._all_clauses.append((reg.reg_id, clause, str(idx)))

    def get_regulation(self, reg_id: str) -> Regulation | None:
        return self._index.get(reg_id)

    def list_categories(self) -> list[str]:
        return sorted({r.category for r in self._regulations})

    def search(self, query: str, top_k: int = 5, threshold: float = 0.30) -> list[tuple[Regulation, float, float, list[int]]]:
        """
        语义检索：返回 (regulation, similarity, authority, matched_clause_indices)
        """
        scores: list[tuple[str, float, int]] = []  # (reg_id, sim_score, clause_idx)

        for reg_id, clause_text, clause_idx_str in self._all_clauses:
            sim = _compute_text_similarity(query, clause_text)
            if sim >= threshold:
                scores.append((reg_id, sim, int(clause_idx_str)))

        # 按 regulation 聚合，取最高分 clause
        reg_best: dict[str, tuple[float, list[int]]] = {}
        for reg_id, sim, clause_idx in scores:
            if reg_id not in reg_best or sim > reg_best[reg_id][0]:
                reg_best[reg_id] = (sim, [clause_idx])
            elif abs(sim - reg_best[reg_id][0]) < 0.001:
                if clause_idx not in reg_best[reg_id][1]:
                    reg_best[reg_id][1].append(clause_idx)

        # 排序取 top_k
        sorted_results = sorted(reg_best.items(), key=lambda x: x[1][0], reverse=True)[:top_k]

        results = []
        for reg_id, (sim, matched_indices) in sorted_results:
            reg = self._index.get(reg_id)
            if reg is None:
                continue
            if reg_id not in self._authority_cache:
                self._authority_cache[reg_id] = _compute_authority_score(reg)
            auth = self._authority_cache[reg_id]
            results.append((reg, sim, auth, matched_indices))

        return results

    def add_regulation(self, reg: Regulation) -> None:
        """增量添加法规"""
        if reg.reg_id in self._index:
            return
        self._regulations.append(reg)
        self._index[reg.reg_id] = reg
        for idx, clause in enumerate(reg.clauses):
            self._all_clauses.append((reg.reg_id, clause, str(idx)))

    @property
    def size(self) -> int:
        return len(self._regulations)

    @property
    def clause_count(self) -> int:
        return len(self._all_clauses)


# 全局默认知识库
_default_kb: RegulationKnowledgeBase | None = None


def get_knowledge_base() -> RegulationKnowledgeBase:
    global _default_kb
    if _default_kb is None:
        _default_kb = RegulationKnowledgeBase()
    return _default_kb
