"""Qt desktop frontend; retains the existing engine, schedules and audit formats."""
import argparse
from datetime import datetime
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid
import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog,
    QHBoxLayout, QHeaderView, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
    QSpinBox, QStackedWidget, QSystemTrayIcon, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QFrame)

from engine import Engine, Settings
from windows_platform import Windows
from common import APP_HOME, DATA_DIR, TITLE, timestamp, atomic_json, load_settings
from reminders import ReminderStore, PHRASES, KINDS, TZ
from report import generate, read_events, summarize
from modern_style import STYLE
from modern_widgets import RestRing, TaskEditor, ReminderPopup, button, card, center_window, eye_icon, text

DATA = DATA_DIR


class EyeGuard(QMainWindow):
    def __init__(self, dry_run=False, store_path=None):
        super().__init__()
        DATA.mkdir(parents=True, exist_ok=True)
        self.dry_run, self.running, self.quitting = dry_run, True, False
        self.windows = Windows()
        self.settings = load_settings()
        state = {}
        if not dry_run and (DATA/'state.json').exists():
            state = json.loads((DATA/'state.json').read_text(encoding='utf-8'))
        self.engine = Engine(self.settings, min(float(state.get('cycle', 0)), self.settings.lock_minutes*60-60))
        self.log_path = DATA / ('qt-test-events.jsonl' if dry_run else 'events.jsonl')
        self.reminders = ReminderStore(store_path or (DATA/'qt-test-reminders.json' if dry_run else APP_HOME/'reminder_config.json'))
        days, plans = summarize(read_events(self.log_path))
        for plan in plans.values():
            if plan['outcome'] == 'pending':
                self.log({'type': 'break_finished', 'id': plan['id'], 'outcome': 'restart', 'rest_seconds': 0})
        self.day = timestamp()[:10]
        self.today = days.get(self.day, {}).get('seconds', 0)
        self.stats = days.get(self.day, {})
        self.buffer = self.pause_buffer = 0
        self.usage_at = timestamp()
        self.last = self.last_flush = time.monotonic()
        self.observation = '正在读取设备活动'
        self.popup = None
        self.tray = None
        self.setWindowTitle(TITLE)
        self.setWindowIcon(eye_icon())
        self.resize(1100, 800)
        self.setMinimumSize(1020, 750)
        self.build_ui()
        if not dry_run:
            self.build_tray()
        self.monitor_timer = QTimer(self)
        self.monitor_timer.setInterval(1000)
        self.monitor_timer.timeout.connect(self.tick)
        self.monitor_timer.start()
        self.table_timer = QTimer(self)
        self.table_timer.setInterval(5000)
        self.table_timer.timeout.connect(self.refresh_tasks)
        self.table_timer.start()
        self.log({'type': 'started', 'settings': self.settings.__dict__, 'dry_run': dry_run, 'ui': 'qt-fluent-light'})
        self.refresh_tasks()
        self.update_ui()

    def build_ui(self):
        shell = QWidget()
        shell.setObjectName('shell')
        self.setCentralWidget(shell)
        root = QHBoxLayout(shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        side = QFrame()
        side.setObjectName('sidebar')
        side.setFixedWidth(205)
        nav = QVBoxLayout(side)
        nav.setContentsMargins(18, 28, 18, 22)
        nav.setSpacing(9)
        brand = text('护眼助手', 'section')
        brand.setStyleSheet('font-size:23px; font-weight:600; color:#1b5d43; padding:5px 12px;')
        nav.addWidget(brand)
        subtitle = text('把休息放回日常', 'subtitle')
        subtitle.setContentsMargins(12, 0, 0, 22)
        nav.addWidget(subtitle)
        self.nav_buttons = []
        for index, name in enumerate(('今日概览', '定时提醒', '提醒语句')):
            item = button(name, lambda checked=False, i=index: self.navigate(i))
            item.setProperty('nav', True)
            item.setCheckable(True)
            nav.addWidget(item)
            self.nav_buttons.append(item)
        report = button('执行复盘  ↗', self.open_report)
        report.setProperty('nav', True)
        nav.addWidget(report)
        nav.addStretch()
        self.side_status = text('● 正在监测', 'subtitle')
        self.side_status.setContentsMargins(12, 0, 0, 5)
        nav.addWidget(self.side_status)
        note = text('记录仅保存在本机', 'subtitle')
        note.setContentsMargins(12, 0, 0, 15)
        nav.addWidget(note)
        nav.addWidget(button('关于与许可证', self.show_about))
        nav.addWidget(button('收起到托盘', self.minimize_to_tray))
        root.addWidget(side)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        self.build_overview()
        self.build_tasks_page()
        self.build_phrases_page()
        self.navigate(0)

    def page(self, title, subtitle):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(19)
        header = QHBoxLayout()
        copy = QVBoxLayout()
        copy.setSpacing(8)
        copy.addWidget(text(title, 'title'))
        copy.addWidget(text(subtitle, 'subtitle'))
        header.addLayout(copy)
        header.addStretch()
        layout.addLayout(header)
        self.pages.addWidget(page)
        return layout, header

    def build_overview(self):
        layout, header = self.page('今天，也照顾好自己。', '留一点时间给身体，留一点目光给远方。')
        self.status_badge = text('监测中', 'badge')
        header.addWidget(self.status_badge)
        hero = card()
        row = QHBoxLayout(hero)
        row.setContentsMargins(24, 20, 30, 20)
        row.setSpacing(32)
        self.ring = RestRing()
        row.addWidget(self.ring)
        summary = QVBoxLayout()
        summary.setSpacing(11)
        summary.addWidget(text('今日活跃用屏', 'subtitle'))
        self.total_label = text('00 小时 00 分', 'metric')
        summary.addWidget(self.total_label)
        self.status_label = text('正在读取设备活动', 'subtitle')
        self.status_label.setWordWrap(True)
        summary.addWidget(self.status_label)
        summary.addSpacing(12)
        self.rate_label = text('休息执行率 —', 'section')
        summary.addWidget(self.rate_label)
        self.plan_label = text('达标 0 次 / 触发 0 次', 'subtitle')
        summary.addWidget(self.plan_label)
        row.addLayout(summary, 1)
        layout.addWidget(hero)
        setting_header = QHBoxLayout()
        setting_header.addWidget(text('你的用眼节奏', 'section'))
        setting_header.addStretch()
        self.save_note = text('', 'subtitle')
        setting_header.addWidget(self.save_note)
        layout.addLayout(setting_header)
        grid = QHBoxLayout()
        grid.setSpacing(12)
        self.settings_inputs = {}
        for key, name, unit, low, high in [
            ('reminder_minutes', '远眺间隔', '分钟', 1, 120), ('lock_minutes', '用屏上限', '分钟', 5, 240),
            ('rest_minutes', '休息时长', '分钟', 1, 60), ('warning_seconds', '锁屏预告', '秒', 10, 120)]:
            box = card()
            inner = QVBoxLayout(box)
            inner.setContentsMargins(16, 15, 16, 15)
            inner.addWidget(text(name, 'subtitle'))
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setValue(getattr(self.settings, key))
            spin.setSuffix(' ' + unit)
            spin.setMinimumWidth(115)
            inner.addWidget(spin)
            self.settings_inputs[key] = spin
            grid.addWidget(box, 1)
        layout.addLayout(grid)
        mode = card()
        mode_row = QHBoxLayout(mode)
        mode_row.setContentsMargins(18, 14, 18, 14)
        self.reading_checkbox = QCheckBox('阅读 / 视频模式')
        self.reading_checkbox.toggled.connect(self.toggle_reading)
        mode_row.addWidget(self.reading_checkbox)
        mode_row.addWidget(text('无键鼠操作时也累计用屏', 'subtitle'))
        mode_row.addStretch()
        mode_row.addWidget(button('保存节奏', self.save_settings, True))
        layout.addWidget(mode)
        actions = QHBoxLayout()
        self.pause_button = button('暂停 15 分钟', self.toggle_pause)
        actions.addWidget(self.pause_button)
        actions.addWidget(button('预览远眺提醒', self.preview_look_far))
        actions.addWidget(button('预览锁屏预告', self.preview_warning))
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        note = text('默认闲置 2 分钟暂停累计。关闭窗口会收起到托盘；从托盘菜单退出才停止。', 'subtitle')
        note.setWordWrap(True)
        layout.addWidget(note)

    def build_tasks_page(self):
        layout, header = self.page('定时提醒', '把想对自己说的话，安排在合适的时刻。')
        header.addWidget(button('＋ 新建提醒', lambda: self.edit_task(False), True))
        box = card()
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(8, 8, 8, 8)
        self.task_table = QTableWidget(0, 5)
        self.task_table.setHorizontalHeaderLabels(['状态', '提醒名称', '重复方式', '下次提醒', '最近结果'])
        self.task_table.verticalHeader().hide()
        self.task_table.verticalHeader().setDefaultSectionSize(53)
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.task_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.task_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.task_table.setShowGrid(False)
        self.task_table.setAlternatingRowColors(True)
        self.task_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.task_table.setColumnWidth(0, 75)
        self.task_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.task_table.itemDoubleClicked.connect(lambda item: self.edit_task(True))
        box_layout.addWidget(self.task_table)
        layout.addWidget(box, 1)
        actions = QHBoxLayout()
        for name, method in [('编辑所选', lambda: self.edit_task(True)), ('启用 / 停用', self.toggle_task),
                             ('预览所选', self.preview_task), ('删除所选', self.delete_task)]:
            actions.addWidget(button(name, method))
        actions.addStretch()
        layout.addLayout(actions)
        self.task_note = text('双击提醒即可编辑。填写具体内容后，提醒只显示你的内容。', 'subtitle')
        self.task_note.setWordWrap(True)
        layout.addWidget(self.task_note)
        footer = text('北京时间 · 程序运行时提醒 · 错过超过 5 分钟不补弹 · 定时任务不会自动锁屏', 'subtitle')
        footer.setWordWrap(True)
        layout.addWidget(footer)

    def build_phrases_page(self):
        layout, header = self.page('提醒语句', '身体、健康、运动、亲子、诗词，以及值得停留片刻的思考。')
        self.phrase_editor = QPlainTextEdit('\n'.join(self.reminders.data['phrases']))
        self.phrase_editor.setStyleSheet('font-size:16px; padding:18px; border-radius:12px;')
        layout.addWidget(self.phrase_editor, 1)
        row = QHBoxLayout()
        row.addWidget(button('保存语句', self.save_phrases, True))
        row.addWidget(button('填入内置语句', lambda: self.phrase_editor.setPlainText('\n'.join(PHRASES))))
        row.addWidget(button('预览远眺', self.preview_look_far))
        row.addStretch()
        layout.addLayout(row)
        self.phrase_note = text('每行一句，最多 100 句。自定义任务填写了正文时，不会叠加这些随机语句。', 'subtitle')
        self.phrase_note.setWordWrap(True)
        layout.addWidget(self.phrase_note)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, item in enumerate(self.nav_buttons):
            item.setChecked(i == index)

    def selected_task(self):
        row = self.task_table.currentRow()
        if row < 0 or not self.task_table.item(row, 0):
            return None
        task_id = self.task_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        return next((task for task in self.reminders.tasks if task['id'] == task_id), None)

    def refresh_tasks(self, selected_id=None):
        selected = self.selected_task()
        selected_id = selected_id or (selected['id'] if selected else None)
        self.task_table.setRowCount(len(self.reminders.tasks))
        for row, task in enumerate(self.reminders.tasks):
            values = ['已开启' if task['enabled'] else '已停用', task['title'], KINDS[task['kind']],
                      task['next_at'][:16].replace('T', ' ') if task['enabled'] else '—', task.get('last_status', '尚未触发')]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, task['id'])
                item.setToolTip(task.get('message', '') if col == 1 else value)
                self.task_table.setItem(row, col, item)
            if task['id'] == selected_id:
                self.task_table.selectRow(row)
        if selected_id is None and self.reminders.tasks:
            self.task_table.selectRow(0)

    def edit_task(self, existing):
        task = self.selected_task() if existing else None
        if existing and not task:
            self.task_note.setText('请先在列表选择一条提醒。')
            return
        editor = TaskEditor(self, task)
        center_window(editor)
        if editor.exec() == QDialog.DialogCode.Accepted:
            self.refresh_tasks(editor.saved_task['id'])
            self.task_note.setText('已保存：' + editor.saved_task['title'])

    def toggle_task(self):
        task = self.selected_task()
        if task:
            try:
                self.reminders.toggle(task['id'], datetime.now(TZ))
                self.log({'type': 'custom_reminder_toggled', 'task_id': task['id']})
                self.refresh_tasks(task['id'])
            except ValueError as exc:
                self.task_note.setText(str(exc))

    def delete_task(self):
        task = self.selected_task()
        if task:
            self.reminders.remove(task['id'])
            self.log({'type': 'custom_reminder_deleted', 'task_id': task['id']})
            self.refresh_tasks()

    def preview_task(self):
        task = self.selected_task()
        if not task:
            self.task_note.setText('请先在列表选择一条提醒。')
        elif self.engine.pending:
            self.task_note.setText('休息计划进行中，请完成后再预览。')
        else:
            self.show_custom_reminder({**task, 'preview': True})

    def save_phrases(self):
        try:
            self.reminders.set_phrases(self.phrase_editor.toPlainText().splitlines())
            self.log({'type': 'phrases_changed', 'count': len(self.reminders.data['phrases'])})
            self.phrase_note.setText('已保存，下一次随机提醒生效。')
        except (ValueError, OSError) as exc:
            self.phrase_note.setText(str(exc))

    def save_settings(self):
        if self.engine.pending:
            self.save_note.setText('请先完成当前休息。')
            return
        try:
            new = Settings(**{key: item.value() for key, item in self.settings_inputs.items()}, idle_seconds=self.settings.idle_seconds).validate()
            atomic_json(APP_HOME/'settings.json', new.__dict__)
            self.settings = self.engine.settings = new
            self.save_note.setText('已保存')
            self.log({'type': 'settings_changed', 'settings': new.__dict__})
        except (ValueError, OSError) as exc:
            self.save_note.setText(str(exc))

    def toggle_reading(self, checked):
        self.engine.reading_mode = checked
        self.log({'type': 'reading_mode', 'enabled': checked})

    def build_tray(self):
        self.tray = QSystemTrayIcon(eye_icon(), self)
        self.tray.setToolTip('护眼助手 · 正在监测')
        menu = QMenu()
        for name, action in [('打开护眼助手', self.reveal), ('定时提醒', lambda: self.open_settings(1)),
                             ('提醒语句', lambda: self.open_settings(2)), ('执行复盘', self.open_report),
                             ('暂停 / 恢复', self.toggle_pause), ('退出护眼助手', self.quit_monitor)]:
            item = QAction(name, menu)
            item.triggered.connect(action)
            menu.addAction(item)
        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.reveal() if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        self.tray.show()
        self.log({'type': 'tray_registered', 'success': QSystemTrayIcon.isSystemTrayAvailable(), 'ui': 'qt'})

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def open_settings(self, page=1):
        self.navigate(page)
        self.reveal()

    def minimize_to_tray(self):
        if self.tray and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
        else:
            self.showMinimized()

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
        else:
            event.ignore()
            self.minimize_to_tray()

    def changeEvent(self, event):
        if event.type() == event.Type.WindowStateChange and self.isMinimized() and self.tray:
            QTimer.singleShot(0, self.minimize_to_tray)
        super().changeEvent(event)

    def log(self, event):
        with self.log_path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'at': timestamp(), **event}, ensure_ascii=False)+'\n')

    def flush(self):
        if self.buffer or self.pause_buffer:
            self.log({'type': 'usage', 'at': self.usage_at, 'seconds': round(self.buffer, 3), 'paused_seconds': round(self.pause_buffer, 3)})
            self.buffer = self.pause_buffer = 0
        if not self.dry_run:
            atomic_json(DATA/'state.json', {**self.engine.snapshot(), 'updated_at': timestamp(), 'running': self.running,
                                         'status': self.observation, 'ui': 'qt-fluent-light'})
        days, _ = summarize(read_events(self.log_path))
        self.stats = days.get(timestamp()[:10], {})
        self.last_flush = time.monotonic()

    def show_popup(self, mode, delivery=None, preview=False, title='', message=''):
        self.hide_popup('interrupted')
        popup = self.popup = ReminderPopup(self, mode, delivery, preview, title, message)
        popup.finished_with_reason.connect(lambda reason: self.popup_finished(popup, reason))
        popup.present()
        bounds = popup.geometry()
        self.log({'type': 'popup_shown', 'kind': mode, 'warning': mode == 'warning', 'preview': preview,
                  'placement': 'screen_center', 'bounds': [bounds.x(), bounds.y(), bounds.width(), bounds.height()],
                  'custom_content': mode == 'custom' and not popup.random_text_shown})
        if not self.dry_run:
            QApplication.beep()
        return popup

    def popup_finished(self, popup, reason):
        if self.popup is popup:
            self.popup = None
        if popup.mode == 'far':
            self.log({'type': 'look_far_overlay_finished', 'outcome': reason, 'seconds': round(time.monotonic()-popup.started, 2)})
        elif popup.mode == 'custom' and not popup.preview:
            self.reminders.finish(popup.delivery['id'], reason)
            self.log({'type': 'custom_reminder_finished', 'id': popup.delivery['id'], 'task_id': popup.delivery['task_id'], 'outcome': reason})
        elif popup.mode == 'warning' and not popup.preview and reason in ('skipped', 'dismissed'):
            self.dispatch(self.engine.cancel('skipped'))

    def hide_popup(self, reason='interrupted'):
        if self.popup:
            self.popup.finish(reason)

    def show_custom_reminder(self, delivery):
        popup = self.show_popup('custom', delivery, delivery.get('preview', False))
        if not delivery.get('preview'):
            self.log({'type': 'custom_reminder_shown', 'id': delivery['id'], 'task_id': delivery['task_id'], 'title': delivery['title']})
        return popup

    def preview_look_far(self):
        if not self.engine.pending:
            self.log({'type': 'look_far_preview'})
            self.show_popup('far', preview=True)

    def preview_warning(self):
        if not self.engine.pending:
            self.log({'type': 'warning_preview'})
            self.show_popup('warning', preview=True)

    def dispatch(self, events):
        for event in events:
            self.log(event)
            kind = event['type']
            if kind == 'look_far':
                self.show_popup('far')
            elif kind == 'break_due':
                self.show_popup('warning')
            elif kind == 'request_lock':
                self.hide_popup('lock_requested')
                if self.dry_run:
                    self.dispatch(self.engine.cancel('lock_failed'))
                else:
                    try:
                        self.windows.lock()
                    except OSError as exc:
                        self.log({'type': 'lock_error', 'error': str(exc)})
                        self.dispatch(self.engine.cancel('lock_failed'))
                        self.show_popup('notice', title='锁屏未成功', message='请手动按 Win+L 锁屏。')
            elif kind == 'lock_observed':
                self.hide_popup('lock_observed')
            elif kind == 'break_finished':
                self.hide_popup(event['outcome'])
                if event['outcome'] == 'early_unlock':
                    self.show_popup('notice', title='本次提前解锁', message=f'目标休息 {self.settings.rest_minutes} 分钟，本次已记录未达标。可以按 Win+L 继续休息。')

    def toggle_pause(self):
        now = time.monotonic()
        if now < self.engine.pause_until:
            self.engine.pause_until = 0
            self.log({'type': 'resumed'})
        else:
            self.dispatch(self.engine.cancel('paused'))
            self.engine.pause_until = now+900
            self.log({'type': 'paused', 'target_seconds': 900})
        self.update_ui()

    def consume_commands(self):
        folder = DATA/'commands'
        if not folder.exists():
            return
        for path in sorted(folder.glob('*.json'))[:1]:
            request = json.loads(path.read_text(encoding='utf-8'))
            path.unlink()
            if (datetime.now(TZ)-datetime.fromisoformat(request['at'])).total_seconds() > 30:
                self.log({'type': 'command_expired', 'id': request['id']})
                return
            actions = {'show': self.reveal, 'settings': lambda: self.open_settings(1), 'phrases': lambda: self.open_settings(2),
                       'tasks': lambda: self.open_settings(1), 'preview-task': self.preview_task, 'preview-warning': self.preview_warning,
                       'preview-look-far': self.preview_look_far, 'dismiss-preview': lambda: self.hide_popup('preview_dismissed') if self.popup and self.popup.preview else None,
                       'quit': self.quit_monitor, 'minimize': self.minimize_to_tray}
            actions[request['action']]()
            self.log({'type': 'command_processed', 'id': request['id'], 'action': request['action']})

    def tick(self):
        if not self.running:
            return
        try:
            self.consume_commands()
            if not self.running:
                return
            if self.windows.consume_show_request():
                self.reveal()
            now = time.monotonic()
            dt, self.last = now-self.last, now
            if timestamp()[:10] != self.day:
                self.flush()
                self.day, self.today = timestamp()[:10], 0
            idle, interactive = self.windows.sample()
            self.usage_at = timestamp()
            paused = now < self.engine.pause_until
            usage, events = self.engine.step(dt, now, idle, interactive, uuid.uuid4().hex)
            self.today += usage
            self.buffer += usage
            if paused and 0 <= dt <= 5:
                self.pause_buffer += dt
            self.observation = '桌面不可交互 / 锁屏中' if not interactive else ('电脑活跃' if usage else '闲置中，暂停累计')
            self.dispatch(events)
            for event in self.reminders.poll(datetime.now(TZ)):
                self.log(event)
            if interactive and not self.engine.pending and not self.popup and self.reminders.peek():
                self.show_custom_reminder(self.reminders.peek())
            if now-self.last_flush >= 30:
                self.flush()
            self.update_ui()
        except Exception as exc:
            self.running = False
            self.monitor_timer.stop()
            self.status_label.setText('监测已停止：'+str(exc))
            self.log({'type': 'monitor_error', 'error': str(exc)})
            if self.tray:
                self.tray.setIcon(eye_icon('#b14c4c'))
                self.tray.setToolTip('护眼助手 · 监测已停止，请查看窗口')
            self.reveal()

    def update_ui(self):
        now = time.monotonic()
        remaining = max(0, self.settings.lock_minutes*60-self.engine.cycle)
        p = self.engine.pending
        paused = now < self.engine.pause_until
        clock, caption, color = remaining, '距离下一次休息', '#24866a'
        badge, status = '正在监测', self.observation
        if paused:
            clock, caption, color = self.engine.pause_until-now, '暂停结束后恢复', '#a16d28'
            badge, status = '暂停中', '休息监测已暂停，定时任务仍按时提醒。'
        elif p:
            if p['phase'] == 'warning':
                badge, clock, caption, color = '休息预告', p['deadline']-now, '即将锁屏', '#a16d28'
                status = '请保存正在编辑的内容。'
            elif p['phase'] == 'rest':
                badge, clock, caption = '正在休息', max(0, self.settings.rest_minutes*60-p.get('rest', 0)), '目标休息剩余'
                status = '保持离屏，让身体也活动一下。'
            else:
                badge, clock, caption = '正在锁屏', 0, '等待系统确认'
        seconds = max(0, math.ceil(clock))
        self.ring.clock, self.ring.caption = f'{seconds//60:02}:{seconds%60:02}', caption
        self.ring.fraction = min(1, self.engine.cycle/(self.settings.lock_minutes*60)) if not p else 1
        self.ring.color = color
        self.ring.update()
        minutes = int(self.today//60)
        self.total_label.setText(f'{minutes//60:02} 小时 {minutes%60:02} 分')
        due, completed = self.stats.get('due', 0), self.stats.get('completed', 0)
        self.rate_label.setText(f'休息执行率 {completed/due:.0%}' if due else '休息执行率 —')
        self.plan_label.setText(f'达标 {completed} 次 / 触发 {due} 次')
        self.status_label.setText(status)
        self.status_badge.setText(badge)
        self.side_status.setText('● '+badge)
        self.pause_button.setText('恢复监测' if paused else '暂停 15 分钟')
        if self.tray:
            self.tray.setToolTip(f'护眼助手 · {badge}｜今日 {minutes} 分钟｜下次休息约 {math.ceil(remaining/60)} 分钟')
            state = 'paused' if paused else 'running'
            if getattr(self, '_tray_state', None) != state:
                self.tray.setIcon(eye_icon('#ac7b36' if paused else '#18775d'))
                self._tray_state = state

    def open_report(self):
        self.flush()
        webbrowser.open(generate(APP_HOME).as_uri())

    def show_about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('关于 Eye Guard')
        dialog.setMinimumSize(620, 440)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(text('Eye Guard 0.1.1', 'title'))
        layout.addWidget(text('本地护眼提醒 · 源码采用 MIT 许可证', 'subtitle'))
        root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
        candidates = [root/'licenses'/'THIRD_PARTY_NOTICES.md', root/'THIRD_PARTY_NOTICES.md']
        content = next((path.read_text(encoding='utf-8') for path in candidates if path.exists()), 'Third-party notices are available with the source distribution.')
        viewer = QPlainTextEdit(content)
        viewer.setReadOnly(True)
        layout.addWidget(viewer, 1)
        row = QHBoxLayout()
        row.addWidget(button('源码与构建说明', lambda: webbrowser.open('https://github.com/neostrive23/eye-guard')))
        license_dir = root/'licenses'
        if license_dir.is_dir():
            row.addWidget(button('查看许可证文件', lambda: os.startfile(str(license_dir))))
        row.addStretch()
        row.addWidget(button('关闭', dialog.accept, True))
        layout.addLayout(row)
        center_window(dialog)
        dialog.exec()

    def quit_monitor(self):
        if self.quitting:
            return
        self.quitting = True
        self.monitor_timer.stop()
        self.table_timer.stop()
        self.hide_popup('app_exit')
        self.dispatch(self.engine.cancel('stopped'))
        self.running = False
        self.flush()
        self.log({'type': 'stopped'})
        if self.tray:
            self.tray.hide()
        self.close()
        if not self.dry_run:
            QApplication.instance().quit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--smoke-test', action='store_true')
    parser.add_argument('--command', choices=['show', 'settings', 'tasks', 'phrases', 'preview-task', 'preview-warning', 'preview-look-far', 'dismiss-preview', 'quit', 'minimize'])
    args = parser.parse_args()
    if sys.platform != 'win32':
        parser.error('Eye Guard currently supports Windows 10/11 only.')
    if args.command:
        request_id = uuid.uuid4().hex
        folder = DATA/'commands'
        folder.mkdir(parents=True, exist_ok=True)
        atomic_json(folder/(request_id+'.json'), {'id': request_id, 'at': timestamp(), 'action': args.command})
        print('Command queued: '+request_id)
        return
    app = QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setFont(QFont('Microsoft YaHei UI', 10))
    app.setQuitOnLastWindowClosed(False)
    windows, mutex = None, None
    try:
        windows = Windows()
        mutex = None if args.smoke_test else windows.singleton()
        if not args.smoke_test and mutex is None:
            return 0
        window = EyeGuard(args.smoke_test)
        window.show()
        center_window(window)
        window.activateWindow()
        if args.smoke_test:
            QTimer.singleShot(1500, window.quit_monitor)
            QTimer.singleShot(1700, app.quit)
        return app.exec()
    except Exception as exc:
        DATA.mkdir(parents=True, exist_ok=True)
        with (DATA/'startup-error.log').open('a', encoding='utf-8') as stream:
            stream.write(timestamp()+' '+repr(exc)+'\n')
        QMessageBox.critical(None, 'Eye Guard 无法启动', str(exc)+'\n\n详细信息保存在应用数据目录的 startup-error.log。')
        return 1
    finally:
        if mutex:
            windows.k.CloseHandle(mutex)
        if windows and windows.show_event:
            windows.k.CloseHandle(windows.show_event)


if __name__ == '__main__':
    sys.exit(main())
