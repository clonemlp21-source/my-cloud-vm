"""Lc0 qua UCI trên máy Linux/Windows. Không dùng ADB."""

from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path


class EngineError(RuntimeError):
    pass


class UciEngine:
    def __init__(self, binary: str, weights: str, nodes: int = 20) -> None:
        self.binary = binary
        self.weights = weights
        self.nodes = nodes
        self._proc: subprocess.Popen[str] | None = None
        self._lines: list[str] = []
        self._cursor = 0
        self._lock = threading.Lock()

    def start(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return
        if not Path(self.binary).exists() and not _on_path(self.binary):
            raise EngineError(f"Không thấy lc0: {self.binary}")
        if not Path(self.weights).exists():
            raise EngineError(f"Không thấy file trọng số: {self.weights}")
        self._proc = subprocess.Popen(
            [self.binary, f"--weights={self.weights}", "--threads=1", "--nncache=200"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        threading.Thread(target=self._read, daemon=True).start()
        self._send("uci")
        self._send("setoption name MultiPV value 2")
        self._send("setoption name ScoreType value centipawn")
        self._send("isready")
        self._wait(lambda line: line.strip() == "readyok", 40)

    def analyze(self, fen: str) -> dict[str, str]:
        self.start()
        with self._lock:
            self._cursor = len(self._lines)
        self._send(f"position fen {fen}")
        self._send(f"go nodes {self.nodes}")
        lines = self._wait(lambda line: line.startswith("bestmove"), 60)
        return _parse(lines)

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        if proc.poll() is None and proc.stdin is not None:
            try:
                proc.stdin.write("quit\n")
                proc.stdin.flush()
            except OSError:
                pass
        try:
            proc.kill()
        except OSError:
            pass

    def _send(self, command: str) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise EngineError("Engine chưa chạy.")
        proc.stdin.write(command + "\n")
        proc.stdin.flush()

    def _read(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        for line in proc.stdout:
            with self._lock:
                self._lines.append(line.rstrip("\r\n"))

    def _wait(self, done, timeout: float) -> list[str]:
        import time

        start = time.monotonic()
        collected: list[str] = []
        while time.monotonic() - start < timeout:
            with self._lock:
                pending = self._lines[self._cursor :]
            for line in pending:
                self._cursor += 1
                collected.append(line)
                if done(line):
                    return collected
            proc = self._proc
            if proc is not None and proc.poll() is not None:
                raise EngineError("lc0 đã thoát trước khi trả nước đi.")
            time.sleep(0.05)
        raise EngineError("Hết thời gian chờ lc0.")


def from_env() -> UciEngine:
    binary = os.environ.get("LC0_BIN", "lc0")
    weights = os.environ.get(
        "LC0_WEIGHTS",
        r"C:\Users\Phong Le\Downloads\t1-256x10-distilled-swa-2432500.pb.gz",
    )
    return UciEngine(binary, weights)


def _on_path(name: str) -> bool:
    from shutil import which

    return which(name) is not None


def _parse(lines: list[str]) -> dict[str, str]:
    best = ""
    second = ""
    best_score = ""
    second_score = ""
    for line in lines:
        if "multipv 1 pv " in line:
            best = _pv(line)
            best_score = _score(line)
        elif "multipv 2 pv " in line:
            second = _pv(line)
            second_score = _score(line)
        if line.startswith("bestmove "):
            token = line.split()
            if len(token) > 1 and token[1] != "(none)":
                best = token[1]
    if not best:
        raise EngineError("Engine không trả bestmove.")
    if not second:
        second = best
    return {
        "best": best,
        "second": second,
        "best_score": best_score,
        "second_score": second_score,
    }


def _pv(line: str) -> str:
    parts = line.split(" pv ")
    if len(parts) < 2:
        return ""
    return parts[1].split()[0]


def _score(line: str) -> str:
    if " score mate " in line:
        return "mate " + line.split(" score mate ")[1].split()[0]
    if " score cp " in line:
        return "cp " + line.split(" score cp ")[1].split()[0]
    return ""
