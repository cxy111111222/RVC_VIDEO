"""音频工具函数."""

from __future__ import annotations

import logging
import struct
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)


def float32_to_bytes(audio: np.ndarray) -> bytes:
    """将 float32 音频数组转换为字节流."""
    if audio.dtype != np.float32:
        audio = audio.astype(np.float32)
    return struct.pack(f"{len(audio)}f", *audio)


def bytes_to_float32(raw: bytes) -> np.ndarray:
    """将字节流转换为 float32 音频数组."""
    num_samples = len(raw) // 4
    return np.array(struct.unpack(f"{num_samples}f", raw), dtype=np.float32)


def int16_to_float32(audio: np.ndarray) -> np.ndarray:
    """将 int16 音频转换为 float32."""
    return audio.astype(np.float32) / 32768.0


def float32_to_int16(audio: np.ndarray) -> np.ndarray:
    """将 float32 音频转换为 int16."""
    return (audio * 32768.0).astype(np.int16)


def normalize_audio(audio: np.ndarray, max_amplitude: float = 0.9) -> np.ndarray:
    """归一化音频振幅."""
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio * (max_amplitude / max_val)
    return audio


def pad_audio(audio: np.ndarray, target_length: int) -> np.ndarray:
    """填充音频到目标长度."""
    if len(audio) >= target_length:
        return audio[:target_length]
    return np.pad(audio, (0, target_length - len(audio)))


def save_audio_file(audio: np.ndarray, sample_rate: int, file_path: Path) -> None:
    """保存音频文件."""
    import soundfile as sf
    sf.write(str(file_path), audio, sample_rate)


def load_audio_file(file_path: Path, sample_rate: int | None = None) -> tuple[np.ndarray, int]:
    """加载音频文件."""
    import soundfile as sf
    data, sr = sf.read(str(file_path))
    if sample_rate is not None and sr != sample_rate:
        from librosa import resample
        data = resample(data, orig_sr=sr, target_sr=sample_rate)
        sr = sample_rate
    return data, sr
