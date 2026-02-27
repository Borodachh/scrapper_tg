# Telegram Favorites Parser

Парсер для сортировки ссылок из "Избранного" (Saved Messages) в Telegram по дате, тематике и актуальности с поддержкой экспорта в CSV, Obsidian и AI-классификацией.

## Особенности

- 🚀 **Быстрый парсинг**: Прямой доступ к Saved Messages через API, без перебора диалогов
- 🧠 **AI-классификация**: Гибридный подход с кластеризацией и API fallback
- 📁 **Obsidian интеграция**: Vault с папками по категориям + Daily notes
- 📊 **CSV экспорт**: Экспорт в удобном табличном формате
- ⏰ **Планировщик**: Cron-like расписание для автоматического парсинга
- 🔍 **Кластеризация**: Автоматическое определение категорий при ≥100 ссылках
- 🤖 **API интеграция**: Поддержка OpenAI GPT и Anthropic Claude

## Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd scrapper_tg
```

2. Создайте виртуальное окружение:
```bash
python -m venv venv

# Windows PowerShell (от имени администратора):
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
venv\Scripts\Activate.ps1

# Windows CMD:
venv\Scripts\activate.bat

# Linux/Mac:
source venv/bin/activate
```

3. Установите зависимости:
```bash
pip install -r requirements.txt
```

4. Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```

5. Получите API данные:
- Получите API ID и API Hash на https://my.telegram.org
- Укажите ваш номер телефона
- (Опционально) Добавьте API ключи OpenAI или Anthropic

## Использование

### Полный цикл (парсинг → классификация → экспорт)

```bash
python main.py run
```

Парсер получит до 1000 последних сообщений из "Избранного" и обработает их.

### Планировщик

```bash
# Запустить планировщик
python main.py schedule start

# Остановить планировщик
python main.py schedule stop

# Статус планировщика
python main.py schedule status

# Однократный запуск
python main.py schedule run

# Переобучение классификатора
python main.py schedule retrain

# Просмотр категорий
python main.py schedule categories
```

### Экспорт

```bash
# Только CSV
python main.py export --format csv

# Только Obsidian
python main.py export --format obsidian

# Все форматы
python main.py export --format all

# Указать свой путь
python main.py export --format csv --path /path/to/export.csv
```

## Конфигурация

### Файл .env

```bash
# Telegram API (обязательно)
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
TELEGRAM_PHONE=+79991234567

# AI API (опционально)
OPENAI_API_KEY=sk-proj-...
ANTHROPIC_API_KEY=sk-ant-...

# Примечание: настройки планировщика, Obsidian, экспорта и AI
# задаются в файле scheduler/scheduler_config.yaml, а не в .env
```

### Файл scheduler/scheduler_config.yaml

```yaml
scheduler:
  enabled: true
  cron: "0 9 * * *"  # Ежедневно в 9:00
  timezone: "Europe/Moscow"

ai:
  clustering:
    min_links: 100
    auto_retrain: false
  
  hybrid:
    confidence_threshold: 0.7
    use_api_fallback: true
  
  api_provider: "openai"  # "openai", "anthropic", "none"

export:
  formats:
    - csv
    - obsidian
  
  csv:
    enabled: true
    path: "exports/favorites.csv"
  
  obsidian:
    enabled: true
    vault_path: "vault/"
    create_folders_by_category: true
    daily_notes: true
```

## Структура проекта

```
scrapper_tg/
├── AGENTS.md              # Гайд для AI агентов
├── main.py                # Точка входа (CLI)
├── parser.py              # Telegram парсер (Saved Messages)
├── analyzer.py            # Базовый анализатор ссылок
├── requirements.txt       # Зависимости
├── .env.example           # Пример конфигурации
│
├── ai_classifier/         # AI классификация
│   ├── __init__.py
│   ├── base.py            # Базовый интерфейс
│   ├── local_classifier.py  # Локальная модель (SVM)
│   ├── api_classifier.py    # API классификатор
│   ├── hybrid_classifier.py # Гибридный подход
│   ├── training.py        # Обучение классификатора
│   ├── clustering/        # Кластеризация
│   │   ├── vectorizer.py  # TF-IDF векторизация
│   │   ├── clusterer.py   # K-Means кластеризация
│   │   └── namer.py       # Именование кластеров
│   └── models/            # Сохраненные модели
│
├── exporters/             # Модули экспорта
│   ├── __init__.py
│   ├── base.py            # Базовый класс
│   ├── csv_exporter.py    # CSV экспорт
│   ├── markdown_exporter.py # Markdown экспорт
│   └── obsidian_exporter.py # Obsidian интеграция
│
├── scheduler/             # Планировщик
│   ├── __init__.py
│   ├── scheduler.py       # APScheduler
│   ├── cli.py             # CLI интерфейс
│   ├── config.py          # Конфигурация
│   └── scheduler_config.yaml # Конфигурационный файл
│
├── vault/                 # Obsidian vault
│   ├── технологии/
│   ├── новости/
│   ├── образование/
│   ├── разное/
│   └── Daily notes/
│
└── exports/               # Папка для экспорта
```

