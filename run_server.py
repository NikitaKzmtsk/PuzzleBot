"""
Упрощенный скрипт запуска для EXE-версии
Запускает Django сервер на localhost:8000
"""
import os
import sys
import subprocess
from pathlib import Path

def main():
    # Определяем базовую директорию
    if getattr(sys, 'frozen', False):
        # Если запущено из EXE
        base_dir = Path(sys._MEIPASS)
    else:
        # Если запущено как обычный Python скрипт
        base_dir = Path(__file__).parent
    
    os.chdir(base_dir)
    
    print("=" * 50)
    print("🤖 Puzzlebot Server")
    print("=" * 50)
    print(f"Рабочая директория: {base_dir}")
    print()
    
    # Проверяем наличие базы данных
    db_path = base_dir / 'db.sqlite3'
    if not db_path.exists():
        print("⚠️  База данных не найдена. Создаем новую...")
        subprocess.run([sys.executable, 'manage.py', 'migrate'], check=True)
        print("✅ База данных создана")
        print()
        
        # Предлагаем создать суперпользователя
        response = input("Создать администратора? (y/n): ")
        if response.lower() == 'y':
            subprocess.run([sys.executable, 'manage.py', 'createsuperuser'])
    
    print()
    print("🚀 Запускаем сервер...")
    print("📍 Адрес: http://127.0.0.1:8000")
    print("🛑 Для остановки нажмите Ctrl+C")
    print("=" * 50)
    print()
    
    # Запускаем сервер
    try:
        subprocess.run([
            sys.executable, 
            'manage.py', 
            'runserver', 
            '127.0.0.1:8000',
            '--noreload'  # Отключаем автоперезагрузку для EXE
        ])
    except KeyboardInterrupt:
        print("\n\n👋 Сервер остановлен")

if __name__ == '__main__':
    main()
