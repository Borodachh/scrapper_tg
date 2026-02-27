import re
import requests
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from urllib.parse import urlparse
import json

class LinkAnalyzer:
    def __init__(self):
        self.categories = {
            'технологии': ['tech', 'dev', 'code', 'programming', 'software', 'ai', 'ml', 'data science',
                          'технолог', 'программирование', 'код', 'разработка', 'python', 'javascript'],
            'новости': ['news', 'breaking', 'update', 'report', 'article',
                       'новост', 'событ', 'репортаж', 'статья'],
            'образование': ['learn', 'course', 'tutorial', 'education', 'study', 'guide',
                           'образован', 'курс', 'урок', 'учеб', 'гайд', 'как'],
            'развлечения': ['entertainment', 'game', 'music', 'movie', 'video', 'fun',
                           'развлечени', 'игр', 'музык', 'фильм', 'видео', 'юмор'],
            'бизнес': ['business', 'finance', 'marketing', 'startup', 'crypto', 'stock',
                      'бизнес', 'маркетинг', 'стартап', 'криптовалют', 'акции'],
            'наука': ['science', 'research', 'study', 'paper', 'journal', 'nature',
                     'наук', 'исследован', 'учен', 'журнал'],
            'здоровье': ['health', 'medical', 'fitness', 'wellness', 'medicine',
                        'здоров', 'медицин', 'фитнес', 'врач'],
            'путешествия': ['travel', 'trip', 'tour', 'hotel', 'flight',
                           'путешеств', 'туризм', 'отел', 'рейс', 'тур'],
            'еда': ['food', 'recipe', 'cook', 'restaurant', 'cafe',
                   'ед', 'рецепт', 'готовка', 'ресторан', 'кафе'],
            'финансы': ['finance', 'money', 'bank', 'invest', 'crypto',
                       'финанс', 'деньги', 'банк', 'инвестиц']
        }
        
        # Домены, которые обычно блокируют парсинг или требуют специальной обработки
        self.problematic_domains = [
            'youtube.com', 'youtu.be',  # YouTube
            't.me', 'telegram.me',       # Telegram
            'drive.google.com',          # Google Drive
            'dropbox.com',               # Dropbox
            'twitter.com', 'x.com',      # Twitter/X
            'instagram.com',             # Instagram
            'facebook.com', 'fb.com',    # Facebook
            'tiktok.com',                # TikTok
            'netflix.com',               # Netflix
            'spotify.com',               # Spotify
        ]
    
    def categorize_url(self, url: str, text: str = '') -> str:
        url_lower = str(url).lower()
        text_lower = str(text).lower()
        
        scores = {}
        for category, keywords in self.categories.items():
            score = 0
            for kw in keywords:
                if kw in url_lower:
                    score += 2
                if kw in text_lower:
                    score += 1
            scores[category] = score
        
        max_score = max(scores.values())
        if max_score == 0:
            return 'разное'
        return max(scores, key=scores.get)

    def get_domain(self, url: str) -> str:
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return 'unknown'
    
    def is_problematic_domain(self, url: str) -> bool:
        """Проверяет, является ли домен проблемным для парсинга"""
        domain = self.get_domain(url).lower()
        return any(problem in domain for problem in self.problematic_domains)
    
    def fetch_page_content(self, url: str) -> Optional[str]:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.text
        except Exception as e:
            print(f"Ошибка при загрузке {url}: {e}")
        return None
    
    def extract_title_and_description(self, url: str) -> Dict[str, str]:
        content = self.fetch_page_content(url)
        if not content:
            return {'title': '', 'description': ''}
        
        try:
            soup = BeautifulSoup(content, 'html.parser')
            title = soup.find('title')
            description = soup.find('meta', attrs={'name': 'description'})
            
            return {
                'title': title.text.strip() if title else '',
                'description': description.get('content', '') if description else ''
            }
        except Exception as e:
            # Ошибка парсинга HTML (например, бинарный контент вместо HTML)
            return {'title': '', 'description': ''}
    
    def analyze_links(self, messages: List[Dict]) -> List[Dict]:
        analyzed = []
        skipped_count = 0
        
        # Подсчитываем общее количество ссылок
        total_urls = sum(len(msg.get('urls', [])) for msg in messages)
        processed = 0
        
        print(f"\nНачинаем анализ {total_urls} ссылок...")
        print(f"(Проблемные домены будут пропущены: YouTube, Telegram и др.)\n")
        
        for msg in messages:
            for url in msg.get('urls', []):
                processed += 1
                
                # Показываем прогресс каждые 10 ссылок или при первой/последней
                if processed % 10 == 0 or processed == 1 or processed == total_urls:
                    progress = (processed / total_urls) * 100
                    url_short = url[:60] + '...' if len(url) > 60 else url
                    print(f"\r[{processed}/{total_urls}] {progress:.1f}% - {url_short}", end='', flush=True)
                
                category = self.categorize_url(url, msg.get('text', ''))
                domain = self.get_domain(url)
                
                # Проверяем, является ли домен проблемным
                if self.is_problematic_domain(url):
                    # Используем текст сообщения как описание
                    msg_text = msg.get('text', '')
                    # Убираем саму ссылку из текста
                    text_without_url = msg_text.replace(url, '').strip()
                    
                    page_info = {
                        'title': f'[{domain}]',
                        'description': text_without_url[:200] if text_without_url else 'Контент недоступен для парсинга'
                    }
                    skipped_count += 1
                else:
                    page_info = self.extract_title_and_description(url)
                
                analyzed.append({
                    'url': url,
                    'domain': domain,
                    'category': category,
                    'title': page_info['title'],
                    'description': page_info['description'],
                    'date': msg.get('date'),
                    'source_dialog': msg.get('dialog_name'),
                    'message_id': msg.get('message_id')
                })
        
        print(f"\n✓ Анализ завершен! Обработано {len(analyzed)} ссылок")
        if skipped_count > 0:
            print(f"  (Пропущено проблемных ссылок: {skipped_count})")
        return analyzed
    
    def group_by_category(self, analyzed_links: List[Dict]) -> Dict[str, List[Dict]]:
        grouped = {}
        for link in analyzed_links:
            category = link['category']
            if category not in grouped:
                grouped[category] = []
            grouped[category].append(link)
        return grouped
    
    def group_by_domain(self, analyzed_links: List[Dict]) -> Dict[str, List[Dict]]:
        grouped = {}
        for link in analyzed_links:
            domain = link['domain']
            if domain not in grouped:
                grouped[domain] = []
            grouped[domain].append(link)
        return grouped