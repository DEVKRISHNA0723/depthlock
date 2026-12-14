from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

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
    try:
        return path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    except OSError:
        return False


def scan_folders(
    folders: list[Path],
    extra_files: list[Path],
    recursive: bool = False,
    sort_by: str = "name",
) -> list[dict[str, Any]]:
    seen: set[Path] = set()
    items: list[dict[str, Any]] = []

    def _add(p: Path, is_extra: bool) -> None:
        try:
            resolved = p.resolve()
        except OSError:
            return
        if resolved in seen or not is_supported_image(resolved):
            return
        seen.add(resolved)
        try:
            mtime = resolved.stat().st_mtime
        except OSError:
            mtime = 0.0
        items.append(
            {
                "name": resolved.name,
                "path": str(resolved),
                "fileUrl": QUrl.fromLocalFile(str(resolved)).toString(),
                "folder": str(resolved.parent),
                "mtime": mtime,
                "isExtra": is_extra,
            }
        )

    for folder in folders:
        try:
            if not folder.is_dir():
                continue
            iterator = folder.rglob("*") if recursive else folder.iterdir()
            for entry in sorted(iterator, key=lambda p: str(p).lower()):
                _add(entry, False)
        except OSError:
            continue

    for extra in extra_files:
        _add(extra, True)

    if sort_by == "date":
        items.sort(key=lambda item: (-float(item["mtime"]), str(item["name"]).lower()))
    elif recursive:
        items.sort(key=lambda item: str(item["name"]).lower())

    return items


class GalleryModel(QAbstractListModel):
    NameRole = Qt.ItemDataRole.UserRole + 1
    PathRole = Qt.ItemDataRole.UserRole + 2
    FileUrlRole = Qt.ItemDataRole.UserRole + 3
    FolderRole = Qt.ItemDataRole.UserRole + 4
    MtimeRole = Qt.ItemDataRole.UserRole + 5
    IsExtraRole = Qt.ItemDataRole.UserRole + 6

    scanningChanged = pyqtSignal()
    foldersChanged = pyqtSignal()
    countChanged = pyqtSignal()
    totalCountChanged = pyqtSignal()
    filterChanged = pyqtSignal()
    _scanCompleted = pyqtSignal(int, list)

    def __init__(
        self,
        default_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._all_items: list[dict[str, Any]] = []
        self._items: list[dict[str, Any]] = []
        self._scanning = False
        self._scan_token = 0
        default_folder = (default_dir or (Path.home() / "Pictures" / "Wallpapers")).expanduser()
        self._folders: list[Path] = [default_folder]
        self._extra_files: list[Path] = []
        self._sort_by = "name"
        self._recursive = False
        self._search_query = ""
        self._scanCompleted.connect(self._apply_scan_results)

    def roleNames(self) -> dict[int, bytes]:
        return {
            self.NameRole: b"name",
            self.PathRole: b"filePath",
            self.FileUrlRole: b"fileUrl",
            self.FolderRole: b"folder",
            self.MtimeRole: b"mtime",
            self.IsExtraRole: b"isExtra",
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
        if role == self.MtimeRole:
            return item["mtime"]
        if role == self.IsExtraRole:
            return item["isExtra"]
        return None

    @pyqtProperty(bool, notify=scanningChanged)
    def scanning(self) -> bool:
        return self._scanning

    @pyqtProperty(int, notify=countChanged)
    def count(self) -> int:
        return len(self._items)

    @pyqtProperty(int, notify=totalCountChanged)
    def totalCount(self) -> int:
        return len(self._all_items)

    @pyqtProperty("QStringList", notify=foldersChanged)
    def folders(self) -> list[str]:
        return [str(f) for f in self._folders]

    @pyqtProperty("QStringList", notify=foldersChanged)
    def extraFiles(self) -> list[str]:
        return [str(f) for f in self._extra_files]

    @pyqtProperty(str, notify=filterChanged)
    def sortBy(self) -> str:
        return self._sort_by

    @sortBy.setter
    def sortBy(self, value: str) -> None:
        if value in ("name", "date") and self._sort_by != value:
            self._sort_by = value
            self.filterChanged.emit()
            self.rescan()

    @pyqtProperty(bool, notify=filterChanged)
    def recursive(self) -> bool:
        return self._recursive

    @recursive.setter
    def recursive(self, value: bool) -> None:
        bval = bool(value)
        if self._recursive != bval:
            self._recursive = bval
            self.filterChanged.emit()
            self.rescan()

    @pyqtProperty(str, notify=filterChanged)
    def searchQuery(self) -> str:
        return self._search_query

    @searchQuery.setter
    def searchQuery(self, value: str) -> None:
        cleaned = str(value)
        if self._search_query != cleaned:
            self._search_query = cleaned
            self.filterChanged.emit()
            self._refilter()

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
            self.foldersChanged.emit()
        self.rescan()
        return str(resolved)

    @pyqtSlot(str, result=bool)
    def removeImageFile(self, file_path: str) -> bool:
        target = Path(file_path).expanduser().resolve()
        new_extras = [f for f in self._extra_files if f.resolve() != target]
        if len(new_extras) == len(self._extra_files):
            return False
        self._extra_files = new_extras
        self.foldersChanged.emit()
        self.rescan()
        return True

    @pyqtSlot()
    def rescan(self) -> None:
        self._scan_token += 1
        token = self._scan_token
        folders_copy = list(self._folders)
        extras_copy = list(self._extra_files)
        recursive = self._recursive
        sort_by = self._sort_by
        if not self._scanning:
            self._scanning = True
            self.scanningChanged.emit()

        def _worker() -> None:
            items = scan_folders(folders_copy, extras_copy, recursive=recursive, sort_by=sort_by)
            self._scanCompleted.emit(token, items)

        threading.Thread(target=_worker, daemon=True).start()

    def _filtered_items(self) -> list[dict[str, Any]]:
        query = self._search_query.strip().lower()
        if not query:
            return list(self._all_items)
        return [item for item in self._all_items if query in str(item["name"]).lower()]

    def _refilter(self) -> None:
        self.beginResetModel()
        self._items = self._filtered_items()
        self.endResetModel()
        self.countChanged.emit()

    @pyqtSlot(int, list)
    def _apply_scan_results(self, token: int, items: list[dict[str, Any]]) -> None:
        if token != self._scan_token:
            return
        self._all_items = items
        self.totalCountChanged.emit()
        self._refilter()
        if self._scanning:
            self._scanning = False
            self.scanningChanged.emit()
