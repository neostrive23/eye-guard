# Third-party notices

Eye Guard application source code is licensed under MIT. Dependencies retain
their own licenses. The Windows executable includes CPython, Qt/PySide6,
shiboken6 and the PyInstaller bootloader; these dependencies are not relicensed
under the application's MIT license. Texts and source links accompany the
portable ZIP and are also embedded in the executable's license directory.

- **PySide6 Essentials 6.12.1** and **shiboken6 6.12.1**, Qt for Python:
  package metadata declares `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`.
  See the [Qt for Python project](https://pyside.org), its
  [licensing documentation](https://doc.qt.io/qtforpython-6/licenses.html),
  and the license files distributed with the installed wheels.
- **Python** is distributed under the Python Software Foundation license.
  See [Python licensing](https://docs.python.org/3/license.html).
- **PyInstaller 6.22.3** uses GPLv2-or-later with its bootloader exception.
  The exception permits distributing bundled applications under their own terms.
  See the included `licenses/PyInstaller-COPYING.txt`.
- Four attributed classical Chinese poetry excerpts in the built-in phrase
  collection are public-domain literary works; the remaining built-in phrases
  are provided with this project's source license.

Running from source downloads dependencies using pip during installation.
The portable executable already contains its runtime and does not require pip
or Python on the destination computer. See `licenses/SOURCES.md` for sources
and the README for rebuilding with modified compatible dependencies.
