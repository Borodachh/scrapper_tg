import copy
import logging
import yaml
import os
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class SchedulerConfig:
    DEFAULT_CONFIG = {
        'scheduler': {
            'enabled': True,
            'cron': '0 9 * * *',
            'timezone': 'Europe/Moscow',
            'auto_start': True
        },
        'ai': {
            'clustering': {
                'min_links': 100,
                'auto_retrain': False,
                'retrain_interval_days': 30
            },
            'hybrid': {
                'confidence_threshold': 0.7,
                'use_api_fallback': True
            },
            'api_provider': 'openai',
            'model': 'gpt-4o-mini',
            'api_key_env': 'OPENAI_API_KEY'
        },
        'export': {
            'formats': ['csv', 'obsidian'],
            'csv': {
                'enabled': True,
                'path': 'exports/favorites.csv',
                'fields': ['category', 'title', 'url', 'date', 'domain']
            },
            'obsidian': {
                'enabled': True,
                'vault_path': 'vault/',
                'create_folders_by_category': True,
                'daily_notes': True,
                'daily_notes_folder': 'Daily notes',
                'frontmatter': {
                    'enabled': True,
                    'include_date': True,
                    'include_tags': True,
                    'include_url': True
                }
            }
        },
        'logging': {
            'level': 'INFO',
            'file': 'scheduler/logs/scheduler.log',
            'max_bytes': 10485760,
            'backup_count': 5
        }
    }
    
    def __init__(self, config_path: str = 'scheduler/scheduler_config.yaml'):
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                logger.debug(f"Конфигурация загружена из {self.config_path}")
                return config
            except Exception as e:
                logger.debug(f"Ошибка загрузки конфигурации: {e}. Используем значения по умолчанию.")
                return copy.deepcopy(self.DEFAULT_CONFIG)
        else:
            logger.debug(f"Файл конфигурации не найден. Создаем {self.config_path}")
            self._save_config(self.DEFAULT_CONFIG)
            return copy.deepcopy(self.DEFAULT_CONFIG)

    def _save_config(self, config: Dict[str, Any]):
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        logger.debug(f"Конфигурация сохранена в {self.config_path}")
    
    def get(self, *keys: str, default=None) -> Any:
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value
    
    def set(self, *keys: str, value: Any) -> None:
        config = self.config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        config[keys[-1]] = value
        self._save_config(self.config)
    
    def get_scheduler_cron(self) -> str:
        return self.get('scheduler', 'cron', default='0 9 * * *')
    
    def get_scheduler_timezone(self) -> str:
        return self.get('scheduler', 'timezone', default='Europe/Moscow')
    
    def is_scheduler_enabled(self) -> bool:
        return self.get('scheduler', 'enabled', default=True)
    
    def get_ai_min_links(self) -> int:
        return self.get('ai', 'clustering', 'min_links', default=100)
    
    def get_ai_confidence_threshold(self) -> float:
        return self.get('ai', 'hybrid', 'confidence_threshold', default=0.7)
    
    def get_api_provider(self) -> str:
        return self.get('ai', 'api_provider', default='openai')
    
    def get_export_formats(self) -> list:
        return self.get('export', 'formats', default=['csv', 'obsidian'])
    
    def get_csv_export_path(self) -> str:
        return self.get('export', 'csv', 'path', default='exports/favorites.csv')
    
    def get_obsidian_vault_path(self) -> str:
        return self.get('export', 'obsidian', 'vault_path', default='vault/')
    
    def get_log_level(self) -> str:
        return self.get('logging', 'level', default='INFO')
    
    def get_log_file(self) -> str:
        return self.get('logging', 'file', default='scheduler/logs/scheduler.log')