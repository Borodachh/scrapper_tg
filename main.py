import asyncio
import argparse
import sys
from collections import Counter

from telethon import TelegramClient
from parser import TelegramFavoritesParser
from analyzer import LinkAnalyzer
from ai_classifier import HybridClassifier, ClassifierTrainer
from exporters import CsvExporter, ObsidianExporter
from scheduler.cli import run_scheduler_cli, run_export_command
from utils import get_telegram_credentials
from pipeline import classify_links_batch


def main():
    parser = argparse.ArgumentParser(
        description='Telegram Favorites Parser - Парсер и сортировка ссылок из избранного',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python main.py run                           - Полный цикл (парсинг → классификация → экспорт)
  python main.py schedule start               - Запустить планировщик
  python main.py schedule status               - Статус планировщика
  python main.py schedule retrain              - Переобучение классификатора
  python main.py export --format csv           - Экспорт в CSV
  python main.py export --format obsidian      - Экспорт в Obsidian
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Команды')
    
    run_parser = subparsers.add_parser('run', help='Запустить полный цикл')
    
    schedule_parser = subparsers.add_parser('schedule', help='Управление планировщиком')
    schedule_subparsers = schedule_parser.add_subparsers(dest='schedule_command', help='Подкоманды планировщика')
    
    schedule_subparsers.add_parser('start', help='Запустить планировщик')
    schedule_subparsers.add_parser('stop', help='Остановить планировщик')
    schedule_subparsers.add_parser('status', help='Статус планировщика')
    schedule_subparsers.add_parser('run', help='Однократный запуск')
    schedule_subparsers.add_parser('retrain', help='Переобучение классификатора')
    schedule_subparsers.add_parser('categories', help='Просмотр категорий')
    
    export_parser = subparsers.add_parser('export', help='Экспорт')
    export_parser.add_argument(
        '--format',
        choices=['csv', 'obsidian', 'all'],
        default='all',
        help='Формат экспорта (default: all)'
    )
    export_parser.add_argument('--path', help='Путь для экспорта')
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        return
    
    if args.command == 'run':
        asyncio.run(run_full_cycle())
    elif args.command == 'schedule':
        if args.schedule_command is None:
            schedule_parser.print_help()
        else:
            run_scheduler_cli([args.schedule_command])
    elif args.command == 'export':
        run_export_command(args.format, args.path)


async def run_full_cycle():
    from scheduler.config import SchedulerConfig

    try:
        api_id, api_hash, phone = get_telegram_credentials()
    except ValueError as e:
        print(f'Ошибка: {e}')
        return

    print("=== Telegram Favorites Parser - Полный цикл ===\n")

    config = SchedulerConfig()
    client = TelegramClient('session_name', api_id, api_hash)
    parser = TelegramFavoritesParser(client)
    
    print("1. Парсинг Telegram избранного...")
    messages = await parser.parse_favorites(limit=1000)
    
    if not messages:
        print("Сообщения с ссылками не найдены")
        return
    
    print(f"   Найдено {len(messages)} сообщений\n")
    
    analyzer = LinkAnalyzer()
    links = analyzer.analyze_links(messages)
    
    print(f"2. Классификация {len(links)} ссылок...")
    
    min_links = config.get_ai_min_links()
    api_provider = config.get_api_provider()
    confidence_threshold = config.get_ai_confidence_threshold()
    
    classifier = HybridClassifier(api_provider=api_provider, confidence_threshold=confidence_threshold)
    
    try:
        classifier.load_model('ai_classifier/models/classifier_model.pkl')
        print("   Загружена существующая модель")
    except Exception:
        print(f"   Модель не найдена")
        
        if len(links) >= min_links:
            print(f"   Достаточно ссылок ({len(links)} >= {min_links}), запускаем обучение...")
            await train_classifier(links)
            classifier.load_model('ai_classifier/models/classifier_model.pkl')
        else:
            print(f"   Недостаточно ссылок для обучения ({len(links)} < {min_links})")
            print("   Используем базовую категоризацию")
    
    total_links = len(links)
    print(f"\n   Классификация {total_links} ссылок...")
    
    # Проверяем, загружена ли модель (проверяем local_classifier.model)
    model_loaded = hasattr(classifier, 'local_classifier') and \
                   hasattr(classifier.local_classifier, 'model') and \
                   classifier.local_classifier.model is not None
    
    print(f"   Модель загружена: {'Да' if model_loaded else 'Нет'}")
    
    # Используем батчевую классификацию
    links = classify_links_batch(links, classifier)
    
    categories_count = len(set(link['category'] for link in links))
    print(f"   ✓ Категоризировано в {categories_count} категорий")

    # Показываем распределение по категориям
    category_dist = Counter(link['category'] for link in links)
    print("   Распределение:")
    for cat, count in sorted(category_dist.items(), key=lambda x: x[1], reverse=True):
        print(f"     {cat}: {count}")
    print()
    
    print("3. Экспорт ссылок...")
    
    export_formats = config.get_export_formats()
    
    if 'csv' in export_formats and config.get('export', 'csv', 'enabled', default=True):
        csv_path = config.get_csv_export_path()
        exporter = CsvExporter(csv_path)
        exporter.export(links)
    
    if 'obsidian' in export_formats and config.get('export', 'obsidian', 'enabled', default=True):
        vault_path = config.get_obsidian_vault_path()
        exporter = ObsidianExporter(
            vault_path=vault_path,
            create_folders=True,
            daily_notes=True
        )
        exporter.export(links)
    
    print("\n=== ПОЛНЫЙ ЦИКЛ ЗАВЕРШЕН ===")
    print(f"Обработано: {len(links)} ссылок")
    print(f"Категорий: {categories_count}")
    print(f"Экспортировано в: {', '.join(export_formats)}")


async def train_classifier(links):
    from scheduler.config import SchedulerConfig
    
    config = SchedulerConfig()
    trainer = ClassifierTrainer(min_links=config.get_ai_min_links())
    
    training_data = []
    for link in links:
        training_data.append({
            'text': link.get('description', ''),
            'url': link['url'],
            'title': link.get('title', ''),
            'description': link.get('description', '')
        })
    
    await asyncio.to_thread(trainer.train_from_scratch, training_data)


if __name__ == '__main__':
    main()