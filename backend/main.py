"""
AI约会分身 - 后端服务
FastAPI + GPT-4o + ChromaDB RAG
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uvicorn
import os
from dotenv import load_dotenv

from services.profile_analyzer import ProfileAnalyzer
from services.image_analyzer import ImageAnalyzer
from services.chat_generator import ChatGenerator
from services.rag_engine import RAGEngine

load_dotenv()

app = FastAPI(
    title="AI Dating Avatar Backend",
    description="智能约会分身后端服务 - 基于GPT-4o和百本恋爱经典知识库",
    version="0.1.0"
)

# CORS配置（允许Android App访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化服务
profile_analyzer = ProfileAnalyzer()
image_analyzer = ImageAnalyzer()
chat_generator = ChatGenerator()
rag_engine = RAGEngine()


# ==================== 数据模型 ====================

class ProfileData(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    zodiac: Optional[str] = None
    distance: Optional[str] = None
    bio: Optional[str] = None
    education: Optional[str] = None
    occupation: Optional[str] = None
    height: Optional[int] = None
    tags: List[str] = []
    is_verified: bool = False
    identity_verified: bool = False
    education_verified: bool = False
    photos: List[str] = []  # Base64 encoded
    source_app: Optional[str] = None
    extras: Dict[str, Any] = {}


class ImageRequest(BaseModel):
    image: str  # Base64 encoded


class ChatMessage(BaseModel):
    sender: str
    message: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    partner_profile: ProfileData


class AnalysisResponse(BaseModel):
    score: float
    recommend: bool
    reasoning: str
    book_reference: Optional[str] = None
    risk_flags: List[str] = []
    suggested_opener: Optional[str] = None


class ImageAnalysisResponse(BaseModel):
    score: float
    tags: List[str]
    risk_flag: bool
    reasoning: str


class ChatSuggestionsResponse(BaseModel):
    suggestions: List[str]


# ==================== API端点 ====================

@app.get("/")
async def root():
    return {"message": "AI Dating Avatar Backend is running", "version": "0.1.0"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_profile(profile: ProfileData):
    """
    分析用户资料，返回匹配度评分和推荐建议
    结合RAG知识库提供书籍理论背书
    """
    try:
        result = await profile_analyzer.analyze(profile.model_dump())
        return AnalysisResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze-image", response_model=ImageAnalysisResponse)
async def analyze_image(request: ImageRequest):
    """
    分析照片，进行面相/气质评估
    使用GPT-4o Vision API
    """
    try:
        result = await image_analyzer.analyze(request.image)
        return ImageAnalysisResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat-suggest", response_model=ChatSuggestionsResponse)
async def get_chat_suggestions(request: ChatRequest):
    """
    根据聊天上下文和对方资料，生成3个回复建议
    使用LoRA微调模型（如已训练）或基础模型
    """
    try:
        messages = [{"sender": m.sender, "message": m.message} for m in request.messages]
        suggestions = await chat_generator.generate_suggestions(
            messages, 
            request.partner_profile.model_dump()
        )
        return ChatSuggestionsResponse(suggestions=suggestions)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/query")
async def query_knowledge_base(query: str, context: Optional[str] = None):
    """
    直接查询恋爱知识库
    用于调试和测试RAG系统
    """
    try:
        results = await rag_engine.query(query, context)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/ingest")
async def ingest_book(file_path: str, metadata: Dict[str, Any] = {}):
    """
    导入新书籍到知识库
    """
    try:
        await rag_engine.ingest_document(file_path, metadata)
        return {"status": "success", "message": f"Ingested {file_path}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/stats")
async def get_rag_stats():
    """获取知识库统计"""
    try:
        stats = await rag_engine.get_stats()
        books = await rag_engine.get_all_books()
        stats["books"] = books
        stats["book_count"] = len(books)
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/batch-ingest")
async def batch_ingest_books(directory: str, max_files: int = 50):
    """
    批量导入目录下的书籍
    """
    try:
        results = await rag_engine.batch_ingest_directory(directory, max_files=max_files)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 智能分身 API ====================

# 延迟导入新模块（避免启动时循环依赖）
identity_generator = None
reflection_engine = None
conversation_memory = None

def _init_advanced_services():
    """初始化高级服务"""
    global identity_generator, reflection_engine, conversation_memory
    if identity_generator is None:
        from services.identity_generator import IdentityGenerator
        from services.reflection_engine import ReflectionEngine
        from services.conversation_memory import ConversationMemory
        
        identity_generator = IdentityGenerator(rag_engine=rag_engine)
        reflection_engine = ReflectionEngine(rag_engine=rag_engine)
        conversation_memory = ConversationMemory()


class IdentityRequest(BaseModel):
    partner_profile: ProfileData
    image_analysis: Optional[Dict[str, Any]] = None


class ReflectionRequest(BaseModel):
    messages: List[ChatMessage]
    partner_profile: ProfileData


class PartnerSaveRequest(BaseModel):
    partner_id: str
    name: str
    profile: ProfileData
    image_analysis: Optional[Dict[str, Any]] = None


@app.post("/api/identity/generate")
async def generate_identity(request: IdentityRequest):
    """
    根据对方信息生成最匹配的虚拟身份
    """
    _init_advanced_services()
    try:
        identity = await identity_generator.generate_identity(
            request.partner_profile.model_dump(),
            request.image_analysis
        )
        return {
            "persona": identity.persona,
            "speaking_style": identity.speaking_style,
            "core_traits": identity.core_traits,
            "topics_to_discuss": identity.topics_to_discuss,
            "topics_to_avoid": identity.topics_to_avoid,
            "opening_strategy": identity.opening_strategy,
            "emotional_approach": identity.emotional_approach,
            "book_references": identity.book_references
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/reflect")
async def reflect_conversation(request: ReflectionRequest):
    """
    反思对话效果，生成策略调整建议
    """
    _init_advanced_services()
    try:
        messages = [{"sender": m.sender, "message": m.message} for m in request.messages]
        result = await reflection_engine.reflect(
            messages,
            request.partner_profile.model_dump()
        )
        return {
            "overall_assessment": result.overall_assessment,
            "what_worked": result.what_worked,
            "what_failed": result.what_failed,
            "next_strategy": result.next_strategy,
            "topics_to_push": result.topics_to_push,
            "topics_to_drop": result.topics_to_drop,
            "tone_adjustment": result.tone_adjustment,
            "urgency_level": result.urgency_level,
            "book_wisdom": result.book_wisdom
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/memory/save-partner")
async def save_partner(request: PartnerSaveRequest):
    """保存聊天对象到记忆"""
    _init_advanced_services()
    try:
        memory = conversation_memory.save_partner(
            request.partner_id,
            request.name,
            request.profile.model_dump(),
            request.image_analysis
        )
        return {"status": "success", "partner_id": request.partner_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/memory/partners")
async def get_all_partners():
    """获取所有聊天对象列表"""
    _init_advanced_services()
    try:
        partners = conversation_memory.get_all_partners()
        stats = conversation_memory.get_stats()
        return {"partners": partners, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/memory/partner/{partner_id}")
async def get_partner_context(partner_id: str):
    """获取特定聊天对象的上下文"""
    _init_advanced_services()
    try:
        context = conversation_memory.get_context_for_chat(partner_id)
        if not context:
            raise HTTPException(status_code=404, detail="Partner not found")
        return context
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
