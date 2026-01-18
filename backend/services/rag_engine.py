"""
RAG引擎 - 恋爱知识库
基于ChromaDB的检索增强生成系统
"""
import os
from typing import List, Dict, Any, Optional

# 尝试导入ChromaDB，不可用时使用简易知识库
try:
    import chromadb
    from chromadb.utils import embedding_functions
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    print("⚠️ ChromaDB不可用，使用SQLite简易知识库")

# 尝试导入 sentence-transformers
try:
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

# 导入简易知识库
from services.simple_knowledge_base import SimpleKnowledgeBase


class RAGEngine:
    def __init__(self):
        # 无论 ChromaDB 是否可用，都初始化简易知识库作为备份
        self.simple_kb = SimpleKnowledgeBase()
        
        if not CHROMA_AVAILABLE:
            # 使用简易知识库模式
            self.collection = None
            self.persist_directory = "./data/chroma"
            self.use_simple_kb = True
            print("📚 RAG引擎使用SQLite简易知识库")
            return
        
        self.use_simple_kb = False
            
        # 初始化ChromaDB
        self.persist_directory = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma")
        os.makedirs(self.persist_directory, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_directory)
        
        # 选择 Embedding 函数（优先本地模型）
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            # 使用本地多语言模型（支持中文，无需API）
            self.embedding_fn = SentenceTransformerEmbeddingFunction(
                model_name="paraphrase-multilingual-MiniLM-L12-v2"
            )
            print("📚 RAG引擎使用本地Embedding: paraphrase-multilingual-MiniLM-L12-v2")
        else:
            # Fallback到默认embedding
            self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
            print("📚 RAG引擎使用默认Embedding")
        
        # 获取或创建集合
        self.collection = self.client.get_or_create_collection(
            name="love_books",
            embedding_function=self.embedding_fn,
            metadata={"description": "恋爱知识库 - 800本书籍精华"}
        )

    async def query(self, query: str, context: Optional[str] = None, n_results: int = 3) -> List[Dict[str, Any]]:
        """
        查询知识库
        返回最相关的书籍片段
        """
        # 使用简易知识库模式
        if self.use_simple_kb or not CHROMA_AVAILABLE or self.collection is None:
            # 使用 SQLite 简易知识库查询
            results = self.simple_kb.search(query, n_results=n_results)
            if results:
                return results
            # 如果没有数据，返回默认示例
            return [
                {
                    "text": "根据《亲密关系》的理论，真正的亲密关系需要双方都愿意展示真实的自我，并接纳对方的不完美。",
                    "metadata": {"book": "亲密关系"},
                    "distance": 0.1
                }
            ]
        
        try:
            # 如果有上下文，拼接到查询中
            full_query = f"{context}\n{query}" if context else query
            
            results = self.collection.query(
                query_texts=[full_query],
                n_results=n_results,
                include=["documents", "metadatas", "distances"]
            )
            
            # 格式化结果
            formatted = []
            if results["documents"] and results["documents"][0]:
                for i, doc in enumerate(results["documents"][0]):
                    formatted.append({
                        "text": doc,
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "distance": results["distances"][0][i] if results["distances"] else 0
                    })
            
            return formatted
            
        except Exception as e:
            print(f"RAG查询失败: {e}")
            return []

    async def ingest_document(self, file_path: str, metadata: Dict[str, Any] = {}):
        """
        导入文档到知识库
        支持txt、epub、pdf格式
        """
        import hashlib
        
        # 读取文件内容
        content = self._read_file(file_path)
        if not content:
            raise ValueError(f"无法读取文件: {file_path}")
        
        # 切分文档
        chunks = self._split_text(content, chunk_size=500, overlap=100)
        
        # 生成ID
        file_hash = hashlib.md5(file_path.encode()).hexdigest()[:8]
        ids = [f"{file_hash}_{i}" for i in range(len(chunks))]
        
        # 为每个chunk添加元数据
        metadatas = []
        for i, chunk in enumerate(chunks):
            chunk_meta = metadata.copy()
            chunk_meta["chunk_index"] = i
            chunk_meta["source_file"] = file_path
            metadatas.append(chunk_meta)
        
        # 添加到ChromaDB
        self.collection.add(
            documents=chunks,
            ids=ids,
            metadatas=metadatas
        )
        
        print(f"✅ 已导入 {len(chunks)} 个片段: {file_path}")

    def _read_file(self, file_path: str) -> str:
        """读取文件内容"""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        
        elif ext == ".epub":
            try:
                import ebooklib
                from ebooklib import epub
                from bs4 import BeautifulSoup
                
                book = epub.read_epub(file_path)
                text_parts = []
                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        soup = BeautifulSoup(item.get_content(), "html.parser")
                        text_parts.append(soup.get_text())
                return "\n".join(text_parts)
            except ImportError:
                print("需要安装 ebooklib 和 beautifulsoup4")
                return ""
        
        elif ext == ".pdf":
            try:
                import pypdf
                reader = pypdf.PdfReader(file_path)
                text_parts = [page.extract_text() for page in reader.pages]
                return "\n".join(text_parts)
            except ImportError:
                print("需要安装 pypdf")
                return ""
        
        return ""

    def _split_text(self, text: str, chunk_size: int = 500, overlap: int = 100) -> List[str]:
        """
        递归字符切分器
        保持段落完整性
        """
        # 先按段落分割
        paragraphs = text.split("\n\n")
        
        chunks = []
        current_chunk = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            # 如果当前chunk加上新段落不超过限制，则合并
            if len(current_chunk) + len(para) + 2 <= chunk_size:
                current_chunk = f"{current_chunk}\n\n{para}" if current_chunk else para
            else:
                # 保存当前chunk
                if current_chunk:
                    chunks.append(current_chunk)
                
                # 如果段落本身超过限制，进一步切分
                if len(para) > chunk_size:
                    sub_chunks = self._split_long_paragraph(para, chunk_size, overlap)
                    chunks.extend(sub_chunks[:-1])
                    current_chunk = sub_chunks[-1]
                else:
                    current_chunk = para
        
        # 添加最后一个chunk
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks

    def _split_long_paragraph(self, text: str, chunk_size: int, overlap: int) -> List[str]:
        """切分超长段落"""
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # 尝试在句号处切分
            if end < len(text):
                last_period = text.rfind("。", start, end)
                if last_period > start:
                    end = last_period + 1
            
            chunks.append(text[start:end])
            start = end - overlap
        
        return chunks

    async def get_stats(self) -> Dict[str, Any]:
        """获取知识库统计信息"""
        if self.use_simple_kb or not CHROMA_AVAILABLE or self.collection is None:
            # 使用简易知识库的统计
            return self.simple_kb.get_stats()
        
        count = self.collection.count()
        return {
            "total_chunks": count,
            "collection_name": self.collection.name,
            "persist_directory": self.persist_directory
        }

    async def batch_ingest_directory(
        self, 
        directory: str, 
        extensions: List[str] = [".txt", ".epub", ".pdf"],
        max_files: int = 100
    ) -> Dict[str, Any]:
        """批量导入目录下的书籍"""
        # 优先使用简易知识库（无需 ChromaDB）
        if self.use_simple_kb or not CHROMA_AVAILABLE:
            return self.simple_kb.batch_ingest_directory(directory, max_files)
        """
        批量导入目录下的书籍
        """
        import glob
        
        results = {
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "details": []
        }
        
        # 递归查找所有匹配文件
        all_files = []
        for ext in extensions:
            pattern = os.path.join(directory, "**", f"*{ext}")
            all_files.extend(glob.glob(pattern, recursive=True))
        
        print(f"📚 找到 {len(all_files)} 个文件，将导入前 {max_files} 个")
        
        for file_path in all_files[:max_files]:
            try:
                # 从文件名提取书名
                book_name = os.path.splitext(os.path.basename(file_path))[0]
                
                # 检查是否已导入
                # 简单检查：如果已有同名书籍的chunks则跳过
                existing = self.collection.get(
                    where={"book": book_name},
                    limit=1
                )
                if existing and existing.get("ids"):
                    results["skipped"] += 1
                    continue
                
                await self.ingest_document(
                    file_path, 
                    metadata={"book": book_name}
                )
                results["success"] += 1
                results["details"].append({"file": book_name, "status": "success"})
                
            except Exception as e:
                results["failed"] += 1
                results["details"].append({
                    "file": os.path.basename(file_path), 
                    "status": "failed", 
                    "error": str(e)[:100]
                })
        
        return results

    async def search_by_book(self, book_name: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """搜索特定书籍的内容"""
        if not CHROMA_AVAILABLE or self.collection is None:
            return []
        
        try:
            results = self.collection.get(
                where={"book": book_name},
                limit=n_results,
                include=["documents", "metadatas"]
            )
            
            formatted = []
            if results["documents"]:
                for i, doc in enumerate(results["documents"]):
                    formatted.append({
                        "text": doc,
                        "metadata": results["metadatas"][i] if results["metadatas"] else {}
                    })
            
            return formatted
        except Exception as e:
            print(f"搜索书籍失败: {e}")
            return []

    async def get_all_books(self) -> List[str]:
        """获取所有已导入的书籍列表"""
        if not CHROMA_AVAILABLE or self.collection is None:
            return []
        
        try:
            # 获取所有元数据
            results = self.collection.get(
                include=["metadatas"],
                limit=10000  # 假设不超过1万个chunks
            )
            
            books = set()
            if results["metadatas"]:
                for meta in results["metadatas"]:
                    if meta and meta.get("book"):
                        books.add(meta["book"])
            
            return sorted(list(books))
        except Exception as e:
            print(f"获取书籍列表失败: {e}")
            return []
