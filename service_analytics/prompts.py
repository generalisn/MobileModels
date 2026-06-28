"""
LLM prompt templates for opportunity mining and quality inspection.
All prompts ask the model to return structured JSON so outputs can be
parsed deterministically.
"""

OPPORTUNITY_SYSTEM = """\
你是一名资深电商商机分析师，擅长从客服聊天记录中识别购买意向、产品偏好和销售机会。
你的输出必须是合法的 JSON 对象，字段名使用英文，字段值可以用中文。
不要输出任何 JSON 以外的内容。
"""

OPPORTUNITY_USER = """\
请分析以下电商客服会话记录，输出商机挖掘结果。

会话记录（按时间顺序）：
{conversation_text}

请严格按照以下 JSON schema 返回结果：
{{
  "intent_level": "A|B|C|D",
  "purchase_stage": "awareness|consideration|decision|repurchase|post_sale",
  "opportunity_score": <0-100的浮点数>,
  "products_of_interest": [
    {{
      "product_name": "...",
      "model_or_sku": "...",
      "interest_signals": ["原话片段1", "原话片段2"],
      "price_point_mentioned": "..."
    }}
  ],
  "budget_signals": ["...", "..."],
  "competitor_mentions": ["竞品品牌或型号"],
  "price_sensitivity": "high|medium|low|unknown",
  "follow_up_priority": "immediate|within_24h|within_week|no_action",
  "follow_up_suggestions": ["话术建议1", "话术建议2"],
  "key_pain_points": ["痛点1", "痛点2"],
  "upsell_opportunities": ["机会1", "机会2"],
  "summary": "一两句话的商机摘要"
}}

评分参考：
- A级（强意向）：明确询价、已加购/下单、催单、要求优惠 → 80-100分
- B级（中意向）：反复咨询参数、对比多款、询问活动 → 50-79分
- C级（弱意向）：泛泛了解，暂无明确购买动作 → 20-49分
- D级（无意向）：纯售后/退换货/投诉/闲聊 → 0-19分
"""

QUALITY_SYSTEM = """\
你是一名专业的电商客服质检专家，负责对客服会话进行全面的服务质量评估。
你的输出必须是合法的 JSON 对象，字段名使用英文，字段值可以用中文。
不要输出任何 JSON 以外的内容。
"""

QUALITY_USER = """\
请对以下电商客服会话进行质检评分分析。

会话记录（按时间顺序）：
{conversation_text}

检测到的违禁词命中（预处理结果）：
{prohibited_hits}

响应时间统计（预处理结果）：
{response_stats}

请严格按照以下 JSON schema 返回结果（总分100分）：
{{
  "score_breakdown": {{
    "response_timeliness": <0-20>,
    "issue_resolution": <0-25>,
    "service_attitude": <0-20>,
    "script_compliance": <0-15>,
    "professionalism": <0-10>,
    "complaint_risk": <0-10>
  }},
  "compliance_issues": ["问题1", "问题2"],
  "positive_highlights": ["亮点1", "亮点2"],
  "issue_resolved": true|false|null,
  "customer_sentiment": "positive|neutral|negative|escalated",
  "complaint_risk_level": "high|medium|low",
  "improvement_suggestions": ["建议1", "建议2"],
  "summary": "一两句话的质检摘要"
}}

评分维度说明：
- response_timeliness（0-20）：首响时长、平均响应时长是否符合SLA
- issue_resolution（0-25）：客户问题是否得到有效解决，解决方案是否合理
- service_attitude（0-20）：礼貌用语、耐心程度、主动服务意识
- script_compliance（0-15）：开场白/结束语、话术规范、敏感词规避
- professionalism（0-10）：产品知识、问题处理专业度
- complaint_risk（0-10）：无投诉风险=10，有风险酌情扣分
"""
