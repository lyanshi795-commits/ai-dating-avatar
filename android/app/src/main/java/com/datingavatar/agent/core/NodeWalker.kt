package com.datingavatar.agent.core

import android.util.Log
import android.view.accessibility.AccessibilityNodeInfo
import com.datingavatar.agent.data.ProfileData
import java.util.ArrayDeque

/**
 * 智能节点遍历器 (View Walker)
 * 
 * 使用语义启发式算法从UI树中提取Profile数据
 * 不依赖不稳定的resource-id，而是基于内容特征定位元素
 */
class NodeWalker {

    companion object {
        private const val TAG = "NodeWalker"
        
        // 星座列表
        private val ZODIAC_SIGNS = listOf(
            "白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座",
            "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座",
            "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
            "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"
        )
        
        // 系统文本（需过滤）
        private val SYSTEM_TEXT = listOf(
            "返回", "设置", "更多", "分享", "举报", "Back", "Settings", "More", "Share", "Report"
        )
        
        // 认证标识
        private val VERIFICATION_KEYWORDS = listOf(
            "已实名", "已认证", "学历认证", "工作认证", "Verified", "Real", "实名"
        )
    }

    /**
     * 分析屏幕提取Profile数据
     * @param rootNode 根节点
     * @param packageName APP包名
     */
    fun analyzeScreen(rootNode: AccessibilityNodeInfo, packageName: String): ProfileData {
        val profile = ProfileData()
        
        // 使用BFS遍历节点树
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(rootNode)
        
        val allTextNodes = mutableListOf<TextNode>()
        val tagCandidates = mutableListOf<String>()
        
        while (queue.isNotEmpty()) {
            val node = queue.removeFirst()
            
            try {
                val text = node.text?.toString() ?: ""
                val contentDesc = node.contentDescription?.toString() ?: ""
                val className = node.className?.toString() ?: ""
                val resourceId = node.viewIdResourceName ?: ""
                
                // 获取节点位置
                val bounds = android.graphics.Rect()
                node.getBoundsInScreen(bounds)
                
                // 收集所有文本节点
                if (text.isNotBlank()) {
                    allTextNodes.add(TextNode(text, bounds, className, resourceId))
                }
                
                // 检查认证状态
                checkVerification(text, contentDesc, profile)
                
                // 提取星座
                extractZodiac(text, profile)
                
                // 提取年龄
                extractAge(text, profile)
                
                // 识别标签容器（通常是RecyclerView或横向滚动容器）
                if (isTagContainer(node, className)) {
                    extractTags(node, tagCandidates)
                }
                
                // 遍历子节点
                for (i in 0 until node.childCount) {
                    node.getChild(i)?.let { queue.add(it) }
                }
                
            } catch (e: Exception) {
                Log.w(TAG, "节点解析异常: ${e.message}")
            }
        }
        
        // 后处理：从所有文本中推断姓名和Bio
        refineProfile(profile, allTextNodes, packageName)
        profile.tags = tagCandidates.distinct()
        
        return profile
    }

    /**
     * 检查认证状态
     */
    private fun checkVerification(text: String, contentDesc: String, profile: ProfileData) {
        val combined = "$text $contentDesc"
        for (keyword in VERIFICATION_KEYWORDS) {
            if (combined.contains(keyword, ignoreCase = true)) {
                profile.isVerified = true
                if (keyword.contains("学历") || keyword.contains("Education")) {
                    profile.educationVerified = true
                }
                if (keyword.contains("实名") || keyword.contains("Real")) {
                    profile.identityVerified = true
                }
            }
        }
    }

    /**
     * 提取星座
     */
    private fun extractZodiac(text: String, profile: ProfileData) {
        for (zodiac in ZODIAC_SIGNS) {
            if (text.contains(zodiac)) {
                profile.zodiac = zodiac
                return
            }
        }
    }

    /**
     * 提取年龄
     */
    private fun extractAge(text: String, profile: ProfileData) {
        // 匹配 "25岁" 或 "25 years" 格式
        val ageRegex = Regex("(\\d{2})[岁\\s]*(years)?", RegexOption.IGNORE_CASE)
        ageRegex.find(text)?.let {
            val age = it.groupValues[1].toIntOrNull()
            if (age != null && age in 18..60) {
                profile.age = age
            }
        }
    }

    /**
     * 判断是否为标签容器
     */
    private fun isTagContainer(node: AccessibilityNodeInfo, className: String): Boolean {
        // RecyclerView 或水平滚动容器通常包含标签
        if (className.contains("RecyclerView") || className.contains("HorizontalScrollView")) {
            // 检查子节点数量（标签容器通常有多个短文本子节点）
            if (node.childCount >= 3) {
                return true
            }
        }
        return false
    }

    /**
     * 从容器中提取标签
     */
    private fun extractTags(container: AccessibilityNodeInfo, tags: MutableList<String>) {
        for (i in 0 until container.childCount) {
            container.getChild(i)?.let { child ->
                val text = child.text?.toString() ?: ""
                // 标签通常是短文本（2-10个字符）
                if (text.length in 2..15 && !SYSTEM_TEXT.contains(text)) {
                    tags.add(text)
                }
            }
        }
    }

    /**
     * 后处理：推断姓名和Bio
     */
    private fun refineProfile(
        profile: ProfileData, 
        textNodes: List<TextNode>,
        packageName: String
    ) {
        // 按屏幕位置排序（从上到下）
        val sortedNodes = textNodes.sortedBy { it.bounds.top }
        
        // 姓名识别：通常在屏幕上方30%区域，且是较短的文本
        val screenTopThreshold = sortedNodes.firstOrNull()?.bounds?.bottom?.let { 
            it + (sortedNodes.lastOrNull()?.bounds?.bottom ?: it) * 0.3 
        } ?: 500
        
        for (node in sortedNodes) {
            if (node.bounds.top < screenTopThreshold 
                && node.text.length in 1..8 
                && !SYSTEM_TEXT.contains(node.text)
                && !node.text.contains("岁")
                && !node.text.any { it.isDigit() }) {
                profile.name = node.text
                break
            }
        }
        
        // Bio识别：通常是较长的文本（>20字符）
        val bioCandidate = textNodes
            .filter { it.text.length > 20 }
            .maxByOrNull { it.text.length }
        
        profile.bio = bioCandidate?.text
        
        // 距离提取
        textNodes.find { it.text.contains("km") || it.text.contains("公里") }?.let {
            profile.distance = it.text
        }
        
        // 职业/学校提取（牵手特有）
        if (packageName == DatingAgentService.PACKAGE_QIANSHOU) {
            textNodes.find { 
                it.text.contains("大学") || it.text.contains("公司") || 
                it.text.contains("985") || it.text.contains("211")
            }?.let {
                profile.education = it.text
            }
        }
    }

    /**
     * 文本节点数据类
     */
    private data class TextNode(
        val text: String,
        val bounds: android.graphics.Rect,
        val className: String,
        val resourceId: String
    )
}
