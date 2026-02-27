from abc import ABC, abstractmethod
from typing import List, Dict, Any
import os


class BaseExporter(ABC):
    def __init__(self, output_path: str):
        self.output_path = output_path
        self.validate_path()

    @abstractmethod
    def export(self, links: List[Dict[str, Any]]) -> None:
        pass
    
    def validate_path(self) -> bool:
        dir_path = os.path.dirname(self.output_path)
        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)
        return True
    
    def prepare_data(self, links: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        prepared = []
        for link in links:
            prepared.append({
                'category': str(link.get('category', 'разное')),
                'title': str(link.get('title', ''))[:200] if link.get('title') else '',
                'url': str(link.get('url', '')),
                'date': link.get('date'),
                'domain': str(link.get('domain', '')),
                'description': str(link.get('description', '')),
                'source_dialog': str(link.get('source_dialog', '')),
                'tags': link.get('tags', [])
            })
        return prepared