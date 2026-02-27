# AGENTS.md

This file contains guidelines for AI coding agents working on this repository.

## Project Overview

Telegram Favorites Parser - A Python application that parses links from Telegram's "Saved Messages" folder, classifies them using AI (hybrid local/API approach), and exports to CSV and Obsidian formats.

## Build/Test/Lint Commands

```bash
# Run the application
python main.py run

# Run specific commands
python main.py schedule start
python main.py export --format csv

# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env

# Run a single Python file directly (for testing modules)
python -m ai_classifier.base
python -m exporters.csv_exporter

# Run tests
pytest tests/
pytest tests/test_analyzer.py -v
pytest tests/test_classifier.py -v
pytest tests/test_exporters.py -v
```

## Code Style Guidelines

### Python Conventions

- **Naming**:
  - Classes: `PascalCase` (e.g., `HybridClassifier`, `BaseExporter`)
  - Functions/Methods: `snake_case` (e.g., `classify_link`, `export_data`)
  - Variables: `snake_case` (e.g., `api_provider`, `confidence_threshold`)
  - Constants: `UPPER_CASE` (e.g., `DEFAULT_CONFIG`)
  - Private methods: `_leading_underscore` (e.g., `_load_config`, `_try_local_classification`)

### Type Hints

Always use type hints for function parameters and return types:

```python
from typing import List, Dict, Any, Optional

def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
    pass

def get_domain(self, url: str) -> str:
    pass
```

### Imports

Group imports in this order with blank lines between:
1. Standard library imports
2. Third-party imports
3. Local module imports (use relative imports within packages)

```python
import asyncio
import os
from typing import List, Dict, Any

from dotenv import load_dotenv
from telethon import TelegramClient

from parser import TelegramFavoritesParser
from ai_classifier import HybridClassifier
```

### Class Structure

- Use abstract base classes for interfaces (see `ai_classifier/base.py`, `exporters/base.py`)
- Include type hints in `__init__` parameters
- Use two blank lines between methods
- Use one blank line between class-level code blocks

```python
class BaseClassifier:
    def __init__(self, categories: List[str]):
        self.categories = categories
    
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError("Subclasses must implement classify()")
```

### Error Handling

- Use try/except with specific exception messages in Russian
- Print user-friendly error messages
- Return sensible defaults on errors (empty dicts/lists)

```python
try:
    return self.local_classifier.load_model(path)
except FileNotFoundError:
    print("Локальная модель не найдена. API будет использоваться как основной классификатор.")
```

### Configuration

- Use `.env` files for secrets (loaded via `python-dotenv`)
- Use YAML for structured config (`scheduler/scheduler_config.yaml`)
- Provide sensible defaults in code

### Output Language

User-facing messages and comments are in **Russian**.
Code (variables, functions, classes) uses **English**.

### File Organization

```
scrapper_tg/
├── main.py                 # CLI entry point
├── parser.py               # Telegram parsing
├── analyzer.py             # Link analysis
├── requirements.txt        # Dependencies
├── .env.example           # Environment template
├── ai_classifier/         # AI classification package
│   ├── __init__.py
│   ├── base.py            # Abstract base class
│   ├── hybrid_classifier.py
│   └── clustering/        # Sub-package
├── exporters/             # Export package
│   ├── __init__.py
│   ├── base.py
│   └── csv_exporter.py
└── scheduler/             # Scheduling package
    ├── config.py
    └── scheduler.py
```

## Architecture Patterns

1. **Abstract Base Classes**: Define interfaces in `base.py` files
2. **Hybrid Approach**: Combine local ML with API fallback for classification
3. **Configuration Classes**: Centralized config loading with defaults
4. **Exporter Pattern**: Pluggable exporters with common base

## Environment Variables

Required:
- `TELEGRAM_API_ID`
- `TELEGRAM_API_HASH`
- `TELEGRAM_PHONE`

Optional:
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`

## Common Tasks

### Adding a new classifier
1. Inherit from `BaseClassifier` in `ai_classifier/base.py`
2. Implement `classify()`, `classify_batch()`, `train()`, `save_model()`, `load_model()`
3. Add to `HybridClassifier` if needed

### Batch Classification
The project supports batch classification for improved performance:
- `classify_batch()` method in `BaseClassifier` - abstract method for batch processing
- `LocalClassifier.classify_batch()` - uses sklearn for efficient batch processing
- `ApiClassifier.classify_batch()` - uses parallel API requests (ThreadPoolExecutor)
- `HybridClassifier.classify_batch()` - combines local and API classification with caching
- Use `classify_links_batch()` from `pipeline.py` for batch classification of links

### Adding a new exporter
1. Inherit from `BaseExporter` in `exporters/base.py`
2. Implement `export()` method
3. Register in `exporters/__init__.py`

### Adding CLI commands
1. Modify argument parser in `main.py`
2. Handle in the main function with if/elif
