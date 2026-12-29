#!/usr/bin/env python3
"""화면과 자료에 실제로 쓰인 글자만 남겨 글꼴 파일을 줄임(첫 화면을 빨리 띄우려는 것)

자료를 새로 만든 뒤 한 번 실행함. 빠진 글자는 맑은 고딕으로 나옴
필요한 것: pip install fonttools brotli
"""
from pathlib import Path
from fontTools import subset

ROOT = Path(__file__).parent.parent
files = [*ROOT.glob('*.html'), *ROOT.glob('assets/*.js'), ROOT / 'data/list.js', *ROOT.glob('data/site/*.js'), *ROOT.glob('data/example/*.js')]
used = {c for f in files if f.name != 'xlsx.full.min.js' for c in f.read_text('utf-8')}
name = {c for f in ROOT.glob('data/list.js') for c in f.read_text('utf-8')} | {c for f in ROOT.glob('*.html') for c in f.read_text('utf-8')} | set((ROOT / 'assets/app.js').read_text('utf-8'))
for f in sorted((ROOT / 'tools/fonts').glob('*-korean-*.woff2')):
    opt = subset.Options(flavor='woff2', layout_features=['*'], hinting=False)
    font = subset.load_font(str(f), opt)
    s = subset.Subsetter(opt); s.populate(text=''.join(used if '-400-' in f.name else name)); s.subset(font)
    out = ROOT / 'assets/fonts' / f.name
    subset.save_font(font, str(out), opt)
    print(f'{out.name}: {f.stat().st_size // 1024}KB -> {out.stat().st_size // 1024}KB')
