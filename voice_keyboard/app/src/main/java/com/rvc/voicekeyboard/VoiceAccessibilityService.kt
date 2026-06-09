package com.rvc.voicekeyboard

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.graphics.Rect
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

class VoiceAccessibilityService : AccessibilityService() {

    companion object {
        private const val TAG = "VoiceA11y"
        @Volatile var instance: VoiceAccessibilityService? = null
        fun requestSend(audioMs: Long) { instance?.doSend(audioMs) }
        fun isReady(): Boolean = instance != null
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        Log.d(TAG, "无障碍服务已连接")
    }

    override fun onAccessibilityEvent(e: AccessibilityEvent?) {}
    override fun onInterrupt() {}
    override fun onDestroy() { super.onDestroy(); instance = null }

    private fun doSend(audioMs: Long) {
        for (round in 1..8) {
            val wins = windows ?: run { sleep(400); continue }

            for (w in wins) {
                val root = w.root ?: continue
                val btn = findVoiceButton(root)
                if (btn != null) {
                    val r = Rect()
                    btn.getBoundsInScreen(r)
                    btn.recycle()

                    val path = Path()
                    path.moveTo(r.centerX().toFloat(), r.centerY().toFloat())
                    val gesture = GestureDescription.Builder()
                        .addStroke(GestureDescription.StrokeDescription(path, 0, audioMs))
                        .build()
                    dispatchGesture(gesture, null, null)
                    Log.d(TAG, "手势发送完成，按住${audioMs}ms")

                    wins.forEach { it.recycle() }
                    return
                }
                root.recycle()
            }
            wins.forEach { it.recycle() }
            sleep(400)
        }
        Log.w(TAG, "未找到微信语音按钮")
    }

    private fun findVoiceButton(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        val txt = node.text?.toString() ?: ""
        val desc = node.contentDescription?.toString() ?: ""

        if ((txt.contains("按住说话") || txt.contains("按住 说话") ||
             desc.contains("按住说话") || desc.contains("按住 说话") ||
             desc.contains("语音") || txt.contains("语音")) &&
            (node.isClickable || node.isLongClickable)) {
            return node
        }

        for (i in 0 until node.childCount) {
            node.getChild(i)?.let { child ->
                findVoiceButton(child)?.let { return it }
            }
        }
        return null
    }

    private fun sleep(ms: Long) { try { Thread.sleep(ms) } catch (_: Exception) {} }
}
