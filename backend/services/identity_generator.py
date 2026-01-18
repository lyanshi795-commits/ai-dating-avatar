"""
虚拟身份生成器
根据对方 Profile 和图像分析，生成最匹配的"我方人设"
"""
import os
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from openai import AsyncOpenAI


@dataclass
class VirtualIdentity:
    """虚拟身份数据结构"""
    persona: str  # 人设定位，如"温暖的邻家学长"
    speaking_style: str  # 说话风格
    core_traits: List[str]  # 核心特质
    topics_to_discuss: List[str]  # 适合聊的话题
    topics_to_avoid: List[str]  # 避免的话题
    opening_strategy: str  # 开场策略
    emotional_approach: str  # 情感路线
    book_references: List[str] = field(default_factory=list)  # 理论依据


class IdentityGenerator:
    """
    智能身份生成器
    
    核心逻辑：
    1. 分析对方的外貌气质、兴趣爱好、价值观
    2. 查询知识库：什么类型的人能吸引对方
    3. 生成最适合的虚拟身份
    """
    
    def __init__(self, rag_engine=None):
        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        self.rag_engine = rag_engine
        
        # 预设人设模板（可从知识库动态扩展）
        self.persona_templates = {
            "温暖学长": {
                "traits": ["成熟稳重", "有责任感", "善于倾听"],
                "style": "温和幽默，偶尔调侃",
                "suitable_for": ["需要安全感的女生", "比较内向的女生"]
            },
            "阳光男孩": {
                "traits": ["活力四射", "爱运动", "乐观开朗"],
                "style": "轻松活泼，多用表情",
                "suitable_for": ["外向女生", "喜欢户外活动的女生"]
            },
            "文艺青年": {
                "traits": ["有深度", "爱阅读", "感性细腻"],
                "style": "文艺走心，偶尔诗意",
                "suitable_for": ["文艺女生", "喜欢思考的女生"]
            },
            "幽默搞怪": {
                "traits": ["风趣", "脑洞大", "不按套路"],
                "style": "段子手，反差萌",
                "suitable_for": ["活泼女生", "喜欢有趣的女生"]
            },
            "霸道总裁": {
                "traits": ["自信", "有主见", "目标明确"],
                "style": "简洁有力，偶尔强势",
                "suitable_for": ["需要被引领的女生", "喜欢强者的女生"]
            }
        }

    async def generate_identity(
        self, 
        partner_profile: Dict[str, Any],
        image_analysis: Optional[Dict[str, Any]] = None
    ) -> VirtualIdentity:
        """
        生成匹配的虚拟身份
        """
        # 1. 整合对方信息
        partner_summary = self._summarize_partner(partner_profile, image_analysis)
        
        # 2. 查询知识库：如何吸引这类人
        book_insights = []
        if self.rag_engine:
            query = f"如何吸引{partner_summary}类型的女生？什么样的男生最能引起她的兴趣？"
            results = await self.rag_engine.query(query, n_results=3)
            book_insights = [r.get("text", "")[:200] for r in results]
        
        # 3. 用 LLM 生成最佳身份
        identity = await self._generate_with_llm(partner_profile, image_analysis, book_insights)
        
        return identity

    def _summarize_partner(
        self, 
        profile: Dict[str, Any], 
        image_analysis: Optional[Dict[str, Any]]
    ) -> str:
        """总结对方特点"""
        parts = []
        
        if profile.get("bio"):
            parts.append(f"简介：{profile['bio'][:100]}")
        if profile.get("tags"):
            parts.append(f"标签：{', '.join(profile['tags'][:5])}")
        if profile.get("zodiac"):
            parts.append(f"星座：{profile['zodiac']}")
        if image_analysis:
            if image_analysis.get("tags"):
                parts.append(f"气质：{', '.join(image_analysis['tags'][:3])}")
            if image_analysis.get("reasoning"):
                parts.append(f"印象：{image_analysis['reasoning'][:100]}")
        
        return "；".join(parts) if parts else "信息有限"

    async def _generate_with_llm(
        self,
        profile: Dict[str, Any],
        image_analysis: Optional[Dict[str, Any]],
        book_insights: List[str]
    ) -> VirtualIdentity:
        """使用 LLM 生成身份"""
        
        prompt = f"""你是一个恋爱策略专家。根据对方的信息，为用户生成一个最能吸引对方的虚拟人设。

【对方信息】
- 名字：{profile.get('name', '未知')}
- 年龄：{profile.get('age', '未知')}
- 星座：{profile.get('zodiac', '未知')}
- 简介：{profile.get('bio', '无')[:200]}
- 标签：{', '.join(profile.get('tags', [])[:5])}
- 图像分析：{image_analysis.get('reasoning', '无') if image_analysis else '无'}
- 气质标签：{', '.join(image_analysis.get('tags', [])) if image_analysis else '无'}

【书籍知识参考】
{chr(10).join(book_insights) if book_insights else '暂无'}

【任务】
设计一个能最大化吸引对方的虚拟人设，输出JSON格式：
{{
    "persona": "人设定位（如：温暖的邻家学长）",
    "speaking_style": "说话风格描述",
    "core_traits": ["特质1", "特质2", "特质3"],
    "topics_to_discuss": ["话题1", "话题2", "话题3"],
    "topics_to_avoid": ["避免话题1", "避免话题2"],
    "opening_strategy": "如何开场",
    "emotional_approach": "情感路线（如：循序渐进、欲擒故纵）"
}}

只输出JSON，不要其他内容。"""

        try:
            response = await self.client.chat.completions.create(
                model="anthropic/claude-3.5-sonnet",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.7
            )
            
            import json
            content = response.choices[0].message.content.strip()
            
            # 解析 JSON
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                import re
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    raise ValueError("无法解析响应")
            
            return VirtualIdentity(
                persona=data.get("persona", "神秘绅士"),
                speaking_style=data.get("speaking_style", "温和幽默"),
                core_traits=data.get("core_traits", ["有趣", "真诚"]),
                topics_to_discuss=data.get("topics_to_discuss", ["兴趣爱好"]),
                topics_to_avoid=data.get("topics_to_avoid", ["前任", "负面话题"]),
                opening_strategy=data.get("opening_strategy", "从共同兴趣切入"),
                emotional_approach=data.get("emotional_approach", "循序渐进"),
                book_references=book_insights[:2]
            )
            
        except Exception as e:
            print(f"身份生成失败: {e}")
            # 返回默认身份
            return VirtualIdentity(
                persona="温暖的邻家学长",
                speaking_style="温和幽默，善于倾听",
                core_traits=["成熟稳重", "有责任感", "幽默风趣"],
                topics_to_discuss=["旅行", "美食", "电影"],
                topics_to_avoid=["前任", "工作压力"],
                opening_strategy="从对方兴趣爱好切入",
                emotional_approach="循序渐进，先建立信任"
            )

    async def update_identity(
        self, 
        current_identity: VirtualIdentity,
        feedback: Dict[str, Any]
    ) -> VirtualIdentity:
        """
        根据反馈更新身份
        """
        # TODO: 根据反思引擎的分析调整人设
        return current_identity
