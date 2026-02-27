from typing import List, Dict, Any
import os
import json
from openai import OpenAI
import anthropic
from concurrent.futures import ThreadPoolExecutor
from .base import BaseClassifier


class ApiClassifier(BaseClassifier):
    def __init__(self, categories: List[str] = None, provider: str = 'openai'):
        self.categories = categories or [
            'технологии', 'новости', 'образование', 'развлечения',
            'бизнес', 'наука', 'здоровье', 'путешествия', 'еда', 'финансы', 'разное'
        ]
        self.provider = provider
        self.client = self._init_client()
    
    def _init_client(self):
        if self.provider == 'openai':
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                print("OPENAI_API_KEY не найден в .env")
                return None
            return OpenAI(api_key=api_key)
        elif self.provider == 'anthropic':
            api_key = os.getenv('ANTHROPIC_API_KEY')
            if not api_key:
                print("ANTHROPIC_API_KEY не найден в .env")
                return None
            return anthropic.Anthropic(api_key=api_key)
        return None
    
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        if self.client is None:
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_unavailable'
            }
        
        title = kwargs.get('title', '')
        description = kwargs.get('description', '')
        
        categories_str = ', '.join(self.categories)
        
        if self.provider == 'openai':
            return self._classify_openai(text, url, title, description, categories_str)
        elif self.provider == 'anthropic':
            return self._classify_anthropic(text, url, title, description, categories_str)
        else:
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_unavailable'
            }
    
    def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """
        Классифицирует список элементов батчем с использованием параллельных API запросов.
        """
        if self.client is None:
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'api_unavailable'
                }
                for _ in items
            ]
        
        if self.provider == 'openai':
            return self._classify_batch_openai(items)
        elif self.provider == 'anthropic':
            return self._classify_batch_anthropic(items)
        else:
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'api_unavailable'
                }
                for _ in items
            ]
    
    def _classify_openai(self, text: str, url: str, title: str, description: str, categories_str: str) -> Dict[str, Any]:
        prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {url}
Заголовок: {title}
Описание: {description}
Текст сообщения: {text}

Ответь только категорией одним словом."""
        
        try:
            response = self.client.chat.completions.create(
                model='gpt-4o-mini',
                messages=[{'role': 'user', 'content': prompt}],
                max_tokens=50,
                temperature=0.3
            )
            
            result = str(response.choices[0].message.content).strip().lower()
            
            if result not in self.categories:
                result = 'разное'
            
            return {
                'category': result,
                'confidence': 0.95,
                'method': 'api_openai'
            }
        except Exception as e:
            print(f"Ошибка OpenAI API: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
    
    def _classify_anthropic(self, text: str, url: str, title: str, description: str, categories_str: str) -> Dict[str, Any]:
        prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {url}
Заголовок: {title}
Описание: {description}
Текст сообщения: {text}

Ответь только категорией одним словом."""
        
        try:
            response = self.client.messages.create(
                model='claude-3-5-sonnet-20241022',
                max_tokens=50,
                messages=[{'role': 'user', 'content': prompt}]
            )
            
            result = str(response.content[0].text).strip().lower()
            
            if result not in self.categories:
                result = 'разное'
            
            return {
                'category': result,
                'confidence': 0.95,
                'method': 'api_anthropic'
            }
        except Exception as e:
            print(f"Ошибка Anthropic API: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
    
    def _classify_batch_openai(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Классифицирует батчем с использованием OpenAI API.
        Использует параллельные запросы через ThreadPoolExecutor.
        """
        categories_str = ', '.join(self.categories)
        
        def classify_single(item):
            prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {item.get('url', '')}
Заголовок: {item.get('title', '')}
Описание: {item.get('description', '')}
Текст сообщения: {item.get('text', '')}

Ответь только категорией одним словом."""
            
            try:
                response = self.client.chat.completions.create(
                    model='gpt-4o-mini',
                    messages=[{'role': 'user', 'content': prompt}],
                    max_tokens=50,
                    temperature=0.3
                )
                
                result = str(response.choices[0].message.content).strip().lower()
                
                if result not in self.categories:
                    result = 'разное'
                
                return {
                    'category': result,
                    'confidence': 0.95,
                    'method': 'api_openai'
                }
            except Exception as e:
                print(f"Ошибка OpenAI API: {e}")
                return {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'api_error'
                }
        
        # Используем ThreadPoolExecutor для параллельных запросов
        max_workers = 5
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(classify_single, items))
        
        return results
    
    def _classify_batch_anthropic(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Классифицирует батчем с использованием Anthropic API.
        """
        categories_str = ', '.join(self.categories)
        
        def classify_single(item):
            prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {item.get('url', '')}
Заголовок: {item.get('title', '')}
Описание: {item.get('description', '')}
Текст сообщения: {item.get('text', '')}

Ответь только категорией одним словом."""
            
            try:
                response = self.client.messages.create(
                    model='claude-3-5-sonnet-20241022',
                    max_tokens=50,
                    messages=[{'role': 'user', 'content': prompt}]
                )
                
                result = str(response.content[0].text).strip().lower()
                
                if result not in self.categories:
                    result = 'разное'
                
                return {
                    'category': result,
                    'confidence': 0.95,
                    'method': 'api_anthropic'
                }
            except Exception as e:
                print(f"Ошибка Anthropic API: {e}")
                return {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'api_error'
                }
        
        max_workers = 5
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(classify_single, items))
        
        return results