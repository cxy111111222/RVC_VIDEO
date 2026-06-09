# RVC Android 工具集

基于 [Retrieval-based Voice Conversion (RVC)](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI) 的 Android 配套客户端集合。通过手机连接 PC 端 RVC 服务，实现低延迟实时变声。

## 项目组成

| 项目 | 说明 |
|------|------|
| [android_rvc](android_rvc/) | 云端变声 App — 实时变声、录制分享、预设音色 |
| [voice_keyboard](voice_keyboard/) | 语音键盘输入法 — 长按按键录音变声，松手发送语音消息 |

## 前置要求

- **PC 端**：Windows / Linux / macOS，已安装 Python 与 RVC 环境
- **网络**：手机与电脑处于同一局域网（WiFi）
- **RVC API 服务**：在电脑上运行 `rvc_cloud_api.py`（端口默认 `8765`）

## 快速开始

### 1. 启动 PC 端 API 服务

```bash
python rvc_cloud_api.py
```

服务启动后会输出本机 IP 地址，例如 `http://192.168.1.100:8765`。

### 2. 构建并安装 Android 应用

#### android_rvc（云端变声 App）

```bash
cd android_rvc
# Windows
gradlew.bat assembleDebug
# Linux / Mac
./gradlew assembleDebug
```

APK 输出路径：`app/build/outputs/apk/debug/app-debug.apk`

#### voice_keyboard（语音键盘）

```bash
cd voice_keyboard
# Windows
gradlew.bat assembleDebug
# Linux / Mac
./gradlew assembleDebug
```

安装后需在系统设置中启用并切换为该输入法。

### 3. 连接使用

1. 打开应用，输入电脑 IP 地址
2. 点击「连接」验证服务可用
3. 选择音色预设
4. 开始实时变声或录音发送

## 功能特性

- **☁️ 云端实时变声**：音频采集后通过 HTTP 发送至 PC 端 RVC 推理，回传播放
- **🎛️ 预设音色**：甜美女声、低沉男声、正太音、御姐音、机器人等多种预设
- **📲 录制与分享**：录制变声音频并分享至微信等应用
- **⌨️ 输入法模式**：语音键盘支持在任意输入场景下长按录音变声发送
- **🔧 参数调节**：支持音调（Pitch）与性别因子（Formant）实时调整

## 技术架构

```
┌─────────────┐      HTTP (WAV)      ┌─────────────────┐
│ Android App │  ◄────────────────►  │  PC RVC API     │
│ / Keyboard  │   POST /process      │  rvc_cloud_api  │
└─────────────┘                      └─────────────────┘
```

- **音频采集**：Android `AudioRecord` / `AudioTrack`
- **网络通信**：OkHttp + Multipart 上传 WAV 音频
- **移动端推理**：当前版本依赖 PC 端进行模型推理（云端方案）
- **模型格式**：支持 ONNX / TorchScript 转换（见 `convert_model.py`）

## 项目结构

```
android_rvc/
├── app/src/main/java/com/rvc/voicechanger/
│   ├── MainActivity.kt          # 主界面
│   ├── CloudRVCProcessor.kt     # 云端音频处理核心
│   └── VoicePreset.kt           # 音色预设配置
├── app/build.gradle
├── convert_model.py             # RVC 模型转换脚本（ONNX / TorchScript）
└── scripts/build_apk.bat        # Windows 一键构建脚本

voice_keyboard/
├── app/src/main/java/com/rvc/voicekeyboard/
│   ├── VoiceKeyboardService.kt  # 输入法服务
│   ├── CloudRVCClient.kt        # RVC HTTP 客户端
│   ├── SettingsActivity.kt      # 设置界面
│   └── VoiceAccessibilityService.kt
└── app/build.gradle
```

## 模型转换

如需将 PC 端 `.pth` 模型转换为移动端格式：

```bash
cd android_rvc
python convert_model.py --model your_model.pth --output model.ptl --format torchscript
```

## 注意事项

- 首次构建可能需要 10~20 分钟下载依赖
- 确保手机与电脑在同一 WiFi 下，且防火墙未拦截端口 `8765`
- 微信语音消息与通话无法直接接入第三方变声，需通过 App 录制后分享
- `venv_rvc/` 与音频文件已被 `.gitignore` 排除，无需提交

## 技术栈

- **Android**：Kotlin、ViewBinding、OkHttp
- **音频**：AudioRecord / AudioTrack（PCM 16bit, 16kHz, Mono）
- **PC 端**：Python、RVC、ONNX Runtime / PyTorch

## License

仅供学习与研究使用，请遵守当地法律法规及 RVC 原始项目许可协议。
