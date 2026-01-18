"""
Profile分析服务
综合评估用户资料，结合RAG知识库提供理论背书
"""
import os
from typing import Dict, Any, List
from .rag_engine import RAGEngine

# 检查OpenAI是否可用
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
MOCK_MODE = not OPENAI_API_KEY or OPENAI_API_KEY.strip() == ""

if not MOCK_MODE:
    from openai import AsyncOpenAI
else:
    print("⚠️ 没有OpenAI API Key，ProfileAnalyzer使用Mock模式")

class ProfileAnalyzer:
    def __init__(self):
        if not MOCK_MODE:
            self.client = AsyncOpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)
        else:
            self.client = None
        self.rag = RAGEngine()
        
        # 星座兼容性矩阵（示例，可扩展）
        self.zodiac_compatibility = {
            "巨蟹座": {
                "天蝎座": 95, "双鱼座": 90, "金牛座": 85,
                "处女座": 80, "摩羯座": 75, "巨蟹座": 70,
                "狮子座": 60, "天秤座": 55, "水瓶座": 50,
                "白羊座": 45, "射手座": 40, "双子座": 35
            }
            # 可以添加更多星座
        }
        
        # 用户偏好（应从配置加载）
        self.user_preferences = {
            "min_age": 22,
            "max_age": 35,
            "ideal_type": "知性、温婉、喜欢阅读",
            "deal_breakers": "夜店风、过于暴露、寻找casual关系",
            "user_zodiac": "巨蟹座",
            "require_verified": False,
            "required_tags": [],
            "exclude_keywords": ["ethically non-monogamous", "looking for something casual", "hookup"]
        }

    async def analyze(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        主分析流程
        1. 硬性条件过滤
        2. 软性偏好评分
        3. RAG知识库背书
        4. 综合推荐
        """
        score = 5.0  # 基础分
        risk_flags = []
        reasoning_parts = []
        
        # ========== 硬性条件检查 ==========
        
        # 年龄检查
        age = profile.get("age")
        if age:
            if age < self.user_preferences["min_age"]:
                return self._reject(f"年龄 {age} 低于最低要求 {self.user_preferences['min_age']}")
            if age > self.user_preferences["max_age"]:
                return self._reject(f"年龄 {age} 超过最高要求 {self.user_preferences['max_age']}")
            
            # 年龄在范围内，加分
            age_center = (self.user_preferences["min_age"] + self.user_preferences["max_age"]) / 2
            age_bonus = 1 - abs(age - age_center) / 10
            score += age_bonus
            reasoning_parts.append(f"年龄 {age} 在理想范围内")
        
        # Bio关键词检查（红旗检测）
        bio = profile.get("bio", "") or ""
        for keyword in self.user_preferences["exclude_keywords"]:
            if keyword.lower() in bio.lower():
                risk_flags.append(f"Bio包含敏感词: {keyword}")
                score -= 2.0
        
        # ========== 软性偏好评分 ==========
        
        # 认证加分
        if profile.get("identity_verified"):
            score += 0.5
            reasoning_parts.append("已实名认证")
        if profile.get("education_verified"):
            score += 0.5
            reasoning_parts.append("学历已认证")
        
        # 星座兼容性
        partner_zodiac = profile.get("zodiac")
        if partner_zodiac and self.user_preferences.get("user_zodiac"):
            user_zodiac = self.user_preferences["user_zodiac"]
            if user_zodiac in self.zodiac_compatibility:
                compat = self.zodiac_compatibility[user_zodiac].get(partner_zodiac, 50)
                zodiac_score = (compat - 50) / 50  # -1 to +1
                score += zodiac_score
                reasoning_parts.append(f"{partner_zodiac}与{user_zodiac}兼容度: {compat}%")
        
        # 标签匹配
        tags = profile.get("tags", [])
        required_tags = self.user_preferences.get("required_tags", [])
        for tag in required_tags:
            if tag in tags:
                score += 0.3
                reasoning_parts.append(f"符合要求标签: {tag}")
        
        # ========== RAG知识库背书 ==========
        
        book_reference = None
        suggested_opener = None
        
        if bio and len(bio) > 20:
            # 生成查询
            query = await self._generate_rag_query(profile)
            rag_results = await self.rag.query(query)
            
            if rag_results:
                book_reference = rag_results[0].get("text", "")[:200]
                source = rag_results[0].get("metadata", {}).get("book", "恋爱经典")
                reasoning_parts.append(f"根据《{source}》的理论，{self._extract_insight(book_reference)}")
                
                # 基于书籍生成开场白建议
                suggested_opener = await self._generate_opener(profile, rag_results)
        
        # ========== 综合评分 ==========
        
        # 确保分数在合理范围
        score = max(0, min(10, score))
        recommend = score >= 6.5 and len(risk_flags) == 0
        
        return {
            "score": round(score, 1),
            "recommend": recommend,
            "reasoning": "。".join(reasoning_parts) if reasoning_parts else "基础评估完成",
            "book_reference": book_reference,
            "risk_flags": risk_flags,
            "suggested_opener": suggested_opener
        }

    def _reject(self, reason: str) -> Dict[str, Any]:
        """快速拒绝返回"""
        return {
            "score": 0,
            "recommend": False,
            "reasoning": f"❌ 不符合硬性条件: {reason}",
            "book_reference": None,
            "risk_flags": [reason],
            "suggested_opener": None
        }

    async def _generate_rag_query(self, profile: Dict[str, Any]) -> str:
        """根据Profile特征生成RAG查询"""
        bio = profile.get("bio", "")
        tags = profile.get("tags", [])
        
        # Mock模式：直接返回基于Bio的简单查询
        if MOCK_MODE or self.client is None:
            return f"如何与喜欢{', '.join(tags[:2]) if tags else '阅读'}的人建立亲密关系？"
        
        prompt = f"""根据以下约会对象的信息，生成一个关于恋爱兼容性的查询问题：
Bio: {bio[:200]}
标签: {', '.join(tags[:5])}
用户理想型: {self.user_preferences['ideal_type']}

只输出问题，不要其他内容。"""

        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100
        )
        
        return response.choices[0].message.content.strip()

    def _extract_insight(self, book_text: str) -> str:
        """从书籍片段提取关键洞察"""
        # 简单截取，实际可以用LLM提炼
        return book_text[:100] + "..." if len(book_text) > 100 else book_text

    async def _generate_opener(self, profile: Dict[str, Any], rag_results: List) -> str:
        """生成基于书籍理论的开场白"""
        bio = profile.get("bio", "")
        tags = profile.get("tags", [])
        name = profile.get("name", "你")
        
        # Mock模式：返回模板开场白
        if MOCK_MODE or self.client is None:
            if "读书" in tags or "阅读" in bio:
                return f"看到{name}也喜欢阅读，最近在看什么书呢？🙂"
            elif "旅行" in tags or "旅行" in bio:
                return f"看到{name}喜欢旅行，最想去的地方是哪里呀？✨"
            elif "咖啡" in tags or "咖啡" in bio:
                return f"也是咖啡爱好者吗？有推荐的店吗？☕"
            else:
                return f"嗨～看到你的资料觉得挺有意思的😊 有什么兴趣爱好吗？"
        
        book_wisdom = rag_results[0].get("text", "") if rag_results else ""
        
        prompt = f"""你是一个恋爱顾问，请根据以下信息生成一个自然、有趣的开场白：

对方Bio: {bio[:150]}
对方标签: {', '.join(tags[:5])}
书籍建议: {book_wisdom[:150]}

要求：
- 真诚、不油腻
- 与对方的兴趣/Bio内容相关
- 能引发对方回复的开放性问题
- 中文，50字以内

只输出开场白，不要其他内容。"""

        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100
        )
        
        return response.choices[0].message.content.strip()
