package com.rvc.voicekeyboard

import android.Manifest
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.widget.TextView
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileOutputStream

class VoiceKeyboardService : android.inputmethodservice.InputMethodService() {

    companion object {
        private const val TAG = "VoiceKB"
        private const val SAMPLE_RATE = 16000
        private const val BUFFER_SIZE = 1600
        /** 松手后继续录制的尾音时长（毫秒） */
        private const val POST_ROLL_MS = 600L
        /** 短于此时长按视为点按（切换预设） */
        private const val TAP_THRESHOLD_MS = 280L
        /** 最短有效录音（毫秒） */
        private const val MIN_RECORD_MS = 400L
        const val PREFS_KEY_IP = "server_ip"
        const val PREFS_KEY_PORT = "server_port"
        const val PREFS_KEY_MODEL = "voice_model"
        const val PREFS_KEY_PITCH = "voice_pitch"
        const val PREFS_KEY_FORMANT = "voice_formant"
        const val PREFS_KEY_PRESET_INDEX = "preset_index"
    }

    // 网络
    private val rvcClient = CloudRVCClient()
    private var isConnected = false
    private var prefs: SharedPreferences? = null
    private val mainHandler = Handler(Looper.getMainLooper())

    // 录音
    private var isRecording = false
    private var audioRecord: AudioRecord? = null
    private var recordedSamples = java.util.ArrayList<ShortArray>()
    private var recordThread: Thread? = null
    private var pressDownTime = 0L
    private var postRollStopRunnable: Runnable? = null

    // UI
    private var keyboardView: View? = null
    private lateinit var tvStatus: TextView
    private lateinit var tvPreset: TextView
    private lateinit var keyVoice: TextView
    private var isUpperCase = false

    // 当前变声结果
    private var lastProcessedAudio: ShortArray? = null

    // 音色预设 — modelName 必须与 PC 端 pth 文件名一致
    private val presets = listOf(
        Preset("甜美女声", "female_coco",     5,  0.10),
        Preset("空灵女声", "female_polaris",  3,  0.15),
        Preset("御姐音",   "female_senior",  -4, -0.10),
        Preset("磁性男声", "male_god",       -6, -0.15),
        Preset("少年音",   "male_youth",      2,  0.05),
        Preset("丁真",     "dingzhen",        0,  0.00),
        Preset("特朗普",   "trump",          -6, -0.15),
        Preset("原声",     "original",        0,  0.00)
    )
    private var currentPresetIndex = 0
    data class Preset(val name: String, val modelName: String, val pitch: Int, val formant: Double)

    // ====================================================================
    override fun onCreate() {
        super.onCreate()
        prefs = getSharedPreferences("voice_keyboard_prefs", MODE_PRIVATE)
        Log.d(TAG, "键盘已创建")
    }

    override fun onCreateInputView(): View {
        keyboardView = layoutInflater.inflate(R.layout.keyboard_view, null)
        setupKeyboard()
        loadSettings()
        Thread { tryConnect() }.start()
        return keyboardView!!
    }

    override fun onStartInputView(info: EditorInfo?, restarting: Boolean) {
        super.onStartInputView(info, restarting)
        updateStatusUI()
    }

