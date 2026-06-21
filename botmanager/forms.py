from django import forms

from .models import TelegramBot, CRMIntegration, BotSettings, KnowledgeBase, KnowledgeBaseCategory


class TelegramBotForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.owner = kwargs.pop('owner', None)
        super().__init__(*args, **kwargs)

    class Meta:
        model = TelegramBot
        fields = ['name', 'token', 'payment_provider_token']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Puzzlebot Pro'}),
            'token': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11'}),
            'payment_provider_token': forms.TextInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Токен от @BotFather (оставьте пустым для Telegram Stars)'
            }),
        }
        labels = {
            'payment_provider_token': 'Платёжный токен (опционально)',
        }
        help_texts = {
            'payment_provider_token': 'Получите токен через @BotFather → /mybots → Payments. Для оплаты через Telegram Stars оставьте пустым.',
        }

    def save(self, commit=True):
        bot = super().save(commit=False)
        if self.owner is not None:
            bot.owner = self.owner
        if commit:
            bot.save()
        return bot


class CRMIntegrationForm(forms.ModelForm):
    class Meta:
        model = CRMIntegration
        fields = ['name', 'webhook_url', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Моя интеграция Bitrix24'}),
            'webhook_url': forms.URLInput(attrs={
                'class': 'form-control', 
                'placeholder': 'https://ваш-домен.bitrix24.ru/rest/1/ваш_токен/'
            }),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'name': 'Название интеграции',
            'webhook_url': 'Webhook URL',
            'is_active': 'Активна',
        }
        help_texts = {
            'webhook_url': '''
                <strong>Как получить Webhook URL:</strong><br>
                1. Откройте ваш Bitrix24<br>
                2. Перейдите в "Приложения" → "Вебхуки" → "Входящий вебхук"<br>
                3. Нажмите "Добавить вебхук"<br>
                4. Выберите права: <strong>CRM (crm)</strong><br>
                5. Скопируйте URL вида: https://ваш-домен.bitrix24.ru/rest/1/ваш_токен/<br>
                <br>
                <em>Примечание: Метод crm.lead.add будет добавлен автоматически</em>
            ''',
        }


class BotSettingsForm(forms.ModelForm):
    """Форма настроек автоответчика"""
    
    class Meta:
        model = BotSettings
        fields = [
            'auto_reply_enabled',
            'response_mode',
            'default_reply',
            'context_enabled',
            'max_history_messages',
            'knowledge_confidence_threshold',
        ]
        widgets = {
            'auto_reply_enabled': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'response_mode': forms.Select(attrs={'class': 'form-select'}),
            'default_reply': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'context_enabled': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'max_history_messages': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 50}),
            'knowledge_confidence_threshold': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 1, 'step': 0.1}),
        }
        labels = {
            'auto_reply_enabled': 'Автоответчик включён',
            'response_mode': 'Режим ответов',
            'default_reply': 'Ответ по умолчанию',
            'context_enabled': 'Учитывать контекст диалога',
            'max_history_messages': 'Макс. сообщений в истории',
            'knowledge_confidence_threshold': 'Порог уверенности (0.0-1.0)',
        }


class LLMSettingsForm(forms.ModelForm):
    """Форма настроек LLM"""
    
    class Meta:
        model = BotSettings
        fields = [
            'llm_enabled',
            'llm_provider',
            'llm_model',
            'llm_system_prompt',
            'llm_max_tokens',
            'llm_temperature',
            'fallback_to_llm',
        ]
        widgets = {
            'llm_enabled': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'llm_provider': forms.Select(attrs={'class': 'form-select'}),
            'llm_model': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'llama-3.3-70b-versatile'}),
            'llm_system_prompt': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'llm_max_tokens': forms.NumberInput(attrs={'class': 'form-control', 'min': 50, 'max': 4000}),
            'llm_temperature': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 1, 'step': 0.1}),
            'fallback_to_llm': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'llm_enabled': 'Включить умный автоответчик',
            'llm_provider': 'Провайдер',
            'llm_model': 'Модель',
            'llm_system_prompt': 'Системный промпт',
            'llm_max_tokens': 'Макс. токенов',
            'llm_temperature': 'Temperature',
            'fallback_to_llm': 'Fallback на LLM (если нет ответа в базе знаний)',
        }
        help_texts = {
            'llm_enabled': 'Включить автоматические ответы с помощью искусственного интеллекта',
            'llm_provider': 'API ключ настраивается в settings.py',
            'llm_model': 'Groq: llama-3.3-70b-versatile, llama-3.1-70b-versatile, mixtral-8x7b-32768, gemma2-9b-it',
            'llm_temperature': '0 = точные ответы, 1 = креативные ответы',
            'llm_system_prompt': 'Инструкция для AI о том, как отвечать пользователям',
        }


