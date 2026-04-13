# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('templates', 'templates')]
binaries = [('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\numpy.libs\\libscipy_openblas64_-63c857e738469261263c764a36be9436.dll', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\numpy.libs\\msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\_soundfile_data\\libsndfile_x64.dll', '_soundfile_data'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\_soundfile_data\\libsndfile_x64.dll', '_soundfile_data'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\numpy.libs\\libscipy_openblas64_-63c857e738469261263c764a36be9436.dll', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\numpy.libs\\msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\_soundfile_data\\libsndfile_x64.dll', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\81d243bd2c585b0f4821__mypyc.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\lameenc.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\_cffi_backend.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\charset_normalizer\\cd.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\charset_normalizer\\md.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\markupsafe\\_speedups.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_avif.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imaging.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imagingcms.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imagingft.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imagingmath.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imagingmorph.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_imagingtk.cp313-win_amd64.pyd', '.'), ('C:\\autorip\\standalone\\venv\\Lib\\site-packages\\PIL\\_webp.cp313-win_amd64.pyd', '.')]
hiddenimports = []
tmp_ret = collect_all('autorip_win')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('soundfile')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('mutagen')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AutoRip',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
