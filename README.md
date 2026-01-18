# AI Dating Avatar (AI约会分身)

> 智能地筛选，有理论地恋爱 ✨

基于Android无障碍服务的跨平台约会助手，集成视觉分析、个性化语言模仿及百本恋爱经典知识库。

## 📁 项目结构

```
ai-dating-avatar/
├── android/                    # Android客户端
│   └── app/
│       └── src/main/
│           ├── java/.../
│           │   ├── core/
│           │   │   ├── DatingAgentService.kt    # 无障碍服务核心
│           │   │   ├── NodeWalker.kt            # UI树遍历算法
│           │   │   └── AgentForegroundService.kt # 保活服务
│           │   ├── data/
│           │   │   └── ProfileData.kt           # 数据模型
│           │   ├── network/
│           │   │   └── ApiClient.kt             # API客户端
│           │   └── ui/
│           │       └── MainActivity.kt          # 主界面
│           └── res/
│               ├── layout/activity_main.xml
│               ├── xml/accessibility_service_config.xml
│               └── values/strings.xml
│
├── backend/                    # Python后端
│   ├── main.py                 # FastAPI入口
│   ├── services/
│   │   ├── profile_analyzer.py # Profile分析（星座+RAG）
│   │   ├── image_analyzer.py   # GPT-4o Vision图像分析
│   │   ├── chat_generator.py   # 聊天回复生成
│   │   └── rag_engine.py       # 知识库检索引擎
│   ├── requirements.txt
│   └── .env.example
│
└── README.md
```

## 🚀 快速开始

### 后端服务

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入 OPENAI_API_KEY

# 启动服务
python main.py
```

服务将在 `http://localhost:8000` 启动。

### Android客户端

1. 使用 Android Studio 打开 `android/` 目录
2. 修改 `ApiClient.kt` 中的 `BASE_URL` 为你的后端地址
3. Build & Run 到真机
4. 在系统设置中开启无障碍服务

## 🔧 核心功能

### 📊 智能筛选
- **硬性条件过滤**：年龄、距离、敏感词检测
- **星座兼容性**：内置12星座匹配矩阵
- **标签匹配**：自定义必要/排除标签
- **红旗检测**：识别 casual/hookup 等关键词

### 📸 视觉分析
- **GPT-4o Vision**：场景、气质、风格分析
- **面相评估**：根据用户偏好评分
- **风险检测**：过度修图、疑似盗图识别

### 📚 RAG知识库
- **百本恋爱经典**：《亲密关系》《爱的五种语言》等
- **理论背书**：每个推荐都有书籍引用
- **智能开场白**：基于对方特点生成

### 💬 聊天辅助
- **风格模仿**：学习你的聊天习惯
- **3选1回复**：幽默/真诚/调皮三种风格
- **悬浮球显示**：不打断正常聊天

### 👆 拟人操作
- **贝塞尔曲线滑动**：模拟真人手指弧线
- **随机时间扰动**：避免机械化检测
- **咖啡时间算法**：强制休息防封号

## ⚙️ 配置说明

### 用户偏好 (`profile_analyzer.py`)

```python
self.user_preferences = {
    "min_age": 22,
    "max_age": 35,
    "ideal_type": "知性、温婉、喜欢阅读",
    "deal_breakers": "夜店风、过于暴露",
    "user_zodiac": "巨蟹座",
    "require_verified": False,
    "exclude_keywords": ["casual", "hookup"]
}
```

### 目标APP包名 (`accessibility_service_config.xml`)

```xml
android:packageNames="com.qianshou.app,com.bumble.app"
```

## 📖 导入恋爱书籍

```bash
# 调用API导入
curl -X POST http://localhost:8000/api/rag/ingest \
  -H "Content-Type: application/json" \
  -d '{"file_path": "/path/to/book.epub", "metadata": {"book": "亲密关系"}}'
```

支持格式：`.txt`, `.epub`, `.pdf`

## ⚠️ 注意事项

1. **仅供学习研究**，请遵守平台服务条款
2. **隐私保护**：截图/聊天数据即时处理，不持久化
3. **专用设备**：建议使用备用手机运行
4. **反检测**：默认关闭全自动，使用辅助模式

## 🗓️ 开发路线图

- [x] 第一阶段：全视之眼 (The Observer)
- [ ] 第二阶段：智慧大脑 (The Judge)
- [ ] 第三阶段：风格分身 (The Mimic)
- [ ] 第四阶段：完全体 (The Agent)

## 📄 License

MIT License - 仅供学习交流使用
