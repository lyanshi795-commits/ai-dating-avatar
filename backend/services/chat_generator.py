"""
聊天生成服务 - 增强版
融合虚拟身份 + RAG知识库 + 反思策略
"""
import os
from typing import List, Dict, Any, Optional
from openai import AsyncOpenAI


class ChatGenerator:
    def __init__(self, rag_engine=None, identity=None, memory_context=None):
        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        self.rag_engine = rag_engine
        self.current_identity = identity
        self.memory_context = memory_context
        
        # 默认用户聊天风格（可被身份覆盖）
        self.default_style = {
            "name": "开发者",
            "traits": [
                "喜欢用emoji表达情绪",
                "不爱用句号结尾",
                "喜欢反问句",
                "偶尔用网络流行语",
                "幽默但不油腻"
            ],
            "preferred_emoji": ["😂", "🤔", "👀", "✨", "🙈"],
            "avoid": ["哈哈哈哈", "亲爱的", "宝贝", "么么哒"]
        }

    def set_identity(self, identity: Dict[str, Any]):
        """设置当前使用的虚拟身份"""
        self.current_identity = identity

    def set_memory_context(self, context: Dict[str, Any]):
        """设置记忆上下文"""
        self.memory_context = context

    async def generate_suggestions_enhanced(
        self, 
        messages: List[Dict[str, str]], 
        partner_profile: Dict[str, Any],
        strategy_notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        增强版回复生成
        融合：身份人设 + 知识库 + 记忆 + 策略
        """
        # 1. 构建对话历史
        conversation = self._format_conversation(messages)
        partner_info = self._format_partner_info(partner_profile)
        
        # 2. 查询知识库获取相关理论
        book_wisdom = ""
        if self.rag_engine and messages:
            last_message = messages[-1].get("message", "") if messages else ""
            query = f"对方说：{last_message}。如何巧妙回应？"
            try:
                results = await self.rag_engine.query(query, n_results=2)
                if results:
                    book_wisdom = "\n".join([r.get("text", "")[:150] for r in results])
            except:
                pass
        
        # 3. 获取身份信息
        identity_info = self._format_identity()
        
        # 4. 获取记忆上下文
        memory_info = self._format_memory()
        
        # 5. 构建增强 prompt
        prompt = f"""你是一个恋爱高手，正在帮助用户生成聊天回复。

【我的人设】
{identity_info}

【对方信息】
{partner_info}

【对话历史】
{conversation}

【书籍智慧参考】
{book_wisdom if book_wisdom else "暂无"}

【历史经验】
{memory_info}

【策略提示】
{strategy_notes if strategy_notes else "正常对话，循序渐进"}

【任务】
基于以上信息，生成3个回复选项，每个风格不同：
1. 幽默风趣型 - 轻松调侃
2. 真诚走心型 - 展现真实
3. 调皮暧昧型 - 适度升温

要求：
- 完全符合"我的人设"的说话风格
- 巧妙运用书籍智慧（如有）
- 避免历史经验中失败的话题
- 每条30字以内
- 能推动关系发展

输出格式（每行一个，不要编号）：
回复1
回复2
回复3"""

        try:
            response = await self.client.chat.completions.create(
                model="anthropic/claude-3.5-sonnet",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.8
            )
            
            content = response.choices[0].message.content.strip()
            suggestions = [line.strip() for line in content.split("\n") if line.strip()]
            
            # 确保3个
            while len(suggestions) < 3:
                suggestions.append("有点忙，稍后回你~")
            
            return {
                "suggestions": suggestions[:3],
                "book_reference": book_wisdom[:200] if book_wisdom else None,
                "identity_used": self.current_identity.get("persona") if self.current_identity else None
            }
            
        except Exception as e:
            return {
                "suggestions": [
                    "有点忙，稍后回你~",
                    "这个话题挺有意思的",
                    "你怎么看呢？"
                ],
                "error": str(e)
            }

    async def generate_suggestions(
        self, 
        messages: List[Dict[str, str]], 
        partner_profile: Dict[str, Any]
    ) -> List[str]:
        """
        兼容旧版API - 生成3个候选回复
        """
        result = await self.generate_suggestions_enhanced(messages, partner_profile)
        return result.get("suggestions", [])

    async def generate_opener_enhanced(
        self, 
        partner_profile: Dict[str, Any],
        image_analysis: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        增强版开场白生成
        """
        partner_info = self._format_partner_info(partner_profile)
        identity_info = self._format_identity()
        
        # 查询知识库
        book_wisdom = ""
        if self.rag_engine:
            bio = partner_profile.get("bio", "")
            tags = partner_profile.get("tags", [])
            query = f"如何开场与喜欢{', '.join(tags[:3]) if tags else '未知'}的人聊天？"
            try:
                results = await self.rag_engine.query(query, n_results=1)
                if results:
                    book_wisdom = results[0].get("text", "")[:200]
            except:
                pass
        
        # 图像分析信息
        image_info = ""
        if image_analysis:
            image_info = f"气质标签：{', '.join(image_analysis.get('tags', []))}"
        
        prompt = f"""你是一个恋爱高手，请生成一个完美的开场白。

【我的人设】
{identity_info}

【对方信息】
{partner_info}
{image_info}

【参考理论】
{book_wisdom if book_wisdom else "从对方兴趣切入"}

【任务】
生成3个不同风格的开场白：
1. 轻松自然型
2. 有趣好奇型
3. 独特印象型

要求：
- 符合我的人设
- 与对方特点相关
- 30字以内
- 引发回复欲

每行一个，不要编号："""

        try:
            response = await self.client.chat.completions.create(
                model="anthropic/claude-3.5-sonnet",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.9
            )
            
            content = response.choices[0].message.content.strip()
            openers = [line.strip() for line in content.split("\n") if line.strip()]
            
            return {
                "openers": openers[:3] if len(openers) >= 3 else openers + ["嗨～看到你的资料觉得挺有意思的😊"],
                "book_reference": book_wisdom if book_wisdom else None,
                "strategy": self.current_identity.get("opening_strategy") if self.current_identity else None
            }
            
        except Exception as e:
            return {
                "openers": ["嗨～看到你的资料觉得挺有意思的😊"],
                "error": str(e)
            }

    async def generate_opener(self, profile: Dict[str, Any]) -> str:
        """兼容旧版API"""
        result = await self.generate_opener_enhanced(profile)
        openers = result.get("openers", [])
        return openers[0] if openers else "嗨～看到你的资料觉得挺有意思的😊"

    def _format_conversation(self, messages: List[Dict[str, str]]) -> str:
        """格式化对话历史"""
        if not messages:
            return "（还没有对话）"
        
        lines = []
        for msg in messages[-8:]:  # 保留最近8条
            sender = "我" if msg.get("sender") == "user" else "对方"
            lines.append(f"{sender}: {msg.get('message', '')}")
        
        return "\n".join(lines)

    def _format_partner_info(self, profile: Dict[str, Any]) -> str:
        """格式化对方信息"""
        parts = []
        if profile.get("name"):
            parts.append(f"名字: {profile['name']}")
        if profile.get("age"):
            parts.append(f"年龄: {profile['age']}")
        if profile.get("zodiac"):
            parts.append(f"星座: {profile['zodiac']}")
        if profile.get("bio"):
            parts.append(f"简介: {profile['bio'][:150]}")
        if profile.get("tags"):
            parts.append(f"标签: {', '.join(profile['tags'][:5])}")
        
        return "\n".join(parts) if parts else "暂无详细信息"

    def _format_identity(self) -> str:
        """格式化身份信息"""
        if not self.current_identity:
            # 使用默认风格
            return f"""人设：普通真诚的年轻人
说话风格：{', '.join(self.default_style['traits'])}
常用emoji：{', '.join(self.default_style['preferred_emoji'])}
避免：{', '.join(self.default_style['avoid'])}"""
        
        identity = self.current_identity
        return f"""人设：{identity.get('persona', '普通青年')}
说话风格：{identity.get('speaking_style', '自然随意')}
核心特质：{', '.join(identity.get('core_traits', []))}
适合话题：{', '.join(identity.get('topics_to_discuss', []))}
避免话题：{', '.join(identity.get('topics_to_avoid', []))}
情感路线：{identity.get('emotional_approach', '循序渐进')}"""

    def _format_memory(self) -> str:
        """格式化记忆上下文"""
        if not self.memory_context:
            return "首次对话，暂无历史经验"
        
        ctx = self.memory_context
        parts = []
        
        if ctx.get("relationship_stage"):
            stage_map = {
                "initial": "刚开始接触",
                "warming": "逐渐升温中",
                "close": "关系较近",
                "date": "已约会过"
            }
            parts.append(f"关系阶段：{stage_map.get(ctx['relationship_stage'], ctx['relationship_stage'])}")
        
        if ctx.get("successful_topics"):
            parts.append(f"成功话题：{', '.join(ctx['successful_topics'][-3:])}")
        
        if ctx.get("failed_topics"):
            parts.append(f"失败话题（避免）：{', '.join(ctx['failed_topics'][-3:])}")
        
        if ctx.get("learned_preferences"):
            parts.append(f"了解到的偏好：{', '.join(ctx['learned_preferences'][-3:])}")
        
        if ctx.get("strategy_notes"):
            parts.append(f"当前策略：{ctx['strategy_notes']}")
        
        return "\n".join(parts) if parts else "暂无历史经验"
