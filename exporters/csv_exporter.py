from typing import List, Dict, Any
import pandas as pd
from .base import BaseExporter


class CsvExporter(BaseExporter):
    def __init__(self, output_path: str = 'exports/favorites.csv'):
        super().__init__(output_path)
        self.fields = ['category', 'title', 'url', 'date', 'domain']
    
    def export(self, links: List[Dict[str, Any]]) -> None:
        total = len(links)
        print(f"\n   Экспорт в CSV ({total} записей)...")
        
        prepared_data = self.prepare_data(links)
        
        # Показываем прогресс подготовки данных
        for idx, _ in enumerate(prepared_data, 1):
            if idx % 100 == 0 or idx == total:
                progress = (idx / total) * 100
                print(f"\r   Подготовка: [{idx}/{total}] {progress:.1f}%", end='', flush=True)
        
        print()
        
        df = pd.DataFrame(prepared_data)
        
        df_filtered = df[self.fields].copy()
        df_filtered['date'] = df_filtered['date'].apply(lambda x: str(x) if x else '')
        
        df_filtered.to_csv(self.output_path, index=False, encoding='utf-8-sig')
        print(f"   ✓ Экспортировано в {self.output_path}")