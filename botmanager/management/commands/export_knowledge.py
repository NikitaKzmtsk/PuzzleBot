import json
import csv
from django.core.management.base import BaseCommand
from django.core.serializers.json import DjangoJSONEncoder
from botmanager.models import TelegramBot, KnowledgeBase, KnowledgeBaseCategory

class Command(BaseCommand):
    help = 'Экспорт базы знаний в JSON или CSV формат'

    def add_arguments(self, parser):
        parser.add_argument('bot_id', type=int, help='ID бота')
        parser.add_argument('--format', type=str, default='json', choices=['json', 'csv'], help='Формат экспорта')
        parser.add_argument('--output', type=str, help='Путь к файлу для экспорта')

    def handle(self, *args, **options):
        bot_id = options['bot_id']
        export_format = options['format']
        output_file = options.get('output')

        try:
            bot = TelegramBot.objects.get(pk=bot_id)
        except TelegramBot.DoesNotExist:
            self.stderr.write(self.style.ERROR(f'Бот с ID {bot_id} не найден'))
            return

        # Получаем данные
        categories = KnowledgeBaseCategory.objects.filter(bot=bot)
        knowledge_items = KnowledgeBase.objects.filter(bot=bot).select_related('category')

        data = {
            'bot': {
                'id': bot.id,
                'name': bot.name,
                'token': bot.token,
            },
            'categories': [
                {
                    'id': cat.id,
                    'name': cat.name,
                    'description': cat.description,
                    'order': cat.order,
                }
                for cat in categories
            ],
            'knowledge_items': [
                {
                    'id': item.id,
                    'category_id': item.category_id,
                    'question': item.question,
                    'keywords': item.keywords,
                    'answer': item.answer,
                    'answer_variant_b': item.answer_variant_b,
                    'priority': item.priority,
                    'is_active': item.is_active,
                    'exact_match': item.exact_match,
                    'tags': item.tags,
                    'ab_test_enabled': item.ab_test_enabled,
                    'use_count': item.use_count,
                    'variant_a_count': item.variant_a_count,
                    'variant_b_count': item.variant_b_count,
                    'created_at': item.created_at.isoformat(),
                    'updated_at': item.updated_at.isoformat(),
                }
                for item in knowledge_items
            ]
        }

        if export_format == 'json':
            self.export_json(data, output_file, bot)
        else:
            self.export_csv(data, output_file, bot)

    def export_json(self, data, output_file, bot):
        """Экспорт в JSON формат"""
        if not output_file:
            output_file = f'knowledge_base_bot_{bot.id}.json'

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, cls=DjangoJSONEncoder)

        self.stdout.write(self.style.SUCCESS(f'База знаний экспортирована в {output_file}'))
        self.stdout.write(f'Категорий: {len(data["categories"])}')
        self.stdout.write(f'Записей: {len(data["knowledge_items"])}')

    def export_csv(self, data, output_file, bot):
        """Экспорт в CSV формат"""
        if not output_file:
            output_file = f'knowledge_base_bot_{bot.id}.csv'

        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Заголовки
            writer.writerow([
                'ID', 'Категория', 'Вопрос', 'Ключевые слова', 'Ответ',
                'Ответ B', 'Приоритет', 'Активно', 'Точное совпадение',
                'Теги', 'A/B тестирование', 'Использований', 'Показов A', 'Показов B'
            ])
            
            # Данные
            for item in data['knowledge_items']:
                category_name = next(
                    (cat['name'] for cat in data['categories'] if cat['id'] == item['category_id']),
                    'Без категории'
                )
                
                writer.writerow([
                    item['id'],
                    category_name,
                    item['question'],
                    item['keywords'],
                    item['answer'],
                    item['answer_variant_b'],
                    item['priority'],
                    'Да' if item['is_active'] else 'Нет',
                    'Да' if item['exact_match'] else 'Нет',
                    item['tags'],
                    'Да' if item['ab_test_enabled'] else 'Нет',
                    item['use_count'],
                    item['variant_a_count'],
                    item['variant_b_count'],
                ])

        self.stdout.write(self.style.SUCCESS(f'База знаний экспортирована в {output_file}'))
        self.stdout.write(f'Записей: {len(data["knowledge_items"])}')