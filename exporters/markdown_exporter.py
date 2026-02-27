from typing import List, Dict, Any
import os
import yaml
from .base import BaseExporter


class MarkdownExporter(BaseExporter):
    def __init__(self, output_path: str = 'exports/favorites.md'):
        super().__init__(output_path)
    
    def export(self, links: List[Dict[str, Any]]) -> None:
        prepared_data = self.prepare_data(links)
        
        grouped_by_category = {}
        for link in prepared_data:
            category = link['category']
            if category not in grouped_by_category:
                grouped_by_category[category] = []
            grouped_by_category[category].append(link)
        
        content = "# Telegram Favorites\n\n"
        content += f"Экспортировано: {len(prepared_data)} ссылок\n\n"
        content += "---\n\n"
        
        for category in sorted(grouped_by_category.keys()):
            content += f"## {category.capitalize()}\n\n"
            for link in grouped_by_category[category]:
                content += f"### [{link['title']}]({link['url']})\n\n"
                content += f"- **Дата:** {link['date']}\n"
                content += f"- **Домен:** {link['domain']}\n"
                if link.get('description'):
                    desc = link['description'][:200]
                    content += f"- **Описание:** {desc}...\n"
                content += "\n"
            content += "---\n\n"
        
        with open(self.output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"Экспортировано {len(prepared_data)} записей в {self.output_path}")
    
    def create_frontmatter(self, data: Dict[str, Any]) -> str:
        return f"---\n{yaml.dump(data, allow_unicode=True, default_flow_style=False)}---\n\n"