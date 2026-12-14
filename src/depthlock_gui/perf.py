from __future__ import annotations

import os
import sys
import time
from typing import Any

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSlot


class PerfMonitor(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._enabled = os.environ.get("DEPTHLOCK_PERF") == "1"
        self._state_writes = 0
        self._scene_updates = 0
        self._reslice_calls = 0
        self._snap_state_writes = 0
        self._snap_scene_updates = 0
        self._snap_reslice_calls = 0
        self._move_t0 = 0.0
        self._slider_pending = False
        self._records: list[dict[str, Any]] = []

    @pyqtProperty(bool, constant=True)
    def enabled(self) -> bool:
        return self._enabled

    def record_state_write(self) -> None:
        if self._enabled:
            self._state_writes += 1

    @pyqtSlot()
    def recordSceneUpdate(self) -> None:
        if self._enabled:
            self._scene_updates += 1

    def record_reslice_call(self) -> None:
        if self._enabled:
            self._reslice_calls += 1

    @pyqtSlot()
    def beginMoveSnapshot(self) -> None:
        if not self._enabled:
            return
        self._snap_state_writes = self._state_writes
        self._snap_scene_updates = self._scene_updates
        self._snap_reslice_calls = self._reslice_calls
        self._move_t0 = time.perf_counter()

    @pyqtSlot(str)
    def finishMove(self, kind: str) -> None:
        if not self._enabled:
            return
        elapsed_ms = (time.perf_counter() - self._move_t0) * 1000.0
        d_state = self._state_writes - self._snap_state_writes
        d_scene = self._scene_updates - self._snap_scene_updates
        d_reslice = self._reslice_calls - self._snap_reslice_calls
        self._snap_state_writes = self._state_writes
        self._snap_scene_updates = self._scene_updates
        self._snap_reslice_calls = self._reslice_calls
        record = {
            "kind": kind,
            "handler_ms": round(elapsed_ms, 3),
            "state_writes": d_state,
            "scene_updates": d_scene,
            "reslice_calls": d_reslice,
        }
        self._records.append(record)
        if len(self._records) > 2000:
            del self._records[:1000]
        print(
            f"DEPTHLOCK_PERF kind={kind} handler_ms={elapsed_ms:.3f} "
            f"state_writes={d_state} scene_updates={d_scene} reslice_calls={d_reslice}",
            file=sys.stderr,
            flush=True,
        )

    @pyqtSlot()
    def scheduleSliderMoveSample(self) -> None:
        if not self._enabled or self._slider_pending:
            return
        self.beginMoveSnapshot()
        self._slider_pending = True
        QTimer.singleShot(0, self._flush_slider_sample)

    def _flush_slider_sample(self) -> None:
        self._slider_pending = False
        self.finishMove("slider_drag")

    def records(self) -> list[dict[str, Any]]:
        return list(self._records)

    def totals(self) -> dict[str, int]:
        return {
            "state_writes": self._state_writes,
            "scene_updates": self._scene_updates,
            "reslice_calls": self._reslice_calls,
        }

    def reset_records(self) -> None:
        self._records.clear()
        self._state_writes = 0
        self._scene_updates = 0
        self._reslice_calls = 0
        self._snap_state_writes = 0
        self._snap_scene_updates = 0
        self._snap_reslice_calls = 0
