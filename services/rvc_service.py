"""RVC 实时变声服务."""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

logger = logging.getLogger(__name__)


class RVCService:
    """RVC 实时变声服务管理器."""
    
    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None
        self._running = False
        self._lock = threading.RLock()
        self._last_status = {
            "running": False,
            "pid": None,
            "input_device": None,
            "output_device": None,
            "output_device2": None,
            "latency_ms": None,
            "error_code": None,
        }
    
    @property
    def running(self) -> bool:
        """服务是否运行中."""
        with self._lock:
            return self._running and self._process is not None
    
    @property
    def pid(self) -> int | None:
        """进程ID."""
        with self._lock:
            return self._process.pid if self._process else None
    
    @property
    def status(self) -> dict:
        """当前状态."""
        with self._lock:
            return self._last_status.copy()
    
    def _update_status(self, **kwargs) -> None:
        """更新状态."""
        with self._lock:
            self._last_status.update(kwargs)
    
    def _monitor_process(self, process: subprocess.Popen) -> None:
        """监控进程状态并持续读取stdout防止管道阻塞."""
        try:
            if process.stdout:
                for line in iter(process.stdout.readline, ""):
                    logger.info(f"[RVC] {line.rstrip()}")
            process.wait()
        except Exception as e:
            logger.error(f"Error monitoring RVC process: {e}")
        finally:
            return_code = process.returncode
            if return_code != 0:
                logger.error(f"RVC process exited with code {return_code}")
                self._update_status(running=False, error_code="PROCESS_EXITED")
            with self._lock:
                self._running = False
                self._process = None
    
    def start(
        self,
        model_path: Path,
        sample_rate: int = 16000,
        chunk_ms: int = 20,
        f0_method: str = "harvest",
        device: str = "cuda:0",
        pitch_shift: int = 0,
        protect: float = 0.33,
        input_device: int | None = None,
        output_device: int | None = None,
        output_device2: int | None = None,
        index_path: str | None = None,
    ) -> dict:
        """启动 RVC 实时变声服务."""
        with self._lock:
            if self._running:
                return {"success": False, "error_code": "ALREADY_RUNNING", "message": "RVC service is already running"}
            
            if not model_path.exists():
                return {"success": False, "error_code": "MODEL_NOT_FOUND", "message": f"Model file not found: {model_path}"}
            
            infer_script = Path(__file__).parent.parent / "infer" / "rvc_realtime_infer.py"
            cmd = [
                sys.executable,
                str(infer_script),
                "--model-path", str(model_path),
                "--sample-rate", str(sample_rate),
                "--chunk-ms", str(chunk_ms),
                "--f0-method", f0_method,
                "--device", device,
                "--pitch-shift", str(pitch_shift),
                "--protect", str(protect),
            ]
            
            if input_device is not None:
                cmd.extend(["--input-device", str(input_device)])
            if output_device is not None:
                cmd.extend(["--output-device", str(output_device)])
            if output_device2 is not None:
                cmd.extend(["--output-device2", str(output_device2)])
            if index_path:
                cmd.extend(["--index-path", index_path])
            
            logger.info(f"Starting RVC process: {' '.join(cmd)}")

            try:
                self._process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                )
                self._running = True
                
                monitor_thread = threading.Thread(
                    target=self._monitor_process,
                    args=(self._process,),
                    daemon=True,
                )
                monitor_thread.start()
                
                startup_wait = 15
                deadline = time.time() + startup_wait
                while time.time() < deadline:
                    if self._process.poll() is not None:
                        time.sleep(0.3)
                        logger.error(f"RVC process exited with code {self._process.returncode}")
                        return {
                            "success": False,
                            "error_code": "PROCESS_START_FAILED",
                            "message": f"RVC process exited with code {self._process.returncode}",
                        }
                    time.sleep(0.5)
                
                if self._process.poll() is not None:
                    return {
                        "success": False,
                        "error_code": "PROCESS_START_FAILED",
                        "message": f"RVC process exited with code {self._process.returncode}",
                    }
                
                logger.info("RVC process started and stable")
                self._update_status(
                    running=True,
                    pid=self._process.pid,
                    input_device=input_device,
                    output_device=output_device,
                    output_device2=output_device2,
                    error_code=None,
                )
                
                return {
                    "success": True,
                    "running": True,
                    "pid": self._process.pid,
                    "message": "RVC service started successfully",
                }
            
            except Exception as e:
                logger.error(f"Failed to start RVC process: {e}")
                return {
                    "success": False,
                    "error_code": "PROCESS_START_ERROR",
                    "message": str(e),
                }
    
    def stop(self) -> dict:
        """停止 RVC 实时变声服务."""
        with self._lock:
            if not self._running or self._process is None:
                return {"success": False, "error_code": "NOT_RUNNING", "message": "RVC service is not running"}
            
            try:
                # 优雅终止
                self._process.terminate()
                # 等待进程结束
                self._process.wait(timeout=5)
                logger.info(f"RVC process {self._process.pid} terminated")
            except subprocess.TimeoutExpired:
                # 强制终止
                self._process.kill()
                logger.warning(f"RVC process {self._process.pid} killed (timeout)")
            except Exception as e:
                logger.error(f"Error stopping RVC process: {e}")
                return {"success": False, "error_code": "STOP_ERROR", "message": str(e)}
            finally:
                self._running = False
                self._process = None
                self._update_status(running=False, pid=None)
            
            return {"success": True, "message": "RVC service stopped successfully"}
    
    def check_dependencies(self) -> tuple[bool, str | None]:
        """检查依赖是否满足."""
        errors = []
        
        # 检查 pyaudio
        try:
            import pyaudio
        except ImportError:
            errors.append("pyaudio not installed")
        
        # 检查 numpy
        try:
            import numpy
        except ImportError:
            errors.append("numpy not installed")
        
        # 检查 soundfile
        try:
            import soundfile
        except ImportError:
            errors.append("soundfile not installed")
        
        # 检查 rvc_python
        try:
            import rvc_python
        except ImportError:
            errors.append("rvc_python not available")
        
        if errors:
            return False, "; ".join(errors)
        
        return True, None


