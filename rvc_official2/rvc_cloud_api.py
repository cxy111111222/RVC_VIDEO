"""
RVC云端API服务器 - 使用真正的RVC模型
使用方法：
1. 在电脑上运行此脚本
2. 确保手机和电脑在同一WiFi网络
3. 在手机上输入电脑的IP地址
"""

import os
import sys
import io
import wave
import traceback
import numpy as np
import torch
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.responses import Response
import uvicorn
import logging
import socket

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# RVC 工作目录（必须在 import infer 模块之前设置）
NOW_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(NOW_DIR)
sys.path.insert(0, NOW_DIR)

# 加载 .env（rmvpe_root、weight_root 等，与 gui_v1 / infer-web 一致）
load_dotenv(os.path.join(NOW_DIR, ".env"))


def ensure_rvc_env():
    """确保 RVC 推理所需环境变量存在（.env 里多为相对路径）"""
    defaults = {
        "rmvpe_root": os.path.join(NOW_DIR, "assets", "rmvpe"),
        "weight_root": os.path.join(NOW_DIR, "assets", "weights"),
        "index_root": os.path.join(NOW_DIR, "logs"),
        "outside_index_root": os.path.join(NOW_DIR, "assets", "indices"),
        "weight_uvr5_root": os.path.join(NOW_DIR, "assets", "uvr5_weights"),
    }
    for key, fallback in defaults.items():
        val = os.getenv(key, "").strip()
        if not val:
            os.environ[key] = fallback
        elif not os.path.isabs(val):
            os.environ[key] = os.path.normpath(os.path.join(NOW_DIR, val))
    rmvpe_pt = os.path.join(os.environ["rmvpe_root"], "rmvpe.pt")
    if not os.path.exists(rmvpe_pt):
        logger.warning(f"rmvpe.pt 不存在: {rmvpe_pt}")


ensure_rvc_env()

# 设置环境变量
os.environ["OMP_NUM_THREADS"] = "4"

app = FastAPI(title="RVC云端变声API")

