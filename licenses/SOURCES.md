# Dependency sources and rebuilding

The application source is MIT-licensed. Dependency components retain their own
licenses. The binary is built from the public application source plus unmodified
upstream wheels; no user configuration, logs or personal files are build inputs.

- Qt 6.12.1: [Qt base source](https://github.com/qt/qtbase/tree/v6.12.1),
  [Qt source archives](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/).
- PySide6 / shiboken6 6.12.1:
  [Qt for Python source](https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.12.1).
- CPython: [source and license](https://www.python.org/downloads/source/).
  The bundled Python version is the version used to run the build script.
- PyInstaller 6.22.3:
  [source](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3).

To rebuild, install Python, create a virtual environment, install
`requirements-build.txt`, then run `python tools/build_windows.py` on Windows.
Interface-compatible modified Qt/PySide6 libraries can be installed into that
environment before rebuilding. There are no signing keys or activation checks
needed to build and use a modified version. Reverse engineering for debugging
modifications to the LGPL libraries is not prohibited by this project.

License texts are in this directory. The application provides an
“关于与许可证” entry for opening the notices bundled into the executable.