# 全局 RVC 服务实例
_rvc_service = RVCService()


def get_rvc_service() -> RVCService:
    """获取全局 RVC 服务实例."""
    return _rvc_service


# 兼容旧接口
def check_vc_dependencies() -> tuple[bool, str | None]:
    """检查变声依赖."""
    return _rvc_service.check_dependencies()


def vc_status() -> dict:
    """获取变声状态."""
    return _rvc_service.status


def start_vc(
    *,
    input_device_index: int | None = None,
    output_device_index: int | None = None,
    output_device_index2: int | None = None,
    pitch_shift: int = 0,
    protect: float = 0.5,
    model_name: str = "model",
    sample_rate: int | None = None,
) -> dict:
    """启动变声服务（兼容旧接口）."""
    from config import settings
    import os

    model_path = Path(settings.rvc_model_dir) / f"{model_name}.pth"
    if not model_path.exists():
        model_path = Path("pth") / f"{model_name}.pth"

    if not model_path.exists():
        return {"success": False, "error_code": "MODEL_NOT_FOUND", "message": f"Model file not found: {model_name}.pth"}

    # 自动检测 index 文件
    index_path = model_path.parent / f"{model_path.stem}.index"
    if not index_path.exists():
        index_path = None
        logger.info(f"No index file found for model: {model_name}")
    else:
        logger.info(f"Found index file: {index_path}")

    # 如果未指定采样率，使用配置文件中的默认值
    if sample_rate is None:
        sample_rate = settings.rvc_sample_rate

    return _rvc_service.start(
        model_path=model_path.resolve(),
        sample_rate=sample_rate,
        chunk_ms=settings.rvc_chunk_ms,
        f0_method=settings.rvc_f0_method,
        device=settings.rvc_device,
        pitch_shift=pitch_shift,
        protect=protect,
        input_device=input_device_index,
        output_device=output_device_index,
        output_device2=output_device_index2,
        index_path=str(index_path) if index_path else None,
    )


def stop_vc() -> dict:
    """停止变声服务（兼容旧接口）."""
    return _rvc_service.stop()
