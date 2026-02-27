# План правок по результатам Code Review

## Статус: 📋 Готов к реализации

---

## 🔴 Фаза 1: Критические правки (быстро, высокий приоритет)

### 1.1 Удалить мёртвый файл `exporters/exporters.py`
- **Файл:** `exporters/exporters.py`
- **Проблема:** Полностью дублирует `exporters/__init__.py`, нигде не импортируется
- **Действие:** Удалить файл
- **Риск:** Нулевой

### 1.2 Убрать код уровня модуля из `parser.py`
- **Файл:** `parser.py:10-24`
- **Проблема:** `load_dotenv()`, создание `TelegramClient` и `raise ValueError` выполняются при любом `import parser`
- **Действие:**
  - Удалить строки 10-24 (глобальные переменные `api_id_str`, `api_hash`, `phone`, `client`)
  - Убрать `raise ValueError` на уровне модуля
  - Оставить только класс `TelegramFavoritesParser` и `if __name__ == '__main__'`
  - В `if __name__ == '__main__'` добавить локальную инициализацию клиента
- **Риск:** Низкий — `main.py` и `scheduler.py` уже передают клиент в конструктор

### 1.3 Исправить конфликт event loop в `scheduler.py`
- **Файл:** `scheduler/scheduler.py:248-254`
- **Проблема:** `_run_cycle_async` создаёт новый event loop внутри `AsyncIOScheduler`
- **Действие:** Сделать `_run_cycle_async` корутиной (`async def`) и использовать `asyncio.ensure_future()`
- **Риск:** Средний — требует тестирования планировщика

### 1.4 Исправить вероятности `LinearSVC`
- **Файл:** `ai_classifier/local_classifier.py:123-129`
- **Проблема:** Применяется `sigmoid` вместо `softmax` для многоклассовой задачи
- **Действие:** Заменить `_decision_to_proba` на корректный `softmax`:
  ```python
  def _decision_to_proba(self, decision):
      import numpy as np
      decision = np.array(decision)
      # softmax для многоклассовой задачи
      exp_d = np.exp(decision - decision.max())
      return exp_d / exp_d.sum()
  ```
- **Риск:** Низкий — улучшает качество классификации

---

## 🟠 Фаза 2: Архитектурные правки (рефакторинг)

### 2.1 Добавить `ABC` в базовые классы
- **Файлы:** `ai_classifier/base.py`, `exporters/base.py`
- **Проблема:** `AGENTS.md` требует ABC, но они не используются
- **Действие:**
  ```python
  from abc import ABC, abstractmethod
  
  class BaseClassifier(ABC):
      @abstractmethod
      def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]: ...
      @abstractmethod
      def train(self, data: List[Dict[str, Any]]) -> None: ...
      @abstractmethod
      def save_model(self, path: str) -> None: ...
      @abstractmethod
      def load_model(self, path: str) -> None: ...
  ```
- **Риск:** Низкий

### 2.2 Вынести дублирующую логику в `utils.py`
- **Файлы:** `main.py:75-87`, `scheduler/scheduler.py:50-60`, `scheduler/cli.py:164-176`
- **Проблема:** Парсинг env-переменных Telegram дублируется в 3 местах
- **Действие:** Создать `utils.py` с функцией:
  ```python
  def get_telegram_credentials() -> tuple[int, str, str]:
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
  ```
- **Риск:** Низкий

### 2.3 Вынести дублирующую логику классификации в `pipeline.py`
- **Файлы:** `main.py:139-158`, `scheduler/scheduler.py:133-142`, `scheduler/cli.py:200-213`
- **Проблема:** Одинаковый код классификации ссылок в 3 местах
- **Действие:** Создать `pipeline.py` с функцией `classify_links(links, classifier)` и `train_classifier(links, config)`
- **Риск:** Средний — требует обновления всех 3 файлов

### 2.4 Убрать лишний файл-прокси `ai_classifier/training.py`
- **Файл:** `ai_classifier/training.py`
- **Проблема:** Просто реэкспортирует `ClassifierTrainer` из `trainer.py`
- **Действие:** Обновить `ai_classifier/__init__.py` — импортировать напрямую из `trainer`:
  ```python
  from .trainer import ClassifierTrainer
  ```
  Затем удалить `training.py`
- **Риск:** Низкий

### 2.5 Убрать `print()` из конструктора `SchedulerConfig`
- **Файл:** `scheduler/config.py:67-74`
- **Проблема:** При каждом создании объекта `SchedulerConfig` выводится сообщение
- **Действие:** Заменить `print()` на `logging.debug()` или убрать совсем
- **Риск:** Нулевой

