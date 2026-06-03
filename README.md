# RVC Voice Changer - 官方实时变声工具

基于 Retrieval-based Voice Conversion (RVC) 技术的高质量实时变声项目，支持微信/QQ通话变声、音频文件转换等功能。

## ✨ 功能特性

### 🎤 实时变声
- 低延迟实时麦克风变声（约 0.05-0.1 秒）
- 支持 GPU 加速（NVIDIA CUDA）
- 支持多种 F0 提取算法（Harvest、RMVPE、FCPE）
- 音调偏移调节 (-16 ~ +16)
- 性别因子/声线粗细调节

### � 命令行变声
- 支持批量音频文件转换
- 支持多种音频格式（WAV、MP3、OGG等）
- 详细的参数配置选项

### 🔊 通话变声
- 支持微信、QQ等通讯软件实时通话变声
- 需要 VB-Audio Cable 虚拟声卡支持

## 🚀 快速开始

### 环境要求
- Python 3.9+
- Windows 10/11
- NVIDIA GPU（推荐，支持 CUDA）
- VB-Audio Cable（用于通话变声）

### 安装步骤

1. **安装 VB-Audio Cable（可选但推荐）**
   ```
   下载地址: https://vb-audio.com/Cable/
   安装后会出现两个虚拟设备:
   - CABLE Input (虚拟输入)
   - CABLE Output (虚拟输出)
   ```

2. **启动虚拟环境**
   ```bash
   d:\333\rvc_venv\Scripts\activate
   ```

3. **启动实时变声 GUI**
   ```bash
   cd d:\333\rvc_official2
   python gui_v1.py
   ```

4. **命令行变声**
   ```bash
   cd d:\333\rvc_official2
   python tools\infer_cli.py --model_name 模型名.pth --input_path 输入文件.wav --opt_path 输出文件.wav
   ```

## 📖 使用指南

### 实时变声配置

1. **选择音频设备**
   - 输入设备：选择你的麦克风
   - 输出设备：选择扬声器或耳机

2. **选择音色模型**
   - 模型文件需放在 `assets/weights/` 目录
   - 支持 `.pth` 格式的 RVC v2 模型

3. **调整参数**
   - Pitch（音调）：正数变高，负数变低
   - Formant（性别因子）：调整声线粗细
   - Index Rate：特征检索比例

4. **启动变声**
   - 点击开始按钮后即可实时变声

### 通话变声配置

1. 设置 RVC 输出到 `CABLE Input`
2. 在微信/QQ 设置中选择 `CABLE Output` 作为麦克风
3. 开始通话即可实现变声

## 📁 项目结构

```
rvc_official2/
├── gui_v1.py                # 实时变声 GUI（主入口）
├── go-realtime-gui.bat      # 启动脚本
├── assets/
│   └── weights/             # 音色模型目录
├── infer/
│   └── lib/                 # RVC 推理库
├── tools/
│   └── infer_cli.py         # 命令行推理工具
└── pth/                     # 备用模型目录
```

## 🛠️ 技术栈

- **框架**: FreeSimpleGUI (GUI)
- **实时变声**: RVC (Retrieval-based Voice Conversion)
- **音频处理**: sounddevice、pyworld、RMVPE
- **向量搜索**: FAISS
- **深度学习**: PyTorch、CUDA

## 📝 注意事项

1. **延迟说明**: 实时变声会有约 0.05-0.1 秒延迟，GPU性能越好延迟越低
2. **模型格式**: 仅支持 `.pth` 格式的 RVC v2 模型
3. **设备选择**: 使用耳机可避免回声
4. **VB-Cable**: 实现微信/QQ通话变声必须安装

## 📄 许可证

MIT License

---

**Enjoy Voice Changer! 🎤✨**

cd d:\333\rvc_official2 ; d:\333\rvc_venv\Scripts\python.exe gui_v1.py