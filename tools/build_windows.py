"""Build a self-contained Windows EXE from only this project's public source."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != 'win32':
        raise SystemExit('Build on 64-bit Windows with requirements-build.txt installed.')
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication
    from modern_widgets import eye_icon
    app = QApplication.instance() or QApplication([])
    work = ROOT/'build'/'windows'
    work.mkdir(parents=True, exist_ok=True)
    icon = work/'EyeGuard.ico'
    if not eye_icon().pixmap(64, 64).save(str(icon), 'ICO'):
        raise RuntimeError('Could not create the application icon')
    version = work/'version.txt'
    version.write_text('''VSVersionInfo(
      ffi=FixedFileInfo(filevers=(0,1,1,0),prodvers=(0,1,1,0),mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),
      kids=[StringFileInfo([StringTable('040904B0',[
        StringStruct('CompanyName','Eye Guard contributors'),
        StringStruct('FileDescription','Eye Guard - local-first screen break reminders'),
        StringStruct('FileVersion','0.1.1'),StringStruct('ProductName','Eye Guard'),
        StringStruct('ProductVersion','0.1.1'),StringStruct('OriginalFilename','EyeGuard.exe'),
        StringStruct('LegalCopyright','Copyright 2026 Eye Guard contributors')])]),
        VarFileInfo([VarStruct('Translation',[1033,1200])])])
''', encoding='utf-8')
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
               '--noupx', '--name', 'EyeGuard', '--distpath', str(ROOT/'dist'),
               '--workpath', str(work/'pyinstaller'), '--specpath', str(work),
               '--icon', str(icon), '--version-file', str(version),
               '--add-data', str(ROOT/'LICENSE')+os.pathsep+'licenses',
               '--add-data', str(ROOT/'THIRD_PARTY_NOTICES.md')+os.pathsep+'licenses',
               '--add-data', str(ROOT/'licenses')+os.pathsep+'licenses/dependencies',
               '--copy-metadata', 'PySide6_Essentials', '--copy-metadata', 'shiboken6',
               '--exclude-module', 'tkinter', '--exclude-module', 'unittest',
               '--exclude-module', 'PySide6.QtQml', '--exclude-module', 'PySide6.QtQuick',
               str(ROOT/'modern_app.py')]
    subprocess.run(command, cwd=ROOT, check=True)
    print('Built dist/EyeGuard.exe. No installed Python is needed to run this file.')


if __name__ == '__main__':
    main()