---

## 🟡 Фаза 3: Качество кода (мелкие правки)

### 3.1 Исправить YAML frontmatter в `markdown_exporter.py`
- **Файл:** `exporters/markdown_exporter.py:41-49`
- **Проблема:** `str(value).replace("'", '"')` генерирует невалидный YAML
- **Действие:** Использовать `yaml.dump()` для сериализации значений:
  ```python
  import yaml
  def create_frontmatter(self, data: Dict[str, Any]) -> str:
      return f"---\n{yaml.dump(data, allow_unicode=True, default_flow_style=False)}---\n\n"
  ```
- **Риск:** Низкий — улучшает совместимость с Obsidian

### 3.2 Исправить теги в YAML frontmatter Obsidian
- **Файл:** `exporters/obsidian_exporter.py:95`
- **Проблема:** `'tags': [f'#{category}']` — `#` в YAML нужно экранировать
- **Действие:** Убрать `#` из значений тегов в frontmatter (Obsidian добавляет `#` сам):
  ```python
  'tags': [category]  # Obsidian сам добавит #
  ```
- **Риск:** Нулевой

### 3.3 Исправить голый `except:` в `analyzer.py`
- **Файл:** `analyzer.py:73-78`
- **Действие:** `except:` → `except Exception:`
- **Риск:** Нулевой

### 3.4 Добавить версии в `requirements.txt`
- **Файл:** `requirements.txt`
- **Проблема:** 7 из 14 пакетов без версий
- **Действие:** Добавить минимальные версии согласно `IMPLEMENTATION_SUMMARY.md`:
  ```
  telethon>=1.20.0
  aiohttp>=3.8.0
  python-dotenv>=1.0.0
  dateparser>=1.1.0
  beautifulsoup4>=4.12.0
  nltk>=3.8.0
  scikit-learn>=1.3.0
  ```
- **Риск:** Нулевой

### 3.5 Исправить shallow copy в `SchedulerConfig`
- **Файл:** `scheduler/config.py:71`
- **Действие:** `self.DEFAULT_CONFIG.copy()` → `copy.deepcopy(self.DEFAULT_CONFIG)`
- **Риск:** Нулевой

### 3.6 Перенести импорты из методов на уровень модуля
- **Файлы:**
  - `ai_classifier/clustering/namer.py:91` — `from collections import Counter`
  - `ai_classifier/trainer.py:174` — `import yaml`
- **Риск:** Нулевой

### 3.7 Исправить устаревший `asyncio.get_event_loop()` в `cli.py`
- **Файл:** `scheduler/cli.py:54`
- **Действие:** `asyncio.get_event_loop().run_forever()` → `asyncio.new_event_loop().run_forever()`
- **Риск:** Низкий

### 3.8 Исправить двойной проход по словарю в `categorize_url`
- **Файл:** `analyzer.py:60-71`
- **Действие:**
  ```python
  max_score = max(scores.values())
  if max_score == 0:
      return 'разное'
  return max(scores, key=scores.get)
  ```
- **Риск:** Нулевой

---

## 🔵 Фаза 4: Производительность

### 4.1 Исправить двойной запуск KMeans
- **Файл:** `ai_classifier/clustering/clusterer.py:33-65`
- **Проблема:** `find_optimal_clusters()` запускает KMeans до 12 раз, затем `cluster()` запускает ещё раз
- **Действие:** Сохранять лучшую модель в `find_optimal_clusters()` и переиспользовать:
  ```python
  def find_optimal_clusters(self, vectors) -> int:
      best_score = -1
      best_k = 8
      best_model = None
      ...
      if score > best_score:
          best_score = score
          best_k = k
          best_model = kmeans  # сохраняем лучшую модель
      ...
      self._best_model = best_model  # кэшируем
      return best_k
  
  def cluster(self, vectors, n_clusters=None):
      if n_clusters is None:
          n_clusters = self.find_optimal_clusters(vectors)
          if hasattr(self, '_best_model') and self._best_model:
              self.model = self._best_model  # переиспользуем
              self.labels = self.model.labels_
              return self.labels
      ...
  ```
- **Риск:** Низкий

### 4.2 Батчевая классификация
- **Файл:** `main.py:139-158`
- **Проблема:** Классификация по одной ссылке вместо батча
- **Действие:** Для `LocalClassifier` добавить метод `classify_batch(items)` с `model.predict(batch)`
- **Риск:** Средний

