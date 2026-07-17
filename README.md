# Прогноз погоды

Приложение на Python для получения текущей погоды через OpenWeatherMap по названию города или координатам. Доступны консольный и Streamlit-интерфейсы.

## Требования

- Python 3.10+
- API-ключ OpenWeatherMap

## Установка

В корне проекта создайте виртуальное окружение и установите зависимости:

```powershell
python -m venv venv; .\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Скопируйте `.env.example` в `.env` и укажите ключ:

```env
API_KEY=ваш_ключ_openweathermap
```

## Запуск

Консольный интерфейс:

```powershell
python weather_app.py
```

Веб-интерфейс Streamlit:

```powershell
streamlit run app.py
```

Также на Windows можно открыть `start.bat` (двойным кликом или из `cmd`) — он откроет окно PowerShell с меню выбора режима:

```
=== ПРОГНОЗ ПОГОДЫ ===
1 — Консольный интерфейс (CLI)
2 — Веб-интерфейс Streamlit
0 — Выход
```

В PowerShell можно вызвать то же меню напрямую:

```powershell
.\start.ps1
```

В VS Code выберите конфигурацию **«Прогноз погоды»** и запустите её клавишей `F5`. Конфигурация использует путь `${workspaceFolder}\venv\Scripts\python.exe`, поэтому не зависит от имени профиля Windows и не содержит хардкодного кириллического пути.

## Совместимость с Windows PowerShell 5.x

- Команды выполняются без абсолютных путей к профилю пользователя.
- Путь к проекту в `start.ps1` определяется автоматически через `$PSScriptRoot`.
- Для перехода в домашнюю директорию используется `$HOME`:

```powershell
Set-Location -Path $HOME
```

- Последовательные команды в PowerShell разделяются точкой с запятой:

```powershell
python -m pip install -r requirements.txt; python weather_app.py
```

Приложение поддерживает поиск по городу и координатам. Последний успешный ответ сохраняется в `weather_cache.json`; при временной ошибке сети свежий кэш можно вывести по запросу.
