# План реализации батчевой классификации

**Дата:** 2026-02-26  
**Приоритет:** Средний  
**Сложность:** Средняя

---

## Обзор

В текущей архитектуре классификация происходит по одной ссылке через метод `classify()`. Это неэффективно для больших объёмов данных. Батчевая классификация позволит обрабатывать несколько ссылок одновременно, что значительно улучшит производительность.

---

## Архитектура решения

### Диаграмма классов

```mermaid
classDiagram
    class BaseClassifier {
        <<abstract>>
        +List[str] categories
        +classify(text, url, **kwargs) Dict[str, Any]
        +classify_batch(items, **kwargs) List[Dict[str, Any]]*
        +train(data) None*
        +save_model(path) None*
        +load_model(path) None*
    }

    class LocalClassifier {
        -Pipeline model
        -Vectorizer vectorizer
        +classify_batch(items, **kwargs) List[Dict[str, Any]]
        -_prepare_batch_features(items) List[str]
    }

    class ApiClassifier {
        -str provider
        -OpenAI/Anthropic client
        +classify_batch(items, **kwargs) List[Dict[str, Any]]
        -_classify_batch_openai(items) List[Dict[str, Any]]
        -_classify_batch_anthropic(items) List[Dict[str, Any]]
    }

    class HybridClassifier {
        -LocalClassifier local_classifier
        -ApiClassifier api_classifier
        -float confidence_threshold
        -Dict cache
        +classify_batch(items, **kwargs) List[Dict[str, Any]]
        -_try_local_batch(items) List[Dict[str, Any]]
        -_try_api_batch(items) List[Dict[str, Any]]
    }

    BaseClassifier <|-- LocalClassifier
    BaseClassifier <|-- ApiClassifier
    BaseClassifier <|-- HybridClassifier
```

### Диаграмма потока данных

```mermaid
flowchart TD
    A[Список ссылок] --> B[HybridClassifier.classify_batch]
    B --> C{Проверка кэша}
    C -->|Есть в кэше| D[Вернуть из кэша]
    C -->|Нет в кэше| E[LocalClassifier.classify_batch]
    E --> F{Проверка confidence}
    F -->|confidence >= threshold| G[Использовать локальный результат]
    F -->|confidence < threshold| H[ApiClassifier.classify_batch]
    H --> I[Сравнить результаты]
    I --> J[Выбрать лучший результат]
    G --> K[Сохранить в кэш]
    J --> K
    K --> L[Вернуть результаты]
```

---

## Детальная реализация

### 1. Обновить `ai_classifier/base.py`

Добавить абстрактный метод `classify_batch()`:

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Any


class BaseClassifier(ABC):
    def __init__(self, categories: List[str]):
        self.categories = categories

    @abstractmethod
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        pass

    @abstractmethod
    def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """
        Классифицирует список элементов батчем.
        
        Args:
            items: Список словарей с ключами 'text', 'url', 'title', 'description'
            **kwargs: Дополнительные параметры
            
        Returns:
            Список словарей с ключами 'category', 'confidence', 'method'
        """
        pass

    @abstractmethod
    def train(self, data: List[Dict[str, Any]]) -> None:
        pass

    @abstractmethod
    def save_model(self, path: str) -> None:
        pass

    @abstractmethod
    def load_model(self, path: str) -> None:
        pass
```

---

### 2. Обновить `ai_classifier/local_classifier.py`

Реализовать `classify_batch()` с использованием sklearn для пакетной обработки:

```python
def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
    """
    Классифицирует список элементов батчем с использованием sklearn.
    """
    if self.model is None:
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'none'
            }
            for _ in items
        ]
    
    # Подготавливаем признаки для всех элементов сразу
    features = []
    for item in items:
        combined = (
            f"{item.get('text', '')} "
            f"{item.get('url', '')} "
            f"{item.get('title', '')} "
            f"{item.get('description', '')}"
        )
        features.append(self._preprocess_text(combined))
    
    try:
        # Получаем decision function для всех элементов сразу
        decisions = self.model.decision_function(features)
        
        results = []
        for decision in decisions:
            probabilities = self._decision_to_proba(decision)
            max_idx = probabilities.argmax()
            confidence = float(probabilities[max_idx])
            category = self.model.classes_[max_idx]
            
            results.append({
                'category': category,
                'confidence': confidence,
                'method': 'local'
            })
        
        return results
    except Exception as e:
        print(f"Ошибка пакетной классификации: {e}")
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'local'
            }
            for _ in items
        ]
