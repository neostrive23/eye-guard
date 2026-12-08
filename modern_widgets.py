"""Modern Qt widgets: readable cards, focused reminders and independent task forms."""
from datetime import datetime, timedelta
import math
import time

from PySide6.QtCore import Qt, QTimer, Signal, QRectF, QDate, QTime
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDateEdit, QDialog,
    QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSpinBox, QTimeEdit, QVBoxLayout, QWidget)

from reminders import KINDS, TZ, custom_reminder_text


def text(value, role=None):
    item = QLabel(value)
    item.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        item.setProperty('role', role)
    return item


def button(value, callback, primary=False):
    item = QPushButton(value)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.setProperty('primary', primary)
    item.clicked.connect(callback)
    return item


def card():
    item = QFrame()
    item.setObjectName('card')
    return item


def eye_icon(color='#18775d'):
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#e1f0e7'))
    painter.drawRoundedRect(QRectF(1, 1, 62, 62), 17, 17)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawEllipse(QRectF(11, 21, 42, 24))
    painter.drawEllipse(QRectF(25, 26, 14, 14))
    painter.end()
    return QIcon(pix)


def center_window(window):
    screen = QApplication.screenAt(window.parentWidget().frameGeometry().center()) if window.parentWidget() else None
    screen = screen or QApplication.primaryScreen()
    bounds = screen.availableGeometry()
    window.adjustSize()
    rect = window.frameGeometry()
    rect.moveCenter(bounds.center())
    window.move(rect.topLeft())


class RestRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(230, 230)
        self.clock, self.caption, self.fraction, self.color = '60:00', '距离下一次休息', 0, '#24866a'

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(16, 16, 198, 198)
        painter.setPen(QPen(QColor('#e8f0eb'), 9))
        painter.drawEllipse(box)
        painter.setPen(QPen(QColor(self.color), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(box, 90*16, -round(max(.002, self.fraction)*360*16))
        painter.setPen(QColor('#203d2e'))
        painter.setFont(QFont('Segoe UI', 32, QFont.Weight.DemiBold))
        painter.drawText(QRectF(20, 73, 190, 59), Qt.AlignmentFlag.AlignCenter, self.clock)
        painter.setPen(QColor('#75857b'))
        painter.setFont(QFont('Microsoft YaHei UI', 10))
        painter.drawText(QRectF(20, 137, 190, 30), Qt.AlignmentFlag.AlignCenter, self.caption)


class TaskEditor(QDialog):
    def __init__(self, owner, existing=None):
        super().__init__(owner)
        self.owner, self.existing, self.saved_task = owner, existing, None
        self.setWindowTitle('编辑提醒' if existing else '新建提醒')
        self.setMinimumWidth(600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(17)
        layout.addWidget(text(self.windowTitle(), 'title'))
        layout.addWidget(text('按北京时间提醒。填写的内容会单独突出显示。', 'subtitle'))
        form = QFormLayout()
        form.setVerticalSpacing(14)
        data = existing or {}
        now = datetime.now(TZ) + timedelta(minutes=5)
        self.title_field = QLineEdit(data.get('title', ''))
        self.title_field.setPlaceholderText('例如：今晚早点休息')
        self.title_field.setMaxLength(60)
        form.addRow('提醒名称', self.title_field)
        self.message_field = QPlainTextEdit(data.get('message', ''))
        self.message_field.setPlaceholderText('写下希望自己看到的话。填写后，不再叠加随机语句。')
        self.message_field.setMinimumHeight(125)
        form.addRow('提醒内容', self.message_field)
        self.kind_field = QComboBox()
        for key, name in KINDS.items():
            self.kind_field.addItem(name, key)
        self.kind_field.setCurrentIndex(list(KINDS).index(data.get('kind', 'daily')))
        form.addRow('重复方式', self.kind_field)
        self.date_field = QDateEdit()
        self.date_field.setCalendarPopup(True)
        self.date_field.setDisplayFormat('yyyy-MM-dd')
        self.date_field.setDate(QDate.fromString(data.get('date', now.date().isoformat()), 'yyyy-MM-dd'))
        self.date_label = text('指定日期')
        form.addRow(self.date_label, self.date_field)
        self.time_field = QTimeEdit()
        self.time_field.setDisplayFormat('HH:mm')
        self.time_field.setTime(QTime.fromString(data.get('time', now.strftime('%H:%M')), 'HH:mm'))
        self.time_label = text('提醒时刻')
        form.addRow(self.time_label, self.time_field)
        self.interval_field = QSpinBox()
        self.interval_field.setRange(1, 10080)
        self.interval_field.setValue(data.get('interval_minutes', 60))
        self.interval_field.setSuffix(' 分钟')
        self.interval_label = text('提醒间隔')
        form.addRow(self.interval_label, self.interval_field)
        self.enabled_field = QCheckBox('启用这条提醒')
        self.enabled_field.setChecked(data.get('enabled', True))
        form.addRow('', self.enabled_field)
        layout.addLayout(form)
        self.error_label = text('')
        self.error_label.setStyleSheet('color:#b14040')
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button('取消', self.reject))
        actions.addWidget(button('保存修改' if existing else '创建提醒', self.save_task, True))
        layout.addLayout(actions)
        self.kind_field.currentIndexChanged.connect(self.update_fields)
        self.update_fields()

    def update_fields(self):
        kind = self.kind_field.currentData()
        for item in (self.date_label, self.date_field):
            item.setVisible(kind == 'once')
        for item in (self.time_label, self.time_field):
            item.setVisible(kind != 'interval')
        for item in (self.interval_label, self.interval_field):
            item.setVisible(kind == 'interval')

    def save_task(self):
        fields = {'title': self.title_field.text(), 'message': self.message_field.toPlainText(),
                  'kind': self.kind_field.currentData(), 'enabled': self.enabled_field.isChecked(),
                  'date': self.date_field.date().toString('yyyy-MM-dd'),
                  'time': self.time_field.time().toString('HH:mm'), 'interval_minutes': self.interval_field.value()}
        try:
            self.saved_task = self.owner.reminders.upsert(fields, datetime.now(TZ), self.existing['id'] if self.existing else None)
            self.owner.log({'type': 'custom_reminder_saved', 'task_id': self.saved_task['id'], 'title': self.saved_task['title']})
        except (ValueError, OSError) as exc:
            self.error_label.setText(str(exc))
            return
        self.accept()


class ReminderPopup(QDialog):
    finished_with_reason = Signal(str)

    def __init__(self, owner, mode, delivery=None, preview=False, title='', message=''):
        super().__init__(owner)
        self.owner, self.mode, self.delivery, self.preview = owner, mode, delivery, preview
        self.started = time.monotonic()
        self.done = False
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle(title or '护眼助手 · 休息提醒')
        fullscreen = mode in ('far', 'warning')
        if fullscreen:
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
            self.setStyleSheet('QDialog {background:#12201b;} QLabel {color:#edf7f0; background:transparent;} QPushButton {color:#dcefe2; background:#233d31; border:1px solid #496252; border-radius:9px; padding:12px 24px;} QPushButton:hover {background:#345342;}')
        else:
            self.setFixedWidth(650)
            self.setMinimumHeight(380)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(44, 36, 44, 36)
        outer.addStretch()
        content = QWidget()
        content.setMaximumWidth(1050 if fullscreen else 570)
        body = QVBoxLayout(content)
        body.setSpacing(22)
        self.main_text = ''
        self.random_text_shown = False
        if mode == 'custom':
            body.addWidget(text(delivery['title'], 'subtitle'))
            self.main_text = custom_reminder_text(delivery, owner.reminders.phrase)
            self.random_text_shown = not bool(str(delivery.get('message') or '').strip())
            main = text(self.main_text)
            main.setStyleSheet('font-size:27px; font-weight:600; color:#1b4432;')
            main.setWordWrap(True)
            body.addWidget(main)
        else:
            heading = ('让眼睛休息一下' if mode == 'far' else f'该休息 {owner.settings.rest_minutes} 分钟了') if fullscreen else title
            h = text(heading)
            h.setStyleSheet('font-size:35px; font-weight:600;')
            h.setAlignment(Qt.AlignmentFlag.AlignCenter if fullscreen else Qt.AlignmentFlag.AlignLeft)
            body.addWidget(h)
            self.main_text = owner.reminders.phrase() if fullscreen else message
            self.random_text_shown = fullscreen
            main = text(self.main_text)
            main.setWordWrap(True)
            main.setStyleSheet('font-size:23px; color:#a9d8bc;' if fullscreen else 'font-size:20px;')
            main.setAlignment(Qt.AlignmentFlag.AlignCenter if fullscreen else Qt.AlignmentFlag.AlignLeft)
            body.addWidget(main)
        self.counter = text('')
        self.counter.setAlignment(Qt.AlignmentFlag.AlignCenter if fullscreen else Qt.AlignmentFlag.AlignLeft)
        self.counter.setStyleSheet('font-size:66px; font-weight:600;' if mode == 'far' else ('font-size:36px;' if fullscreen else 'font-size:12px; color:#7c8a80;'))
        body.addWidget(self.counter)
        if mode == 'far':
            hint = text('看向 6 米以外，放松对焦，完整眨眼。')
        elif mode == 'warning':
            hint = text('请先保存内容，然后离开屏幕活动一下。' if not preview else '这是预览，不会触发锁屏。')
        else:
            hint = None
        if hint:
            hint.setStyleSheet('font-size:17px; color:#a7c1af;')
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            body.addWidget(hint)
        action_row = QHBoxLayout()
        if fullscreen:
            action_row.addStretch()
        caption = '提前结束' if mode == 'far' else ('结束预览' if mode == 'warning' and preview else ('本次跳过 · 记入复盘' if mode == 'warning' else '知道了'))
        reason = 'early_dismiss' if mode == 'far' else ('preview_dismissed' if preview and mode == 'warning' else ('skipped' if mode == 'warning' else 'acknowledged'))
        action_row.addWidget(button(caption, lambda: self.finish(reason), not fullscreen))
        action_row.addStretch()
        body.addLayout(action_row)
        outer.addWidget(content, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch()
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start()
        self.update_countdown()

    def present(self):
        if self.mode in ('far', 'warning'):
            screen = self.owner.screen() or QApplication.primaryScreen()
            self.setGeometry(screen.geometry())
            self.showFullScreen()
        else:
            self.show()
            center_window(self)
        self.raise_()
        self.activateWindow()

    def update_countdown(self):
        if self.done:
            return
        elapsed = time.monotonic() - self.started
        if self.mode == 'far':
            left = max(0, math.ceil(20 - elapsed))
            self.counter.setText(f'{left} 秒')
            if left <= 0:
                self.finish('elapsed')
        elif self.mode == 'warning':
            plan = self.owner.engine.pending
            deadline = self.started + self.owner.settings.warning_seconds if self.preview else (plan['deadline'] if plan else self.started)
            left = max(0, math.ceil(deadline - time.monotonic()))
            self.counter.setText(f'{left} 秒后自动锁屏' if not self.preview else f'{left} 秒 · 预览')
            if self.preview and left <= 0:
                self.finish('preview_elapsed')
        else:
            self.counter.setText(f'{max(0, math.ceil(20-elapsed))} 秒后收起')
            if elapsed >= 20:
                self.finish('elapsed')

    def finish(self, reason):
        if self.done:
            return
        self.done = True
        self.timer.stop()
        self.hide()
        self.finished_with_reason.emit(reason)
        self.deleteLater()

    def reject(self):
        self.finish('preview_dismissed' if self.preview else ('skipped' if self.mode == 'warning' else ('early_dismiss' if self.mode == 'far' else 'dismissed')))

    def closeEvent(self, event):
        event.ignore()
        self.reject()