# 可用的音色预设列表（对应pth目录中的权重文件）
# 同时支持中文名称和英文名称
AVAILABLE_MODELS = {
    # 英文名称（RVC模型文件名）— 默认参数经调音优化
    "female_coco": {"pth": "d:\\333\\rvc_official2\\pth\\female_coco.pth", "index": "d:\\333\\rvc_official2\\pth\\female_coco.index", "pitch": 5, "formant": 0.10},
    "female_polaris": {"pth": "d:\\333\\rvc_official2\\pth\\female_polaris.pth", "index": "d:\\333\\rvc_official2\\pth\\female_polaris.index", "pitch": 3, "formant": 0.15},
    "female_senior": {"pth": "d:\\333\\rvc_official2\\pth\\female_senior.pth", "index": "d:\\333\\rvc_official2\\pth\\female_senior.index", "pitch": -4, "formant": -0.10},
    "male_god": {"pth": "d:\\333\\rvc_official2\\pth\\male_god.pth", "index": "d:\\333\\rvc_official2\\pth\\male_god.index", "pitch": -6, "formant": -0.15},
    "male_youth": {"pth": "d:\\333\\rvc_official2\\pth\\male_youth.pth", "index": "d:\\333\\rvc_official2\\pth\\male_youth.index", "pitch": 2, "formant": 0.05},
    "dingzhen": {"pth": "d:\\333\\rvc_official2\\pth\\dingzhen.pth", "index": "d:\\333\\rvc_official2\\pth\\dingzhen.index", "pitch": 0, "formant": 0.0},
    "trump": {"pth": "d:\\333\\rvc_official2\\pth\\trump.pth", "index": "d:\\333\\rvc_official2\\pth\\trump.index", "pitch": -6, "formant": -0.15},
    "lazy_sheep": {"pth": "d:\\333\\rvc_official2\\pth\\lazy_sheep.pth", "index": "d:\\333\\rvc_official2\\pth\\lazy_sheep.index", "pitch": 4, "formant": 0.12},
    "lubenwei": {"pth": "d:\\333\\rvc_official2\\pth\\lubenwei.pth", "index": "d:\\333\\rvc_official2\\pth\\lubenwei.index", "pitch": -3, "formant": -0.08},
    "mambo": {"pth": "d:\\333\\rvc_official2\\pth\\mambo.pth", "index": "d:\\333\\rvc_official2\\pth\\mambo.index", "pitch": 2, "formant": 0.06},
    # 原声直通（不做 RVC 推理）
    "original": {"pth": None, "index": None, "pitch": 0, "formant": 0.0},
    # 中文名称映射（与手机端预设一致）
    "甜美女声": {"pth": "d:\\333\\rvc_official2\\pth\\female_coco.pth", "index": "d:\\333\\rvc_official2\\pth\\female_coco.index", "pitch": 5, "formant": 0.10},
    "空灵女声": {"pth": "d:\\333\\rvc_official2\\pth\\female_polaris.pth", "index": "d:\\333\\rvc_official2\\pth\\female_polaris.index", "pitch": 3, "formant": 0.18},
    "御姐音": {"pth": "d:\\333\\rvc_official2\\pth\\female_senior.pth", "index": "d:\\333\\rvc_official2\\pth\\female_senior.index", "pitch": -4, "formant": -0.10},
    "磁性男声": {"pth": "d:\\333\\rvc_official2\\pth\\male_god.pth", "index": "d:\\333\\rvc_official2\\pth\\male_god.index", "pitch": -6, "formant": -0.15},
    "少年音": {"pth": "d:\\333\\rvc_official2\\pth\\male_youth.pth", "index": "d:\\333\\rvc_official2\\pth\\male_youth.index", "pitch": 3, "formant": 0.08},
    "丁真": {"pth": "d:\\333\\rvc_official2\\pth\\dingzhen.pth", "index": "d:\\333\\rvc_official2\\pth\\dingzhen.index", "pitch": 2, "formant": 0.05},
    "特朗普": {"pth": "d:\\333\\rvc_official2\\pth\\trump.pth", "index": "d:\\333\\rvc_official2\\pth\\trump.index", "pitch": -7, "formant": -0.18},
    "原声": {"pth": None, "index": None, "pitch": 0, "formant": 0.0},
}

# 全局 VC 实例（使用与 PC infer_cli 相同的高质量 pipeline）
vc_instance = None
current_pth_path = None
current_model_name = None

# 高质量推理参数
INFER_INDEX_RATE = 0.88
INFER_FILTER_RADIUS = 3
INFER_RMS_MIX_RATE = 0.40
INFER_PROTECT = 0.33
INFER_F0_METHOD = "rmvpe"


def resolve_model(model_name):
    """解析模型名 → pth/index 路径，仅使用英文 model_name"""
    info = AVAILABLE_MODELS.get(model_name)
    if not info:
        raise ValueError(f"未知模型: {model_name}")
    return info

