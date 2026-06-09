package com.rvc.voicekeyboard

import android.Manifest
import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.os.Bundle
import android.provider.Settings
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class SettingsActivity : AppCompatActivity() {

    companion object { private const val REQ_RECORD = 1001 }

    private lateinit var etIp: EditText
    private lateinit var etPort: EditText
    private lateinit var tvStatus: TextView
    private lateinit var tvPermStatus: TextView
    private lateinit var tvA11yStatus: TextView
    private lateinit var btnSave: Button
    private lateinit var btnEnable: Button
    private lateinit var btnTest: Button
    private lateinit var btnGrantPerm: Button
    private lateinit var btnA11y: Button
    private lateinit var prefs: SharedPreferences
    private val rvcClient = CloudRVCClient()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        etIp = findViewById(R.id.etIp)
        etPort = findViewById(R.id.etPort)
        tvStatus = findViewById(R.id.tvConnectionStatus)
        tvPermStatus = findViewById(R.id.tvPermStatus)
        tvA11yStatus = findViewById(R.id.tvAccessibilityStatus)
        btnSave = findViewById(R.id.btnSave)
        btnEnable = findViewById(R.id.btnEnableKeyboard)
        btnTest = findViewById(R.id.btnTestConnection)
        btnGrantPerm = findViewById(R.id.btnGrantPerm)
        btnA11y = findViewById(R.id.btnEnableAccessibility)

        prefs = getSharedPreferences("voice_keyboard_prefs", MODE_PRIVATE)
        etIp.setText(prefs.getString("server_ip", ""))
        etPort.setText(prefs.getInt("server_port", 8765).toString())
        refreshAll()

        btnGrantPerm.setOnClickListener { requestRecordPermission() }
        btnA11y.setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            Toast.makeText(this, "在列表中找到「变声键盘」并开启", Toast.LENGTH_LONG).show()
        }

        btnSave.setOnClickListener {
            val ip = etIp.text.toString().trim()
            val port = etPort.text.toString().trim().toIntOrNull() ?: 8765
            if (ip.isEmpty()) { Toast.makeText(this, "请输入IP", Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            prefs.edit().putString("server_ip", ip).putInt("server_port", port).apply()
            rvcClient.setServerAddress(ip, port)
            Toast.makeText(this, "已保存", Toast.LENGTH_SHORT).show()
        }

        btnTest.setOnClickListener {
            val ip = etIp.text.toString().trim()
            val port = etPort.text.toString().trim().toIntOrNull() ?: 8765
            if (ip.isEmpty()) { Toast.makeText(this, "请输入IP", Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            tvStatus.text = "连接中…"
            rvcClient.setServerAddress(ip, port)
            Thread {
                val ok = rvcClient.checkHealth()
                runOnUiThread {
                    tvStatus.text = if (ok) "已连接" else "连接失败"
                    tvStatus.setTextColor(if (ok) 0xFF52C41A.toInt() else 0xFFFF6666.toInt())
                    Toast.makeText(this, if (ok) "成功!" else "失败", Toast.LENGTH_SHORT).show()
                    if (ok) prefs.edit().putString("server_ip", ip).putInt("server_port", port).apply()
                }
            }.start()
        }

        btnEnable.setOnClickListener { startActivity(Intent(Settings.ACTION_INPUT_METHOD_SETTINGS)) }
    }

    override fun onResume() { super.onResume(); refreshAll() }

    private fun refreshAll() { updatePermStatus(); updateA11yStatus(); updateStatus() }

    private fun requestRecordPermission() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.RECORD_AUDIO), REQ_RECORD)
        else { Toast.makeText(this, "已授予", Toast.LENGTH_SHORT).show(); updatePermStatus() }
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, perms, results)
        if (code == REQ_RECORD) {
            updatePermStatus()
            Toast.makeText(this, if (results.isNotEmpty() && results[0] == PackageManager.PERMISSION_GRANTED) "已授予" else "被拒绝", Toast.LENGTH_SHORT).show()
        }
    }

    private fun updatePermStatus() {
        val ok = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        tvPermStatus.text = if (ok) "录音权限: 已授予" else "录音权限: 未授予"
        tvPermStatus.setTextColor(if (ok) 0xFF52C41A.toInt() else 0xFFFF4444.toInt())
        btnGrantPerm.text = if (ok) "已授予" else "授予录音权限"
        btnGrantPerm.isEnabled = !ok
    }

    private fun updateA11yStatus() {
        val ok = isAccessibilityOn()
        tvA11yStatus.text = if (ok) "无障碍服务: 已开启 (可自动发送)" else "无障碍服务: 未开启 (需手动发送)"
        tvA11yStatus.setTextColor(if (ok) 0xFF52C41A.toInt() else 0xFFFF4444.toInt())
        btnA11y.text = if (ok) "已开启" else "开启无障碍服务（自动发送）"
        btnA11y.isEnabled = !ok
    }

    private fun updateStatus() {
        val ip = prefs.getString("server_ip", "")
        tvStatus.text = if (ip.isNullOrEmpty()) "未配置" else "已配置: $ip:${prefs.getInt("server_port", 8765)}"
        tvStatus.setTextColor(if (ip.isNullOrEmpty()) 0xFFFF6666.toInt() else 0xFF888888.toInt())
    }

    private fun isAccessibilityOn(): Boolean {
        val am = getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager
        for (info in am.getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK)) {
            if (info.resolveInfo.serviceInfo.packageName == packageName &&
                info.resolveInfo.serviceInfo.name.contains("VoiceAccessibility")) return true
        }
        return false
    }
}
