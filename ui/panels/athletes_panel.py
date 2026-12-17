"""Левая панель: спортсmenы и подгруппы (как коллекции в библиотеке)."""
from __future__ import annotations

from typing import Dict, List, Optional, TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QDrag, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from core.models import ATHLETE_GENDER_LABELS

if TYPE_CHECKING:
    from ui.canvas.viewport import CanvasView

ROLE_KIND = Qt.ItemDataRole.UserRole
ROLE_ID = Qt.ItemDataRole.UserRole + 1
KIND_GROUP = "group"
KIND_ATHLETE = "athlete"
KIND_ROSTER = "roster_head"

MIME_ATHLETE = "application/x-training-athlete-id"


class _AthleteTree(QTreeWidget):
    def __init__(self, panel: "AthletesPanel"):
        super().__init__()
        self._panel = panel
        self.setHeaderHidden(True)
        self.setIndentation(16)
        self.setAnimated(True)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    def _context_menu(self, pos) -> None:
        from PyQt6.QtWidgets import QMenu

        item = self.itemAt(pos)
        menu = QMenu(self)
        if item is None:
            return
        kind = item.data(0, ROLE_KIND)
        if kind == KIND_GROUP:
            menu.addAction("Добавить спортсmena в подгруппу…",
                           lambda: self._panel._pick_athlete_for_group(
                               item.data(0, ROLE_ID)))
        elif kind == KIND_ATHLETE:
            parent = item.parent()
            if parent and parent.data(0, ROLE_KIND) == KIND_GROUP:
                gid = parent.data(0, ROLE_ID)
                aid = item.data(0, ROLE_ID)
                menu.addAction(
                    "Убрать из этой подгруппы",
                    lambda: self._panel._remove_from_group(aid, gid),
                )
        if menu.actions():
            menu.exec(self.viewport().mapToGlobal(pos))

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if item is None or item.data(0, ROLE_KIND) != KIND_ATHLETE:
            return
        athlete_id = item.data(0, ROLE_ID)
        if not athlete_id:
            return
        from PyQt6.QtCore import QMimeData

        mime = QMimeData()
        mime.setData(MIME_ATHLETE, athlete_id.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(MIME_ATHLETE):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if not event.mimeData().hasFormat(MIME_ATHLETE):
            return
        if self._group_item_at(event.position().toPoint()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasFormat(MIME_ATHLETE):
            return
        group_item = self._group_item_at(event.position().toPoint())
        if group_item is None:
            return
        athlete_id = bytes(event.mimeData().data(MIME_ATHLETE)).decode("utf-8")
        group_id = group_item.data(0, ROLE_ID)
        self._panel._add_to_group(athlete_id, group_id)
        event.acceptProposedAction()

    def _group_item_at(self, pos) -> Optional[QTreeWidgetItem]:
        item = self.itemAt(pos)
        while item is not None:
            if item.data(0, ROLE_KIND) == KIND_GROUP:
                return item
            item = item.parent()
        return None


class _PickAthleteDialog(QDialog):
    def __init__(self, panel: "AthletesPanel", group_id: str, parent=None):
        super().__init__(parent)
        self._panel = panel
        self._group_id = group_id
        self.selected_id: Optional[str] = None
        self.setWindowTitle("Добавить в подгруппу")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Поиск по имени или логину:"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Ярик, yarik…")
        lay.addWidget(self.search)
        self.combo = QComboBox()
        self.combo.setEditable(False)
        lay.addWidget(self.combo)
        self.search.textChanged.connect(self._refill)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._refill("")
        self.search.setFocus()

    def _refill(self, text: str) -> None:
        plan = self._panel._plan()
        self.combo.clear()
        if plan is None:
            return
        for athlete in plan.find_athletes_by_query(text):
            label = athlete.display_name or athlete.login
            if athlete.login and label != athlete.login:
                label = f"{label} ({athlete.login})"
            self.combo.addItem(label, athlete.id)
        if self.combo.count():
            self.combo.setCurrentIndex(0)

    def _accept(self) -> None:
        if self.combo.count() == 0:
            QMessageBox.information(self, "Подгруппа", "Нет подходящих спортсmenов.")
            return
        self.selected_id = self.combo.currentData()
        self.accept()


class AthletesPanel(QFrame):
    roster_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("library_panel")
        self._canvas: Optional[CanvasView] = None
        self._loading = False
        self._selection_kind: Optional[str] = None
        self._selection_id: Optional[str] = None
        self._group_checks: Dict[str, QCheckBox] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        title = QLabel("Группа / Спортсmenы")
        title.setObjectName("panel_title")
        root.addWidget(title)

        hint = QLabel(
            "Создайте подгруппы под себя. Один спортсmen может быть в нескольких: "
            "перетащите его на подгруппу или добавьте через кнопку / ПКМ по подгруппе."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.tree = _AthleteTree(self)
        self.tree.currentItemChanged.connect(self._on_tree_selection)
        root.addWidget(self.tree, 1)

        row = QHBoxLayout()
        self.btn_new_group = QPushButton("＋ Подгруппа")
        self.btn_new_group.clicked.connect(self._create_group)
        self.btn_add = QPushButton("＋ Спортсmen")
        self.btn_add.setObjectName("accent")
        self.btn_remove = QPushButton("Удалить")
        self.btn_add.clicked.connect(self._add_athlete)
        self.btn_remove.clicked.connect(self._remove_selection)
        row.addWidget(self.btn_new_group)
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_remove)
        root.addLayout(row)

        self.stack = QWidget()
        stack_lay = QVBoxLayout(self.stack)
        stack_lay.setContentsMargins(0, 0, 0, 0)

        self.group_form = QWidget()
        gf = QVBoxLayout(self.group_form)
        gf.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        self.group_title = QLineEdit()
        self.group_title.setPlaceholderText("Название подгруппы")
        self.group_title.editingFinished.connect(self._apply_group_title)
        form.addRow("Подгруппа", self.group_title)
        gf.addLayout(form)
        self.btn_add_to_group = QPushButton("Добавить спортсmena в подгруппу…")
        self.btn_add_to_group.clicked.connect(self._add_to_group_from_form)
        gf.addWidget(self.btn_add_to_group)

        self.athlete_form = QWidget()
        af = QFormLayout(self.athlete_form)
        self.name_edit = QLineEdit()
        self.login_edit = QLineEdit()
        self.gender_combo = QComboBox()
        for key, label in ATHLETE_GENDER_LABELS.items():
            self.gender_combo.addItem(label, key)
        af.addRow("Имя", self.name_edit)
        af.addRow("Логин", self.login_edit)
        af.addRow("Пол", self.gender_combo)

        self.groups_host = QWidget()
        self.groups_lay = QVBoxLayout(self.groups_host)
        self.groups_lay.setContentsMargins(0, 0, 0, 0)
        self.groups_lay.setSpacing(4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMaximumHeight(120)
        scroll.setWidget(self.groups_host)
        af.addRow("Подгруппы", scroll)

        self.name_edit.editingFinished.connect(self._apply_athlete_edits)
        self.login_edit.editingFinished.connect(self._apply_athlete_edits)
        self.gender_combo.currentIndexChanged.connect(self._apply_athlete_edits)

        stack_lay.addWidget(self.group_form)
        stack_lay.addWidget(self.athlete_form)
        root.addWidget(self.stack)

        self.placeholder = QLabel("Выберите подгруппу или спортсmena")
        self.placeholder.setObjectName("hint")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.placeholder)

        self._show_form(None)

    def bind_canvas(self, canvas: CanvasView) -> None:
        self._canvas = canvas

    def reload(self) -> None:
        self._loading = True
        try:
            self.tree.clear()
            plan = self._plan()
            if plan is None:
                self._show_form(None)
                return

            if plan.athletes:
                roster = QTreeWidgetItem(["Все спортсmenы"])
                roster.setData(0, ROLE_KIND, KIND_ROSTER)
                roster.setData(0, ROLE_ID, "")
                roster.setFont(0, QFont("Segoe UI", 11, QFont.Weight.DemiBold))
                roster.setExpanded(True)
                roster.setToolTip(0, "Перетащите спортсmena на подгруппу ниже")
                for athlete in plan.athletes:
                    child = self._athlete_item(athlete)
                    roster.addChild(child)
                self.tree.addTopLevelItem(roster)

            for group in plan.athlete_groups:
                head = QTreeWidgetItem([group.title])
                head.setData(0, ROLE_KIND, KIND_GROUP)
                head.setData(0, ROLE_ID, group.id)
                head.setFont(0, QFont("Segoe UI", 11, QFont.Weight.Bold))
                head.setExpanded(True)
                head.setToolTip(0, "Перетащите сюда спортсmena или ПКМ → добавить")
                head.setFlags(
                    head.flags()
                    | Qt.ItemFlag.ItemIsDropEnabled
                    | Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable)
                members = [a for a in plan.athletes if group.id in a.group_ids]
                if not members:
                    ph = QTreeWidgetItem(["— перетащите спортсmena сюда —"])
                    ph.setFlags(Qt.ItemFlag.NoItemFlags)
                    head.addChild(ph)
                for athlete in members:
                    head.addChild(self._athlete_item(athlete))
                self.tree.addTopLevelItem(head)

            if not plan.athlete_groups and not plan.athletes:
                ph = QTreeWidgetItem(["Создайте подгруппу или спортсmena"])
                ph.setFlags(Qt.ItemFlag.NoItemFlags)
                self.tree.addTopLevelItem(ph)
        finally:
            self._loading = False
        self._show_form(None)

    @staticmethod
    def _athlete_item(athlete) -> QTreeWidgetItem:
        label = athlete.display_name or athlete.login
        if athlete.gender:
            gender = ATHLETE_GENDER_LABELS.get(athlete.gender, "")
            if gender:
                label = f"{label} · {gender}"
        item = QTreeWidgetItem([label])
        item.setData(0, ROLE_KIND, KIND_ATHLETE)
        item.setData(0, ROLE_ID, athlete.id)
        item.setToolTip(0, f"Логин: {athlete.login}")
        item.setFlags(
            item.flags()
            | Qt.ItemFlag.ItemIsDragEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsEnabled)
        return item

    def apply_filter(self, text: str) -> None:
        text = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            head = self.tree.topLevelItem(i)
            kind = head.data(0, ROLE_KIND)
            if kind not in (KIND_GROUP, KIND_ROSTER):
                head.setHidden(bool(text))
                continue
            any_visible = text in head.text(0).lower()
            for j in range(head.childCount()):
                child = head.child(j)
                if not child.flags() & Qt.ItemFlag.ItemIsSelectable:
                    continue
                vis = text in child.text(0).lower() or text in child.toolTip(0).lower()
                child.setHidden(not vis and bool(text))
                any_visible = any_visible or vis
            head.setHidden(not any_visible and bool(text))

    def _plan(self):
        return self._canvas.plan if self._canvas else None

    def _show_form(self, kind: Optional[str]) -> None:
        self.group_form.setVisible(kind == KIND_GROUP)
        self.athlete_form.setVisible(kind == KIND_ATHLETE)
        self.placeholder.setVisible(kind is None)
        self.stack.setVisible(kind is not None)

    def _on_tree_selection(self, current: Optional[QTreeWidgetItem], _prev) -> None:
        if self._loading or current is None:
            return
        kind = current.data(0, ROLE_KIND)
        obj_id = current.data(0, ROLE_ID)
        self._selection_kind = kind
        self._selection_id = obj_id
        plan = self._plan()
        if plan is None:
            return

        if kind == KIND_GROUP:
            group = plan.athlete_group_by_id(obj_id)
            if group is None:
                return
            self._loading = True
            self.group_title.setText(group.title)
            self._loading = False
            self._show_form(KIND_GROUP)
            return

        if kind == KIND_ATHLETE:
            athlete = plan.athlete_by_id(obj_id)
            if athlete is None:
                return
            self._loading = True
            self.name_edit.setText(athlete.display_name)
            self.login_edit.setText(athlete.login)
            idx = self.gender_combo.findData(athlete.gender)
            self.gender_combo.setCurrentIndex(max(0, idx))
            self._rebuild_group_checks(plan, athlete.group_ids)
            self._loading = False
            self._show_form(KIND_ATHLETE)
            return

        self._show_form(None)

    def _rebuild_group_checks(self, plan, selected_ids: List[str]) -> None:
        while self.groups_lay.count():
            item = self.groups_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._group_checks.clear()
        if not plan.athlete_groups:
            lbl = QLabel("Создайте подгруппу выше")
            lbl.setObjectName("hint")
            self.groups_lay.addWidget(lbl)
            return
        for group in plan.athlete_groups:
            cb = QCheckBox(group.title)
            cb.setChecked(group.id in selected_ids)
            cb.toggled.connect(self._apply_athlete_edits)
            self.groups_lay.addWidget(cb)
            self._group_checks[group.id] = cb

    def _add_to_group(self, athlete_id: str, group_id: str) -> None:
        plan = self._plan()
        if plan is None:
            return
        if not plan.add_athlete_to_group(athlete_id, group_id):
            return
        self.reload()
        self.roster_changed.emit()

    def _remove_from_group(self, athlete_id: str, group_id: str) -> None:
        plan = self._plan()
        if plan is None:
            return
        plan.remove_athlete_from_group(athlete_id, group_id)
        self.reload()
        self.roster_changed.emit()

    def _pick_athlete_for_group(self, group_id: str) -> None:
        dlg = _PickAthleteDialog(self, group_id, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.selected_id:
            return
        self._add_to_group(dlg.selected_id, group_id)

    def _add_to_group_from_form(self) -> None:
        if self._selection_kind != KIND_GROUP or not self._selection_id:
            return
        self._pick_athlete_for_group(self._selection_id)

    def _create_group(self) -> None:
        plan = self._plan()
        if plan is None:
            return
        name, ok = QInputDialog.getText(self, "Новая подгруппа", "Название:")
        if not ok or not name.strip():
            return
        group = plan.add_athlete_group(name.strip())
        self.reload()
        self._select_group(group.id)
        self.roster_changed.emit()

    def _select_group(self, group_id: str) -> None:
        for i in range(self.tree.topLevelItemCount()):
            head = self.tree.topLevelItem(i)
            if head.data(0, ROLE_ID) == group_id:
                self.tree.setCurrentItem(head)
                return

    def _selected_group_id_for_add(self) -> Optional[str]:
        if self._selection_kind == KIND_GROUP and self._selection_id:
            return self._selection_id
        return None

    def _add_athlete(self) -> None:
        plan = self._plan()
        if plan is None:
            return
        n = len(plan.athletes) + 1
        gid = self._selected_group_id_for_add()
        group_ids = [gid] if gid else None
        athlete = plan.add_athlete(f"Спортсmen {n}", f"athlete{n}", group_ids=group_ids)
        if athlete is None:
            QMessageBox.warning(self, "Группа", "Не удалось добавить спортсmena.")
            return
        self.reload()
        self._select_athlete(athlete.id)
        self.name_edit.setFocus()
        self.name_edit.selectAll()
        self.roster_changed.emit()

    def _select_athlete(self, athlete_id: str) -> None:
        for i in range(self.tree.topLevelItemCount()):
            head = self.tree.topLevelItem(i)
            for j in range(head.childCount()):
                child = head.child(j)
                if child.data(0, ROLE_ID) == athlete_id:
                    self.tree.setCurrentItem(child)
                    return

    def _remove_selection(self) -> None:
        if self._selection_kind == KIND_GROUP and self._selection_id:
            self._remove_group(self._selection_id)
        elif self._selection_kind == KIND_ATHLETE and self._selection_id:
            self._remove_athlete(self._selection_id)

    def _remove_group(self, group_id: str) -> None:
        plan = self._plan()
        if plan is None:
            return
        group = plan.athlete_group_by_id(group_id)
        if group is None:
            return
        if QMessageBox.question(
                self, "Удалить подгруппу",
                f"Удалить «{group.title}»?\n"
                "Спортсmenы останутся в плане; назначения упражнений по этой "
                "подгруппе будут сняты.",
        ) != QMessageBox.StandardButton.Yes:
            return
        plan.remove_athlete_group(group_id)
        self._selection_kind = None
        self.reload()
        self.roster_changed.emit()

    def _remove_athlete(self, athlete_id: str) -> None:
        plan = self._plan()
        if plan is None:
            return
        athlete = plan.athlete_by_id(athlete_id)
        if athlete is None:
            return
        name = athlete.display_name or athlete.login
        if QMessageBox.question(
                self, "Удалить спортсmena",
                f"Удалить «{name}»?\n"
                "Персональные назначения упражнений для него будут сняты.",
        ) != QMessageBox.StandardButton.Yes:
            return
        plan.remove_athlete(athlete_id)
        self._selection_kind = None
        self.reload()
        self.roster_changed.emit()

    def _apply_group_title(self) -> None:
        if self._loading or self._selection_kind != KIND_GROUP:
            return
        plan = self._plan()
        if plan is None or not self._selection_id:
            return
        title = self.group_title.text().strip()
        if not title:
            return
        plan.rename_athlete_group(self._selection_id, title)
        self.reload()
        self._select_group(self._selection_id)
        self.roster_changed.emit()

    def _apply_athlete_edits(self) -> None:
        if self._loading or self._selection_kind != KIND_ATHLETE:
            return
        plan = self._plan()
        if plan is None or not self._selection_id:
            return
        group_ids = [gid for gid, cb in self._group_checks.items() if cb.isChecked()]
        gender = self.gender_combo.currentData()
        if not plan.update_athlete(
                self._selection_id,
                self.name_edit.text(),
                self.login_edit.text(),
                gender=gender,
                group_ids=group_ids,
        ):
            QMessageBox.warning(
                self, "Группа",
                "Не удалось сохранить: логин пустой или уже занят.",
            )
            athlete = plan.athlete_by_id(self._selection_id)
            if athlete:
                self._loading = True
                self.name_edit.setText(athlete.display_name)
                self.login_edit.setText(athlete.login)
                self._loading = False
            return
        self.reload()
        self._select_athlete(self._selection_id)
        self.roster_changed.emit()
