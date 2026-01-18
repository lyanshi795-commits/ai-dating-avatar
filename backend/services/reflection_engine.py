"""
反思引擎
分析对话效果，动态调整策略
"""
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from openai import AsyncOpenAI


@dataclass
class ConversationTurn:
    """单轮对话"""
    sender: str  # "user" or "partner"
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    reaction_time_seconds: Optional[float] = None  # 对方回复用时


@dataclass
class StrategyAdjustment:
    """策略调整建议"""
    overall_assessment: str  # 整体评估
    what_worked: List[str]  # 成功之处
    what_failed: List[str]  # 失败之处
    next_strategy: str  # 下一步策略
    topics_to_push: List[str]  # 可以深入的话题
    topics_to_drop: List[str]  # 应该放弃的话题
    tone_adjustment: str  # 语气调整建议
    urgency_level: str  # 紧迫程度：low/medium/high
    book_wisdom: str  # 书籍理论支持


class ReflectionEngine:
    """
    反思引擎
    
    核心功能：
    1. 分析对话节奏（回复速度、长度、情绪）
    2. 识别积极/消极信号
    3. 查询书籍：类似情况的处理建议
    4. 生成策略调整方案
    """
    
    def __init__(self, rag_engine=None):
        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        self.rag_engine = rag_engine
        
        # 情绪词典
        self.positive_signals = [
            "哈哈", "😂", "😊", "❤", "好有趣", "太好了", "期待", 
            "想", "喜欢", "开心", "可爱", "！", "～", "嘻嘻"
        ]
        self.negative_signals = [
            "嗯", "哦", "好吧", "行吧", "随便", "都可以", 
            "没什么", "再说吧", "忙", "累", "。"
        ]
        self.escalation_signals = [
            "见面", "约", "电话", "微信", "周末", "一起", "下次"
        ]

    async def reflect(
        self,
        conversation: List[Dict[str, str]],
        partner_profile: Dict[str, Any],
        current_identity: Optional[Any] = None
    ) -> StrategyAdjustment:
        """
        反思对话，生成策略调整
        """
        # 1. 分析对话指标
        metrics = self._analyze_metrics(conversation)
        
        # 2. 查询书籍知识
        book_wisdom = ""
        if self.rag_engine and conversation:
            last_exchange = conversation[-2:] if len(conversation) >= 2 else conversation
            context = " ".join([m.get("message", "") for m in last_exchange])
            query = f"对方说'{context}'，这意味着什么？应该如何回应？"
            results = await self.rag_engine.query(query, n_results=2)
            if results:
                book_wisdom = results[0].get("text", "")[:300]
        
        # 3. 用 LLM 生成策略调整
        adjustment = await self._generate_adjustment(
            conversation, partner_profile, metrics, book_wisdom
        )
        
        return adjustment

    def _analyze_metrics(self, conversation: List[Dict[str, str]]) -> Dict[str, Any]:
        """分析对话指标"""
        if not conversation:
            return {"status": "no_conversation"}
        
        partner_messages = [m for m in conversation if m.get("sender") == "partner"]
        user_messages = [m for m in conversation if m.get("sender") == "user"]
        
        # 计算指标
        metrics = {
            "total_turns": len(conversation),
            "partner_messages": len(partner_messages),
            "user_messages": len(user_messages),
            "avg_partner_length": 0,
            "avg_user_length": 0,
            "positive_count": 0,
            "negative_count": 0,
            "escalation_signals": 0,
            "last_sender": conversation[-1].get("sender") if conversation else None
        }
        
        # 平均消息长度
        if partner_messages:
            metrics["avg_partner_length"] = sum(
                len(m.get("message", "")) for m in partner_messages
            ) / len(partner_messages)
        if user_messages:
            metrics["avg_user_length"] = sum(
                len(m.get("message", "")) for m in user_messages
            ) / len(user_messages)
        
        # 情绪信号
        for msg in partner_messages:
            text = msg.get("message", "")
            for signal in self.positive_signals:
                if signal in text:
                    metrics["positive_count"] += 1
            for signal in self.negative_signals:
                if signal in text:
                    metrics["negative_count"] += 1
            for signal in self.escalation_signals:
                if signal in text:
                    metrics["escalation_signals"] += 1
        
        # 计算情绪倾向
        total_signals = metrics["positive_count"] + metrics["negative_count"]
        if total_signals > 0:
            metrics["sentiment_ratio"] = metrics["positive_count"] / total_signals
        else:
            metrics["sentiment_ratio"] = 0.5
        
        # 投入度（对方消息长度/我方消息长度）
        if metrics["avg_user_length"] > 0:
            metrics["investment_ratio"] = metrics["avg_partner_length"] / metrics["avg_user_length"]
        else:
            metrics["investment_ratio"] = 1.0
        
        return metrics

    async def _generate_adjustment(
        self,
        conversation: List[Dict[str, str]],
        partner_profile: Dict[str, Any],
        metrics: Dict[str, Any],
        book_wisdom: str
    ) -> StrategyAdjustment:
        """使用 LLM 生成策略调整"""
        
        # 格式化对话
        conv_text = "\n".join([
            f"{'我' if m.get('sender') == 'user' else '对方'}: {m.get('message', '')}"
            for m in conversation[-10:]  # 最近10条
        ])
        
        prompt = f"""你是一个恋爱策略顾问。分析以下对话，给出策略调整建议。

【对方信息】
- 名字：{partner_profile.get('name', '未知')}
- 年龄：{partner_profile.get('age', '未知')}
- 简介：{partner_profile.get('bio', '无')[:100]}

【对话记录】
{conv_text}

【对话指标】
- 对方平均消息长度：{metrics.get('avg_partner_length', 0):.0f}字
- 积极信号：{metrics.get('positive_count', 0)}次
- 消极信号：{metrics.get('negative_count', 0)}次
- 情绪倾向：{metrics.get('sentiment_ratio', 0.5):.0%}积极
- 投入比：{metrics.get('investment_ratio', 1):.1f}

【书籍参考】
{book_wisdom if book_wisdom else '暂无'}

【任务】
分析对话效果并给出调整建议，输出JSON：
{{
    "overall_assessment": "整体评估（1-2句话）",
    "what_worked": ["成功之处1", "成功之处2"],
    "what_failed": ["失败之处1"],
    "next_strategy": "下一步策略建议",
    "topics_to_push": ["可以深入的话题"],
    "topics_to_drop": ["应该放弃的话题"],
    "tone_adjustment": "语气调整建议",
    "urgency_level": "low/medium/high"
}}

只输出JSON。"""

        try:
            response = await self.client.chat.completions.create(
                model="anthropic/claude-3.5-sonnet",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.6
            )
            
            import json
            content = response.choices[0].message.content.strip()
            
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                import re
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    raise ValueError("无法解析")
            
            return StrategyAdjustment(
                overall_assessment=data.get("overall_assessment", "对话进展正常"),
                what_worked=data.get("what_worked", []),
                what_failed=data.get("what_failed", []),
                next_strategy=data.get("next_strategy", "继续当前策略"),
                topics_to_push=data.get("topics_to_push", []),
                topics_to_drop=data.get("topics_to_drop", []),
                tone_adjustment=data.get("tone_adjustment", "保持当前语气"),
                urgency_level=data.get("urgency_level", "medium"),
                book_wisdom=book_wisdom
            )
            
        except Exception as e:
            print(f"反思分析失败: {e}")
            # 基于规则返回
            sentiment = metrics.get("sentiment_ratio", 0.5)
            if sentiment >= 0.7:
                assessment = "对话进展顺利，对方情绪积极"
                strategy = "可以适当升温，尝试更深入的话题"
            elif sentiment >= 0.4:
                assessment = "对话平稳，需要激发更多兴趣"
                strategy = "尝试新话题或有趣的互动"
            else:
                assessment = "对方兴趣不高，需要调整方向"
                strategy = "避免追问，换个轻松话题或暂时冷却"
            
            return StrategyAdjustment(
                overall_assessment=assessment,
                what_worked=[],
                what_failed=[],
                next_strategy=strategy,
                topics_to_push=[],
                topics_to_drop=[],
                tone_adjustment="根据对方反应调整",
                urgency_level="medium",
                book_wisdom=book_wisdom
            )

    def quick_signal_check(self, message: str) -> Dict[str, Any]:
        """快速检查单条消息的信号"""
        result = {
            "positive": 0,
            "negative": 0,
            "escalation": 0,
            "length": len(message),
            "has_question": "?" in message or "？" in message
        }
        
        for signal in self.positive_signals:
            if signal in message:
                result["positive"] += 1
        for signal in self.negative_signals:
            if signal in message:
                result["negative"] += 1
        for signal in self.escalation_signals:
            if signal in message:
                result["escalation"] += 1
        
        return result
