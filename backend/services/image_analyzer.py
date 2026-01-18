"""
图像分析服务
使用GPT-4o Vision进行面相/气质分析
"""
import os
import base64
from typing import Dict, Any
from openai import AsyncOpenAI


class ImageAnalyzer:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        
        # 用户偏好（应从配置加载）
        self.preferences = {
            "ideal_type": "知性、温婉、喜欢阅读",
            "dislike": "夜店风、过于暴露",
            "face_preferences": "眼神清澈、鼻梁高挺"
        }

    async def analyze(self, image_base64: str) -> Dict[str, Any]:
        """
        分析照片，返回评分和特征标签
        """
        try:
            # 构建GPT-4o Vision请求（使用OpenRouter格式）
            response = await self.client.chat.completions.create(
                model="anthropic/claude-3.5-sonnet",  # 使用 Claude 模型
                messages=[
                    {
                        "role": "system",
                        "content": """你是一个约会照片风格顾问。你的任务是分析照片的整体风格和氛围，帮助用户判断是否符合其审美偏好。

请以JSON格式输出结果，包含以下字段：
{
    "score": 1-10的评分,
    "tags": ["标签1", "标签2", ...],  // 如：书卷气、户外风、文艺范、休闲风
    "risk_flag": true/false,  // 是否存在过度滤镜等不真实迹象
    "reasoning": "分析说明"
}

只输出JSON，不要Markdown标记。"""
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"""请分析这张照片的整体风格和氛围：

我的审美偏好：
- 喜欢：{self.preferences['ideal_type']}
- 不喜欢：{self.preferences['dislike']}

分析要点：
1. 场景：照片的拍摄环境是什么？（咖啡厅、户外、室内等）
2. 穿搭风格：衣着打扮反映了什么审美？
3. 整体氛围：给你什么感觉？
4. 真实性：是否有明显的过度美颜或滤镜？"""
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_base64}",
                                    "detail": "low"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=500
            )
            
            # 解析响应
            content = response.choices[0].message.content
            
            # 尝试解析JSON
            import json
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                # 如果解析失败，尝试提取JSON部分
                import re
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    result = {
                        "score": 5.0,
                        "tags": [],
                        "risk_flag": False,
                        "reasoning": content
                    }
            
            return {
                "score": float(result.get("score", 5)),
                "tags": result.get("tags", []),
                "risk_flag": result.get("risk_flag", False),
                "reasoning": result.get("reasoning", "分析完成")
            }
            
        except Exception as e:
            return {
                "score": 5.0,
                "tags": [],
                "risk_flag": False,
                "reasoning": f"图片分析失败: {str(e)}"
            }

    async def analyze_multiple(self, images: list) -> Dict[str, Any]:
        """
        分析多张照片，返回综合评估
        """
        if not images:
            return {"score": 5.0, "tags": [], "risk_flag": False, "reasoning": "没有照片"}
        
        # 分析每张照片
        results = []
        for img in images[:3]:  # 最多分析3张以节省Token
            result = await self.analyze(img)
            results.append(result)
        
        # 综合评分
        avg_score = sum(r["score"] for r in results) / len(results)
        all_tags = list(set(tag for r in results for tag in r.get("tags", [])))
        any_risk = any(r.get("risk_flag", False) for r in results)
        
        return {
            "score": round(avg_score, 1),
            "tags": all_tags,
            "risk_flag": any_risk,
            "reasoning": " | ".join(r.get("reasoning", "")[:50] for r in results)
        }
