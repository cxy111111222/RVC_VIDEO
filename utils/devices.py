"""音频设备管理工具."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

logger = logging.getLogger(__name__)


@dataclass
class AudioDevice:
    """音频设备信息."""
    
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: float
    
    @property
    def is_input(self) -> bool:
        """是否为输入设备."""
        return self.max_input_channels > 0
    
    @property
    def is_output(self) -> bool:
        """是否为输出设备."""
        return self.max_output_channels > 0
    
    def to_dict(self) -> dict:
        """转换为字典."""
        return {
            "index": self.index,
            "name": self.name,
            "max_input_channels": self.max_input_channels,
            "max_output_channels": self.max_output_channels,
            "default_sample_rate": self.default_sample_rate,
        }


class AudioDeviceManager:
    """音频设备管理器."""
    
    def __init__(self) -> None:
        self._pyaudio = None
        self._devices: list[AudioDevice] = []
    
    def _ensure_pyaudio(self) -> None:
        if self._pyaudio is None:
            try:
                import pyaudio
                self._pyaudio = pyaudio.PyAudio()
            except ImportError as e:
                raise RuntimeError(f"pyaudio not installed: {e}")
    
    def refresh_devices(self) -> None:
        """刷新设备列表."""
        self._ensure_pyaudio()
        self._devices = []
        
        device_count = self._pyaudio.get_device_count()
        logger.debug(f"Found {device_count} audio devices")
        
        for i in range(device_count):
            try:
                info = self._pyaudio.get_device_info_by_index(i)
                self._devices.append(AudioDevice(
                    index=i,
                    name=info["name"],
                    max_input_channels=info["maxInputChannels"],
                    max_output_channels=info["maxOutputChannels"],
                    default_sample_rate=info["defaultSampleRate"],
                ))
            except Exception as e:
                logger.warning(f"Failed to get device info for index {i}: {e}")
    
    @property
    def devices(self) -> list[AudioDevice]:
        """获取所有设备."""
        if not self._devices:
            self.refresh_devices()
        return self._devices
    
    @property
    def input_devices(self) -> list[AudioDevice]:
        """获取所有输入设备."""
        return [d for d in self.devices if d.is_input]
    
    @property
    def output_devices(self) -> list[AudioDevice]:
        """获取所有输出设备."""
        return [d for d in self.devices if d.is_output]
    
    def get_device_by_index(self, index: int) -> AudioDevice | None:
        """通过索引获取设备."""
        for device in self.devices:
            if device.index == index:
                return device
        return None
    
    def find_device_by_name(self, name: str, exact: bool = False) -> AudioDevice | None:
        """通过名称查找设备."""
        name_lower = name.lower()
        for device in self.devices:
            device_name_lower = device.name.lower()
            if exact:
                if device_name_lower == name_lower:
                    return device
            else:
                if name_lower in device_name_lower:
                    return device
        return None
    
    def find_cable_input(self, name_pattern: str = "CABLE Input") -> AudioDevice | None:
        """查找 VB-Cable 输入设备."""
        return self.find_device_by_name(name_pattern)
    
    def find_cable_output(self, name_pattern: str = "CABLE Output") -> AudioDevice | None:
        """查找 VB-Cable 输出设备."""
        return self.find_device_by_name(name_pattern)
    
    def get_default_input(self) -> AudioDevice | None:
        """获取默认输入设备."""
        self._ensure_pyaudio()
        try:
            index = self._pyaudio.get_default_input_device_info()["index"]
            return self.get_device_by_index(index)
        except Exception as e:
            logger.warning(f"Failed to get default input device: {e}")
            return self.input_devices[0] if self.input_devices else None
    
    def get_default_output(self) -> AudioDevice | None:
        """获取默认输出设备."""
        self._ensure_pyaudio()
        try:
            index = self._pyaudio.get_default_output_device_info()["index"]
            return self.get_device_by_index(index)
        except Exception as e:
            logger.warning(f"Failed to get default output device: {e}")
            return self.output_devices[0] if self.output_devices else None
    
    def close(self) -> None:
        """关闭资源."""
        if self._pyaudio:
            self._pyaudio.terminate()
            self._pyaudio = None


# 全局设备管理器实例
_device_manager = AudioDeviceManager()


def get_device_manager() -> AudioDeviceManager:
    """获取全局设备管理器."""
    return _device_manager


def list_input_devices() -> list[AudioDevice]:
    """获取所有输入设备列表."""
    return _device_manager.input_devices


def list_output_devices() -> list[AudioDevice]:
    """获取所有输出设备列表."""
    return _device_manager.output_devices


def get_device_info(index: int) -> AudioDevice | None:
    """获取设备信息."""
    return _device_manager.get_device_by_index(index)
