from typing import List, Dict, Any
import os
from datetime import datetime
from .markdown_exporter import MarkdownExporter


class ObsidianExporter(MarkdownExporter):
    def __init__(self, vault_path: str = 'vault/', create_folders: bool = True, daily_notes: bool = True):
        super().__init__(vault_path)
        self.vault_path = vault_path
        self.create_folders = create_folders
        self.daily_notes = daily_notes
        self.daily_notes_folder = 'Daily notes'
    
    def export(self, links: List[Dict[str, Any]]) -> None:
        total = len(links)
        print(f"\n   Экспорт в Obsidian ({total} записей)...")
        
        prepared_data = self.prepare_data(links)
        
        if self.create_folders:
            grouped_by_category = {}
            for link in prepared_data:
                category = link['category']
                normalized_category = self._normalize_category(category)
                if normalized_category not in grouped_by_category:
                    grouped_by_category[normalized_category] = []
                grouped_by_category[normalized_category].append(link)
            
            total_categories = len(grouped_by_category)
            print(f"   Создание заметок по {total_categories} категориям...")
            
            for idx, (category, category_links) in enumerate(grouped_by_category.items(), 1):
                progress = (idx / total_categories) * 100
                print(f"\r   [{idx}/{total_categories}] {progress:.1f}% - {category} ({len(category_links)} записей)", end='', flush=True)
                self._create_category_notes(category, category_links)
            
            print()
        
        if self.daily_notes:
            print("   Создание Daily Notes...")
            self._create_daily_notes(prepared_data)
        
        print(f"   ✓ Экспортировано в {self.vault_path}")
    
    def _normalize_category(self, category: str) -> str:
        normalized = str(category).lower().strip()
        replacements = {
            ' ': '_',
            '&': 'and',
            '/': '_'
        }
        for old, new in replacements.items():
            normalized = normalized.replace(old, new)
        return normalized
    
    def _parse_date(self, date_str) -> datetime:
        """Парсит дату из строки или возвращает datetime объект как есть."""
        if not date_str:
            return datetime.now()
        if isinstance(date_str, str):
            try:
                return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            except Exception:
                return datetime.now()
        return date_str

    def _create_category_notes(self, category: str, links: List[Dict[str, Any]]) -> None:
        category_path = os.path.join(self.vault_path, category)

        try:
            os.makedirs(category_path, exist_ok=True)
            print(f"      Создана папка: {category_path}")
        except Exception as e:
            print(f"      ✗ Ошибка создания папки {category_path}: {e}")
            return

        created_count = 0
        for link in links:
            date_obj = self._parse_date(link['date'])
            date_formatted = date_obj.strftime('%Y-%m-%d')
            title = link['title'][:50] if link['title'] else 'Без названия'
            filename = f"{date_formatted} - {title}.md"
            filename = self._sanitize_filename(filename)

            filepath = os.path.join(category_path, filename)

            frontmatter_data = {
                'type': 'article',
                'category': category,
                'date': date_formatted,
                'created': datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
                'source': 'Telegram',
                'url': link['url'],
                'tags': [category]  # Obsidian сам добавит #
            }

            if link.get('tags'):
                frontmatter_data['tags'].extend(link['tags'])

            content = self.create_frontmatter(frontmatter_data)

            wikilink_title = title.replace(' ', '_')
            content += f"# [[{wikilink_title}]]\n\n"
            content += f"Ссылка: {link['url']}\n\n"
            content += f"**Дата сохранения:** {date_formatted}\n\n"
            content += f"**Источник:** Избранное в Telegram\n\n"

            if link.get('description'):
                content += "## Описание\n\n"
                content += f"{link['description']}\n\n"

            if link.get('source_dialog'):
                content += f"**Диалог:** {link['source_dialog']}\n\n"

            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                created_count += 1
            except Exception as e:
                print(f"      ✗ Ошибка создания файла {filepath}: {e}")

        print(f"      ✓ Создано {created_count}/{len(links)} заметок в '{category}'")

    def _create_daily_notes(self, links: List[Dict[str, Any]]) -> None:
        daily_folder = os.path.join(self.vault_path, self.daily_notes_folder)
        os.makedirs(daily_folder, exist_ok=True)

        links_by_date = {}
        for link in links:
            date_obj = self._parse_date(link['date'])
            date_key = date_obj.strftime('%Y-%m-%d')
            if date_key not in links_by_date:
                links_by_date[date_key] = []
            links_by_date[date_key].append(link)
        
        for date, date_links in links_by_date.items():
            filepath = os.path.join(daily_folder, f"{date}.md")
            
            frontmatter_data = {
                'date': date,
                'type': 'daily'
            }
            
            content = self.create_frontmatter(frontmatter_data)
            content += f"# Daily Notes - {date}\n\n"
            content += "## Новые ссылки\n\n"
            
            links_by_category = {}
            for link in date_links:
                category = link['category']
                if category not in links_by_category:
                    links_by_category[category] = []
                links_by_category[category].append(link)
            
            for category in sorted(links_by_category.keys()):
                content += f"### {category.capitalize()}\n"
                for link in links_by_category[category]:
                    title = link['title'][:30] if link['title'] else 'Без названия'
                    content += f"- [[{title}]]\n"
                content += "\n"
            
            content += "---\n"
            content += "*Автоматически создано Telegram Favorites Parser*\n"
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
    
    def _sanitize_filename(self, filename: str) -> str:
        # Удаляем запрещенные символы Windows
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '')
        
        # Удаляем символы новой строки и табуляции
        filename = filename.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
        
        # Убираем лишние пробелы
        filename = ' '.join(filename.split())
        
        # Ограничиваем длину имени файла (оставляем запас для расширения .md)
        max_length = 200
        if len(filename) > max_length:
            filename = filename[:max_length]
        
        return filename.strip()