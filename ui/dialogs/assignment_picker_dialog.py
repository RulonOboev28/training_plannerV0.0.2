"""Диалог множественного выбора (подгруппы / спортсmenы) с поиском."""
from __future__ import annotations

from typing import List, Sequence, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout,
)


class _LinkButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("assignment_pick")
        self.setFlat(True)


class AssignmentPickerDialog(QDialog):
    """items: (id, label); selected_ids — начальное выделение."""

    def __init__(self, title: str, items: Sequence[Tuple[str, str]],
                 selected_ids: Sequence[str], search_hint: str = "Поиск…",
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._items = list(items)
        self._selected = set(selected_ids)
        self.setMinimumWidth(360)
        self.setMinimumHeight(420)

        root = QVBoxLayout(self)
        root.addWidget(QLabel("Отметьте один или несколько пунктов:"))
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(search_hint)
        self.search.textChanged.connect(self._apply_filter)
        btn_all = _LinkButton("Все")
        btn_none = _LinkButton("Снять")
        btn_all.clicked.connect(self._select_all_visible)
        btn_none.clicked.connect(self._select_none_visible)
        row.addWidget(self.search, 1)
        row.addWidget(btn_all)
        row.addWidget(btn_none)
        root.addLayout(row)

        self.list = QListWidget()
        self.list.setObjectName("assignment_picker_list")
        root.addWidget(self.list, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._populate()

    def selected_ids(self) -> List[str]:
        return sorted(self._selected)

    def _populate(self) -> None:
        self.list.clear()
        filter_text = self.search.text().strip().lower()
        for item_id, label in self._items:
            if filter_text and filter_text not in label.lower():
                continue
            row = QListWidgetItem(label)
            row.setData(Qt.ItemDataRole.UserRole, item_id)
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(
                Qt.CheckState.Checked if item_id in self._selected else Qt.CheckState.Unchecked)
            self.list.addItem(row)

    def _apply_filter(self, _text: str) -> None:
        self._sync_checks_from_list()
        self._populate()

    def _sync_checks_from_list(self) -> None:
        for i in range(self.list.count()):
            row = self.list.item(i)
            item_id = row.data(Qt.ItemDataRole.UserRole)
            if row.checkState() == Qt.CheckState.Checked:
                self._selected.add(item_id)
            else:
                self._selected.discard(item_id)

    def _select_all_visible(self) -> None:
        for i in range(self.list.count()):
            row = self.list.item(i)
            row.setCheckState(Qt.CheckState.Checked)
            self._selected.add(row.data(Qt.ItemDataRole.UserRole))

    def _select_none_visible(self) -> None:
        for i in range(self.list.count()):
            row = self.list.item(i)
            row.setCheckState(Qt.CheckState.Unchecked)
            self._selected.discard(row.data(Qt.ItemDataRole.UserRole))

    def accept(self) -> None:
        self._sync_checks_from_list()
        super().accept()
