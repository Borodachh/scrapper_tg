from abc import ABC, abstractmethod
from typing import List, Dict, Any


class BaseClassifier(ABC):
    def __init__(self, categories: List[str]):
        self.categories = categories

    @abstractmethod
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        pass

    @abstractmethod
    def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """
        Классифицирует список элементов батчем.
        
        Args:
            items: Список словарей с ключами 'text', 'url', 'title', 'description'
            **kwargs: Дополнительные параметры
            
        Returns:
            Список словарей с ключами 'category', 'confidence', 'method'
        """
        pass

    @abstractmethod
    def train(self, data: List[Dict[str, Any]]) -> None:
        pass

    @abstractmethod
    def save_model(self, path: str) -> None:
        pass

    @abstractmethod
    def load_model(self, path: str) -> None:
        pass