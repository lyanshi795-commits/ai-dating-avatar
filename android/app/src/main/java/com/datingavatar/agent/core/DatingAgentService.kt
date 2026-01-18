package com.datingavatar.agent.core

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Path
import android.graphics.Rect
import android.os.Build
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.datingavatar.agent.data.ProfileData
import com.datingavatar.agent.network.ApiClient
import kotlinx.coroutines.*
import kotlin.math.pow
import kotlin.random.Random

/**
 * AI约会分身核心服务
 * 
 * 基于Android无障碍服务的"视觉-触觉代理"
 * 监听牵手/Bumble的界面变化，提取用户资料，执行智能决策
 */
class DatingAgentService : AccessibilityService() {

    companion object {
        private const val TAG = "DatingAgentService"
        
        // 目标APP包名
        const val PACKAGE_QIANSHOU = "com.qianshou.app"
        const val PACKAGE_BUMBLE = "com.bumble.app"
        
        // 单例引用，用于外部控制
        var instance: DatingAgentService? = null
            private set
    }

    // 协程作用域
    private val serviceScope = CoroutineScope(Dispatchers.Default + SupervisorJob())
    
    // 节点遍历器
    private val nodeWalker = NodeWalker()
    
    // API客户端
    private lateinit var apiClient: ApiClient
    
    // 当前分析状态
    private var isAnalyzing = false
    private var currentPackage: String? = null
    private var lastProfileHash: Int = 0

    override fun onCreate() {
        super.onCreate()
        instance = this
        apiClient = ApiClient(applicationContext)
        Log.i(TAG, "🚀 AI约会分身服务已启动")
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
        serviceScope.cancel()
        Log.i(TAG, "❌ AI约会分身服务已停止")
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        Log.i(TAG, "✅ 无障碍服务已连接")
        
        // 启动前台服务保活
        startForegroundServiceIfNeeded()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        event ?: return
        
        val packageName = event.packageName?.toString() ?: return
        
        // 只处理目标APP
        if (packageName != PACKAGE_QIANSHOU && packageName != PACKAGE_BUMBLE) {
            return
        }
        
        currentPackage = packageName
        
        when (event.eventType) {
            AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED,
            AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED -> {
                handleContentChanged(packageName)
            }
            AccessibilityEvent.TYPE_VIEW_SCROLLED -> {
                handleScrollEvent(packageName)
            }
        }
    }

    override fun onInterrupt() {
        Log.w(TAG, "⚠️ 服务被中断")
    }

    /**
     * 处理窗口内容变化事件
     */
    private fun handleContentChanged(packageName: String) {
        if (isAnalyzing) return
        
        val rootNode = rootInActiveWindow ?: return
        
        serviceScope.launch {
            try {
                isAnalyzing = true
                
                // 使用NodeWalker提取Profile数据
                val profile = nodeWalker.analyzeScreen(rootNode, packageName)
                
                // 检查是否与上次相同（避免重复分析）
                val profileHash = profile.hashCode()
                if (profileHash == lastProfileHash) {
                    return@launch
                }
                lastProfileHash = profileHash
                
                // 如果提取到有效数据，发送到后端分析
                if (profile.isValid()) {
                    Log.d(TAG, "📋 发现新Profile: ${profile.name}, ${profile.age}岁")
                    analyzeProfile(profile)
                }
                
            } catch (e: Exception) {
                Log.e(TAG, "分析失败: ${e.message}")
            } finally {
                isAnalyzing = false
            }
        }
    }

    /**
     * 处理滚动事件（用于拼接长Bio）
     */
    private fun handleScrollEvent(packageName: String) {
        // TODO: 实现滚动-扫描-去重逻辑
    }

    /**
     * 发送Profile到后端进行深度分析
     */
    private suspend fun analyzeProfile(profile: ProfileData) {
        try {
            val result = apiClient.analyzeProfile(profile)
            
            Log.d(TAG, """
                📊 分析结果:
                - 匹配度: ${result.score}/10
                - 推荐: ${if (result.recommend) "✅ 右滑" else "❌ 左滑"}
                - 理由: ${result.reasoning}
            """.trimIndent())
            
            // 发送结果到悬浮窗显示
            broadcastAnalysisResult(result)
            
        } catch (e: Exception) {
            Log.e(TAG, "API调用失败: ${e.message}")
        }
    }

