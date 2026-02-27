import asyncio
import os
from datetime import datetime, timezone
from telethon import TelegramClient
from typing import List, Dict, Any
import re
import json


class TelegramFavoritesParser:
    def __init__(self, client: TelegramClient):
        self.client = client
        self.favorites = []
    
    async def parse_favorites(self, limit: int = 1000) -> List[Dict[str, Any]]:
        try:
            await self.client.start(phone)
            
            print("Получаем диалог 'Избранное' (Saved Messages)...")
            
            # Получаем entity текущего пользователя (Saved Messages)
            me = await self.client.get_entity('me')
            
            # Проверяем, что получили одну сущность, а не список
            if isinstance(me, list):
                me = me[0]
            
            all_messages = []
            message_count = 0
            
            print(f"Начинаем парсинг сообщений из 'Избранное' (лимит: {limit})...")
            
            async for msg in self.client.iter_messages(me, limit=limit):
                if msg and msg.message and self._contains_url(msg.message):
                    all_messages.append({
                        'dialog_name': 'Избранное',
                        'dialog_id': me.id,
                        'message_id': msg.id,
                        'text': str(msg.message),
                        'date': msg.date,
                        'urls': self._extract_urls(msg.message),
                        'has_media': bool(msg.media)
                    })
                    message_count += 1
                    
                    if message_count % 100 == 0:
                        print(f"  Обработано {message_count} сообщений с ссылками...")
            
            print(f"\n✓ Парсинг завершен! Найдено {len(all_messages)} сообщений с ссылками")
            self.favorites = all_messages
            return all_messages
            
        except Exception as e:
            print(f"\n✗ Ошибка при парсинге: {e}")
            return []
        finally:
            await self.client.disconnect()
    
    def _contains_url(self, text: str) -> bool:
        url_pattern = r'https?://(?:[-\w.]|(?:%[\da-fA-F]{2}))+[/\w .-]*/?'
        return bool(re.search(url_pattern, str(text)))
    
    def _extract_urls(self, text: str) -> List[str]:
        url_pattern = r'https?://(?:[-\w.]|(?:%[\da-fA-F]{2}))+[/\w .-]*/?'
        return re.findall(url_pattern, str(text))
    
    def sort_by_date(self, reverse: bool = True) -> List[Dict[str, Any]]:
        return sorted(self.favorites, key=lambda x: x['date'], reverse=reverse)
    
    def sort_by_relevance(self) -> List[Dict[str, Any]]:
        return sorted(self.favorites, key=lambda x: self._calculate_relevance(x), reverse=True)
    
    def _calculate_relevance(self, item: Dict[str, Any]) -> float:
        score = 0.0
        age_days = (datetime.now(timezone.utc) - item['date']).days
        
        if age_days < 7:
            score += 100
        elif age_days < 30:
            score += 70
        elif age_days < 90:
            score += 40
        elif age_days < 180:
            score += 20
        
        if item['has_media']:
            score += 10
        
        keywords = ['важно', 'срочно', 'важная', 'важный', 'важное', 'важные']
        text_lower = str(item['text']).lower()
        for kw in keywords:
            if kw in text_lower:
                score += 15
                break
        
        return score

async def main():
    from dotenv import load_dotenv
    load_dotenv()

    api_id_str = os.getenv('TELEGRAM_API_ID')
    api_hash = os.getenv('TELEGRAM_API_HASH')
    phone = os.getenv('TELEGRAM_PHONE')

    if not api_id_str or not api_hash or not phone:
        raise ValueError('TELEGRAM_API_ID, TELEGRAM_API_HASH и TELEGRAM_PHONE должны быть заданы в .env')

    try:
        api_id = int(api_id_str)
    except ValueError:
        raise ValueError('TELEGRAM_API_ID должен быть числом')

    client = TelegramClient('session_name', api_id, api_hash)
    parser = TelegramFavoritesParser(client)
    messages = await parser.parse_favorites(limit=1000)
    
    print(f"\nНайдено {len(messages)} сообщений с ссылками\n")
    
    sorted_by_date = parser.sort_by_date(reverse=True)
    print("=== СОРТИРОВКА ПО ДАТЕ (новые сначала) ===\n")
    for i, msg in enumerate(sorted_by_date[:10], 1):
        print(f"{i}. [{msg['date'].strftime('%Y-%m-%d %H:%M')}] {msg['dialog_name']}")
        for url in msg['urls']:
            print(f"   URL: {url}")
        print()
    
    print("\n=== СОРТИРОВКА ПО АКТУАЛЬНОСТИ ===\n")
    sorted_by_relevance = parser.sort_by_relevance()
    for i, msg in enumerate(sorted_by_relevance[:10], 1):
        print(f"{i}. [{msg['date'].strftime('%Y-%m-%d %H:%M')}] {msg['dialog_name']}")
        for url in msg['urls']:
            print(f"   URL: {url}")
        relevance = parser._calculate_relevance(msg)
        print(f"   Актуальность: {relevance:.1f}")
        print()
    
    with open('favorites_export.json', 'w', encoding='utf-8') as f:
        json.dump(messages, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"Экспортировано {len(messages)} сообщений в favorites_export.json")

if __name__ == '__main__':
    asyncio.run(main())