def get_ip_address():
    """获取本机IP地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def is_passthrough_model(model_name):
    """原声直通，不做 RVC 推理"""
    return model_name in ("original", "原声", "passthrough")

def load_vc_model_from_path(vc, pth_path):
    """从完整路径加载 VC 模型（与 infer-web 相同逻辑）"""
    from infer.modules.vc.modules import (
        SynthesizerTrnMs256NSFsid,
        SynthesizerTrnMs256NSFsid_nono,
        SynthesizerTrnMs768NSFsid,
        SynthesizerTrnMs768NSFsid_nono,
    )
    from infer.modules.vc.pipeline import Pipeline

    logger.info(f"Loading VC model: {pth_path}")
    cpt = torch.load(pth_path, map_location="cpu")
    vc.cpt = cpt
    vc.tgt_sr = cpt["config"][-1]
    vc.cpt["config"][-3] = cpt["weight"]["emb_g.weight"].shape[0]
    vc.if_f0 = cpt.get("f0", 1)
    vc.version = cpt.get("version", "v1")

    synthesizer_class = {
        ("v1", 1): SynthesizerTrnMs256NSFsid,
        ("v1", 0): SynthesizerTrnMs256NSFsid_nono,
        ("v2", 1): SynthesizerTrnMs768NSFsid,
        ("v2", 0): SynthesizerTrnMs768NSFsid_nono,
    }
    vc.net_g = synthesizer_class.get(
        (vc.version, vc.if_f0), SynthesizerTrnMs256NSFsid
    )(*vc.cpt["config"], is_half=vc.config.is_half)

    del vc.net_g.enc_q
    vc.net_g.load_state_dict(vc.cpt["weight"], strict=False)
    vc.net_g.eval().to(vc.config.device)
    if vc.config.is_half:
        vc.net_g = vc.net_g.half()
    else:
        vc.net_g = vc.net_g.float()

    vc.pipeline = Pipeline(vc.tgt_sr, vc.config)
    vc.n_spk = vc.cpt["config"][-3]
    logger.info(f"VC model loaded: sr={vc.tgt_sr}, version={vc.version}")


def load_rvc_model(model_name):
    """加载/切换 VC 模型"""
    global vc_instance, current_pth_path, current_model_name

    try:
        if is_passthrough_model(model_name):
            current_model_name = model_name
            current_pth_path = None
            return True

        model_info = resolve_model(model_name)
        pth_path = model_info["pth"]

        # 按 pth 路径缓存，避免中文/英文别名导致模型未切换
        if current_pth_path == pth_path and vc_instance is not None and vc_instance.net_g is not None:
            current_model_name = model_name
            return True

        if not pth_path:
            logger.error(f"模型 {model_name} 无权重路径")
            return False
        if not os.path.exists(pth_path):
            logger.error(f"模型文件不存在: {pth_path}")
            return False

        from configs.config import Config
        from infer.modules.vc.modules import VC

        if vc_instance is None:
            config = Config()
            vc_instance = VC(config)

        load_vc_model_from_path(vc_instance, pth_path)
        current_pth_path = pth_path
        current_model_name = model_name
        logger.info(f"模型已加载: {model_name} ← {pth_path}")
        return True

    except Exception as e:
        logger.error(f"加载模型失败: {e}")
        logger.error(traceback.format_exc())
        return False


def run_rvc_inference(audio_data, model_name, pitch, formant):
    """使用 VC pipeline 做完整音频推理（音质与 PC infer_cli 一致）"""
    global vc_instance

    try:
        if not load_rvc_model(model_name):
            return None, None

        model_info = resolve_model(model_name)
        index_path = model_info.get("index") or ""
        if index_path and not os.path.exists(index_path):
            logger.warning(f"Index 不存在，跳过检索: {index_path}")
            index_path = ""

        import tempfile
        import soundfile as sf

        audio = audio_data.astype(np.float32)
        peak = np.max(np.abs(audio))
        if peak > 1e-6:
            audio = audio / peak * 0.95

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
            sf.write(tmp_path, audio, 16000)

        try:
            if vc_instance.hubert_model is None:
                from infer.modules.vc.utils import load_hubert
                vc_instance.hubert_model = load_hubert(vc_instance.config)

            logger.info(f"VC推理: model={model_name} pth={current_pth_path} pitch={pitch} index_rate={INFER_INDEX_RATE}")

            info, opt = vc_instance.vc_single(
                0,
                tmp_path,
                int(pitch),
                None,
                INFER_F0_METHOD,
                index_path,
                None,
                INFER_INDEX_RATE,
                INFER_FILTER_RADIUS,
                0,
                INFER_RMS_MIX_RATE,
                INFER_PROTECT,
            )

            if opt is None or opt[1] is None:
                logger.error(f"VC pipeline 失败: {info}")
                return None, None

            tgt_sr, audio_out = opt
            audio_out = audio_out.astype(np.float32)

            logger.info(f"VC 成功: {len(audio_data)}→{len(audio_out)} @{tgt_sr}Hz")
            return audio_out, int(tgt_sr)

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"RVC推理失败: {e}")
        logger.error(traceback.format_exc())
        return None, None

def post_process_audio(audio, sr, light=False):
    """轻量后处理，避免过度滤波导致音质下降"""
    peak = np.max(np.abs(audio))
    if peak > 0.99:
        audio = audio / peak * 0.95
    elif peak > 1e-6 and peak < 0.08:
        audio = audio / peak * 0.85
    return audio.astype(np.float32)


def apply_formant_shift(audio, sr, shift_factor):
    """应用共振峰移位来改变音色"""
    import librosa
    
    n_fft = 512
    hop_length = 128
    
    stft = librosa.stft(audio.astype(np.float64), n_fft=n_fft, hop_length=hop_length)
    magnitude, phase = librosa.magphase(stft)
    
    freq_axis = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    new_freq_axis = freq_axis * shift_factor
    
    new_magnitude = np.zeros_like(magnitude)
    for i in range(magnitude.shape[1]):
        new_magnitude[:, i] = np.interp(new_freq_axis, freq_axis, magnitude[:, i])
    
    new_stft = new_magnitude * phase
    result = librosa.istft(new_stft, hop_length=hop_length, dtype=np.float64)
    
    return result.astype(np.float32)

@app.get("/")
async def root():
    """API信息"""
    return {
        "name": "RVC云端变声API",
        "version": "2.0",
        "status": "running",
        "available_models": list(AVAILABLE_MODELS.keys()),
        "ip_address": get_ip_address(),
        "current_model": current_model_name
    }

@app.get("/models")
async def list_models():
    """列出可用的模型"""
    models_info = []
    for name, info in AVAILABLE_MODELS.items():
        pth_path = info.get("pth")
        index_path = info.get("index")
        pth_exists = pth_path and os.path.exists(pth_path)
        index_exists = index_path and os.path.exists(index_path)
        models_info.append({
            "name": name,
            "pth_path": pth_path,
            "index_path": index_path,
            "pth_exists": bool(pth_exists),
            "index_exists": bool(index_exists),
            "passthrough": is_passthrough_model(name),
            "default_pitch": info["pitch"],
            "default_formant": info["formant"]
        })
    return {"models": models_info}

@app.post("/process")
async def process_audio(
    audio: UploadFile = File(...),
    model_name: str = Form("female_coco"),
    pitch: int = Form(0),
    formant: float = Form(0.0)
):
    """
    处理音频文件
    
    参数:
    - audio: WAV音频文件
    - model_name: 模型名称（选择预设音色）
    - pitch: 音调调整 (-12 到 +12)
    - formant: 共振峰调整 (-1.0 到 +1.0)
    
    返回:
    - 处理后的WAV音频文件
    """
    try:
        # 读取音频文件
        audio_data = await audio.read()
        
        # 解码为numpy数组
        import librosa
        wav, sr = librosa.load(io.BytesIO(audio_data), sr=16000, mono=True)
        
        logger.info(f"收到音频: {len(wav)} 采样点, 采样率: {sr}Hz")
        logger.info(f"使用参数: model={model_name}, pitch={pitch}, formant={formant}")
        
        if is_passthrough_model(model_name):
            wav_processed = wav.astype(np.float32)
            output_sr = 16000
            logger.info("原声直通，跳过 RVC 推理")
        else:
            wav_processed, output_sr = run_rvc_inference(wav, model_name, pitch, formant)

        if wav_processed is None:
            logger.error("RVC 推理失败，请检查 PC 端日志和模型文件")
            raise HTTPException(status_code=500, detail="RVC推理失败，请确认模型文件存在且已重启API")

        if output_sr != 16000:
            import librosa
            logger.info(f"重采样 {output_sr}Hz → 16000Hz (kaiser_best)")
            wav_processed = librosa.resample(
                y=wav_processed.astype(np.float64),
                orig_sr=output_sr,
                target_sr=16000,
                res_type="kaiser_best",
            ).astype(np.float32)
            output_sr = 16000
        
        # 音频后处理
        wav_processed = post_process_audio(
            wav_processed, output_sr, light=is_passthrough_model(model_name)
        )
        
        # 转换回16bit
        wav_int16 = (wav_processed * 32767).astype(np.int16)
        
        # 编码为WAV
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(output_sr)
            wf.writeframes(wav_int16.tobytes())
        
        logger.info(f"处理完成，返回音频 {len(wav_int16)}采样点 @ {output_sr}Hz")
        
        return Response(
            content=buffer.getvalue(),
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=processed.wav"}
        )
        
    except Exception as e:
        logger.error(f"处理失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

def run_librosa_inference(wav, sr, pitch, formant):
    """使用librosa进行变声处理（降级方案）"""
    import librosa
    
    target_sr = 16000
    if sr != target_sr:
        wav = librosa.resample(wav, orig_sr=sr, target_sr=target_sr)
        sr = target_sr
    
    # 归一化并增强音量
    max_val = np.max(np.abs(wav))
    if max_val > 0:
        wav = wav / max_val * 0.95
    
    org_length = len(wav)
    
    # 增强音调变换效果 - 多次叠加
    wav_processed = wav.copy()
    for _ in range(2):  # 多次处理增强效果
        wav_processed = librosa.effects.pitch_shift(
            y=wav_processed,
            sr=sr,
            n_steps=pitch / 2,  # 分两次处理，每次幅度减半
            bins_per_octave=12
        )
    
    # 简化共振峰调整 - 使用更直接的方法
    if formant != 0.0:
        # 使用速率调整来模拟共振峰变化（更明显的效果）
        speed_factor = 1.0 + formant * 0.2  # formant > 0 时加速（女声），< 0 时减速（男声）
        wav_processed = librosa.effects.time_stretch(wav_processed, rate=speed_factor)
        
        # 补偿长度变化
        if len(wav_processed) < org_length:
            wav_processed = np.pad(wav_processed, (0, org_length - len(wav_processed)))
        else:
            wav_processed = wav_processed[:org_length]
    
    # 最终音量增强
    max_val = np.max(np.abs(wav_processed))
    if max_val > 0:
        wav_processed = wav_processed / max_val * 0.95
    
    # 确保长度一致
    if len(wav_processed) < org_length:
        wav_processed = np.pad(wav_processed, (0, org_length - len(wav_processed)))
    else:
        wav_processed = wav_processed[:org_length]
    
    logger.info(f"librosa处理完成: pitch={pitch}, formant={formant}, 输出长度={len(wav_processed)}")
    return wav_processed

@app.post("/process_realtime")
async def process_realtime(
    audio: UploadFile = File(...),
    model_name: str = Form("female_coco"),
    pitch: int = Form(0),
    formant: float = Form(0.0)
):
    """实时处理音频流（简化版）"""
    return await process_audio(audio, model_name, pitch, formant)

@app.post("/load_model")
async def load_model_endpoint(model_name: str = Form(...)):
    """预加载模型"""
    if model_name not in AVAILABLE_MODELS:
        raise HTTPException(status_code=400, detail=f"未知模型: {model_name}")
    
    success = load_rvc_model(model_name)
    if success:
        return {"status": "success", "message": f"模型 {model_name} 加载成功"}
    else:
        raise HTTPException(status_code=500, detail="模型加载失败")

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "current_model": current_model_name}

def main():
    """启动服务器"""
    ip = get_ip_address()
    port = 8765
    
    print("=" * 60)
    print("  RVC 云端变声 API 服务器 (v2.0)")
    print("=" * 60)
    print(f"  服务器地址: http://{ip}:{port}")
    print(f"  手机端请访问: http://{ip}:{port}")
    print("=" * 60)
    print("\n  可用模型:")
    for name in AVAILABLE_MODELS.keys():
        print(f"    - {name}")
    print("\n  首次请求会自动加载模型，可能需要几秒时间")
    print("  按 Ctrl+C 停止服务器")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")

if __name__ == "__main__":
    main()