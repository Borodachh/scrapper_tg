# План исправления конфликта event loop

## Анализ текущей ситуации

### Проблемы с event loop

1. **`scheduler/scheduler.py:251-259` - Метод `run_once()`**
   - Создаёт новый event loop каждый раз при вызове
   - Использует `asyncio.new_event_loop()` и `loop.run_until_complete()`
   - Проблема: Может вызвать конфликт, если уже есть запущенный event loop

2. **`scheduler/cli.py:55-57` - Метод `_start()`**
   - Создаёт новый event loop и запускает `loop.run_forever()`
   - Проблема: AsyncIOScheduler уже управляет event loop, создание дополнительного loop избыточно

3. **`scheduler/cli.py:172-173` - Метод `run_export_command()`**
   - Создаёт новый event loop
   - Это корректно, так как это отдельная команда

### Текущее состояние

- [`_run_cycle_async()`](scheduler/scheduler.py:238-239) уже является корутиной (`async def`)
- Метод вызывается планировщиком APScheduler через [`add_job()`](scheduler/scheduler.py:221-227)
- AsyncIOScheduler уже управляет event loop

## План исправления

### 1. Исправить метод `run_once()` в `scheduler/scheduler.py`

**Проблема:** Метод создаёт новый event loop, что может вызвать конфликт.

**Решение:** Использовать `asyncio.run()` вместо ручного создания loop.

```python
def run_once(self) -> Dict[str, Any]:
    self.logger.info("Однократный запуск")
    return asyncio.run(self.run_full_cycle())
```

**Преимущества:**
- `asyncio.run()` автоматически создаёт и закрывает event loop
- Это рекомендуемый способ запуска корутин в Python 3.7+
- Упрощает код

### 2. Исправить метод `_start()` в `scheduler/cli.py`

**Проблема:** Создаёт новый event loop и запускает `loop.run_forever()`, хотя AsyncIOScheduler уже управляет loop.

**Решение:** Использовать `asyncio.run()` с бесконечным ожиданием.

```python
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
        # Используем asyncio.run() вместо ручного создания loop
        asyncio.run(self._wait_forever())
    except KeyboardInterrupt:
        print("\nОстановка планировщика...")
        self.scheduler.stop()
        print("Планировщик остановлен")

async def _wait_forever(self):
    """Бесконечное ожидание для работы планировщика"""
    try:
        # Просто ждём прерывания
        while True:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        pass
```

**Преимущества:**
- AsyncIOScheduler управляет своим event loop
- Мы просто создаём отдельный loop для ожидания
- Более чистая архитектура

### 3. Оставить `run_export_command()` без изменений

Метод [`run_export_command()`](scheduler/cli.py:159-221) корректно создаёт новый event loop, так как это отдельная команда, которая не связана с планировщиком.

## Диаграмма потока управления

```mermaid
graph TD
    A[Пользователь запускает команду] --> B{Тип команды?}
    
    B -->|schedule start| C[cli.py: _start]
    B -->|schedule run| D[cli.py: _run_once]
    B -->|export| E[cli.py: run_export_command]
    
    C --> F[scheduler.start]
    F --> G[AsyncIOScheduler.add_job]
    G --> H[Запуск планировщика]
    H --> I[asyncio.run _wait_forever]
    
    D --> J[scheduler.run_once]
    J --> K[asyncio.run run_full_cycle]
    
    E --> L[asyncio.new_event_loop]
    L --> M[Экспорт данных]
    
    style K fill:#90EE90
    style I fill:#90EE90
```

## Файлы для изменения

1. [`scheduler/scheduler.py`](scheduler/scheduler.py:251-259)
   - Метод `run_once()`: заменить ручное создание loop на `asyncio.run()`

2. [`scheduler/cli.py`](scheduler/cli.py:55-57)
   - Метод `_start()`: заменить `loop.run_forever()` на `asyncio.run(_wait_forever())`
   - Добавить новый асинхронный метод `_wait_forever()`

## Тестирование

После внесения изменений необходимо протестировать:

1. **Запуск планировщика:**
   ```bash
   python main.py schedule start
   ```
   - Проверить, что планировщик запускается
   - Проверить, что Ctrl+C корректно останавливает планировщик

2. **Однократный запуск:**
   ```bash
   python main.py schedule run
   ```
   - Проверить, что цикл выполняется один раз
   - Проверить отсутствие ошибок event loop

3. **Экспорт:**
   ```bash
   python main.py export --format csv
   ```
   - Проверить, что экспорт работает корректно

## Риски

- **Низкий риск:** Изменения затрагивают только управление event loop
- **Требуется тестирование:** Необходимо проверить работу планировщика после изменений
- **Обратная совместимость:** Изменения не затрагивают API методов

## Вывод

Проблема с event loop заключается в избыточном ручном создании event loop в методах `run_once()` и `_start()`. Использование `asyncio.run()` упростит код и устранит потенциальные конфликты.
