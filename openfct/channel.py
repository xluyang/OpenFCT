"""通道抽象。

框架只依赖 open / send / recv / close 四个动作，不规定底层是什么协议。
真正接硬件的适配器由适配者提供；这里只给空实现和内存模拟实现，
让框架自检与单测不碰硬件。
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod


class Channel(ABC):
    @abstractmethod
    def open(self) -> None:
        """建立连接。失败应抛异常。"""

    @abstractmethod
    def send(self, data: str) -> None:
        """向设备下发数据。"""

    @abstractmethod
    def recv(self, timeout: float = 1.0) -> str:
        """回收设备输出，超时返回已收到的部分或空串。"""

    @abstractmethod
    def close(self) -> None:
        """关闭连接。必须可重入。"""

    def recv_until(self, terminator: str = "\n", timeout: float = 1.0) -> str:
        """持续读取直到出现 terminator，返回完整一行（含 terminator）。

        - terminator 之后的残余数据会暂存，供下一次 recv/recv_until 先消费；
        - 超时或设备无输出时返回已收到的部分，不回退；
        - 不需要适配器重写：基于各自的 recv() 实现，适配器无需改动。
        """
        if not terminator:
            raise ValueError("terminator 不能为空")
        buffer = getattr(self, "_recv_until_buffer", "")
        setattr(self, "_recv_until_buffer", "")
        deadline = time.monotonic() + timeout if timeout is not None else None
        while True:
            index = buffer.find(terminator)
            if index >= 0:
                end = index + len(terminator)
                setattr(self, "_recv_until_buffer", buffer[end:])
                return buffer[:end]
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return buffer
                chunk = self.recv(remaining)
            else:
                chunk = self.recv(1.0)
            if chunk:
                buffer += chunk
            elif deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    time.sleep(min(0.01, remaining))

    def __enter__(self) -> "Channel":
        self.open()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


class NullChannel(Channel):
    """什么都不做的通道，供不需要设备的用例使用。"""

    def open(self) -> None:
        return None

    def send(self, data: str) -> None:
        return None

    def recv(self, timeout: float = 1.0) -> str:
        return ""

    def close(self) -> None:
        return None


class MockChannel(Channel):
    """内存模拟通道：记录下发内容，按序返回预设回复。"""

    def __init__(self, responses: list[str] | None = None) -> None:
        self._responses = list(responses or [])
        self.sent: list[str] = []
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def send(self, data: str) -> None:
        self.sent.append(data)

    def recv(self, timeout: float = 1.0) -> str:
        if not self._responses:
            return ""
        return self._responses.pop(0)

    def close(self) -> None:
        self.opened = False


__all__ = ["Channel", "MockChannel", "NullChannel"]
