"""Test process isolation: keep yt-dlp from loading plugins installed under the user's profile."""

from __future__ import annotations

import os
import tempfile

os.environ['APPDATA'] = tempfile.mkdtemp(prefix='mrds66-appdata-')
os.environ['XDG_CONFIG_HOME'] = tempfile.mkdtemp(prefix='mrds66-xdg-')