## AI Классификация

### Логика работы

1. **При наличии модели**: Используется локальная SVM модель
2. **При низкой уверенности (<0.7)**: Запрос к API (OpenAI/Anthropic)
3. **При отсутствии API**: Используется локальный результат
4. **При отсутствии модели и ≥100 ссылок**: Автоматическая кластеризация
5. **При <100 ссылок**: Базовая эвристическая категоризация

### Производительность

Проект использует батчевую классификацию для обработки ссылок, что значительно улучшает производительность:

- **Локальная классификация**: Использует sklearn для пакетной обработки
- **API классификация**: Использует параллельные запросы (по умолчанию 5 воркеров)
- **Гибридная классификация**: Комбинирует оба подхода с кэшированием результатов

Для больших объёмов данных батчевая классификация может быть в 5-10 раз быстрее по сравнению с поодиночной классификацией.

### Категории

Предопределенные категории:
- технологии
- новости
- образование
- развлечения
- бизнес
- наука
- здоровье
- путешествия
- еда
- финансы
- разное

### Переобучение

```bash
# Переобучение классификатора
python main.py schedule retrain
```

## Obsidian Интеграция

### Формат заметок

```markdown
---
type: article
category: технологии
date: 2026-02-03
created: 2026-02-03T09:30:00
source: Telegram
url: https://example.com
tags: [python, async, #технологии]
---

# [[Python Async Guide]]

Ссылка: https://example.com

**Дата сохранения:** 2026-02-03

**Источник:** Избранное в Telegram

## Описание
Краткое описание статьи...
```

### Daily Notes

```
vault/Daily notes/2026-02-03.md
```

Ежедневные заметки с перечнем новых ссылок, сгруппированных по категориям.

## CSV Экспорт

### Формат

| Категория | Заголовок | Ссылка | Дата | Домен |
|-----------|-----------|--------|------|-------|
| технологии | Python Async Guide | https://... | 2026-02-03 | example.com |

Поля:
- Категория
- Заголовок
- Ссылка
- Дата
- Домен

## Планировщик

### Cron-расписание

```
"0 9 * * *"  # Ежедневно в 9:00
"0 */6 * * *" # Каждые 6 часов
"0 0 * * 0"  # Еженедельно в воскресенье
```

### Логирование

Логи сохраняются в `scheduler/logs/scheduler.log`

## Результаты работы

- `exports/favorites.csv` - CSV файл с классифицированными ссылками
- `vault/` - Obsidian vault с папками по категориям
- `ai_classifier/auto_categories.yaml` - Сохраненные категории
- `ai_classifier/models/classifier_model.pkl` - Обученная модель
- `scheduler/logs/scheduler.log` - Логи планировщика
- `session_name.session` - Файл сессии Telegram

## Зависимости

- `telethon` - Telegram клиент
- `aiohttp` - Асинхронный HTTP клиент
- `python-dotenv` - Управление переменными окружения
- `pandas` - Работа с CSV
- `numpy` - Вычисления
- `requests` - HTTP запросы
- `apscheduler` - Планировщик
- `pyyaml` - YAML конфигурация
- `openai` - OpenAI API клиент
- `anthropic` - Anthropic API клиент
- `nltk` - Обработка текста
- `scikit-learn` - Машинное обучение
- `beautifulsoup4` - Парсинг HTML

## Устранение неполадок

### Ошибка "Model not found"

- Убедитесь, что `ai_classifier/models/classifier_model.pkl` существует
- Запустите переобучение: `python main.py schedule retrain`

### Ошибка "No messages found"

- Проверьте, что в "Избранном" есть сообщения с ссылками
- Убедитесь, что TELEGRAM_API_ID, TELEGRAM_API_HASH и TELEGRAM_PHONE верны
- Попробуйте удалить `session_name.session` и авторизоваться заново

### Ошибка API

- Проверьте, что API ключи заданы в `.env`
- Проверьте баланс аккаунта API провайдера

### Ошибка виртуального окружения (Windows)

Если не активируется venv:
```powershell
# PowerShell от имени администратора:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Затем:
venv\Scripts\Activate.ps1
```

Или используйте обычную командную строку:
```cmd
venv\Scripts\activate.bat
```

## Лицензия

MIT License

## Contributing

Contributions are welcome! Please open an issue or submit a pull request.
