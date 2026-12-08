"""串口 Channel 参考适配器。

把 pyserial 的字节流语义包成框架的 Channel 四动作。串口是真正的流：
数据可能分多次到达，因此按行读取请使用框架提供的 recv_until()。

pyserial 是可选依赖，使用本适配器时自行安装：pip install pyserial。
"""

from __future__ import annotations

import threading
import time
from typing import Any

from .channel import Channel


class SerialChannel(Channel):
    """一路串口字节流：后台线程收字节，send/recv 只是读写语义。"""

    def __init__(
        self,
        port: str,
        baud: int = 115200,
        read_timeout: float = 0.02,
    ) -> None:
        self.port = port
        self.baud = baud
        self.read_timeout = read_timeout
        self._serial: Any = None
        self._buf = bytearray()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- Channel 契约 -------------------------------------------------------
    def open(self) -> None:
        if self._serial is not None:
            return
        try:
            import serial
        except ImportError as exc:
            raise RuntimeError(
                "缺少 pyserial，请先执行: pip install pyserial"
            ) from exc
        self._serial = serial.Serial(self.port, self.baud, timeout=self.read_timeout)
        try:
            self._serial.reset_input_buffer()
        except Exception:
            pass
        self._stop.clear()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def send(self, data: str) -> None:
        self._ensure_open()
        self._serial.write(data.encode("utf-8", errors="replace"))
        self._serial.flush()

    def recv(self, timeout: float = 1.0) -> str:
        self._ensure_open()
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            with self._lock:
                if self._buf:
                    data = bytes(self._buf)
                    self._buf.clear()
                    return data.decode("utf-8", errors="replace").replace(
                        "\r\n", "\n"
                    ).replace("\r", "\n")
            if time.monotonic() >= deadline:
                return ""
            time.sleep(min(0.01, max(0.001, deadline - time.monotonic())))

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None
        with self._lock:
            self._buf.clear()

    # -- 内部 ---------------------------------------------------------------
    def _ensure_open(self) -> None:
        if self._serial is None:
            raise RuntimeError("串口尚未打开（先调用 open()）")

    def _reader(self) -> None:
        while not self._stop.is_set():
            serial = self._serial
            if serial is None:
                break
            try:
                count = serial.in_waiting
                data = serial.read(count or 1)
            except Exception:
                break
            if data:
                with self._lock:
                    self._buf.extend(data)
            else:
                time.sleep(0.005)