### 4.3 Асинхронные HTTP-запросы (опционально, высокая сложность)
- **Файл:** `analyzer.py:85-168`
- **Проблема:** Синхронные `requests.get()` блокируют при большом числе ссылок
- **Действие:** Переписать `analyze_links()` на `aiohttp` с `asyncio.gather()` и семафором
- **Риск:** Высокий — требует изменения сигнатуры метода и всех вызывающих мест
- **Примечание:** `aiohttp` уже есть в `requirements.txt`

---

## 🟢 Фаза 5: Надёжность

### 5.1 Исправить `os.makedirs('')` в `scheduler.py`
- **Файл:** `scheduler/scheduler.py:35`
- **Действие:**
  ```python
  log_dir = os.path.dirname(log_file)
  if log_dir:  # только если директория не пустая
      os.makedirs(log_dir, exist_ok=True)
  ```
- **Риск:** Нулевой

### 5.2 Вынести дублирующий парсинг дат в `obsidian_exporter.py`
- **Файл:** `exporters/obsidian_exporter.py:69-79` и `131-141`
- **Действие:** Создать приватный метод `_parse_date(date_str) -> datetime`
- **Риск:** Нулевой

### 5.3 Исправить двойной вызов `filter_small_clusters` в `trainer.py`
- **Файл:** `ai_classifier/trainer.py:52` и `69`
- **Действие:** Убрать дублирующий вызов на строке 69
- **Риск:** Нулевой

### 5.4 Добавить базовые тесты
- **Новые файлы:** `tests/test_analyzer.py`, `tests/test_classifier.py`, `tests/test_exporters.py`
- **Действие:** Создать `tests/` директорию с pytest тестами для:
  - `test_analyzer.py` — тесты `categorize_url()`, `get_domain()`, `is_problematic_domain()`
  - `tests/test_classifier.py` — тесты `LocalClassifier.classify()` без модели
  - `tests/test_exporters.py` — тесты `BaseExporter.prepare_data()`, `CsvExporter.export()`
- **Риск:** Нулевой

---

## 📝 Фаза 6: Документация

### 6.1 Исправить несоответствие `.env` и YAML конфига в `README.md`
- **Файл:** `README.md:115-130`
- **Проблема:** `ENABLE_SCHEDULER`, `OBSIDIAN_VAULT_PATH` и другие переменные описаны в `.env`, но реально читаются только из YAML
- **Действие:** Либо добавить чтение этих переменных из `.env` в `SchedulerConfig`, либо убрать их из примера `.env` в README
- **Риск:** Нулевой

### 6.2 Обновить `AGENTS.md` — добавить команды для тестов
- **Файл:** `AGENTS.md:9-30`
- **Действие:** Добавить команды запуска тестов после их создания:
  ```bash
  # Запуск тестов
  pytest tests/
  pytest tests/test_analyzer.py -v
  ```
- **Риск:** Нулевой

---

## Порядок реализации

```
Фаза 1 (критично, быстро):
  1.1 Удалить exporters/exporters.py
  1.2 Исправить parser.py
  1.4 Исправить вероятности LinearSVC

Фаза 2 (архитектура):
  2.1 Добавить ABC в base.py
  2.4 Убрать training.py
  2.2 Создать utils.py
  2.5 Убрать print() из SchedulerConfig

Фаза 3 (мелкие правки, все быстрые):
  3.1-3.8 Все мелкие исправления

Фаза 4 (производительность):
  4.1 Исправить двойной KMeans
  4.2 Батчевая классификация

Фаза 5 (надёжность):
  5.1-5.3 Мелкие исправления
  5.4 Добавить тесты

Фаза 6 (документация):
  6.1-6.2 Обновить README и AGENTS.md

Фаза 1.3 (конфликт event loop) — отдельно, требует тестирования
Фаза 4.3 (async HTTP) — отдельно, высокая сложность
```

---

## Оценка объёма

| Фаза | Файлов затронуто | Сложность |
|------|-----------------|-----------|
| Фаза 1 | 3 | Низкая-Средняя |
| Фаза 2 | 7 (+2 новых) | Средняя |
| Фаза 3 | 8 | Низкая |
| Фаза 4 | 2 | Средняя |
| Фаза 5 | 4 (+3 новых) | Низкая-Средняя |
| Фаза 6 | 2 | Низкая |
| **Итого** | **~26 файлов** | |
