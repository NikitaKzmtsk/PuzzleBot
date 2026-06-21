"""
Скрипт для создания EXE-файла Django приложения с помощью PyInstaller
"""
import os
import sys

# Настройки для PyInstaller
project_name = "Puzzlebot"
main_script = "manage.py"

# Создаем spec файл для PyInstaller
spec_content = f"""
# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['{main_script}'],
    pathex=[],
    binaries=[],
    datas=[
        ('templates', 'templates'),
        ('static', 'static'),
        ('botmanager', 'botmanager'),
        ('posts', 'posts'),
        ('media', 'media'),
        ('db.sqlite3', '.'),
    ],
    hiddenimports=[
        'django',
        'django.contrib.admin',
        'django.contrib.auth',
        'django.contrib.contenttypes',
        'django.contrib.sessions',
        'django.contrib.messages',
        'django.contrib.staticfiles',
        'botmanager',
        'posts',
        'requests',
        'PIL',
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='{project_name}',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico'  # Добавьте свою иконку если есть
)
"""

# Сохраняем spec файл
with open(f'{project_name}.spec', 'w', encoding='utf-8') as f:
    f.write(spec_content)

print(f"Spec файл создан: {project_name}.spec")
print("\nДля сборки EXE выполните команды:")
print(f"1. pip install pyinstaller")
print(f"2. pyinstaller {project_name}.spec")
print(f"\nГотовый EXE будет в папке: dist/{project_name}.exe")
