"""
Скрипт для проверки применения дизайна
"""
import os
from pathlib import Path

def check_design():
    print("🎨 Проверка дизайна Puzzlebot...\n")
    
    # Проверка CSS файла
    css_path = Path("static/css/theme.css")
    if css_path.exists():
        size = css_path.stat().st_size
        print(f"✅ CSS файл найден: {css_path}")
        print(f"   Размер: {size:,} байт")
        
        # Проверка содержимого
        with open(css_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if '--primary: #8b5cf6' in content:
                print("✅ CSS переменные найдены")
            else:
                print("❌ CSS переменные не найдены")
                
            if 'PUZZLEBOT - MODERN DARK THEME' in content:
                print("✅ Новый дизайн применен")
            else:
                print("⚠️  Возможно, используется старый CSS")
    else:
        print(f"❌ CSS файл не найден: {css_path}")
    
    print()
    
    # Проверка базового шаблона
    base_template = Path("templates/base.html")
    if base_template.exists():
        print(f"✅ Базовый шаблон найден: {base_template}")
        
        with open(base_template, 'r', encoding='utf-8') as f:
            content = f.read()
            if "{% static 'css/theme.css' %}" in content:
                print("✅ CSS подключен в шаблоне")
            else:
                print("❌ CSS не подключен в шаблоне")
    else:
        print(f"❌ Базовый шаблон не найден: {base_template}")
    
    print()
    
    # Проверка settings.py
    settings_path = Path("puzzlebot_project/settings.py")
    if settings_path.exists():
        print(f"✅ Settings.py найден")
        
        with open(settings_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if 'STATIC_ROOT' in content:
                print("✅ STATIC_ROOT настроен")
            else:
                print("⚠️  STATIC_ROOT не настроен")
                
            if 'STATICFILES_DIRS' in content:
                print("✅ STATICFILES_DIRS настроен")
            else:
                print("❌ STATICFILES_DIRS не настроен")
    
    print()
    print("=" * 50)
    print("\n📋 Инструкция:")
    print("1. Перезапустите Django сервер")
    print("2. Очистите кэш браузера (Ctrl+Shift+Delete)")
    print("3. Обновите страницу (Ctrl+F5)")
    print("\n🎉 Готово! Наслаждайтесь новым дизайном!")

if __name__ == "__main__":
    check_design()
