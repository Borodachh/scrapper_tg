"""
Общие функции пайплайна классификации и обучения.
Устраняет дублирование кода между main.py, scheduler/scheduler.py и scheduler/cli.py.
"""
import asyncio
from typing import List, Dict, Any

from ai_classifier import HybridClassifier, ClassifierTrainer


def classify_links(links: List[Dict[str, Any]], classifier: HybridClassifier) -> List[Dict[str, Any]]:
    """
    Классифицирует список ссылок с помощью переданного классификатора.
    Возвращает тот же список с заполненным полем 'category'.
    """
    model_loaded = (
        hasattr(classifier, 'local_classifier')
        and hasattr(classifier.local_classifier, 'model')
        and classifier.local_classifier.model is not None
    )

    for link in links:
        result = classifier.classify(
            text=link.get('description', ''),
            url=link['url'],
            title=link.get('title', ''),
            description=link.get('description', '')
        )
        # Если модель не загружена и классификатор вернул 'разное',
        # сохраняем существующую категорию от analyzer
        if not model_loaded and result['category'] == 'разное' and result.get('method') == 'none':
            pass  # link['category'] уже установлен в analyze_links
        else:
            link['category'] = result['category']

    return links


def classify_links_batch(links: List[Dict[str, Any]], classifier: HybridClassifier) -> List[Dict[str, Any]]:
    """
    Классифицирует список ссылок батчем с помощью переданного классификатора.
    Возвращает тот же список с заполненным полем 'category'.
    """
    model_loaded = (
        hasattr(classifier, 'local_classifier')
        and hasattr(classifier.local_classifier, 'model')
        and classifier.local_classifier.model is not None
    )

    # Подготавливаем данные для батчевой классификации
    items = [
        {
            'text': link.get('description', ''),
            'url': link['url'],
            'title': link.get('title', ''),
            'description': link.get('description', '')
        }
        for link in links
    ]

    # Классифицируем батчем
    results = classifier.classify_batch(items)

    # Обновляем категории в ссылках
    for link, result in zip(links, results):
        # Если модель не загружена и классификатор вернул 'разное',
        # сохраняем существующую категорию от analyzer
        if not model_loaded and result['category'] == 'разное' and result.get('method') == 'none':
            pass  # link['category'] уже установлен в analyze_links
        else:
            link['category'] = result['category']

    return links


async def train_classifier_async(links: List[Dict[str, Any]], min_links: int = 100) -> None:
    """
    Асинхронно обучает классификатор на переданных ссылках.
    """
    trainer = ClassifierTrainer(min_links=min_links)

    training_data = [
        {
            'text': link.get('description', ''),
            'url': link['url'],
            'title': link.get('title', ''),
            'description': link.get('description', '')
        }
        for link in links
    ]

    await asyncio.to_thread(trainer.train_from_scratch, training_data)
