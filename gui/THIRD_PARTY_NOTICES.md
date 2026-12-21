# Third-party notices

GPA6 protocol framing and LGHT v2 handling in `gui/protocol.py`, `gui/device.py`
and `gui/lighting.py` were implemented from the public OpenFlydigi project:

- OpenFlydigi, Copyright (c) 2026 Mikalai Kaliaha, MIT License
  (https://github.com/mkaliaha/openflydigi). Protocol documentation and research
  notes are CC0-1.0 per its LICENSE/REUSE.toml.

Protocol facts were cross-checked with the public Flydigi Vader 5 Pro firmware
reconstruction `savely-krasovsky/flydigi-vader-5-pro-fw` (public sources only).
No Flydigi proprietary binaries, images, dumps or personal data are included.

## MIT License text (OpenFlydigi)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Desktop packages

The binary distributions use dynamically loaded Qt 6.8.3, PySide6 Essentials
and Shiboken 6.8.3 under LGPLv3. The libraries in runtime can be replaced
with compatible builds. See licenses/LGPL-3.0-only.txt and GPL-3.0-only.txt.
Upstream sources are available for [Qt](https://download.qt.io/archive/qt/6.8/6.8.3/)
and [Qt for Python](https://download.qt.io/archive/qtforpython/pyside6/6.8.3/).

SDL 3.4.4 is modified for Flydigi devices. See licenses/SDL.txt and the
[patch and build sources](https://github.com/AltMugen/Vader5-Control).
The Windows package includes CPython 3.12.10 (runtime/LICENSE.txt).