    // ====================================================================
    private fun setupKeyboard() {
        val view = keyboardView ?: return
        tvStatus = view.findViewById(R.id.tvConnectionStatus)
        tvPreset = view.findViewById(R.id.tvPresetName)
        keyVoice = view.findViewById(R.id.key_voice)

        // ---- 字母键 ----
        "qwertyuiop".forEach { c -> setLetterKey(view, c) }
        "asdfghjkl".forEach { c -> setLetterKey(view, c) }
        "zxcvbnm".forEach { c -> setLetterKey(view, c) }

        // 数字键
        for (i in 0..9) {
            val id = "key_$i"
            val resId = resources.getIdentifier(id, "id", packageName)
            view.findViewById<TextView>(resId)?.setOnClickListener { commitText(i.toString()) }
        }

        // 功能键
        view.findViewById<TextView>(R.id.key_shift).setOnClickListener {
            isUpperCase = !isUpperCase
            refreshLetterKeys(view)
        }
        view.findViewById<TextView>(R.id.key_symbol).setOnClickListener { commitText("?") }
        view.findViewById<TextView>(R.id.key_space).setOnClickListener { commitText(" ") }
        view.findViewById<TextView>(R.id.key_backspace).setOnClickListener { onBackspace() }
        view.findViewById<TextView>(R.id.key_backspace).setOnLongClickListener { onBackspace(); true }
        view.findViewById<TextView>(R.id.key_enter).setOnClickListener { commitText("\n") }

        // 语音键：按住说话，松手后再收一段尾音
        keyVoice.setOnLongClickListener(null)
        keyVoice.setOnClickListener(null)
        keyVoice.setOnTouchListener { v, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    v.isPressed = true
                    pressDownTime = System.currentTimeMillis()
                    cancelPostRollStop()
                    if (!isRecording) startVoiceRecording()
                    true
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    v.isPressed = false
                    val pressMs = System.currentTimeMillis() - pressDownTime
                    if (isRecording) {
                        if (pressMs < TAP_THRESHOLD_MS) {
                            // 极短触碰：取消录音，当作点按
                            cancelRecording()
                            handleVoiceKeyTap()
                        } else {
                            scheduleStopWithPostRoll()
                        }
                    } else {
                        handleVoiceKeyTap()
                    }
                    true
                }
                else -> false
            }
        }
    }

    private fun handleVoiceKeyTap() {
        if (lastProcessedAudio != null) {
            doSendWithSpeaker(lastProcessedAudio!!)
        } else {
            cyclePreset()
        }
    }

    private fun cancelPostRollStop() {
        postRollStopRunnable?.let { mainHandler.removeCallbacks(it) }
        postRollStopRunnable = null
    }

    /** 松手后不立刻停，继续录 POST_ROLL_MS 以收完尾音 */
    private fun scheduleStopWithPostRoll() {
        cancelPostRollStop()
        keyVoice.text = "收音尾…"
        postRollStopRunnable = Runnable {
            postRollStopRunnable = null
            stopAndProcess()
        }
        mainHandler.postDelayed(postRollStopRunnable!!, POST_ROLL_MS)
    }

    private fun cancelRecording() {
        cancelPostRollStop()
        isRecording = false
        audioRecord?.stop()
        audioRecord?.release()
        audioRecord = null
        recordThread = null
        recordedSamples.clear()
        keyVoice.text = "录音"
    }

    private fun setLetterKey(view: View, letter: Char) {
        val idName = "key_$letter"
        val resId = resources.getIdentifier(idName, "id", packageName)
        view.findViewById<TextView>(resId)?.setOnClickListener { onLetterClick(letter) }
    }

    private fun refreshLetterKeys(view: View) {
        "qwertyuiopasdfghjklzxcvbnm".forEach { c ->
            val resId = resources.getIdentifier("key_$c", "id", packageName)
            val tv = view.findViewById<TextView>(resId) ?: return@forEach
            tv.text = if (isUpperCase) c.uppercase() else c.toString()
        }
    }

    private fun onLetterClick(letter: Char) {
        commitText(if (isUpperCase) letter.uppercase() else letter.toString())
    }

    private fun onBackspace() {
        currentInputConnection?.deleteSurroundingText(1, 0)
    }

    private fun commitText(text: String) {
        val ic = currentInputConnection ?: return
        ic.commitText(text, 1)
    }

    // ====================================================================
    // 音色切换
    // ====================================================================
    private fun cyclePreset() {
        currentPresetIndex = (currentPresetIndex + 1) % presets.size
        applyCurrentPreset()
        val p = presets[currentPresetIndex]
        showToast("${p.name} (${p.modelName})")
        Thread { rvcClient.preloadModel(p.modelName) }.start()
    }

    /** 将当前预设同步到 UI 和网络客户端（录音前必须调用） */
    private fun applyCurrentPreset() {
        val p = presets[currentPresetIndex]
        tvPreset.text = p.name
        rvcClient.setVoiceParams(p.modelName, p.pitch, p.formant)
        Log.i(TAG, "应用预设[${currentPresetIndex}]: ${p.name} → ${p.modelName} pitch=${p.pitch} formant=${p.formant}")
        prefs?.edit()?.apply {
            putInt(PREFS_KEY_PRESET_INDEX, currentPresetIndex)
            putString(PREFS_KEY_MODEL, p.modelName)
            putInt(PREFS_KEY_PITCH, p.pitch)
            putString(PREFS_KEY_FORMANT, p.formant.toString())
            apply()
        }
    }

    // ====================================================================
    // 录音
    // ====================================================================
    private fun startVoiceRecording() {
        if (!isConnected) { showToast("请先连接服务器"); return }
        if (isRecording) return

        applyCurrentPreset()

        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
            != PackageManager.PERMISSION_GRANTED) {
            showToast("请打开设置授予录音权限")
            keyVoice.text = "无权限"
            return
        }

        lastProcessedAudio = null
        isRecording = true
        recordedSamples.clear()
        keyVoice.text = "说话中…"

        audioRecord = AudioRecord(
            MediaRecorder.AudioSource.MIC, SAMPLE_RATE,
            AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
            BUFFER_SIZE * 2
        )

        audioRecord?.startRecording()
        recordThread = Thread {
            val buf = ShortArray(BUFFER_SIZE)
            while (isRecording) {
                val n = audioRecord?.read(buf, 0, BUFFER_SIZE) ?: -1
                if (n > 0) {
                    recordedSamples.add(buf.copyOf(n))
                }
            }
        }
        recordThread?.start()
    }

    private fun stopAndProcess() {
        if (!isRecording) return
        isRecording = false
        cancelPostRollStop()
        audioRecord?.stop()
        audioRecord?.release()
        audioRecord = null
        recordThread = null
        keyVoice.text = "处理中…"

        if (recordedSamples.isEmpty()) { keyVoice.text = "录音"; return }

        var total = 0
        for (arr in recordedSamples) total += arr.size
        val durationMs = total * 1000L / SAMPLE_RATE
        if (durationMs < MIN_RECORD_MS) {
            recordedSamples.clear()
            keyVoice.text = "录音"
            showToast("按住多说一会儿再松手")
            return
        }

        val all = ShortArray(total)
        var off = 0
        for (arr in recordedSamples) { System.arraycopy(arr, 0, all, off, arr.size); off += arr.size }
        recordedSamples.clear()

        Log.d(TAG, "录音: ${all.size}采样 ${all.size / SAMPLE_RATE}s")

        Thread {
            val processed = rvcClient.processAudio(all, SAMPLE_RATE)
            mainHandler.post {
                if (processed != null && processed.isNotEmpty()) {
                    val a11yReady = VoiceAccessibilityService.isReady()
                    Log.d(TAG, "a11yReady=$a11yReady")
                    keyVoice.text = if (a11yReady) "自动发送" else "点我发送"
                    showToast(if (a11yReady) "变声完成，自动发送中" else "变声完成，点「发送」并按住微信语音键")
                    if (a11yReady) {
                        doAutoSend(processed)
                    } else {
                        lastProcessedAudio = processed
                    }
                } else {
                    keyVoice.text = "失败"
                    showToast("变声失败，检查服务器")
                }
            }
        }.start()
    }

    // ====================================================================
    // 自动发送：无障碍长按语音键 + 扬声器播放
    // ====================================================================
    private fun doAutoSend(audioData: ShortArray) {
        val audioMs = (audioData.size * 1000L) / SAMPLE_RATE
        keyVoice.text = "准备发送"
        requestHideSelf(0)

        mainHandler.postDelayed({
            Thread { playPcm(audioData) }.start()
            Thread { VoiceAccessibilityService.requestSend(audioMs) }.start()
            keyVoice.text = "录音"
        }, 1800)
    }

    // ====================================================================
    // 手动发送（无障碍未开启时的降级方案）
    // ====================================================================
    private fun doSendWithSpeaker(audioData: ShortArray) {
        lastProcessedAudio = null
        keyVoice.text = "播放中"
        requestHideSelf(0)

        showToast("3秒后播放，请按住微信「按住说话」")
        mainHandler.postDelayed({ showToast("2…") }, 1000L)
        mainHandler.postDelayed({ showToast("1…") }, 2000L)
        mainHandler.postDelayed({
            showToast("播放!")
            playPcm(audioData)
            keyVoice.text = "录音"
        }, 3000L)
    }

    private fun playPcm(data: ShortArray) {
        val track = android.media.AudioTrack(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                .setFlags(AudioAttributes.FLAG_AUDIBILITY_ENFORCED)
                .build(),
            AudioFormat.Builder()
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setSampleRate(SAMPLE_RATE)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                .build(),
            data.size * 2,
            android.media.AudioTrack.MODE_STATIC,
            android.media.AudioManager.AUDIO_SESSION_ID_GENERATE
        )
        track.write(data, 0, data.size)
        track.play()
        val dur = (data.size * 1000L) / SAMPLE_RATE + 500
        mainHandler.postDelayed({ track.stop(); track.release() }, dur)
    }

    // ====================================================================
    private fun updateStatusUI() {
        tvStatus.text = if (isConnected) "已连接" else "未连接"
        tvStatus.setTextColor(if (isConnected) 0xFF52C41A.toInt() else 0xFFFF6666.toInt())
    }

    private fun loadSettings() {
        val ip = prefs?.getString(PREFS_KEY_IP, "") ?: ""
        val port = prefs?.getInt(PREFS_KEY_PORT, 8765) ?: 8765
        if (ip.isNotEmpty()) rvcClient.setServerAddress(ip, port)
        currentPresetIndex = prefs?.getInt(PREFS_KEY_PRESET_INDEX, 0)?.coerceIn(0, presets.size - 1) ?: 0
        applyCurrentPreset()
        Thread { rvcClient.preloadModel(presets[currentPresetIndex].modelName) }.start()
    }

    private fun tryConnect() {
        val ok = rvcClient.checkHealth()
        mainHandler.post {
            isConnected = ok
            updateStatusUI()
            Log.d(TAG, "连接=" + if (ok) "成功" else "失败")
        }
    }

    private fun showToast(msg: String) {
        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_SHORT).show()
    }
}
