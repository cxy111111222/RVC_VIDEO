package com.rvc.voicekeyboard

import android.util.Log
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * 云端 RVC 变声 HTTP 客户端
 * 连接 PC 端 RVC API 进行实时变声
 */
class CloudRVCClient {

    companion object {
        private const val TAG = "RVCClient"
        private const val WAV_SAMPLE_RATE = 16000
        private const val DEFAULT_PORT = 8765
    }

    private var serverIp: String = ""
    private var serverPort: Int = DEFAULT_PORT
    private var currentModel: String = "female_coco"
    private var pitch: Int = 5
    private var formant: Double = 0.10

    private val client = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    private val WAV_MEDIA_TYPE = "audio/wav".toMediaType()

    /** 设置服务器地址 */
    fun setServerAddress(ip: String, port: Int = DEFAULT_PORT) {
        serverIp = ip
        serverPort = port
    }

    /** 设置变声参数 */
    fun setVoiceParams(model: String, pitch: Int, formant: Double) {
        currentModel = model
        this.pitch = pitch
        this.formant = formant
        Log.i(TAG, "参数: model=$model pitch=$pitch formant=$formant")
    }

    /** 预加载模型到 PC 端 */
    fun preloadModel(modelName: String): Boolean {
        if (serverIp.isEmpty() || modelName == "original") return true
        return try {
            val body = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("model_name", modelName)
                .build()
            val request = Request.Builder()
                .url("http://$serverIp:$serverPort/load_model")
                .post(body)
                .build()
            client.newCall(request).execute().use { it.isSuccessful }
        } catch (e: Exception) {
            Log.w(TAG, "预加载失败: ${e.message}")
            false
        }
    }

    /** 检查服务器健康状态 */
    fun checkHealth(): Boolean {
        if (serverIp.isEmpty()) return false
        return try {
            val request = Request.Builder()
                .url("http://$serverIp:$serverPort/health")
                .get()
                .build()
            val response = client.newCall(request).execute()
            val ok = response.isSuccessful
            response.close()
            ok
        } catch (e: Exception) {
            Log.e(TAG, "检查健康状态失败: ${e.message}")
            false
        }
    }

    /** 
     * 发送 PCM 音频，返回变声后的 PCM 音频
     * @param audioData 原始 PCM 16bit mono 数据
     * @param sampleRate 采样率
     * @return 变声后的 PCM 数据，失败返回 null
     */
    fun processAudio(audioData: ShortArray, sampleRate: Int = WAV_SAMPLE_RATE): ShortArray? {
        if (serverIp.isEmpty()) {
            Log.e(TAG, "服务器地址未设置")
            return null
        }

        try {
            val wavData = shortArrayToWav(audioData, sampleRate)

            Log.i(TAG, "请求变声: model=$currentModel pitch=$pitch formant=$formant samples=${audioData.size}")

            val requestBody = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("model_name", currentModel)
                .addFormDataPart("pitch", pitch.toString())
                .addFormDataPart("formant", formant.toString())
                .addFormDataPart("audio", "audio.wav", wavData.toRequestBody(WAV_MEDIA_TYPE))
                .build()

            val request = Request.Builder()
                .url("http://$serverIp:$serverPort/process")
                .post(requestBody)
                .build()

            val response = client.newCall(request).execute()
            if (!response.isSuccessful) {
                Log.e(TAG, "处理请求失败: ${response.code}")
                response.close()
                return null
            }

            val responseBytes = response.body?.bytes()
            response.close()

            if (responseBytes == null || responseBytes.isEmpty()) {
                Log.e(TAG, "响应为空")
                return null
            }

            val result = wavToShortArray(responseBytes)
            Log.d(TAG, "变声成功: 输入${audioData.size}采样点 → 输出${result?.size ?: 0}采样点")
            return result

        } catch (e: Exception) {
            Log.e(TAG, "处理音频失败: ${e.message}")
            return null
        }
    }

    /** ShortArray → WAV ByteArray */
    private fun shortArrayToWav(audioData: ShortArray, sampleRate: Int): ByteArray {
        val byteData = ByteArray(audioData.size * 2)
        for (i in audioData.indices) {
            byteData[i * 2] = (audioData[i].toInt() and 0xFF).toByte()
            byteData[i * 2 + 1] = (audioData[i].toInt() shr 8 and 0xFF).toByte()
        }

        val outputStream = ByteArrayOutputStream()
        val waveFile = java.io.DataOutputStream(outputStream)

        waveFile.writeBytes("RIFF")
        writeInt32LE(waveFile, 36 + byteData.size)
        waveFile.writeBytes("WAVE")

        waveFile.writeBytes("fmt ")
        writeInt32LE(waveFile, 16)
        writeInt16LE(waveFile, 1)
        writeInt16LE(waveFile, 1)
        writeInt32LE(waveFile, sampleRate)
        writeInt32LE(waveFile, sampleRate * 2)
        writeInt16LE(waveFile, 2)
        writeInt16LE(waveFile, 16)

        waveFile.writeBytes("data")
        writeInt32LE(waveFile, byteData.size)
        waveFile.write(byteData)
        waveFile.flush()

        return outputStream.toByteArray()
    }

    /** WAV ByteArray → ShortArray */
    private fun wavToShortArray(wavData: ByteArray): ShortArray? {
        try {
            val inputStream = java.io.ByteArrayInputStream(wavData)

            val riff = ByteArray(4)
            inputStream.read(riff)
            if (String(riff) != "RIFF") return null

            inputStream.read(ByteArray(4))
            val wave = ByteArray(4)
            inputStream.read(wave)
            if (String(wave) != "WAVE") return null

            var foundData = false
            var dataSize = 0

            while (!foundData) {
                val chunkId = ByteArray(4)
                val bytesRead = inputStream.read(chunkId)
                if (bytesRead < 4) break

                val sizeBytes = ByteArray(4)
                inputStream.read(sizeBytes)
                val chunkSize = (sizeBytes[0].toInt() and 0xFF) or
                        ((sizeBytes[1].toInt() and 0xFF) shl 8) or
                        ((sizeBytes[2].toInt() and 0xFF) shl 16) or
                        ((sizeBytes[3].toInt() and 0xFF) shl 24)

                if (String(chunkId) == "data") {
                    dataSize = chunkSize
                    foundData = true
                } else {
                    inputStream.skip(chunkSize.toLong())
                }
            }

            if (!foundData || dataSize <= 0) return null

            val sampleCount = dataSize / 2
            val result = ShortArray(sampleCount)
            for (i in 0 until sampleCount) {
                val lo = inputStream.read()
                val hi = inputStream.read()
                if (lo < 0 || hi < 0) break
                result[i] = ((hi and 0xFF) shl 8 or (lo and 0xFF)).toShort()
            }
            return result
        } catch (e: Exception) {
            Log.e(TAG, "WAV解析失败: ${e.message}")
            return null
        }
    }

    private fun writeInt32LE(out: java.io.DataOutputStream, value: Int) {
        out.write(value and 0xFF)
        out.write((value shr 8) and 0xFF)
        out.write((value shr 16) and 0xFF)
        out.write((value shr 24) and 0xFF)
    }

    private fun writeInt16LE(out: java.io.DataOutputStream, value: Int) {
        out.write(value and 0xFF)
        out.write((value shr 8) and 0xFF)
    }
}
