"""
Модуль умного автоответчика для Puzzlebot

Поддерживает три режима работы:
1. База знаний - ответы из предустановленной базы
2. LLM - генерация ответов с помощью языковых моделей
3. Гибридный - сначала база знаний, затем LLM
"""
import logging
import re
import random
from difflib import SequenceMatcher
from django.utils import timezone
from typing import Optional, Tuple

from .models import (
    KnowledgeBase, 
    AIDialogSession, 
    BotSettings, 
    BotUser, 
    AIResponseLog,
    TelegramBot
)
from .llm_provider import get_llm_provider_from_settings, LLMResponse

logger = logging.getLogger(__name__)


class AIResponder:
    """Класс для интеллектуального ответа на сообщения пользователей"""
    
    def __init__(self, bot: TelegramBot):
        self.bot = bot
        self.settings = self._get_settings()
        self.llm_provider = None
        
        # Инициализируем LLM если включён
        if self.settings.llm_enabled:
            self.llm_provider = get_llm_provider_from_settings(self.settings)
            if self.llm_provider:
                logger.info(f"LLM провайдер инициализирован для бота {bot.name}")
            else:
                logger.warning(f"Не удалось инициализировать LLM для бота {bot.name}")
    
    def _get_settings(self) -> BotSettings:
        """Получает или создаёт настройки бота"""
        settings, created = BotSettings.objects.get_or_create(
            bot=self.bot,
            defaults={
                'auto_reply_enabled': True,
                'default_reply': "Спасибо за сообщение! Я передам ваш вопрос администратору.",
                'welcome_message': "Привет! Я умный бот. Задайте мне вопрос, и я постараюсь помочь!",
            }
        )
        return settings
    
    def get_or_create_session(self, bot_user: BotUser) -> AIDialogSession:
        """Получает или создаёт сессию диалога"""
        session, created = AIDialogSession.objects.get_or_create(
            bot_user=bot_user
        )
        return session
    
    def find_best_match(self, text: str) -> Tuple[Optional[KnowledgeBase], float]:
        """
        Находит лучший ответ из базы знаний
        
        Args:
            text: Текст сообщения пользователя
            
        Returns:
            (knowledge_item, confidence) или (None, 0)
        """
        text_lower = text.lower().strip()
        
        # Получаем активные записи базы знаний для этого бота
        knowledge_items = KnowledgeBase.objects.filter(
            bot=self.bot,
            is_active=True
        ).select_related('category').order_by('-priority')
        
        best_match = None
        best_score = 0
        
        for item in knowledge_items:
            score = self._calculate_match_score(text_lower, item)
            
            if score > best_score:
                best_score = score
                best_match = item
        
        # Возвращаем только если уверенность достаточная
        threshold = self.settings.knowledge_confidence_threshold
        if best_score >= threshold:
            return best_match, best_score
        
        return None, 0
    
    def _calculate_match_score(self, text: str, knowledge_item: KnowledgeBase) -> float:
        """
        Вычисляет степень совпадения текста с записью базы знаний
        
        Учитывает:
        - Точное совпадение
        - Ключевые слова
        - Похожие фразы
        """
        # Если включено точное совпадение
        if knowledge_item.exact_match:
            if text == knowledge_item.question.lower().strip():
                return 1.0
            # Проверяем ключевые слова на точное совпадение
            for keyword in knowledge_item.get_keywords_list():
                if text == keyword:
                    return 0.95
            return 0
        
        score = 0
        
        # 1. Проверка ключевых слов (самый важный фактор)
        keywords = knowledge_item.get_keywords_list()
        if keywords:
            matched_keywords = 0
            for keyword in keywords:
                if keyword in text:
                    matched_keywords += 1
                else:
                    # Проверяем похожесть (для опечаток)
                    words = text.split()
                    for word in words:
                        if self._similarity(word, keyword) > 0.8:
                            matched_keywords += 0.5
                            break
            
            if matched_keywords > 0:
                # Нормализуем score по количеству ключевых слов
                keyword_score = min(1.0, matched_keywords / len(keywords))
                score = max(score, keyword_score * 0.9)  # До 90% за ключевые слова
        
        # 2. Проверка похожести с вопросом
        question_similarity = self._similarity(text, knowledge_item.question.lower())
        if question_similarity > 0.7:
            score = max(score, question_similarity * 0.8)
        
        # 3. Проверка содержания вопроса в тексте
        question_words = knowledge_item.question.lower().split()
        if len(question_words) > 1:
            words_in_text = sum(1 for w in question_words if w in text)
            if words_in_text > 0:
                containment_score = words_in_text / len(question_words)
                score = max(score, containment_score * 0.7)
        
        return score
    
    def _similarity(self, a: str, b: str) -> float:
        """Вычисляет схожесть двух строк"""
        return SequenceMatcher(None, a, b).ratio()
    
    def generate_response(self, bot_user: BotUser, user_message: str) -> Tuple[Optional[str], Optional[KnowledgeBase], str]:
        """
        Генерирует ответ на сообщение пользователя
        
        Args:
            bot_user: Пользователь бота
            user_message: Текст сообщения
            
        Returns:
            (response_text, matched_knowledge, source)
            source: 'knowledge_base', 'llm', 'default'
        """
        # Проверяем, включен ли автоответчик
        if not self.settings.auto_reply_enabled:
            return None, None, 'disabled'
        
        # Получаем или создаём сессию
        session = self.get_or_create_session(bot_user)
        
        # Добавляем сообщение пользователя в историю
        if self.settings.context_enabled:
            session.add_message('user', user_message, self.settings.max_history_messages)
        
        response = None
        matched_knowledge = None
        source = 'default'
        confidence = 0
        
        # Определяем режим работы
        mode = self.settings.response_mode
        
        if mode == 'knowledge_base':
            # Только база знаний
            matched_knowledge, confidence = self.find_best_match(user_message)
            if matched_knowledge:
                response = self._format_response(
                    matched_knowledge.get_random_answer(), 
                    bot_user, 
                    confidence
                )
                source = 'knowledge_base'
                matched_knowledge.increment_use_count()
                
        elif mode == 'llm':
            # Только LLM
            response = self._generate_llm_response(bot_user, user_message, session)
            if response:
                source = 'llm'
                
        else:  # hybrid
            # Сначала пробуем базу знаний
            matched_knowledge, confidence = self.find_best_match(user_message)
            
            if matched_knowledge:
                response = self._format_response(
                    matched_knowledge.get_random_answer(),
                    bot_user,
                    confidence
                )
                source = 'knowledge_base'
                matched_knowledge.increment_use_count()
            elif self.settings.fallback_to_llm and self.llm_provider:
                # Fallback на LLM
                response = self._generate_llm_response(bot_user, user_message, session)
                if response:
                    source = 'llm'
        
        # Если не нашли ответ - используем дефолтный
        if not response:
            response = self._format_response(self.settings.default_reply, bot_user, 0)
            source = 'default'
        
        # Обновляем сессию
        if self.settings.context_enabled and response:
            session.add_message('bot', response, self.settings.max_history_messages)
        session.save()
        
        # Логируем ответ
        self._log_response(bot_user, user_message, response, source, matched_knowledge, confidence)
        
        return response, matched_knowledge, source
    
    def _generate_llm_response(
        self, 
        bot_user: BotUser, 
        user_message: str,
        session: AIDialogSession
    ) -> Optional[str]:
        """Генерирует ответ с помощью LLM"""
        
        if not self.llm_provider:
            logger.warning("LLM провайдер не инициализирован")
            return None
        
        logger.info(f"Генерация LLM ответа для бота {self.bot.name}, пользователь {bot_user.telegram_id}")
        logger.debug(f"Сообщение пользователя: {user_message[:100]}...")
        
        # Формируем системный промпт
        system_prompt = self.settings.get_effective_system_prompt()
        
        # Добавляем информацию о пользователе
        user_info = f"\n\nИнформация о пользователе:\n"
        user_info += f"- Имя: {bot_user.first_name or 'Не указано'}\n"
        if bot_user.username:
            user_info += f"- Username: @{bot_user.username}\n"
        user_info += f"- ID: {bot_user.telegram_id}"
        
        full_system_prompt = system_prompt + user_info
        
        logger.debug(f"Системный промпт: {full_system_prompt[:200]}...")
        
        # Получаем историю диалога
        history = []
        if self.settings.context_enabled:
            context = session.get_context(max_messages=5)
            for msg in context:
                # Конвертируем 'bot' в 'assistant' для OpenAI API
                role = msg['role']
                if role == 'bot':
                    role = 'assistant'
                history.append({
                    "role": role,
                    "content": msg['text']
                })
            logger.debug(f"История диалога: {len(history)} сообщений")
        
        # Генерируем ответ
        try:
            logger.info(f"Отправка запроса к LLM провайдеру {self.settings.llm_provider}")
            
            llm_response = self.llm_provider.generate(
                prompt=user_message,
                system_prompt=full_system_prompt,
                history=history if history else None
            )
            
            if llm_response:
                # Логируем использование токенов
                logger.info(
                    f"LLM ответ получен: bot={self.bot.name}, "
                    f"model={llm_response.model}, "
                    f"tokens={llm_response.tokens_used}"
                )
                
                # Сохраняем информацию о модели в сессии
                session.last_matched_knowledge = None
                session.save(update_fields=['last_matched_knowledge'])
                
                return llm_response.text
            else:
                logger.error("Пустой ответ от LLM провайдера")
                logger.error(f"Проверьте настройки LLM для бота {self.bot.name}:")
                logger.error(f"  - Провайдер: {self.settings.llm_provider}")
                logger.error(f"  - Модель: {self.settings.llm_model}")
                logger.error(f"  - API ключ настроен в settings.py")
                
        except Exception as e:
            logger.exception(f"Ошибка генерации LLM ответа: {e}")
            logger.error(f"Детали ошибки для бота {self.bot.name}:")
            logger.error(f"  - Провайдер: {self.settings.llm_provider}")
            logger.error(f"  - Модель: {self.settings.llm_model}")
            logger.error(f"  - Base URL: {self.settings.llm_base_url}")
        
        return None
    
    def _format_response(self, template: str, bot_user: BotUser, confidence: float) -> str:
        """Форматирует ответ с подстановкой переменных"""
        # Поддерживаемые переменные
        variables = {
            '{name}': bot_user.first_name or 'пользователь',
            '{username}': bot_user.username or f'user_{bot_user.telegram_id}',
            '{bot_name}': self.bot.name,
            '{confidence}': f'{confidence:.0%}',
        }
        
        result = template
        for var, value in variables.items():
            result = result.replace(var, value)
        
        return result
    
    def _log_response(
        self,
        bot_user: BotUser,
        user_message: str,
        bot_response: str,
        source: str,
        matched_knowledge: Optional[KnowledgeBase],
        confidence: float
    ):
        """Логирует ответ для аналитики"""
        try:
            AIResponseLog.objects.create(
                bot=self.bot,
                bot_user=bot_user,
                user_message=user_message[:500],  # Ограничиваем длину
                bot_response=bot_response[:2000],
                response_source=source,
                matched_knowledge=matched_knowledge,
                confidence_score=confidence if source == 'knowledge_base' else None,
            )
        except Exception as e:
            logger.warning(f"Не удалось сохранить лог ответа: {e}")
    
    def get_contextual_response(self, bot_user: BotUser, user_message: str) -> Tuple[Optional[str], Optional[KnowledgeBase], str]:
        """
        Генерирует контекстный ответ, учитывая историю диалога
        
        Используется для более сложных сценариев, когда ответ зависит
        от предыдущих сообщений
        """
        # Сейчас это алиас для generate_response
        # Можно расширить логикой для контекстных ответов
        return self.generate_response(bot_user, user_message)


def process_user_message(bot: TelegramBot, bot_user: BotUser, message_text: str) -> Tuple[Optional[str], Optional[KnowledgeBase], str]:
    """
    Главная функция для обработки сообщения пользователя
    
    Используется в webhook_handlers.py
    
    Returns:
        (response_text, matched_knowledge, source)
    """
    responder = AIResponder(bot)
    return responder.generate_response(bot_user, message_text)