    /**
     * 广播分析结果到悬浮窗
     */
    private fun broadcastAnalysisResult(result: Any) {
        val intent = Intent("com.datingavatar.ANALYSIS_RESULT").apply {
            // TODO: 添加结果数据
        }
        sendBroadcast(intent)
    }

    // ==================== 手势操作 ====================

    /**
     * 执行拟人化右滑手势
     * 使用贝塞尔曲线模拟真人滑动
     */
    fun performSwipeRight() {
        val displayMetrics = resources.displayMetrics
        val screenWidth = displayMetrics.widthPixels
        val screenHeight = displayMetrics.heightPixels
        
        // 起点：屏幕中央偏左
        val startX = screenWidth * 0.3f
        val startY = screenHeight * 0.5f
        
        // 终点：屏幕右侧
        val endX = screenWidth * 0.9f
        val endY = screenHeight * 0.5f + Random.nextFloat() * 50 - 25 // 加入随机扰动
        
        performBezierSwipe(startX, startY, endX, endY)
    }

    /**
     * 执行拟人化左滑手势
     */
    fun performSwipeLeft() {
        val displayMetrics = resources.displayMetrics
        val screenWidth = displayMetrics.widthPixels
        val screenHeight = displayMetrics.heightPixels
        
        val startX = screenWidth * 0.7f
        val startY = screenHeight * 0.5f
        val endX = screenWidth * 0.1f
        val endY = screenHeight * 0.5f + Random.nextFloat() * 50 - 25
        
        performBezierSwipe(startX, startY, endX, endY)
    }

    /**
     * 贝塞尔曲线手势生成
     * 模拟真人手指的弧线运动轨迹
     */
    private fun performBezierSwipe(
        startX: Float, startY: Float,
        endX: Float, endY: Float
    ) {
        // 生成随机控制点（模拟手指弧线）
        val controlX = (startX + endX) / 2 + Random.nextFloat() * 100 - 50
        val controlY = (startY + endY) / 2 - Random.nextFloat() * 150 // 向上弯曲
        
        val path = Path()
        path.moveTo(startX, startY)
        path.quadTo(controlX, controlY, endX, endY)
        
        // 随机滑动时间：150-400ms（模拟加速-减速）
        val duration = Random.nextLong(150, 400)
        
        val gestureBuilder = GestureDescription.Builder()
        gestureBuilder.addStroke(GestureDescription.StrokeDescription(path, 0, duration))
        
        dispatchGesture(gestureBuilder.build(), object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                Log.d(TAG, "👆 手势执行完成")
            }
            override fun onCancelled(gestureDescription: GestureDescription?) {
                Log.w(TAG, "⚠️ 手势被取消")
            }
        }, null)
    }

    /**
     * 模拟点击
     */
    fun performClick(x: Float, y: Float) {
        val path = Path()
        path.moveTo(x, y)
        
        val gestureBuilder = GestureDescription.Builder()
        gestureBuilder.addStroke(GestureDescription.StrokeDescription(path, 0, 50))
        
        dispatchGesture(gestureBuilder.build(), null, null)
    }

    /**
     * 截取当前屏幕
     */
    fun captureScreen(callback: (android.graphics.Bitmap?) -> Unit) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            takeScreenshot(
                android.view.Display.DEFAULT_DISPLAY,
                mainExecutor,
                object : TakeScreenshotCallback {
                    override fun onSuccess(screenshot: ScreenshotResult) {
                        val bitmap = android.graphics.Bitmap.wrapHardwareBuffer(
                            screenshot.hardwareBuffer,
                            screenshot.colorSpace
                        )
                        callback(bitmap)
                        screenshot.hardwareBuffer.close()
                    }
                    override fun onFailure(errorCode: Int) {
                        Log.e(TAG, "截图失败: $errorCode")
                        callback(null)
                    }
                }
            )
        } else {
            Log.w(TAG, "Android版本过低，不支持截图")
            callback(null)
        }
    }

    private fun startForegroundServiceIfNeeded() {
        val intent = Intent(this, AgentForegroundService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(intent)
        } else {
            startService(intent)
        }
    }
}
