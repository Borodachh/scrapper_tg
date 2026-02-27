import sys
import json
import asyncio
from datetime import datetime
from typing import Optional
from .config import SchedulerConfig
from .scheduler import TelegramFavoritesScheduler
from ai_classifier import ClassifierTrainer
from utils import get_telegram_credentials
from pipeline import classify_links_batch


class SchedulerCLI:
    def __init__(self):
        self.config = SchedulerConfig()
        self.scheduler: Optional[TelegramFavoritesScheduler] = None
    
    def handle_command(self, args: list) -> None:
        if not args:
            self._print_help()
            return
        
        command = args[0].lower()
        
        if command == 'start':
            self._start()
        elif command == 'stop':
            self._stop()
        elif command == 'status':
            self._status()
        elif command == 'run':
            self._run_once()
        elif command == 'retrain':
            self._retrain()
        elif command == 'categories':
            self._categories()
        else:
            print(f"Неизвестная команда: {command}")
            self._print_help()
    
    def _start(self) -> None:
        print("Запуск планировщика...")
        
        self.scheduler = TelegramFavoritesScheduler(self.config)
        self.scheduler.start()
        
        status = self.scheduler.get_status()
        print(f"Планировщик запущен")
        print(f"  Расписание: {status['cron_expression']}")
        print(f"  Часовой пояс: {status['timezone']}")
        print(f"  Следующий запуск: {status['next_run']}")
        
        print("\nНажмите Ctrl+C для остановки...")
        
        try:
            asyncio.run(self._wait_forever())
        except KeyboardInterrupt:
            print("\nОстановка планировщика...")
            self.scheduler.stop()
            print("Планировщик остановлен")
    
    async def _wait_forever(self) -> None:
        """Бесконечное ожидание для работы планировщика"""
        try:
            # Просто ждём прерывания
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
    
    def _stop(self) -> None:
        print("Остановка планировщика...")
        
        if self.scheduler is None:
            self.scheduler = TelegramFavoritesScheduler(self.config)
        
        self.scheduler.stop()
        print("Планировщик остановлен")
    
    def _status(self) -> None:
        self.scheduler = TelegramFavoritesScheduler(self.config)
        status = self.scheduler.get_status()
        
        print("=== СТАТУС ПЛАНИРОВЩИКА ===\n")
        
        print(f"Состояние: {'Запущен' if status['is_running'] else 'Остановлен'}")
        print(f"Расписание: {status['cron_expression']}")
        print(f"Часовой пояс: {status['timezone']}")
        
        if status['last_run']:
            last_run = datetime.fromisoformat(status['last_run'])
            print(f"Последний запуск: {last_run.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            print("Последний запуск: еще не запускался")
        
        if status['next_run']:
            next_run = datetime.fromisoformat(status['next_run'])
            print(f"Следующий запуск: {next_run.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            print("Следующий запуск: не запланирован")
        
        print(f"\nЭкспорт форматы: {', '.join(self.config.get_export_formats())}")
        print(f"AI провайдер: {self.config.get_api_provider()}")
        print(f"Порог уверенности: {self.config.get_ai_confidence_threshold()}")
    
    def _run_once(self) -> None:
        print("Однократный запуск полного цикла...")
        
        self.scheduler = TelegramFavoritesScheduler(self.config)
        result = self.scheduler.run_once()
        
        print("\n=== РЕЗУЛЬТАТ ВЫПОЛНЕНИЯ ===\n")
        
        if result['success']:
            print(f"✓ Успешно выполнено")
            print(f"  Обработано ссылок: {result['links_count']}")
            print(f"  Категорий найдено: {result['categories_count']}")
            print(f"  Экспортировано в: {', '.join(result['export_formats'])}")
        else:
            print(f"✗ Ошибка выполнения")
            if result['errors']:
                print(f"  Ошибки:")
                for error in result['errors']:
                    print(f"    - {error}")
    
    def _retrain(self) -> None:
        print("Переобучение классификатора...")
        
        self.scheduler = TelegramFavoritesScheduler(self.config)
        result = self.scheduler.retrain()
        
        print("\n=== РЕЗУЛЬТАТ ПЕРЕОБУЧЕНИЯ ===\n")
        
        if result['success']:
            print(f"✓ Обучение успешно завершено")
            print(f"  {result['message']}")
        else:
            print(f"✗ Ошибка переобучения")
            print(f"  {result['message']}")
    
    def _categories(self) -> None:
        trainer = ClassifierTrainer()
        trainer.print_category_summary()
    
    def _print_help(self) -> None:
        print("=== TELEGRAM FAVORITES PARSER - CLI ===\n")
        print("Управление планировщиком:")
        print("  python main.py schedule start     - Запустить планировщик")
        print("  python main.py schedule stop      - Остановить планировщик")
        print("  python main.py schedule status    - Статус планировщика")
        print("  python main.py schedule run       - Однократный запуск")
        print("  python main.py schedule retrain   - Переобучение классификатора")
        print("  python main.py schedule categories - Просмотр категорий")
        print()
        print("Экспорт:")
        print("  python main.py export --format <csv|obsidian|all> --path <путь>")
        print()
        print("Полный цикл:")
        print("  python main.py run                - Запустить полный цикл")


def run_scheduler_cli(args: list):
    cli = SchedulerCLI()
    cli.handle_command(args)


def run_export_command(format_type: str = 'all', path: str = None) -> None:
    from telethon import TelegramClient

    try:
        api_id, api_hash, phone = get_telegram_credentials()
    except ValueError as e:
        print(f'Ошибка: {e}')
        return

    client = TelegramClient('session_name', api_id, api_hash)
    
    config = SchedulerConfig()
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        from parser import TelegramFavoritesParser
        from analyzer import LinkAnalyzer
        from ai_classifier import HybridClassifier
        from exporters import CsvExporter, ObsidianExporter
        
        parser = TelegramFavoritesParser(client)
        messages = loop.run_until_complete(parser.parse_favorites(limit=1000))
        
        if not messages:
            print("Сообщения с ссылками не найдены")
            return
        
        analyzer = LinkAnalyzer()
        links = analyzer.analyze_links(messages)
        
        classifier = HybridClassifier()
        try:
            classifier.load_model('ai_classifier/models/classifier_model.pkl')
            # Используем батчевую классификацию
            links = classify_links_batch(links, classifier)
        except Exception:
            for link in links:
                link['category'] = 'разное'
        
        if format_type in ['csv', 'all']:
            csv_path = path or config.get_csv_export_path()
            exporter = CsvExporter(csv_path)
            exporter.export(links)
        
        if format_type in ['obsidian', 'all']:
            vault_path = path or config.get_obsidian_vault_path()
            exporter = ObsidianExporter(
                vault_path=vault_path,
                create_folders=True,
                daily_notes=True
            )
            exporter.export(links)
        
        print(f"Экспорт завершен. Формат: {format_type}")
    finally:
        loop.close()