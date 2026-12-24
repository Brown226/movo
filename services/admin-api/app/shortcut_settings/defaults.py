from __future__ import annotations


DEFAULT_SHORTCUT_ENTRIES = [
    ("content.wechat", "content", "内容生成", "通知公告", "newspaper", "请围绕 {topic} 起草一份内部通知或工作联系单，明确事项背景、具体要求、责任分工和完成时限，语言简洁规范。"),
    ("content.report", "content", "内容生成", "汇报材料", "document", "请围绕 {topic} 撰写一份工程汇报提纲，包含背景现状、工作进展、存在问题、原因分析、下一步措施和需协调事项。"),
    ("content.ppt", "content", "内容生成", "PPT生成", "easel", "请围绕 {topic} 生成一份面向工程管理层的汇报 PPT 大纲，不超过 12 页，每页给出标题、要点和数据/图表建议。"),
    ("content.image_prd", "content", "内容生成", "图片转说明", "image", "我将上传系统截图或现场照片，请识别其中的关键信息，整理成结构化的工程说明或问题清单，并标注需补充确认的内容。"),
    ("content.translate", "content", "内容生成", "文档翻译", "language", "我将上传一份工程文档，请将其翻译为中文（或英文），保留原有章节结构、表格、术语和缩写，并统一专业术语表述。"),
    ("content.fill_form", "content", "内容生成", "文档填表", "grid", "我将上传一份资料文档和一份表格模板，请从资料中提取关键信息填入模板，缺失或不确定的字段标注为“待补充”。"),
    ("external.web", "external", "外部搜索", "标准规范检索", "search", "请检索关于 {topic} 的公开标准规范和技术资料，整理来源、适用范围、关键条款和注意事项。"),
    ("external.industry", "external", "外部搜索", "行业动态", "earth", "请调研 {industry/topic} 领域的发展动态，涵盖技术趋势、主要单位、关键数据和风险提示。"),
    ("external.competitor", "external", "外部搜索", "技术方案对比", "analytics", "请调研 {competitor/field} 并进行对比，涵盖技术路线、核心指标、实施成本、优劣势和可借鉴之处。"),
    ("external.policy_news", "external", "外部搜索", "政策法规", "shield", "请检索关于 {topic} 的最新政策法规或行业通知，按时间线整理，并说明对工程管理可能产生的影响。"),
    ("external.overview", "external", "外部搜索", "资料综述", "albums", "请汇总并梳理关于 {topic} 的技术资料，按主题或观点分类、注明来源并总结结论。"),
    ("external.fact_check", "external", "外部搜索", "数据核实", "stats", "请核实以下数据或说法：{claim to check}。给出依据、可信度和尚待确认的部分。"),
    ("internal.search", "internal", "内部知识", "查知识库", "qa", "请在内部知识库中检索与 {topic} 相关的制度、规程或技术资料，按背景、关键条款、可引用依据和待确认问题整理结果。"),
    ("internal.history", "internal", "内部知识", "查历史文档", "files", "请查找与 {topic} 相关的历史工程文档、会议纪要和往来函件，按来源、主要结论和可复用内容整理。"),
    ("internal.policy", "internal", "内部知识", "查制度规范", "briefcase", "请查找公司关于 {topic} 的管理制度、流程规范或操作规程，总结适用范围、核心要求、执行要点和注意事项。"),
    ("internal.project", "internal", "内部知识", "查项目资料", "albums", "请检索与 {project/topic} 相关的项目资料，总结项目背景、当前进展、存在问题、风险和建议的下一步工作。"),
    ("internal.customer", "internal", "内部知识", "查会议纪要", "document", "请查找与 {topic} 相关的会议纪要和工作联系单，整理议定事项、责任人、完成时限和待办事项。"),
    ("internal.training", "internal", "内部知识", "查培训资料", "library", "请查找关于 {topic} 的培训课件、技术交底或学习材料，整理成学习大纲、核心要点和实操注意事项。"),
    ("systems.sales", "systems", "连接系统", "查进度台账", "stats", "请查询 {project/topic} 当前的形象进度和考核节点完成情况，汇总计划完成率、滞后项及原因说明。"),
    ("systems.root_cause", "systems", "连接系统", "偏差分析", "analytics", "请基于近 30 天的进度、质量或安全数据，分析主要偏差及原因，区分人员、设备、材料、工艺、环境和计划因素。"),
    ("systems.inventory", "systems", "连接系统", "查物料库存", "files", "请查询当前物料库存和近 7 天领用记录，识别紧缺、积压或需要补采的物料，并给出处理建议。"),
    ("systems.customer", "systems", "连接系统", "查合同履约", "briefcase", "请查询相关合同和采购订单的执行情况，汇总合同金额、到货/付款节点、履约偏差和风险提示。"),
    ("systems.daily", "systems", "连接系统", "工程日报", "document", "请生成今日工程/运维日报，涵盖施工或运维进展、质量安全情况、存在问题、明日计划及需协调事项。"),
    ("systems.mcp", "systems", "连接系统", "调用内部工具", "build", "请使用已配置的内部系统或 MCP 工具完成以下任务：{task goal}。先说明拟使用的工具和数据来源，再执行并总结结果。"),
]

CATEGORY_ICON_KEYS = {
    "content": "create",
    "external": "globe",
    "internal": "library",
    "systems": "server",
}


def default_entries() -> list[dict[str, object]]:
    return [
        {
            "id": entry_id,
            "type": "prompt",
            "categoryKey": category_key,
            "categoryLabel": category_label,
            "label": label,
            "iconKey": icon_key,
            "categoryIconKey": CATEGORY_ICON_KEYS.get(category_key, "grid"),
            "iconSvg": "",
            "categoryIconSvg": "",
            "prompt": prompt,
            "resourceId": "",
            "enabled": True,
            "locked": False,
        }
        for entry_id, category_key, category_label, label, icon_key, prompt in DEFAULT_SHORTCUT_ENTRIES
    ]