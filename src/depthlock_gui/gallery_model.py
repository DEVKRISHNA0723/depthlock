"""Asynchronous wallpaper gallery model with custom folders and file selection."""

from __future__ import annotations

import threading
from pathlib import Path

from PyQt6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QObject,
    Qt,
    QUrl,
    pyqtProperty,
    pyqtSignal,
    pyqtSlot,
)

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def is_supported_image(path: Path) -> bool:
    """Return True if path is an existing regular file with a supported image extension."""
    try:
        return path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    except OSError:
        return False


def scan_folders(folders: list[Path], extra_files: list[Path]) -> list[dict[str, str]]:
    """Scan folders and extra individual files for supported images (sorted by name)."""
    seen: set[Path] = set()
    items: list[dict[str, str]] = []

    def _add(p: Path) -> None:
        try:
            resolved = p.resolve()
        except OSError:
            return
        if resolved in seen or not is_supported_image(resolved):
            return
        seen.add(resolved)
        items.append(
            {
                "name": resolved.name,
                "path": str(resolved),
                "fileUrl": QUrl.fromLocalFile(str(resolved)).toString(),
                "folder": str(resolved.parent),
            }
        )

    for folder in folders:
        try:
            if not folder.is_dir():
                continue
            for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                _add(entry)
        except OSError:
            continue

    for extra in extra_files:
        _add(extra)

    return items


class GalleryModel(QAbstractListModel):
    """Virtualizable list model for GridView wallpaper thumbnails."""

    NameRole = Qt.ItemDataRole.UserRole + 1
    PathRole = Qt.ItemDataRole.UserRole + 2
    FileUrlRole = Qt.ItemDataRole.UserRole + 3
    FolderRole = Qt.ItemDataRole.UserRole + 4

    scanningChanged = pyqtSignal()
    foldersChanged = pyqtSignal()
    countChanged = pyqtSignal()
    _scanCompleted = pyqtSignal(int, list)

    def __init__(
        self,
        default_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._items: list[dict[str, str]] = []
        self._scanning = False
        self._scan_token = 0
        default_folder = (default_dir or (Path.home() / "Pictures" / "Wallpapers")).expanduser()
        self._folders: list[Path] = [default_folder]
        self._extra_files: list[Path] = []
        self._scanCompleted.connect(self._apply_scan_results)

    def roleNames(self) -> dict[int, bytes]:
        return {
            self.NameRole: b"name",
            self.PathRole: b"filePath",
            self.FileUrlRole: b"fileUrl",
            self.FolderRole: b"folder",
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        item = self._items[index.row()]
        if role == self.NameRole:
            return item["name"]
        if role == self.PathRole:
            return item["path"]
        if role == self.FileUrlRole:
            return item["fileUrl"]
        if role == self.FolderRole:
            return item["folder"]
        return None

    @pyqtProperty(bool, notify=scanningChanged)
    def scanning(self) -> bool:
        return self._scanning

    @pyqtProperty(int, notify=countChanged)
    def count(self) -> int:
        return len(self._items)

    @pyqtProperty("QStringList", notify=foldersChanged)
    def folders(self) -> list[str]:
        return [str(f) for f in self._folders]

    def set_sources(self, folders: list[str], extra_files: list[str]) -> None:
        self._folders = [Path(f).expanduser() for f in folders if f]
        self._extra_files = [Path(f).expanduser() for f in extra_files if f]
        self.foldersChanged.emit()
        self.rescan()

    @pyqtSlot(str, result=bool)
    def addFolder(self, folder_url_or_path: str) -> bool:
        raw = QUrl(folder_url_or_path).toLocalFile() if folder_url_or_path.startswith("file://") else folder_url_or_path
        folder = Path(raw).expanduser()
        if not folder.is_dir():
            return False
        resolved = folder.resolve()
        if any(f.resolve() == resolved for f in self._folders if f.exists()):
            return False
        self._folders.append(resolved)
        self.foldersChanged.emit()
        self.rescan()
        return True

    @pyqtSlot(str, result=bool)
    def removeFolder(self, folder_path: str) -> bool:
        if len(self._folders) <= 1:
            return False
        target = Path(folder_path).expanduser()
        new_folders = [f for f in self._folders if f != target]
        if len(new_folders) == len(self._folders):
            return False
        self._folders = new_folders
        self.foldersChanged.emit()
        self.rescan()
        return True

    @pyqtSlot(str, result=str)
    def addImageFile(self, file_url_or_path: str) -> str:
        raw = QUrl(file_url_or_path).toLocalFile() if file_url_or_path.startswith("file://") else file_url_or_path
        path = Path(raw).expanduser()
        if not is_supported_image(path):
            return ""
        resolved = path.resolve()
        if resolved not in self._extra_files:
            self._extra_files.append(resolved)
        self.rescan()
        return str(resolved)

    @pyqtSlot()
    def rescan(self) -> None:
        self._scan_token += 1
        token = self._scan_token
        folders_copy = list(self._folders)
        extras_copy = list(self._extra_files)
        if not self._scanning:
            self._scanning = True
            self.scanningChanged.emit()

        def _worker() -> None:
            items = scan_folders(folders_copy, extras_copy)
            self._scanCompleted.emit(token, items)

        threading.Thread(target=_worker, daemon=True).start()

    @pyqtSlot(int, list)
    def _apply_scan_results(self, token: int, items: list[dict[str, str]]) -> None:
        if token != self._scan_token:
            return
        self.beginResetModel()
        self._items = items
        self.endResetModel()
        self.countChanged.emit()
        if self._scanning:
            self._scanning = False
            self.scanningChanged.emit()
