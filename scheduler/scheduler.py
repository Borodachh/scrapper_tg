import os
import logging
import asyncio
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from typing import Callable, Optional, Dict, Any
import sys
import traceback

from telethon import TelegramClient
from parser import TelegramFavoritesParser
from analyzer import LinkAnalyzer
from ai_classifier import HybridClassifier, ClassifierTrainer
from exporters import CsvExporter, ObsidianExporter
from .config import SchedulerConfig
from utils import get_telegram_credentials
from pipeline import classify_links_batch


class TelegramFavoritesScheduler:
    def __init__(self, config: SchedulerConfig = None):
        self.config = config or SchedulerConfig()
        self.scheduler = AsyncIOScheduler(timezone=self.config.get_scheduler_timezone())
        self.client: Optional[TelegramClient] = None
        self.is_running = False
        self.last_run: Optional[datetime] = None
        self.next_run: Optional[datetime] = None
        
        self._setup_logging()
    
    def _setup_logging(self):
        log_level = self.config.get_log_level()
        log_file = self.config.get_log_file()
        
        log_dir = os.path.dirname(log_file)
        if log_dir:  # только если директория не пустая
            os.makedirs(log_dir, exist_ok=True)
        
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def _init_telegram_client(self):
        api_id, api_hash, phone = get_telegram_credentials()
        self.client = TelegramClient('session_name', api_id, api_hash)
    
    async def run_full_cycle(self) -> Dict[str, Any]:
        self.logger.info("Начало выполнения полного цикла")
        
        result = {
            'success': False,
            'links_count': 0,
            'categories_count': 0,
            'export_formats': [],
            'errors': []
        }
        
        try:
            self._init_telegram_client()
            parser = TelegramFavoritesParser(self.client)
            
            self.logger.info("Парсинг Telegram избранного...")
            messages = await parser.parse_favorites(limit=1000)
            result['links_count'] = len(messages)
            
            if not messages:
                self.logger.warning("Сообщения с ссылками не найдены")
                result['success'] = True
                return result
            
            self.logger.info(f"Найдено {len(messages)} сообщений")
            
            analyzer = LinkAnalyzer()
            
            links = analyzer.analyze_links(messages)
            
            self.logger.info("Классификация ссылок...")
            classified_links = await self._classify_links(links)
            result['categories_count'] = len(set(link['category'] for link in classified_links))
            
            self.logger.info("Экспорт ссылок...")
            export_result = await self._export_links(classified_links)
            result['export_formats'] = export_result['formats']
            
            self.last_run = datetime.now()
            result['success'] = True
            
            self.logger.info("Полный цикл выполнен успешно")
            
        except Exception as e:
            self.logger.error(f"Ошибка выполнения цикла: {e}")
            self.logger.error(traceback.format_exc())
            result['errors'].append(str(e))
        
        return result
    
    async def _classify_links(self, links: list) -> list:
        min_links = self.config.get_ai_min_links()
        api_provider = self.config.get_api_provider()
        confidence_threshold = self.config.get_ai_confidence_threshold()
        
        classifier = HybridClassifier(api_provider=api_provider, confidence_threshold=confidence_threshold)
        
        try:
            classifier.load_model('ai_classifier/models/classifier_model.pkl')
            self.logger.info("Используем существующую модель")
        except Exception:
            self.logger.info("Модель не найдена, проверяем необходимость кластеризации...")
            
            if len(links) >= min_links:
                self.logger.info(f"Достаточно ссылок ({len(links)} >= {min_links}), запускаем обучение...")
                await self._train_classifier(links)
                classifier.load_model('ai_classifier/models/classifier_model.pkl')
            else:
                self.logger.info(f"Недостаточно ссылок для обучения ({len(links)} < {min_links}), используем базовую классификацию")
        
        # Используем батчевую классификацию
        links = classify_links_batch(links, classifier)
        
        return links
    
    async def _train_classifier(self, links: list):
        trainer = ClassifierTrainer(min_links=self.config.get_ai_min_links())
        
        training_data = []
        for link in links:
            training_data.append({
                'text': link.get('description', ''),
                'url': link['url'],
                'title': link.get('title', ''),
                'description': link.get('description', '')
            })
        
        await asyncio.to_thread(trainer.train_from_scratch, training_data)
        self.logger.info("Обучение классификатора завершено")
    
    async def _export_links(self, links: list) -> Dict[str, Any]:
        formats = self.config.get_export_formats()
        exported = []
        
        if 'csv' in formats and self.config.get('export', 'csv', 'enabled', default=True):
            csv_path = self.config.get_csv_export_path()
            exporter = CsvExporter(csv_path)
            await asyncio.to_thread(exporter.export, links)
            exported.append('csv')
            self.logger.info(f"CSV экспорт завершен: {csv_path}")
        
        if 'obsidian' in formats and self.config.get('export', 'obsidian', 'enabled', default=True):
            vault_path = self.config.get_obsidian_vault_path()
            exporter = ObsidianExporter(
                vault_path=vault_path,
                create_folders=True,
                daily_notes=True
            )
            await asyncio.to_thread(exporter.export, links)
            exported.append('obsidian')
            self.logger.info(f"Obsidian экспорт завершен: {vault_path}")
        
        return {'formats': exported}
    
    async def retrain(self) -> Dict[str, Any]:
        self.logger.info("Запуск переобучения классификатора")
        
        result = {'success': False, 'message': ''}
        
        try:
            self._init_telegram_client()
            parser = TelegramFavoritesParser(self.client)
            
            messages = await parser.parse_favorites(limit=1000)
            
            if not messages:
                result['message'] = 'Нет ссылок для обучения'
                return result
            
            analyzer = LinkAnalyzer()
            links = analyzer.analyze_links(messages)
            
            trainer = ClassifierTrainer(min_links=self.config.get_ai_min_links())
            
            if len(links) < self.config.get_ai_min_links():
                result['message'] = f'Недостаточно ссылок ({len(links)} < {self.config.get_ai_min_links()})'
                return result
            
            training_result = await asyncio.to_thread(trainer.train_from_scratch, links)
            
            result['success'] = True
            result['message'] = f'Обучение завершено: {training_result["clusters"]} кластеров'
            result['training_result'] = training_result
            
        except Exception as e:
            self.logger.error(f"Ошибка переобучения: {e}")
            result['message'] = f'Ошибка: {str(e)}'
        
        return result
    
    def start(self):
        if self.is_running:
            self.logger.warning("Планировщик уже запущен")
            return
        
        if not self.config.is_scheduler_enabled():
            self.logger.info("Планировщик отключен в конфигурации")
            return
        
        cron_expr = self.config.get_scheduler_cron()
        self.logger.info(f"Запуск планировщика с расписанием: {cron_expr}")
        
        self.scheduler.add_job(
            self._run_cycle_async,
            trigger=CronTrigger.from_crontab(cron_expr),
            id='telegram_favorites_cycle',
            name='Telegram Favorites Parser Cycle',
            replace_existing=True
        )
        
        self.scheduler.start()
        self.is_running = True
        
        job = self.scheduler.get_job('telegram_favorites_cycle')
        if job:
            self.next_run = job.next_run_time
        
        self.logger.info(f"Планировщик запущен. Следующий запуск: {self.next_run}")
    
    async def _run_cycle_async(self):
        await self.run_full_cycle()
    
    def stop(self):
        if not self.is_running:
            self.logger.warning("Планировщик не запущен")
            return
        
        self.logger.info("Остановка планировщика")
        self.scheduler.shutdown()
        self.is_running = False
        self.next_run = None
    
    def run_once(self) -> Dict[str, Any]:
        self.logger.info("Однократный запуск")
        return asyncio.run(self.run_full_cycle())
    
    def get_status(self) -> Dict[str, Any]:
        job = self.scheduler.get_job('telegram_favorites_cycle')
        
        return {
            'is_running': self.is_running,
            'last_run': self.last_run.isoformat() if self.last_run else None,
            'next_run': job.next_run_time.isoformat() if job else None,
            'cron_expression': self.config.get_scheduler_cron(),
            'timezone': self.config.get_scheduler_timezone()
        }