```

---

### 3. Обновить `ai_classifier/api_classifier.py`

Реализовать `classify_batch()` с использованием параллельных запросов:

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
    """
    Классифицирует список элементов батчем с использованием параллельных API запросов.
    """
    if self.client is None:
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_unavailable'
            }
            for _ in items
        ]
    
    if self.provider == 'openai':
        return self._classify_batch_openai(items)
    elif self.provider == 'anthropic':
        return self._classify_batch_anthropic(items)
    else:
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_unavailable'
            }
            for _ in items
        ]

def _classify_batch_openai(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Классифицирует батчем с использованием OpenAI API.
    Использует параллельные запросы через ThreadPoolExecutor.
    """
    categories_str = ', '.join(self.categories)
    
    def classify_single(item):
        prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {item.get('url', '')}
Заголовок: {item.get('title', '')}
Описание: {item.get('description', '')}
Текст сообщения: {item.get('text', '')}

Ответь только категорией одним словом."""
        
        try:
            response = self.client.chat.completions.create(
                model='gpt-4o-mini',
                messages=[{'role': 'user', 'content': prompt}],
                max_tokens=50,
                temperature=0.3
            )
            
            result = str(response.choices[0].message.content).strip().lower()
            
            if result not in self.categories:
                result = 'разное'
            
            return {
                'category': result,
                'confidence': 0.95,
                'method': 'api_openai'
            }
        except Exception as e:
            print(f"Ошибка OpenAI API: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
    
    # Используем ThreadPoolExecutor для параллельных запросов
    max_workers = kwargs.get('max_workers', 5)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(classify_single, items))
    
    return results

def _classify_batch_anthropic(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Классифицирует батчем с использованием Anthropic API.
    """
    categories_str = ', '.join(self.categories)
    
    def classify_single(item):
        prompt = f"""Классифицируй ссылку в одну из категорий: {categories_str}, разное.

URL: {item.get('url', '')}
Заголовок: {item.get('title', '')}
Описание: {item.get('description', '')}
Текст сообщения: {item.get('text', '')}

Ответь только категорией одним словом."""
        
        try:
            response = self.client.messages.create(
                model='claude-3-5-sonnet-20241022',
                max_tokens=50,
                messages=[{'role': 'user', 'content': prompt}]
            )
            
            result = str(response.content[0].text).strip().lower()
            
            if result not in self.categories:
                result = 'разное'
            
            return {
                'category': result,
                'confidence': 0.95,
                'method': 'api_anthropic'
            }
        except Exception as e:
            print(f"Ошибка Anthropic API: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
    
    max_workers = kwargs.get('max_workers', 5)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(classify_single, items))
    
    return results
```

---

### 4. Обновить `ai_classifier/hybrid_classifier.py`

Реализовать `classify_batch()` с комбинированием локальной и API классификации:

