from tests.runtime import TEST_HOME

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
import unittest
from unittest.mock import Mock

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtCore import Qt
from modern_app import EyeGuard
from modern_style import STYLE
from modern_widgets import TaskEditor
from reminders import TZ


class ModernUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setStyle('Fusion')
        cls.qt.setStyleSheet(STYLE)
        cls.qt.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.window = EyeGuard(True, Path(self.temp.name)/'reminders.json')
        self.window.show()
        self.qt.processEvents()

    def tearDown(self):
        self.window.quit_monitor()
        self.window.deleteLater()
        self.qt.processEvents()
        self.temp.cleanup()

    def test_explicit_message_never_selects_or_displays_random_phrase(self):
        self.window.reminders.phrase = Mock(return_value='不应显示的随机句子')
        popup = self.window.show_custom_reminder({'title': '晚间提醒', 'message': '今天到这里，好好休息。', 'preview': True})
        self.qt.processEvents()
        labels = [item.text() for item in popup.findChildren(QLabel)]
        self.assertIn('今天到这里，好好休息。', labels)
        self.assertNotIn('不应显示的随机句子', labels)
        self.assertFalse(popup.random_text_shown)
        self.window.reminders.phrase.assert_not_called()

    def test_empty_message_uses_a_single_fallback(self):
        self.window.reminders.phrase = Mock(return_value='起身看看窗外。')
        popup = self.window.show_custom_reminder({'title': '休息', 'message': '  ', 'preview': True})
        self.assertEqual(popup.main_text, '起身看看窗外。')
        self.assertTrue(popup.random_text_shown)
        self.window.reminders.phrase.assert_called_once()

    def test_task_editor_updates_saved_reminder_without_duplication(self):
        task = self.window.reminders.upsert({'title': '提醒', 'message': '旧内容', 'kind': 'daily', 'time': '22:00'}, datetime.now(TZ))
        editor = TaskEditor(self.window, task)
        editor.message_field.setPlainText('新内容')
        editor.title_field.setText('新的名称')
        editor.save_task()
        self.assertEqual(len(self.window.reminders.tasks), 1)
        self.assertEqual(editor.saved_task['id'], task['id'])
        self.assertEqual(editor.saved_task['message'], '新内容')
        self.assertEqual(editor.saved_task['title'], '新的名称')
        self.assertEqual(editor.saved_task['next_at'], task['next_at'])

    def test_warning_preview_is_fullscreen_and_does_not_create_lock_plan(self):
        self.window.preview_warning()
        self.qt.processEvents()
        self.assertIsNone(self.window.engine.pending)
        self.assertTrue(self.window.popup.preview)
        self.assertTrue(self.window.popup.isFullScreen())
        self.assertEqual(self.window.popup.geometry(), self.window.screen().geometry())

    def test_user_message_is_plain_text(self):
        popup = self.window.show_custom_reminder({'title': '提醒', 'message': '<b>休息</b>', 'preview': True})
        label = next(item for item in popup.findChildren(QLabel) if item.text() == '<b>休息</b>')
        self.assertEqual(label.textFormat(), Qt.TextFormat.PlainText)


if __name__ == '__main__':
    unittest.main()
