"""Render this app's own demo UI; never captures the desktop or loads user data."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    with TemporaryDirectory(prefix='eye-guard-demo-') as temporary:
        os.environ['EYE_GUARD_HOME'] = temporary
        from PySide6.QtWidgets import QApplication
        from modern_app import EyeGuard
        from modern_style import STYLE
        app = QApplication.instance() or QApplication([])
        app.setStyle('Fusion')
        app.setStyleSheet(STYLE)
        app.setQuitOnLastWindowClosed(False)
        window = EyeGuard(True)
        window.monitor_timer.stop()
        window.table_timer.stop()
        window.today = 5400
        window.engine.cycle = 1200
        window.stats = {'due': 2, 'completed': 2}
        window.observation = '演示预览 · 无个人数据'
        window.update_ui()
        window.resize(1100, 800)
        window.show()
        app.processEvents()
        output = ROOT/'docs'/'screenshot.png'
        output.parent.mkdir(exist_ok=True)
        if not window.grab().save(str(output)):
            raise RuntimeError('Could not save demo image')
        window.quit_monitor()
        app.processEvents()
        print(output.name+' generated using synthetic data')


if __name__ == '__main__':
    main()
