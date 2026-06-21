import json
import csv
from django.core.management.base import BaseCommand
from django.utils import timezone
from botmanager.models import TelegramBot, KnowledgeBase, KnowledgeBaseCategory

class Command(BaseCommand):
    help = 'Импорт базы знаний из JSON или CSV формата'

    def add_arguments(self, parser):
        parser.add_argument('bot_id', type=int, help='ID бота')
        parser.add_argument('input_file', type=str, help='Путь к файлу для импорта')
        parser.add_argument('--format', type=str, default='json', choices=['json', 'csv'], help='Формат импорта')
        parser.add_argument('--update', action='store_true', help='Обновить существующие записи')

    def handle(self, *args, **options):
        bot_id = options['bot_id']
        input_file = options['input_file']
        import_format = options['format']
        update_existing = options['update']

        try:
            bot = TelegramBot.objects.get(pk=bot_id)
        except TelegramBot.DoesNotExist:
            self.stderr.write(self.style.ERROR(f'Бот с ID {bot_id} не найден'))
            return

        try:
            if import_format == 'json':
                imported_count = self.import_json(input_file, bot, update_existing)
            else:
                imported_count = self.import_csv(input_file, bot, update_existing)

            self.stdout.write(self.style.SUCCESS(f'Импортировано {imported_count} записей'))

        except FileNotFoundError:
            self.stderr.write(self.style.ERROR(f'Файл {input_file} не найден'))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'Ошибка импорта: {str(e)}'))

    def import_json(self, input_file, bot, update_existing):
        """Импорт из JSON формата"""
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        imported_count = 0

        # Импорт категорий
        category_map = {}
        for cat_data in data.get('categories', []):
            category, created = KnowledgeBaseCategory.objects.get_or_create(
                bot=bot,
                name=cat_data['name'],
                defaults={
                    'description': cat_data.get('description', ''),
                    'order': cat_data.get('order', 0),
                }
            )
            category_map[cat_data['id']] = category.id
            if created:
                self.stdout.write(f'Создана категория: {category.name}')

        # Импорт записей
        for item_data in data.get('knowledge_items', []):
            category_id = category_map.get(item_data.get('category_id'))
            
            defaults = {
                'question': item_data['question'],
                'keywords': item_data.get('keywords', ''),
                'answer': item_data.get('answer', ''),
                'answer_variant_b': item_data.get('answer_variant_b', ''),
                'priority': item_data.get('priority', 0),
                'is_active': item_data.get('is_active', True),
                'exact_match': item_data.get('exact_match', False),
                'tags': item_data.get('tags', ''),
                'ab_test_enabled': item_data.get('ab_test_enabled', False),
            }

            if update_existing:
                # Обновляем существующую запись
                item, created = KnowledgeBase.objects.update_or_create(
                    bot=bot,
                    question=item_data['question'],
                    defaults=defaults
                )
            else:
                # Создаём новую запись
                item, created = KnowledgeBase.objects.get_or_create(
                    bot=bot,
                    question=item_data['question'],
                    defaults=defaults
                )

            if category_id:
                item.category_id = category_id
                item.save()

            if created:
                imported_count += 1
                self.stdout.write(f'Создана запись: {item.question}')

        return imported_count

    def import_csv(self, input_file, bot, update_existing):
        """Импорт из CSV формата"""
        imported_count = 0

        with open(input_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                # Получаем или создаём категорию
                category = None
                if row.get('Категория') and row['Категория'] != 'Без категории':
                    category, _ = KnowledgeBaseCategory.objects.get_or_create(
                        bot=bot,
                        name=row['Категория'],
                        defaults={'description': '', 'order': 0}
                    )

                defaults = {
                    'keywords': row.get('Ключевые слова', ''),
                    'answer': row.get('Ответ', ''),
                    'answer_variant_b': row.get('Ответ B', ''),
                    'priority': int(row.get('Приоритет', 0)),
                    'is_active': row.get('Активно', 'Да').lower() == 'да',
                    'exact_match': row.get('Точное совпадение', 'Нет').lower() == 'да',
                    'tags': row.get('Теги', ''),
                    'ab_test_enabled': row.get('A/B тестирование', 'Нет').lower() == 'да',
                }

                if update_existing:
                    # Обновляем существующую запись
                    item, created = KnowledgeBase.objects.update_or_create(
                        bot=bot,
                        question=row['Вопрос'],
                        defaults=defaults
                    )
                else:
                    # Создаём новую запись
                    item, created = KnowledgeBase.objects.get_or_create(
                        bot=bot,
                        question=row['Вопрос'],
                        defaults=defaults
                    )

                if category:
                    item.category = category
                    item.save()

                if created:
                    imported_count += 1
                    self.stdout.write(f'Создана запись: {item.question}')

        return imported_count