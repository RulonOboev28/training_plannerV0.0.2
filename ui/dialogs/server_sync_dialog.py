"""Настройки подключения к серверу и вход тренера."""
from __future__ import annotations

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from core.cloud_sync import CloudSyncError, coach_login, normalize_server_url

ORG = "TrainingPlanner"
APP = "Desktop"


def load_sync_settings() -> QSettings:
    return QSettings(ORG, APP)


class ServerSyncDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Синхронизация с сервером")
        self.setMinimumWidth(420)

        self._settings = load_sync_settings()

        self.url_edit = QLineEdit(self._settings.value("server_url", "http://127.0.0.1:8000", str))
        self.login_edit = QLineEdit(self._settings.value("coach_login", "", str))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit = QLineEdit(self._settings.value("coach_token", "", str))
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.auto_check = QCheckBox("Автоматически подтягивать состав группы")
        self.auto_check.setChecked(self._settings.value("auto_roster_sync", True, bool))

        login_btn = QPushButton("Войти на сервер")
        login_btn.clicked.connect(self._do_login)

        form = QFormLayout()
        form.addRow("Адрес сервера", self.url_edit)
        form.addRow("Логин тренера", self.login_edit)
        form.addRow("Пароль", self.password_edit)
        row = QHBoxLayout()
        row.addWidget(login_btn)
        form.addRow("", row)
        form.addRow("Токен (JWT)", self.token_edit)

        hint = QLabel(
            "Токен сохраняется локально. Состав синхронизируется по версии roster_version с сайта."
        )
        hint.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.auto_check)
        layout.addWidget(hint)
        layout.addWidget(buttons)

    def _do_login(self) -> None:
        try:
            token = coach_login(
                self.url_edit.text(),
                self.login_edit.text(),
                self.password_edit.text(),
            )
        except CloudSyncError as exc:
            QMessageBox.warning(self, "Вход", str(exc))
            return
        self.token_edit.setText(token)
        QMessageBox.information(self, "Вход", "Токен получен — нажмите «Сохранить».")

    def _save(self) -> None:
        self._settings.setValue("server_url", normalize_server_url(self.url_edit.text()))
        self._settings.setValue("coach_login", self.login_edit.text().strip())
        self._settings.setValue("coach_token", self.token_edit.text().strip())
        self._settings.setValue("auto_roster_sync", self.auto_check.isChecked())
        self.accept()
