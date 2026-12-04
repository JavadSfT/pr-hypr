#!/usr/bin/env python3
"""Resolve launcher geometry before Wofi maps its first surface."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys


def menu_geometry():
    try:
        result = subprocess.run(
            ['hyprctl', '-j', 'monitors'], check=True, capture_output=True, text=True, timeout=2,
        )
        monitors = json.loads(result.stdout)
        if not isinstance(monitors, list):
            raise ValueError('Invalid monitor response')
        focused = [monitor for monitor in monitors if isinstance(monitor, dict) and monitor.get('focused') is True]
        if len(focused) != 1:
            raise ValueError('Focused output unavailable')
        monitor = focused[0]
        width, height, scale = (float(monitor[key]) for key in ('width', 'height', 'scale'))
        if not all(math.isfinite(value) and value > 0 for value in (width, height, scale)):
            raise ValueError('Invalid output geometry')
        if monitor.get('transform', 0) in (1, 3, 5, 7):
            width, height = height, width
        width, height = int(width / scale * 0.82), int(height / scale * 0.64)
        if not (1 <= width <= 16384 and 1 <= height <= 16384):
            raise ValueError('Output geometry outside supported bounds')
        return width, height
    except (OSError, ValueError, KeyError, TypeError, OverflowError, subprocess.SubprocessError):
        print('Launcher: focused output unavailable; using fixed fallback geometry.', file=sys.stderr)
        return 920, 600


def main():
    width, height = menu_geometry()
    columns = 4 if width >= 1000 else 3 if width >= 760 else 2
    directory = Path.home() / '.config/wofi'
    # Wofi initially parses "82%" as 82 pixels and resizes only after mapping.
    # Passing final logical pixels avoids that tiny search-only first surface.
    os.execvp('wofi', [
        'wofi', '--show', 'drun', '--conf', str(directory / 'apps.conf'),
        '--style', str(directory / 'apps.css'), '--width', str(width), '--height', str(height),
        '--define', f'columns={columns}',
    ])


if __name__ == '__main__':
    main()