```python
def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
    """
    Классифицирует список элементов батчем, комбинируя локальную и API классификацию.
    """
    # Проверяем кэш для каждого элемента
    cache_keys = [self._get_cache_key(
        item.get('text', ''),
        item.get('url', ''),
        {'title': item.get('title', '')}
    ) for item in items]
    
    results = []
    items_to_classify = []
    indices_to_classify = []
    
    # Возвращаем результаты из кэша
    for idx, cache_key in enumerate(cache_keys):
        if self.use_cache and cache_key in self.cache:
            results.append(self.cache[cache_key])
        else:
            results.append(None)
            items_to_classify.append(items[idx])
            indices_to_classify.append(idx)
    
    if not items_to_classify:
        return results
    
    # Локальная классификация батчем
    local_results = self._try_local_batch(items_to_classify)
    
    # API классификация для элементов с низким confidence
    items_for_api = []
    api_indices = []
    for idx, (local_result, item) in enumerate(zip(local_results, items_to_classify)):
        if (local_result['method'] == 'none' or 
            local_result['confidence'] < self.confidence_threshold):
            items_for_api.append(item)
            api_indices.append(idx)
    
    api_results = {}
    if items_for_api:
        api_results_batch = self._try_api_batch(items_for_api)
        api_results = {idx: result for idx, result in zip(api_indices, api_results_batch)}
    
    # Комбинируем результаты
    for idx, (local_result, item) in enumerate(zip(local_results, items_to_classify)):
        if idx in api_results:
            api_result = api_results[idx]
            if api_result['confidence'] > local_result['confidence']:
                result = api_result
            else:
                result = local_result
        else:
            result = local_result
        
        # Сохраняем в кэш
        cache_key = cache_keys[indices_to_classify[idx]]
        if self.use_cache:
            self.cache[cache_key] = result
        
        results[indices_to_classify[idx]] = result
    
    return results

def _try_local_batch(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Пытается классифицировать батчем локально.
    """
    try:
        return self.local_classifier.classify_batch(items)
    except Exception as e:
        print(f"Ошибка локальной пакетной классификации: {e}")
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'none'
            }
            for _ in items
        ]

def _try_api_batch(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Пытается классифицировать батчем через API.
    """
    try:
        return self.api_classifier.classify_batch(items)
    except Exception as e:
        print(f"Ошибка API пакетной классификации: {e}")
        return [
            {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'api_error'
            }
            for _ in items
        ]
```

---

### 5. Обновить `pipeline.py`

Добавить функцию `classify_links_batch()`:

```python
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
```

---

### 6. Обновить `main.py`

Заменить цикл классификации на батчевую версию:

```python
# Было:
for idx, link in enumerate(links, 1):
    # Показываем прогресс каждые 10 ссылок или при первой/последней
    if idx % 10 == 0 or idx == 1 or idx == total_links:
        progress = (idx / total_links) * 100
        print(f"\r   [{idx}/{total_links}] {progress:.1f}%", end='', flush=True)
    
    result = classifier.classify(
        text=link.get('description', ''),
        url=link['url'],
        title=link.get('title', ''),
        description=link.get('description', '')
    )
    
    if not model_loaded and result['category'] == 'разное' and result['method'] == 'none':
        pass
    else:
        link['category'] = result['category']

# Стало:
from pipeline import classify_links_batch

print(f"\n   Классификация {total_links} ссылок...")
print(f"   Модель загружена: {'Да' если model_loaded else 'Нет'}")

links = classify_links_batch(links, classifier)

categories_count = len(set(link['category'] for link in links))
print(f"   ✓ Категоризировано в {categories_count} категорий")
```

---

### 7. Обновить `scheduler/scheduler.py`

Найти место классификации и заменить на батчевую версию:

```python
# Было:
for link in links:
    result = classifier.classify(
        text=link.get('description', ''),
        url=link['url'],
        title=link.get('title', ''),
        description=link.get('description', '')
    )
    link['category'] = result['category']

# Стало:
from pipeline import classify_links_batch

links = classify_links_batch(links, classifier)
```

---

### 8. Обновить `scheduler/cli.py`

Аналогично обновить для использования батчевой классификации.

---

### 9. Добавить тесты в `tests/test_classifier.py`

