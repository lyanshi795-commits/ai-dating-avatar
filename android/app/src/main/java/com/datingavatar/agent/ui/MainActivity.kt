package com.datingavatar.agent.ui

import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.Switch
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.datingavatar.agent.R
import com.datingavatar.agent.core.DatingAgentService

/**
 * 主界面
 * 控制AI分身服务的开关和状态显示
 */
class MainActivity : AppCompatActivity() {

    private lateinit var statusText: TextView
    private lateinit var serviceSwitch: Switch
    private lateinit var openSettingsBtn: Button
    private lateinit var statsText: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        
        initViews()
        setupListeners()
    }

    override fun onResume() {
        super.onResume()
        updateServiceStatus()
    }

    private fun initViews() {
        statusText = findViewById(R.id.tv_status)
        serviceSwitch = findViewById(R.id.switch_service)
        openSettingsBtn = findViewById(R.id.btn_open_settings)
        statsText = findViewById(R.id.tv_stats)
    }

    private fun setupListeners() {
        serviceSwitch.setOnCheckedChangeListener { _, isChecked ->
            if (isChecked) {
                if (!isAccessibilityServiceEnabled()) {
                    openAccessibilitySettings()
                    serviceSwitch.isChecked = false
                }
            }
        }

        openSettingsBtn.setOnClickListener {
            openAccessibilitySettings()
        }
    }

    private fun updateServiceStatus() {
        val isEnabled = isAccessibilityServiceEnabled()
        val isRunning = DatingAgentService.instance != null
        
        serviceSwitch.isChecked = isEnabled
        
        statusText.text = when {
            isRunning -> "✅ AI分身正在运行"
            isEnabled -> "⚠️ 服务已启用，等待目标APP"
            else -> "❌ 服务未启用"
        }
        
        // TODO: 从服务获取统计数据
        statsText.text = """
            📊 今日统计
            ━━━━━━━━━━━━━━━━
            浏览: 0 人
            右滑: 0 人
            左滑: 0 人
            匹配: 0 人
        """.trimIndent()
    }

    private fun isAccessibilityServiceEnabled(): Boolean {
        val am = getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager
        val enabledServices = am.getEnabledAccessibilityServiceList(
            AccessibilityServiceInfo.FEEDBACK_GENERIC
        )
        
        return enabledServices.any { 
            it.resolveInfo.serviceInfo.packageName == packageName 
        }
    }

    private fun openAccessibilitySettings() {
        val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
        startActivity(intent)
    }
}
