"""
简易知识库存储
使用 SQLite + JSON 作为 ChromaDB 的临时替代方案
待 ChromaDB 安装成功后可无缝切换
"""
import os
import json
import sqlite3
from typing import List, Dict, Any, Optional
import hashlib


class SimpleKnowledgeBase:
    """
    简易知识库
    使用 SQLite 存储文档，TF-IDF 简单匹配
    """
    
    def __init__(self, db_path: str = "./data/knowledge.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建文档表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                book_name TEXT,
                chunk_index INTEGER,
                keywords TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 创建关键词索引表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS keywords (
                keyword TEXT,
                doc_id TEXT,
                frequency INTEGER,
                PRIMARY KEY (keyword, doc_id)
            )
        """)
        
        conn.commit()
        conn.close()
        print("📚 简易知识库初始化完成")
    
    def add_document(self, content: str, book_name: str, chunk_index: int = 0):
        """添加文档"""
        doc_id = hashlib.md5(f"{book_name}_{chunk_index}_{content[:50]}".encode()).hexdigest()
        
        # 提取关键词（简单分词）
        keywords = self._extract_keywords(content)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # 插入文档
            cursor.execute("""
                INSERT OR REPLACE INTO documents (id, content, book_name, chunk_index, keywords)
                VALUES (?, ?, ?, ?, ?)
            """, (doc_id, content, book_name, chunk_index, json.dumps(keywords)))
            
            # 插入关键词索引
            for kw, freq in keywords.items():
                cursor.execute("""
                    INSERT OR REPLACE INTO keywords (keyword, doc_id, frequency)
                    VALUES (?, ?, ?)
                """, (kw, doc_id, freq))
            
            conn.commit()
        finally:
            conn.close()
        
        return doc_id
    
    def search(self, query: str, n_results: int = 3) -> List[Dict[str, Any]]:
        """搜索相关文档"""
        query_keywords = set(self._extract_keywords(query).keys())
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # 查找包含查询关键词的文档
            if not query_keywords:
                # 如果没有关键词，返回随机文档
                cursor.execute("""
                    SELECT id, content, book_name FROM documents 
                    ORDER BY RANDOM() LIMIT ?
                """, (n_results,))
            else:
                # 按匹配关键词数量排序
                placeholders = ','.join(['?' for _ in query_keywords])
                cursor.execute(f"""
                    SELECT d.id, d.content, d.book_name, COUNT(k.keyword) as match_count
                    FROM documents d
                    JOIN keywords k ON d.id = k.doc_id
                    WHERE k.keyword IN ({placeholders})
                    GROUP BY d.id
                    ORDER BY match_count DESC
                    LIMIT ?
                """, list(query_keywords) + [n_results])
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    "text": row[1],
                    "metadata": {"book": row[2]},
                    "distance": 0.5  # 模拟距离
                })
            
            return results
        finally:
            conn.close()
    
    def _extract_keywords(self, text: str) -> Dict[str, int]:
        """提取关键词（简单实现）"""
        # 中文关键词列表
        important_words = [
            "爱情", "关系", "亲密", "信任", "沟通", "理解", "尊重", "包容",
            "吸引", "魅力", "自信", "幽默", "真诚", "温暖", "浪漫", "激情",
            "约会", "表白", "追求", "暧昧", "心理", "情感", "依恋", "安全感",
            "女生", "男生", "恋爱", "感情", "心动", "喜欢", "爱", "情侣",
            "开场", "搭讪", "聊天", "话题", "回复", "互动", "升温", "暧昧"
        ]
        
        keywords = {}
        for word in important_words:
            count = text.count(word)
            if count > 0:
                keywords[word] = count
        
        return keywords
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT COUNT(*) FROM documents")
            doc_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(DISTINCT book_name) FROM documents")
            book_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT DISTINCT book_name FROM documents")
            books = [row[0] for row in cursor.fetchall()]
            
            return {
                "total_chunks": doc_count,
                "book_count": book_count,
                "books": books
            }
        finally:
            conn.close()
    
    def ingest_file(self, file_path: str, chunk_size: int = 500) -> int:
        """导入文件"""
        book_name = os.path.splitext(os.path.basename(file_path))[0]
        
        # 读取文件
        content = self._read_file(file_path)
        if not content:
            return 0
        
        # 切分文档
        chunks = self._split_text(content, chunk_size)
        
        # 添加到数据库
        for i, chunk in enumerate(chunks):
            self.add_document(chunk, book_name, i)
        
        print(f"✅ 已导入 {len(chunks)} 个片段: {book_name}")
        return len(chunks)
    
    def _read_file(self, file_path: str) -> str:
        """读取文件"""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == ".txt":
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()
            except:
                with open(file_path, "r", encoding="gbk", errors="ignore") as f:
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
                print("需要安装 ebooklib")
                return ""
            except Exception as e:
                print(f"读取epub失败: {e}")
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
            except Exception as e:
                print(f"读取pdf失败: {e}")
                return ""
        
        return ""
    
    def _split_text(self, text: str, chunk_size: int = 500) -> List[str]:
        """切分文本"""
        paragraphs = text.split("\n\n")
        
        chunks = []
        current_chunk = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            if len(current_chunk) + len(para) + 2 <= chunk_size:
                current_chunk = f"{current_chunk}\n\n{para}" if current_chunk else para
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = para[:chunk_size] if len(para) > chunk_size else para
        
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks
    
    def batch_ingest_directory(self, directory: str, max_files: int = 100) -> Dict[str, Any]:
        """批量导入目录"""
        import glob
        
        results = {"success": 0, "failed": 0, "total_chunks": 0}
        
        # 查找所有文件
        all_files = []
        for ext in [".txt", ".epub", ".pdf"]:
            pattern = os.path.join(directory, "**", f"*{ext}")
            all_files.extend(glob.glob(pattern, recursive=True))
        
        print(f"📚 找到 {len(all_files)} 个文件，将导入前 {max_files} 个")
        
        for file_path in all_files[:max_files]:
            try:
                count = self.ingest_file(file_path)
                if count > 0:
                    results["success"] += 1
                    results["total_chunks"] += count
            except Exception as e:
                results["failed"] += 1
                print(f"导入失败: {file_path} - {e}")
        
        return results


# 创建全局实例
simple_kb = SimpleKnowledgeBase()