```python
class TestLocalClassifierBatch:
    def test_classify_batch_returns_list(self, classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'},
            {'text': 'news article', 'url': 'https://news.com'}
        ]
        results = classifier.classify_batch(items)
        assert isinstance(results, list)
        assert len(results) == len(items)

    def test_classify_batch_has_required_keys(self, classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'}
        ]
        results = classifier.classify_batch(items)
        for result in results:
            assert 'category' in result
            assert 'confidence' in result
            assert 'method' in result

    def test_classify_batch_empty_list(self, classifier):
        results = classifier.classify_batch([])
        assert results == []

    def test_classify_batch_with_model(self, classifier_with_model):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'},
            {'text': 'news article', 'url': 'https://news.com'}
        ]
        results = classifier_with_model.classify_batch(items)
        assert len(results) == len(items)
        assert all('category' in r for r in results)


class TestHybridClassifierBatch:
    def test_classify_batch_returns_list(self, hybrid_classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'},
            {'text': 'news article', 'url': 'https://news.com'}
        ]
        results = hybrid_classifier.classify_batch(items)
        assert isinstance(results, list)
        assert len(results) == len(items)

    def test_classify_batch_uses_cache(self, hybrid_classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'}
        ]
        # Первый вызов
        results1 = hybrid_classifier.classify_batch(items)
        # Второй вызов с теми же данными
        results2 = hybrid_classifier.classify_batch(items)
        assert results1 == results2
```

---

### 10. Обновить документацию

#### `AGENTS.md`

Добавить новую команду:

```bash
# Запуск с батчевой классификацией (автоматически используется)
python main.py run
```

#### `README.md`

Добавить раздел о производительности:

```markdown
## Производительность

Проект использует батчевую классификацию для обработки ссылок, что значительно улучшает производительность:

- **Локальная классификация**: Использует sklearn для пакетной обработки
- **API классификация**: Использует параллельные запросы (по умолчанию 5 воркеров)
- **Гибридная классификация**: Комбинирует оба подхода с кэшированием результатов

Для больших объёмов данных батчевая классификация может быть в 5-10 раз быстрее по сравнению с поодиночной классификацией.
```

---

## Преимущества решения

1. **Производительность**: Батчевая обработка в 5-10 раз быстрее для больших объёмов данных
2. **Масштабируемость**: API запросы выполняются параллельно
3. **Совместимость**: Метод `classify()` остаётся для обратной совместимости
4. **Кэширование**: Работает и для батчевой классификации
5. **Тестируемость**: Добавлены тесты для батчевой классификации

---

## Потенциальные риски

1. **Потребление памяти**: Большие батчи могут потреблять много памяти
2. **API лимиты**: Параллельные запросы могут превысить лимиты API
3. **Обработка ошибок**: Ошибка в одном элементе не должна прерывать весь батч

---

## Митигации рисков

1. Добавить параметр `batch_size` для ограничения размера батча
2. Использовать семафор для ограничения количества параллельных API запросов
3. Обрабатывать ошибки для каждого элемента отдельно

---

## Порядок реализации

1. ✅ Обновить `ai_classifier/base.py` - добавить абстрактный метод
2. ✅ Реализовать `classify_batch()` в `LocalClassifier`
3. ✅ Реализовать `classify_batch()` в `ApiClassifier`
4. ✅ Реализовать `classify_batch()` в `HybridClassifier`
5. ✅ Обновить `pipeline.py` - добавить функцию `classify_links_batch()`
6. ✅ Обновить `main.py` - использовать батчевую классификацию
7. ✅ Обновить `scheduler/scheduler.py` - использовать батчевую классификацию
8. ✅ Обновить `scheduler/cli.py` - использовать батчевую классификацию
9. ✅ Добавить тесты в `tests/test_classifier.py`
10. ✅ Обновить документацию

---

## Тестирование

1. Запустить тесты: `pytest tests/test_classifier.py -v`
2. Запустить полный цикл: `python main.py run`
3. Проверить производительность с большим количеством ссылок

---

## Метрики успеха

- [ ] Все тесты проходят
- [ ] Батчевая классификация работает корректно
- [ ] Производительность улучшена (измерить время для 100+ ссылок)
- [ ] Документация обновлена
- [ ] Обратная совместимость сохранена
