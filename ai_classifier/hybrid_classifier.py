from typing import List, Dict, Any
from .local_classifier import LocalClassifier
from .api_classifier import ApiClassifier
from .base import BaseClassifier


class HybridClassifier(BaseClassifier):
    def __init__(
        self,
        categories: List[str] = None,
        api_provider: str = 'openai',
        confidence_threshold: float = 0.7,
        use_cache: bool = True
    ):
        self.categories = categories or [
            'технологии', 'новости', 'образование', 'развлечения',
            'бизнес', 'наука', 'здоровье', 'путешествия', 'еда', 'финансы', 'разное'
        ]
        self.local_classifier = LocalClassifier(self.categories)
        self.api_classifier = ApiClassifier(self.categories, api_provider)
        self.confidence_threshold = confidence_threshold
        self.use_cache = use_cache
        self.cache = {}
    
    def train(self, data: List[Dict[str, Any]]) -> None:
        self.local_classifier.train(data)
    
    def save_model(self, path: str) -> None:
        self.local_classifier.save_model(path)
    
    def load_model(self, path: str) -> None:
        try:
            self.local_classifier.load_model(path)
        except FileNotFoundError:
            print("Локальная модель не найдена. API будет использоваться как основной классификатор.")
    
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        cache_key = self._get_cache_key(text, url, kwargs)
        
        if self.use_cache and cache_key in self.cache:
            return self.cache[cache_key]
        
        local_result = self._try_local_classification(text, url, **kwargs)
        
        if (local_result['method'] == 'none' or 
            local_result['confidence'] < self.confidence_threshold):
            api_result = self._try_api_classification(text, url, **kwargs)
            
            if api_result['confidence'] > local_result['confidence']:
                result = api_result
            else:
                result = local_result
        else:
            result = local_result
        
        if self.use_cache:
            self.cache[cache_key] = result
        
        return result
    
    def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """
        Классифицирует список элементов батчем, комбинируя локальную и API классификацию.
        """
        # Проверяем кэш для каждого элемента
        cache_keys = [self._get_cache_key(
            item.get('text', ''),
            item.get('url', ''),
            {'title': item.get('title', '')}
        ) for item in items]
        
        results = []
        items_to_classify = []
        indices_to_classify = []
        
        # Возвращаем результаты из кэша
        for idx, cache_key in enumerate(cache_keys):
            if self.use_cache and cache_key in self.cache:
                results.append(self.cache[cache_key])
            else:
                results.append(None)
                items_to_classify.append(items[idx])
                indices_to_classify.append(idx)
        
        if not items_to_classify:
            return results
        
        # Локальная классификация батчем
        local_results = self._try_local_batch(items_to_classify)
        
        # API классификация для элементов с низким confidence
        items_for_api = []
        api_indices = []
        for idx, (local_result, item) in enumerate(zip(local_results, items_to_classify)):
            if (local_result['method'] == 'none' or 
                local_result['confidence'] < self.confidence_threshold):
                items_for_api.append(item)
                api_indices.append(idx)
        
        api_results = {}
        if items_for_api:
            api_results_batch = self._try_api_batch(items_for_api)
            api_results = {idx: result for idx, result in zip(api_indices, api_results_batch)}
        
        # Комбинируем результаты
        for idx, (local_result, item) in enumerate(zip(local_results, items_to_classify)):
            if idx in api_results:
                api_result = api_results[idx]
                if api_result['confidence'] > local_result['confidence']:
                    result = api_result
                else:
                    result = local_result
            else:
                result = local_result
            
            # Сохраняем в кэш
            cache_key = cache_keys[indices_to_classify[idx]]
            if self.use_cache:
                self.cache[cache_key] = result
            
            results[indices_to_classify[idx]] = result
        
        return results
    
    def _try_local_classification(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        try:
            return self.local_classifier.classify(text, url, **kwargs)
        except Exception as e:
            print(f"Ошибка локальной классификации: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'none'
            }
    
    def _try_api_classification(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        try:
            return self.api_classifier.classify(text, url, **kwargs)
        except Exception as e:
            print(f"Ошибка API классификации: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
    
    def _try_local_batch(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Пытается классифицировать батчем локально.
        """
        try:
            return self.local_classifier.classify_batch(items)
        except Exception as e:
            print(f"Ошибка локальной пакетной классификации: {e}")
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'none'
                }
                for _ in items
            ]
    
    def _try_api_batch(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Пытается классифицировать батчем через API.
        """
        try:
            return self.api_classifier.classify_batch(items)
        except Exception as e:
            print(f"Ошибка API пакетной классификации: {e}")
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'api_error'
                }
                for _ in items
            ]
    
    def _get_cache_key(self, text: str, url: str, kwargs: Dict[str, Any]) -> str:
        key_parts = [url]
        if text:
            key_parts.append(text[:100])
        if kwargs.get('title'):
            key_parts.append(kwargs['title'][:50])
        return '|'.join(key_parts)
    
    def clear_cache(self):
        self.cache = {}
        print("Кэш очищен")