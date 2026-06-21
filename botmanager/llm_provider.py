"""
Модуль интеграции с LLM провайдерами для умного автоответчика

Поддерживаемые провайдеры:
- OpenAI (GPT-4, GPT-3.5)
- Anthropic (Claude)
- Локальные модели через OpenAI-совместимый API
- DeepSeek
- YandexGPT
- Groq (Llama, Mixtral, Gemma)
"""
import logging
import requests
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass
from abc import ABC, abstractmethod
import json

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Ответ от LLM"""
    text: str
    model: str
    tokens_used: int
    provider: str
    raw_response: Dict[str, Any] = None


class LLMProvider(ABC):
    """Базовый класс для LLM провайдеров"""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: str = None, **kwargs) -> Optional[LLMResponse]:
        """Генерирует ответ на основе промпта"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Проверяет доступность провайдера"""
        pass


class OpenAICompatibleProvider(LLMProvider):
    """
    Универсальный провайдер для OpenAI-совместимых API
    
    Работает с:
    - OpenAI (GPT-4, GPT-3.5-turbo)
    - DeepSeek
    - Локальными моделями (Ollama, LM Studio)
    - Любым OpenAI-совместимым API
    """
    
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-3.5-turbo",
        base_url: str = "https://api.openai.com/v1",
        max_tokens: int = 500,
        temperature: float = 0.7,
        timeout: int = 30
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip('/')
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
    
    def is_available(self) -> bool:
        """Проверяет доступность API"""
        try:
            headers = self._get_headers()
            response = requests.get(
                f"{self.base_url}/models",
                headers=headers,
                timeout=5
            )
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"OpenAI API недоступен: {e}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """Возвращает заголовки для запроса"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def generate(
        self, 
        prompt: str, 
        system_prompt: str = None,
        history: List[Dict[str, str]] = None,
        **kwargs
    ) -> Optional[LLMResponse]:
        """
        Генерирует ответ через OpenAI-совместимый API
        
        Args:
            prompt: Текст запроса пользователя
            system_prompt: Системный промпт
            history: История диалога [{"role": "user/assistant", "content": "..."}]
        
        Returns:
            LLMResponse или None при ошибке
        """
        messages = []
        
        # Добавляем системный промпт
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # Добавляем историю
        if history:
            messages.extend(history)
        
        # Добавляем текущий запрос
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": kwargs.get('max_tokens', self.max_tokens),
            "temperature": kwargs.get('temperature', self.temperature),
        }
        
        try:
            logger.debug(f"Отправка запроса к {self.base_url} с моделью {self.model}")
            logger.debug(f"Промпт: {prompt[:100]}...")
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
                timeout=self.timeout
            )
            
            logger.debug(f"Получен ответ: статус {response.status_code}")
            
            if response.status_code != 200:
                error_msg = f"API error {response.status_code}: {response.text}"
                logger.error(error_msg)
                
                # Детальный анализ ошибок
                if response.status_code == 401:
                    logger.error("Ошибка аутентификации: проверьте API ключ")
                elif response.status_code == 404:
                    logger.error(f"Ресурс не найден: проверьте URL {self.base_url}")
                elif response.status_code == 429:
                    logger.error("Превышен лимит запросов: попробуйте позже")
                elif response.status_code >= 500:
                    logger.error("Ошибка сервера провайдера")
                
                return None
            
            data = response.json()
            
            if 'choices' not in data or not data['choices']:
                logger.error(f"Неожиданный ответ API: {data}")
                return None
            
            if 'message' not in data['choices'][0]:
                logger.error(f"Нет поля 'message' в ответе: {data}")
                return None
            
            content = data['choices'][0]['message']['content']
            
            if not content or content.strip() == "":
                logger.error("Пустой ответ от LLM (content пустой)")
                return None
            
            tokens_used = data.get('usage', {}).get('total_tokens', 0)
            
            logger.info(f"Успешный ответ от {self.model}: {tokens_used} токенов")
            
            return LLMResponse(
                text=content,
                model=self.model,
                tokens_used=tokens_used,
                provider='openai_compatible',
                raw_response=data
            )
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout ({self.timeout} сек) при запросе к {self.base_url}")
            return None
        except requests.exceptions.ConnectionError:
            logger.error(f"Ошибка подключения к {self.base_url}")
            return None
        except json.JSONDecodeError:
            logger.error(f"Некорректный JSON в ответе от {self.base_url}")
            return None
        except Exception as e:
            logger.exception(f"Неожиданная ошибка при генерации ответа: {e}")
            return None


class DeepSeekProvider(OpenAICompatibleProvider):
    """Провайдер для DeepSeek API"""
    
    def __init__(self, api_key: str, model: str = "deepseek-chat", **kwargs):
        # Удаляем base_url из kwargs, если он там есть, чтобы избежать конфликта
        kwargs.pop('base_url', None)
        super().__init__(
            api_key=api_key,
            model=model,
            base_url="https://api.deepseek.com/v1",
            **kwargs
        )
        self.provider_name = 'deepseek'