class KnowledgeBaseCategoryForm(forms.ModelForm):
    """Форма категории базы знаний"""
    
    class Meta:
        model = KnowledgeBaseCategory
        fields = ['name', 'description', 'order']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'name': 'Название категории',
            'description': 'Описание',
            'order': 'Порядок',
        }


class KnowledgeBaseForm(forms.ModelForm):
    """Форма записи базы знаний"""
    
    class Meta:
        model = KnowledgeBase
        fields = [
            'category',
            'question',
            'keywords',
            'answer',
            'answer_variant_b',
            'priority',
            'is_active',
            'exact_match',
            'tags',
            'ab_test_enabled',
        ]
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'question': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Какой у вас вопрос?'}),
            'keywords': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'вопрос, цена, стоимость'}),
            'answer': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'answer_variant_b': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'priority': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'exact_match': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'faq, pricing, support'}),
            'ab_test_enabled': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'category': 'Категория',
            'question': 'Вопрос/тема',
            'keywords': 'Ключевые слова',
            'answer': 'Ответ',
            'answer_variant_b': 'Вариант ответа B (для A/B тестирования)',
            'priority': 'Приоритет',
            'is_active': 'Активно',
            'exact_match': 'Точное совпадение',
            'tags': 'Теги',
            'ab_test_enabled': 'Включить A/B тестирование',
        }
        help_texts = {
            'keywords': 'Ключевые слова через запятую. Используются для поиска подходящего ответа.',
            'answer_variant_b': 'Если включено A/B тестирование, будет случайно показываться вариант A или B.',
            'priority': 'Выше число = выше приоритет. Записи с более высоким приоритетом предлагаются первыми.',
        }
    
    def __init__(self, *args, **kwargs):
        bot = kwargs.pop('bot', None)
        super().__init__(*args, **kwargs)
        
        if bot:
            # Фильтруем категории по боту
            self.fields['category'].queryset = KnowledgeBaseCategory.objects.filter(bot=bot)
            self.fields['category'].empty_label = '-- Без категории --'


class KnowledgeBaseImportForm(forms.Form):
    """Форма импорта базы знаний"""
    import_file = forms.FileField(
        label='Файл для импорта',
        help_text='JSON или CSV файл с базой знаний'
    )
    format = forms.ChoiceField(
        choices=[('json', 'JSON'), ('csv', 'CSV')],
        initial='json',
        label='Формат файла'
    )
    update_existing = forms.BooleanField(
        required=False,
        initial=False,
        label='Обновить существующие записи',
        help_text='Если запись с таким вопросом уже существует, она будет обновлена'
    )
    
    def __init__(self, *args, **kwargs):
        self.bot = kwargs.pop('bot', None)
        super().__init__(*args, **kwargs)
    
    def save(self):
        import json
        import csv
        from io import TextIOWrapper
        from .models import KnowledgeBase, KnowledgeBaseCategory
        
        import_file = self.cleaned_data['import_file']
        import_format = self.cleaned_data['format']
        update_existing = self.cleaned_data['update_existing']
        
        imported_count = 0
        
        if import_format == 'json':
            # Импорт JSON
            data = json.load(TextIOWrapper(import_file.file, encoding='utf-8'))
            
            # Импорт категорий
            category_map = {}
            for cat_data in data.get('categories', []):
                category, created = KnowledgeBaseCategory.objects.get_or_create(
                    bot=self.bot,
                    name=cat_data['name'],
                    defaults={
                        'description': cat_data.get('description', ''),
                        'order': cat_data.get('order', 0),
                    }
                )
                category_map[cat_data['id']] = category.id
            
            # Импорт записей
            for item_data in data.get('knowledge_items', []):
                category_id = category_map.get(item_data.get('category_id'))
                
                defaults = {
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
                    item, created = KnowledgeBase.objects.update_or_create(
                        bot=self.bot,
                        question=item_data['question'],
                        defaults=defaults
                    )
                else:
                    item, created = KnowledgeBase.objects.get_or_create(
                        bot=self.bot,
                        question=item_data['question'],
                        defaults=defaults
                    )
                
                if category_id:
                    item.category_id = category_id
                    item.save()
                
                if created:
                    imported_count += 1
        
        else:
            # Импорт CSV
            reader = csv.DictReader(TextIOWrapper(import_file.file, encoding='utf-8'))
            
            for row in reader:
                # Получаем или создаём категорию
                category = None
                if row.get('Категория') and row['Категория'] != 'Без категории':
                    category, _ = KnowledgeBaseCategory.objects.get_or_create(
                        bot=self.bot,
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
                    item, created = KnowledgeBase.objects.update_or_create(
                        bot=self.bot,
                        question=row['Вопрос'],
                        defaults=defaults
                    )
                else:
                    item, created = KnowledgeBase.objects.get_or_create(
                        bot=self.bot,
                        question=row['Вопрос'],
                        defaults=defaults
                    )
                
                if category:
                    item.category = category
                    item.save()
                
                if created:
                    imported_count += 1
        
        return imported_count