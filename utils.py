import os
from typing import Tuple

from dotenv import load_dotenv


def get_telegram_credentials() -> Tuple[int, str, str]:
    """Возвращает (api_id, api_hash, phone) из .env"""
    load_dotenv()
    api_id_str = os.getenv('TELEGRAM_API_ID')
    api_hash = os.getenv('TELEGRAM_API_HASH')
    phone = os.getenv('TELEGRAM_PHONE')
    if not api_id_str or not api_hash or not phone:
        raise ValueError('TELEGRAM_API_ID, TELEGRAM_API_HASH и TELEGRAM_PHONE должны быть заданы в .env')
    try:
        return int(api_id_str), api_hash, phone
    except ValueError:
        raise ValueError('TELEGRAM_API_ID должен быть числом')