class YandexGPTProvider(LLMProvider):
    """Провайдер для YandexGPT API"""
    
    def __init__(
        self,
        api_key: str,
        folder_id: str,
        model: str = "yandexgpt-lite",
        max_tokens: int = 500,
        temperature: float = 0.7,
        timeout: int = 30
    ):
        self.api_key = api_key
        self.folder_id = folder_id
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
    
    def is_available(self) -> bool:
        """Проверяет доступность API"""
        return bool(self.api_key and self.folder_id)
    
    def generate(
        self,
        prompt: str,
        system_prompt: str = None,
        history: List[Dict[str, str]] = None,
        **kwargs
    ) -> Optional[LLMResponse]:
        """Генерирует ответ через YandexGPT API"""
        
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "text": system_prompt})
        
        if history:
            for msg in history:
                messages.append({
                    "role": msg["role"],
                    "text": msg["content"]
                })
        
        messages.append({"role": "user", "text": prompt})
        
        payload = {
            "modelUri": f"gpt://{self.folder_id}/{self.model}",
            "completionOptions": {
                "stream": False,
                "temperature": kwargs.get('temperature', self.temperature),
                "maxTokens": str(kwargs.get('max_tokens', self.max_tokens))
            },
            "messages": messages
        }
        
        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(
                "https://llm.api.cloud.yandex.net/foundationModels/v1/completion",
                headers=headers,
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"YandexGPT API error: {response.status_code} - {response.text}")
                return None
            
            data = response.json()
            
            if 'result' not in data or 'alternatives' not in data['result']:
                logger.error(f"Unexpected YandexGPT response: {data}")
                return None
            
            content = data['result']['alternatives'][0]['message']['text']
            tokens_used = data['result'].get('usage', {}).get('totalTokens', 0)
            
            return LLMResponse(
                text=content,
                model=self.model,
                tokens_used=int(tokens_used),
                provider='yandexgpt',
                raw_response=data
            )
            
        except Exception as e:
            logger.exception(f"Ошибка при генерации ответа YandexGPT: {e}")
            return None


class GroqProvider(OpenAICompatibleProvider):
    """Провайдер для Groq API"""
    
    def __init__(self, api_key: str, model: str = "llama3-70b-8192", **kwargs):
        # Удаляем base_url из kwargs, если он там есть, чтобы избежать конфликта
        kwargs.pop('base_url', None)
        super().__init__(
            api_key=api_key,
            model=model,
            base_url="https://api.groq.com/openai/v1",
            **kwargs
        )
        self.provider_name = 'groq'


class LLMProviderFactory:
    """Фабрика для создания LLM провайдеров"""
    
    PROVIDERS = {
        'openai': {
            'class': OpenAICompatibleProvider,
            'default_url': 'https://api.openai.com/v1',
            'default_model': 'gpt-3.5-turbo'
        },
        'deepseek': {
            'class': DeepSeekProvider,
            'default_url': 'https://api.deepseek.com/v1',
            'default_model': 'deepseek-chat'
        },
        'yandex': {
            'class': YandexGPTProvider,
            'default_model': 'yandexgpt-lite'
        },
        'groq': {
            'class': GroqProvider,
            'default_url': 'https://api.groq.com/openai/v1',
            'default_model': 'llama3-70b-8192'
        },
        'custom': {
            'class': OpenAICompatibleProvider,
        }
    }
    
    @classmethod
    def create(
        cls,
        provider_type: str,
        api_key: str,
        model: str = None,
        base_url: str = None,
        folder_id: str = None,
        **kwargs
    ) -> Optional[LLMProvider]:
        """
        Создаёт LLM провайдер по типу
        
        Args:
            provider_type: Тип провайдера (openai, deepseek, yandex, custom)
            api_key: API ключ
            model: Название модели
            base_url: Базовый URL (для custom)
            folder_id: ID папки (для Yandex)
            **kwargs: Дополнительные параметры
        
        Returns:
            LLMProvider или None
        """
        if provider_type not in cls.PROVIDERS:
            logger.error(f"Неизвестный тип провайдера: {provider_type}")
            return None
        
        config = cls.PROVIDERS[provider_type]
        provider_class = config['class']
        
        # Устанавливаем значения по умолчанию
        if model is None:
            model = config.get('default_model', 'gpt-3.5-turbo')
        
        try:
            if provider_type == 'yandex':
                if not folder_id:
                    logger.error("folder_id обязателен для YandexGPT")
                    return None
                return provider_class(
                    api_key=api_key,
                    folder_id=folder_id,
                    model=model,
                    **kwargs
                )
            else:
                if base_url is None:
                    base_url = config.get('default_url', 'https://api.openai.com/v1')
                
                return provider_class(
                    api_key=api_key,
                    model=model,
                    base_url=base_url,
                    **kwargs
                )
        except Exception as e:
            logger.exception(f"Ошибка создания провайдера {provider_type}: {e}")
            return None


def get_llm_provider_from_settings(bot_settings) -> Optional[LLMProvider]:
    """
    Создаёт LLM провайдер из настроек бота
    
    Args:
        bot_settings: Объект BotSettings с настройками LLM
    
    Returns:
        LLMProvider или None
    """
    from django.conf import settings
    
    if not bot_settings.llm_enabled:
        return None
    
    # Получаем API ключ из настроек Django в зависимости от провайдера
    provider = bot_settings.llm_provider or 'groq'
    
    api_key = None
    if provider == 'groq':
        api_key = getattr(settings, 'GROQ_API_KEY', None)
    elif provider == 'openai':
        api_key = getattr(settings, 'OPENAI_API_KEY', None)
    elif provider == 'deepseek':
        api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)
    elif provider == 'yandex':
        api_key = getattr(settings, 'YANDEX_API_KEY', None)
    
    if not api_key:
        logger.warning(f"LLM включён, но API ключ для {provider} не настроен в settings.py")
        return None
    
    return LLMProviderFactory.create(
        provider_type=provider,
        api_key=api_key,
        model=bot_settings.llm_model,
        base_url=bot_settings.llm_base_url,
        folder_id=bot_settings.llm_folder_id,
        max_tokens=bot_settings.llm_max_tokens,
        temperature=bot_settings.llm_temperature
    )
