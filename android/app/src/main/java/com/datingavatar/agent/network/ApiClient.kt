package com.datingavatar.agent.network

import android.content.Context
import android.graphics.Bitmap
import android.util.Base64
import android.util.Log
import com.datingavatar.agent.data.AnalysisResult
import com.datingavatar.agent.data.ProfileData
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

/**
 * API客户端
 * 与后端FastAPI服务通信
 */
class ApiClient(private val context: Context) {

    companion object {
        private const val TAG = "ApiClient"
        
        // 后端服务地址（本地开发）
        // 生产环境可通过内网穿透或自建服务器
        private const val BASE_URL = "http://192.168.10.176:8000"
        
        private const val TIMEOUT_MS = 30000
    }

    /**
     * 发送Profile到后端进行分析
     */
    suspend fun analyzeProfile(profile: ProfileData): AnalysisResult = withContext(Dispatchers.IO) {
        try {
            val url = URL("$BASE_URL/api/analyze")
            val connection = url.openConnection() as HttpURLConnection
            
            connection.apply {
                requestMethod = "POST"
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                connectTimeout = TIMEOUT_MS
                readTimeout = TIMEOUT_MS
                doOutput = true
            }
            
            // 构建请求体
            val requestBody = JSONObject(profile.toApiRequest()).toString()
            
            OutputStreamWriter(connection.outputStream).use {
                it.write(requestBody)
            }
            
            val responseCode = connection.responseCode
            if (responseCode != HttpURLConnection.HTTP_OK) {
                throw Exception("API返回错误: $responseCode")
            }
            
            val response = connection.inputStream.bufferedReader().readText()
            parseAnalysisResult(response)
            
        } catch (e: Exception) {
            Log.e(TAG, "API调用失败: ${e.message}")
            // 返回默认结果
            AnalysisResult(
                score = 5f,
                recommend = false,
                reasoning = "分析服务暂不可用: ${e.message}"
            )
        }
    }

    /**
     * 发送图片进行视觉分析
     */
    suspend fun analyzeImage(bitmap: Bitmap): Map<String, Any> = withContext(Dispatchers.IO) {
        try {
            val url = URL("$BASE_URL/api/analyze-image")
            val connection = url.openConnection() as HttpURLConnection
            
            connection.apply {
                requestMethod = "POST"
                setRequestProperty("Content-Type", "application/json")
                connectTimeout = TIMEOUT_MS
                readTimeout = TIMEOUT_MS
                doOutput = true
            }
            
            // 将Bitmap转为Base64
            val base64Image = bitmapToBase64(bitmap)
            
            val requestBody = JSONObject().apply {
                put("image", base64Image)
            }.toString()
            
            OutputStreamWriter(connection.outputStream).use {
                it.write(requestBody)
            }
            
            val responseCode = connection.responseCode
            if (responseCode != HttpURLConnection.HTTP_OK) {
                throw Exception("图片分析API返回错误: $responseCode")
            }
            
            val response = connection.inputStream.bufferedReader().readText()
            val json = JSONObject(response)
            
            mapOf(
                "score" to json.optDouble("score", 5.0),
                "tags" to json.optJSONArray("tags")?.let { 
                    (0 until it.length()).map { i -> it.getString(i) }
                } ?: emptyList<String>(),
                "risk_flag" to json.optBoolean("risk_flag", false),
                "reasoning" to json.optString("reasoning", "")
            )
            
        } catch (e: Exception) {
            Log.e(TAG, "图片分析失败: ${e.message}")
            mapOf("error" to e.message)
        }
    }

    /**
     * 获取聊天回复建议
     */
    suspend fun getChatSuggestions(
        recentMessages: List<Pair<String, String>>, // (sender, message)
        partnerProfile: ProfileData
    ): List<String> = withContext(Dispatchers.IO) {
        try {
            val url = URL("$BASE_URL/api/chat-suggest")
            val connection = url.openConnection() as HttpURLConnection
            
            connection.apply {
                requestMethod = "POST"
                setRequestProperty("Content-Type", "application/json")
                connectTimeout = TIMEOUT_MS
                readTimeout = TIMEOUT_MS
                doOutput = true
            }
            
            val messagesJson = recentMessages.map { (sender, msg) ->
                JSONObject().apply {
                    put("sender", sender)
                    put("message", msg)
                }
            }
            
            val requestBody = JSONObject().apply {
                put("messages", messagesJson)
                put("partner_profile", JSONObject(partnerProfile.toApiRequest()))
            }.toString()
            
            OutputStreamWriter(connection.outputStream).use {
                it.write(requestBody)
            }
            
            val response = connection.inputStream.bufferedReader().readText()
            val json = JSONObject(response)
            val suggestions = json.optJSONArray("suggestions") ?: return@withContext emptyList()
            
            (0 until suggestions.length()).map { suggestions.getString(it) }
            
        } catch (e: Exception) {
            Log.e(TAG, "获取聊天建议失败: ${e.message}")
            listOf("抱歉，AI暂时无法生成回复建议")
        }
    }

    private fun parseAnalysisResult(response: String): AnalysisResult {
        val json = JSONObject(response)
        return AnalysisResult(
            score = json.optDouble("score", 5.0).toFloat(),
            recommend = json.optBoolean("recommend", false),
            reasoning = json.optString("reasoning", "无分析结果"),
            bookReference = json.optString("book_reference", null),
            riskFlags = json.optJSONArray("risk_flags")?.let { arr ->
                (0 until arr.length()).map { arr.getString(it) }
            } ?: emptyList(),
            suggestedOpener = json.optString("suggested_opener", null)
        )
    }

    private fun bitmapToBase64(bitmap: Bitmap): String {
        val outputStream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.JPEG, 80, outputStream)
        return Base64.encodeToString(outputStream.toByteArray(), Base64.NO_WRAP)
    }
}
