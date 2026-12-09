"""SSH Channel 参考适配器。

把 paramiko 的 exec 语义包成框架的 Channel 四动作：

    open()                    建立 SSH 连接（进程内复用，可重复 open）
    send(text)                按行执行命令：没有换行的部分先攒着
    recv(timeout)             取出已执行命令的全部输出（stdout+stderr）
    close()                   幂等关闭

框架在四动作之上提供的 recv_until() 同样可用：按行读取时用它，
不要假设一次 recv() 就是完整一行。

默认校验 known_hosts，拒绝未知主机密钥。只有显式设置
``allow_unknown_host_key=True`` 才使用 paramiko.AutoAddPolicy。paramiko 是可选依赖，
使用本适配器时自行安装：pip install paramiko。
"""

from __future__ import annotations

import time
from typing import Any

from .channel import Channel


class SshChannel(Channel):
    """一条可复用的 SSH 连接，适配器只暴露字节流语义。"""

    def __init__(
        self,
        host: str,
        port: int = 22,
        user: str = "root",
        password: str | None = None,
        key_filename: str | None = None,
        connect_timeout: float = 10.0,
        command_timeout: float = 60.0,
        look_for_keys: bool = True,
        allow_agent: bool = True,
        known_hosts: str | None = None,
        allow_unknown_host_key: bool = False,
    ) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.key_filename = key_filename
        self.connect_timeout = connect_timeout
        self.command_timeout = command_timeout
        self.look_for_keys = look_for_keys
        self.allow_agent = allow_agent
        self.known_hosts = known_hosts
        self.allow_unknown_host_key = allow_unknown_host_key
        self._client: Any = None
        self._pending = ""
        self._out = bytearray()
        self._last_status: int | None = None

    # -- Channel 契约 -------------------------------------------------------
    def open(self) -> None:
        paramiko = self._paramiko()
        if self._client is not None:
            return
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        if self.known_hosts:
            client.load_host_keys(self.known_hosts)
        policy = (
            paramiko.AutoAddPolicy()
            if self.allow_unknown_host_key
            else paramiko.RejectPolicy()
        )
        client.set_missing_host_key_policy(policy)
        client.connect(
            hostname=self.host,
            port=self.port,
            username=self.user,
            password=self.password,
            key_filename=self.key_filename,
            timeout=self.connect_timeout,
            look_for_keys=self.look_for_keys,
            allow_agent=self.allow_agent,
        )
        self._client = client

    def send(self, data: str) -> None:
        self._ensure_open()
        self._pending += data
        while "\n" in self._pending:
            line, self._pending = self._pending.split("\n", 1)
            line = line.rstrip("\r")
            if not line.strip():
                continue
            self._out.extend(self._exec(line).encode("utf-8", errors="replace"))

    def recv(self, timeout: float = 1.0) -> str:
        self._ensure_open()
        data = bytes(self._out)
        self._out.clear()
        text = data.decode("utf-8", errors="replace")
        return text.replace("\r\n", "\n").replace("\r", "\n")

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
        self._client = None
        self._out.clear()

    # -- 内部 ---------------------------------------------------------------
    @property
    def last_status(self) -> int | None:
        """最近一条命令的退出码；连接关闭或未执行过命令时为 None。"""
        return self._last_status

    def _paramiko(self) -> Any:
        try:
            import paramiko
        except ImportError as exc:
            raise RuntimeError(
                "缺少 paramiko，请先执行: pip install paramiko"
            ) from exc
        return paramiko

    def _ensure_open(self) -> None:
        if self._client is None:
            raise RuntimeError("SSH 通道尚未打开（先调用 open()）")

    def _exec(self, cmd: str) -> str:
        transport = self._client.get_transport()
        if transport is None or not transport.is_active():
            raise RuntimeError("SSH 连接已失效，请重新 open()")
        channel = transport.open_session()
        channel.set_combine_stderr(True)
        channel.settimeout(1.0)
        channel.exec_command(cmd)

        chunks: list[str] = []
        deadline = time.monotonic() + self.command_timeout
        while True:
            if channel.recv_ready():
                data = channel.recv(65536)
                if data:
                    chunks.append(data.decode("utf-8", errors="replace"))
            if channel.exit_status_ready() and not channel.recv_ready():
                break
            if time.monotonic() > deadline:
                channel.close()
                raise RuntimeError(f"SSH 命令超过 {self.command_timeout:.0f}s: {cmd}")
            time.sleep(0.02)

        while channel.recv_ready():
            chunks.append(channel.recv(65536).decode("utf-8", errors="replace"))
        self._last_status = channel.recv_exit_status()
        channel.close()
        return "".join(chunks)
