"""
对话记忆管理
持久化存储与每个聊天对象的交互历史和学到的经验
"""
import os
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

# 尝试导入 ChromaDB
try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False


@dataclass
class PartnerMemory:
    """单个聊天对象的记忆"""
    partner_id: str
    name: str
    profile: Dict[str, Any]
    image_analysis: Optional[Dict[str, Any]]
    our_identity: Dict[str, Any]  # 我们采用的身份
    conversation_summary: str
    learned_preferences: List[str]  # 学到的对方偏好
    successful_topics: List[str]  # 成功的话题
    failed_topics: List[str]  # 失败的话题
    strategy_notes: str  # 策略备注
    relationship_stage: str  # 关系阶段：initial/warming/close/date
    last_interaction: str
    total_messages: int
    sentiment_trend: float  # -1 to 1


class ConversationMemory:
    """
    对话记忆管理器
    
    功能：
    1. 保存每个聊天对象的完整信息
    2. 记录对话历史和学到的经验
    3. 跨会话保持记忆
    """
    
    def __init__(self, persist_dir: str = "./data/memory"):
        self.persist_dir = persist_dir
        os.makedirs(persist_dir, exist_ok=True)
        
        # 内存缓存
        self.memories: Dict[str, PartnerMemory] = {}
        
        # 加载已有记忆
        self._load_all_memories()
        
        # ChromaDB 用于语义搜索历史
        if CHROMA_AVAILABLE:
            self.client = chromadb.PersistentClient(path=os.path.join(persist_dir, "chroma"))
            self.history_collection = self.client.get_or_create_collection(
                name="conversation_history",
                metadata={"description": "所有对话历史"}
            )
        else:
            self.history_collection = None

    def _load_all_memories(self):
        """加载所有已保存的记忆"""
        memory_file = os.path.join(self.persist_dir, "memories.json")
        if os.path.exists(memory_file):
            try:
                with open(memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for partner_id, mem_data in data.items():
                        self.memories[partner_id] = PartnerMemory(**mem_data)
                print(f"📚 已加载 {len(self.memories)} 个聊天对象的记忆")
            except Exception as e:
                print(f"加载记忆失败: {e}")

    def _save_all_memories(self):
        """保存所有记忆到磁盘"""
        memory_file = os.path.join(self.persist_dir, "memories.json")
        try:
            data = {pid: asdict(mem) for pid, mem in self.memories.items()}
            with open(memory_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存记忆失败: {e}")

    def save_partner(
        self,
        partner_id: str,
        name: str,
        profile: Dict[str, Any],
        image_analysis: Optional[Dict[str, Any]] = None,
        our_identity: Optional[Dict[str, Any]] = None
    ) -> PartnerMemory:
        """保存新的聊天对象"""
        memory = PartnerMemory(
            partner_id=partner_id,
            name=name,
            profile=profile,
            image_analysis=image_analysis,
            our_identity=our_identity or {},
            conversation_summary="刚开始接触",
            learned_preferences=[],
            successful_topics=[],
            failed_topics=[],
            strategy_notes="",
            relationship_stage="initial",
            last_interaction=datetime.now().isoformat(),
            total_messages=0,
            sentiment_trend=0.0
        )
        
        self.memories[partner_id] = memory
        self._save_all_memories()
        
        return memory

    def get_partner(self, partner_id: str) -> Optional[PartnerMemory]:
        """获取聊天对象的记忆"""
        return self.memories.get(partner_id)

    def update_after_conversation(
        self,
        partner_id: str,
        new_messages: List[Dict[str, str]],
        reflection_result: Optional[Dict[str, Any]] = None
    ):
        """对话后更新记忆"""
        if partner_id not in self.memories:
            return
        
        memory = self.memories[partner_id]
        memory.total_messages += len(new_messages)
        memory.last_interaction = datetime.now().isoformat()
        
        # 应用反思结果
        if reflection_result:
            # 更新成功/失败话题
            if reflection_result.get("topics_to_push"):
                for topic in reflection_result["topics_to_push"]:
                    if topic not in memory.successful_topics:
                        memory.successful_topics.append(topic)
            
            if reflection_result.get("topics_to_drop"):
                for topic in reflection_result["topics_to_drop"]:
                    if topic not in memory.failed_topics:
                        memory.failed_topics.append(topic)
            
            # 更新策略备注
            if reflection_result.get("next_strategy"):
                memory.strategy_notes = reflection_result["next_strategy"]
            
            # 更新情绪趋势
            if reflection_result.get("what_worked"):
                memory.sentiment_trend = min(1.0, memory.sentiment_trend + 0.1)
            if reflection_result.get("what_failed"):
                memory.sentiment_trend = max(-1.0, memory.sentiment_trend - 0.1)
        
        # 更新关系阶段
        if memory.total_messages > 50 and memory.sentiment_trend > 0.3:
            memory.relationship_stage = "close"
        elif memory.total_messages > 20:
            memory.relationship_stage = "warming"
        
        # 保存对话到向量数据库（用于语义搜索）
        if self.history_collection and new_messages:
            for i, msg in enumerate(new_messages):
                self.history_collection.add(
                    documents=[msg.get("message", "")],
                    ids=[f"{partner_id}_{memory.total_messages}_{i}"],
                    metadatas=[{
                        "partner_id": partner_id,
                        "sender": msg.get("sender", "unknown"),
                        "timestamp": datetime.now().isoformat()
                    }]
                )
        
        self._save_all_memories()

    def update_identity(self, partner_id: str, identity: Dict[str, Any]):
        """更新我方身份"""
        if partner_id in self.memories:
            self.memories[partner_id].our_identity = identity
            self._save_all_memories()

    def add_learned_preference(self, partner_id: str, preference: str):
        """添加学到的偏好"""
        if partner_id in self.memories:
            if preference not in self.memories[partner_id].learned_preferences:
                self.memories[partner_id].learned_preferences.append(preference)
                self._save_all_memories()

    def get_context_for_chat(self, partner_id: str) -> Dict[str, Any]:
        """获取聊天时需要的上下文"""
        memory = self.memories.get(partner_id)
        if not memory:
            return {}
        
        return {
            "partner_name": memory.name,
            "partner_profile": memory.profile,
            "our_identity": memory.our_identity,
            "relationship_stage": memory.relationship_stage,
            "learned_preferences": memory.learned_preferences,
            "successful_topics": memory.successful_topics[-5:],  # 最近5个成功话题
            "failed_topics": memory.failed_topics[-5:],
            "strategy_notes": memory.strategy_notes,
            "sentiment_trend": memory.sentiment_trend,
            "total_messages": memory.total_messages
        }

    def search_similar_conversations(
        self, 
        query: str, 
        partner_id: Optional[str] = None,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """搜索相似的历史对话"""
        if not self.history_collection:
            return []
        
        try:
            where_filter = {"partner_id": partner_id} if partner_id else None
            results = self.history_collection.query(
                query_texts=[query],
                n_results=n_results,
                where=where_filter
            )
            
            formatted = []
            if results["documents"] and results["documents"][0]:
                for i, doc in enumerate(results["documents"][0]):
                    formatted.append({
                        "message": doc,
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {}
                    })
            
            return formatted
        except Exception as e:
            print(f"搜索历史失败: {e}")
            return []

    def get_all_partners(self) -> List[Dict[str, Any]]:
        """获取所有聊天对象列表"""
        return [
            {
                "id": pid,
                "name": mem.name,
                "stage": mem.relationship_stage,
                "messages": mem.total_messages,
                "last_interaction": mem.last_interaction
            }
            for pid, mem in self.memories.items()
        ]

    def get_stats(self) -> Dict[str, Any]:
        """获取记忆统计"""
        return {
            "total_partners": len(self.memories),
            "total_messages": sum(m.total_messages for m in self.memories.values()),
            "stages": {
                "initial": sum(1 for m in self.memories.values() if m.relationship_stage == "initial"),
                "warming": sum(1 for m in self.memories.values() if m.relationship_stage == "warming"),
                "close": sum(1 for m in self.memories.values() if m.relationship_stage == "close"),
                "date": sum(1 for m in self.memories.values() if m.relationship_stage == "date")
            }
        }
