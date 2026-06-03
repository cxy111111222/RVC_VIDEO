"""Voice Lab API 数据模型."""

from __future__ import annotations

from pydantic import BaseModel, Field


# ─── 实时变声 (Real-time Voice Conversion) ───

class VCStartRequest(BaseModel):
    input_device_index: int | None = None
    output_device_index: int | None = None
    output_device_index2: int | None = None
    pitch_shift: int = Field(default=0, ge=-24, le=24)
    protect: float = Field(default=0.5, ge=0.0, le=1.0)
    model_name: str = Field(default="model")
    sample_rate: int | None = Field(default=None, description="音频采样率，默认使用配置文件中的值")


class VCStatusResponse(BaseModel):
    running: bool
    pid: int | None = None
    input_device: int | None = None
    output_device: int | None = None
    output_device2: int | None = None
    latency_ms: float | None = None
    rvc_model_loaded: bool = False
    error_code: str | None = None


class AudioDevice(BaseModel):
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: float


class AudioDeviceList(BaseModel):
    devices: list[AudioDevice]


# ─── 语音消息转换 (ASR → TTS) ───

class VoiceMessageConvertResponse(BaseModel):
    success: bool
    recognized_text: str | None = None
    audio_url: str | None = None
    tts_source: str | None = None
    asr_model: str | None = None
    error_code: str | None = None
    processing_time_ms: float | None = None


class ASRStatusResponse(BaseModel):
    configured: bool
    model_size: str
    device: str
    model_loaded: bool = False
    error_code: str | None = None


# ─── 通用 ───

class HealthResponse(BaseModel):
    status: str
    ok: bool
    tts: bool
    gpt_sovits: dict
    vc_dependencies_ok: bool
    vc_deps_error: str | None = None
    vc_running: bool
    asr: dict
