#!/usr/bin/env python3
"""protected_species.txt를 화면에서 쓰는 assets/protected.js로 바꿈"""
import json
from pathlib import Path
from build_data import names_file
out = Path(__file__).parent.parent / 'assets/protected.js'
out.write_text('// tools/protected_js.py로 만든 파일. 직접 고치지 않음\nwindow.WZ_PROTECTED=' + json.dumps(names_file(), ensure_ascii=False) + ';\n', 'utf-8')
