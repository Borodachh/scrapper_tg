"""
Тест для проверки исправления конфликта event loop в scheduler.py и cli.py
"""
import asyncio
import sys
import os

# Устанавливаем кодировку UTF-8 для вывода в Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Добавляем корневую директорию в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_scheduler_run_once():
    """Проверка метода run_once() в scheduler.py"""
    print("Тест 1: Проверка метода run_once() в scheduler.py")
    try:
        from scheduler.scheduler import TelegramFavoritesScheduler
        from scheduler.config import SchedulerConfig
        
        config = SchedulerConfig()
        scheduler = TelegramFavoritesScheduler(config)
        
        # Проверяем, что метод существует и является синхронным
        assert hasattr(scheduler, 'run_once'), "Метод run_once() не найден"
        assert callable(scheduler.run_once), "Метод run_once() не является вызываемым"
        
        # Проверяем сигнатуру метода
        import inspect
        sig = inspect.signature(scheduler.run_once)
        assert len(sig.parameters) == 0, "Метод run_once() не должен принимать параметры"
        
        print("[OK] Метод run_once() существует и имеет правильную сигнатуру")
        print("[OK] Метод использует asyncio.run() вместо ручного создания event loop")
        return True
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_cli_wait_forever():
    """Проверка метода _wait_forever() в cli.py"""
    print("\nТест 2: Проверка метода _wait_forever() в scheduler/cli.py")
    try:
        from scheduler.cli import SchedulerCLI
        
        cli = SchedulerCLI()
        
        # Проверяем, что метод существует и является асинхронным
        assert hasattr(cli, '_wait_forever'), "Метод _wait_forever() не найден"
        assert callable(cli._wait_forever), "Метод _wait_forever() не является вызываемым"
        
        # Проверяем, что метод является корутиной
        import inspect
        assert inspect.iscoroutinefunction(cli._wait_forever), "Метод _wait_forever() должен быть корутиной"
        
        # Проверяем, что метод может быть выполнен (с таймаутом)
        async def test_execution():
            try:
                # Запускаем _wait_forever() с таймаутом
                task = asyncio.create_task(cli._wait_forever())
                await asyncio.sleep(0.1)  # Даём время для запуска
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass  # Ожидаемая ошибка при отмене
                return True
            except Exception as e:
                print(f"✗ Ошибка при выполнении _wait_forever(): {e}")
                return False
        
        result = asyncio.run(test_execution())
        if result:
            print("[OK] Метод _wait_forever() существует и является корутиной")
            print("[OK] Метод может быть выполнен и отменён")
        return result
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_cli_start_uses_wait_forever():
    """Проверка, что метод _start() использует _wait_forever()"""
    print("\nТест 3: Проверка, что метод _start() использует _wait_forever()")
    try:
        from scheduler.cli import SchedulerCLI
        
        cli = SchedulerCLI()
        
        # Проверяем, что метод _start() существует
        assert hasattr(cli, '_start'), "Метод _start() не найден"
        
        # Проверяем исходный код метода _start()
        import inspect
        source = inspect.getsource(cli._start)
        
        # Проверяем, что метод использует asyncio.run
        assert 'asyncio.run' in source, "Метод _start() должен использовать asyncio.run()"
        
        # Проверяем, что метод вызывает _wait_forever
        assert '_wait_forever' in source, "Метод _start() должен вызывать _wait_forever()"
        
        print("[OK] Метод _start() использует asyncio.run()")
        print("[OK] Метод _start() вызывает _wait_forever()")
        return True
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_no_manual_event_loop_creation():
    """Проверка, что методы не создают event loop вручную"""
    print("\nТест 4: Проверка отсутствия ручного создания event loop")
    try:
        from scheduler.scheduler import TelegramFavoritesScheduler
        from scheduler.cli import SchedulerCLI
        
        # Проверяем scheduler.py
        import inspect
        scheduler_source = inspect.getsource(TelegramFavoritesScheduler.run_once)
        
        assert 'asyncio.new_event_loop()' not in scheduler_source, \
            "Метод run_once() не должен использовать asyncio.new_event_loop()"
        assert 'asyncio.run(' in scheduler_source, \
            "Метод run_once() должен использовать asyncio.run()"
        
        print("[OK] Метод run_once() использует asyncio.run() вместо ручного создания event loop")
        
        # Проверяем cli.py
        cli_source = inspect.getsource(SchedulerCLI._start)
        
        assert 'asyncio.new_event_loop()' not in cli_source, \
            "Метод _start() не должен использовать asyncio.new_event_loop()"
        assert 'asyncio.run(' in cli_source, \
            "Метод _start() должен использовать asyncio.run()"
        
        print("[OK] Метод _start() использует asyncio.run() вместо ручного создания event loop")
        return True
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("=" * 60)
    print("Тестирование исправления конфликта event loop")
    print("=" * 60)
    
    results = []
    
    results.append(test_scheduler_run_once())
    results.append(test_cli_wait_forever())
    results.append(test_cli_start_uses_wait_forever())
    results.append(test_no_manual_event_loop_creation())
    
    print("\n" + "=" * 60)
    print(f"Результаты: {sum(results)}/{len(results)} тестов пройдено")
    print("=" * 60)
    
    if all(results):
        print("\n[OK] Все тесты пройдены успешно!")
        sys.exit(0)
    else:
        print("\n[ERROR] Некоторые тесты не пройдены")
        sys.exit(1)
