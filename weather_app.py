"""Консольное приложение для получения текущей погоды OpenWeatherMap."""

import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

try:
    import requests
    from dotenv import load_dotenv
except ImportError:
    print(
        "Ошибка: зависимости не установлены. "
        "Выполните: python -m pip install -r requirements.txt"
    )
    sys.exit(1)


PROJECT_DIR = Path(__file__).resolve().parent
ENV_FILE = PROJECT_DIR / ".env"
load_dotenv(ENV_FILE, override=True, encoding="utf-8-sig")
API_KEY = os.getenv("API_KEY", "").strip()

BASE_URL_GEOCODING = "http://api.openweathermap.org/geo/1.0/direct"
BASE_URL_WEATHER = "https://api.openweathermap.org/data/2.5/weather"
TIMEOUT = 10
MAX_RETRIES = 3
INITIAL_RETRY_DELAY = 1
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
CACHE_FILE = str(PROJECT_DIR / "weather_cache.json")
CACHE_MAX_AGE_HOURS = 3


class WeatherAppError(Exception):
    """Ожидаемая ошибка, сообщение которой можно показать пользователю."""


class NetworkError(WeatherAppError):
    """Ошибка сети, при которой можно предложить сохранённый кэш."""


class RetryExhaustedError(NetworkError):
    """Временная ошибка, которая сохранилась после всех попыток."""


def _ensure_api_key() -> None:
    global API_KEY

    # Повторное чтение позволяет применить ключ после изменения .env,
    # не используя устаревшее значение из окружения терминала или VS Code.
    load_dotenv(ENV_FILE, override=True, encoding="utf-8-sig")
    API_KEY = os.getenv("API_KEY", "").strip()
    if not API_KEY:
        raise WeatherAppError("Ошибка: API-ключ не найден. Проверьте файл .env")


def _request_with_retries(url: str, params: dict) -> requests.Response:
    """Выполнить HTTP-запрос с повторами при временных ошибках."""
    delay = INITIAL_RETRY_DELAY
    last_error_message = "Сетевая ошибка: не удалось подключиться к серверу."

    for _ in range(MAX_RETRIES):
        try:
            response = requests.get(url, params=params, timeout=TIMEOUT)
        except requests.exceptions.RequestException:
            last_error_message = (
                "Сетевая ошибка: не удалось подключиться к серверу."
            )
        else:
            if response.status_code not in RETRYABLE_STATUSES:
                return response
            last_error_message = f"Ошибка сервера: {response.status_code}."

        time.sleep(delay)
        delay *= 2

    raise RetryExhaustedError(
        f"{last_error_message}\n"
        f"Не удалось получить данные после {MAX_RETRIES} попыток."
    )


def save_cache(data: dict) -> None:
    """Атомарно сохранить последний успешный ответ о погоде."""
    temporary_file = f"{CACHE_FILE}.tmp"
    try:
        cache = {
            "city": data.get("city") or "неизвестно",
            "lat": float(data["lat"]),
            "lon": float(data["lon"]),
            "temperature": data["temperature"],
            "description": data["description"],
            "fetched_at": data.get("fetched_at")
            or datetime.now().isoformat(timespec="seconds"),
        }
        with open(temporary_file, "w", encoding="utf-8") as file:
            json.dump(cache, file, ensure_ascii=False, indent=2)
        os.replace(temporary_file, CACHE_FILE)
    except (KeyError, OSError, TypeError, ValueError):
        print("Предупреждение: не удалось сохранить кэш.")
        try:
            if os.path.exists(temporary_file):
                os.remove(temporary_file)
        except OSError:
            pass


def load_cache() -> dict | None:
    """Прочитать и проверить данные последнего успешного ответа."""
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)

        required_fields = {
            "city",
            "lat",
            "lon",
            "temperature",
            "description",
            "fetched_at",
        }
        if not isinstance(cache, dict) or not required_fields.issubset(cache):
            raise ValueError
        if not isinstance(cache["city"], str):
            raise ValueError
        if not isinstance(cache["lat"], (int, float)):
            raise ValueError
        if not isinstance(cache["lon"], (int, float)):
            raise ValueError
        if not isinstance(cache["temperature"], (int, float)):
            raise ValueError
        if not isinstance(cache["description"], str):
            raise ValueError
        if not isinstance(cache["fetched_at"], str):
            raise ValueError
        datetime.fromisoformat(cache["fetched_at"])
        return cache
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError, TypeError, ValueError):
        print("Предупреждение: не удалось прочитать кэш.")
        return None


def _get_cache_age(cache: dict) -> timedelta:
    fetched_at = datetime.fromisoformat(cache["fetched_at"])
    return datetime.now(fetched_at.tzinfo) - fetched_at


def is_cache_fresh(cache: dict, max_age_hours: int = 3) -> bool:
    """Проверить, что кэш не старше указанного количества часов."""
    try:
        age = _get_cache_age(cache)
        return timedelta(0) <= age < timedelta(hours=max_age_hours)
    except (KeyError, TypeError, ValueError):
        return False


def _format_cache_age(cache: dict) -> str:
    seconds = max(0, int(_get_cache_age(cache).total_seconds()))
    if seconds < 60:
        return "меньше минуты назад"
    if seconds < 3600:
        return f"{seconds // 60} мин назад"

    hours = seconds // 3600
    minutes = seconds % 3600 // 60
    if minutes:
        return f"{hours}ч {minutes}мин назад"
    return f"{hours}ч назад"


def _offer_cache() -> None:
    cache = load_cache()
    if cache is None:
        print("Свежие данные в кэше отсутствуют.")
        return
    if not is_cache_fresh(cache, CACHE_MAX_AGE_HOURS):
        print("Внимание: данные устарели (>3 часов).")
        return

    try:
        answer = input("Показать кэш? (y/n): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nПоказ кэша отменён.")
        return

    if answer not in {"y", "yes", "д", "да"}:
        return

    fetched_at = datetime.fromisoformat(cache["fetched_at"])
    fetched_time = fetched_at.strftime("%d.%m.%Y %H:%M")
    print(
        f"Данные из кэша ({fetched_time}, {_format_cache_age(cache)}): "
        f"{cache['city']}, {cache['temperature']}°C, "
        f"{cache['description']}"
    )


def get_coordinates(city: str) -> tuple[float, float]:
    """Получить широту и долготу города через Geocoding API."""
    _ensure_api_key()
    params = {
        "q": city,
        "limit": 1,
        "appid": API_KEY,
        "lang": "ru",
    }

    response = _request_with_retries(BASE_URL_GEOCODING, params)

    if response.status_code == 401:
        raise WeatherAppError("Ошибка: неверный API-ключ.")
    if response.status_code != 200:
        raise WeatherAppError(
            f"Ошибка геокодинга: {response.status_code}. "
            "Проверьте название города."
        )

    try:
        data = response.json()
    except ValueError:
        raise WeatherAppError("Ошибка: некорректный ответ сервера.") from None

    if not isinstance(data, list):
        raise WeatherAppError("Ошибка: некорректный ответ сервера.")
    if not data:
        raise WeatherAppError(f'Город "{city}" не найден.')

    try:
        return float(data[0]["lat"]), float(data[0]["lon"])
    except (KeyError, TypeError, ValueError, IndexError):
        raise WeatherAppError("Ошибка: некорректный ответ сервера.") from None


def get_weather_by_coordinates(lat: float, lon: float) -> dict:
    """Получить текущую погоду по широте и долготе."""
    _ensure_api_key()
    params = {
        "lat": lat,
        "lon": lon,
        "appid": API_KEY,
        "units": "metric",
        "lang": "ru",
    }

    response = _request_with_retries(BASE_URL_WEATHER, params)

    if response.status_code == 401:
        raise WeatherAppError("Ошибка: неверный API-ключ.")
    if response.status_code != 200:
        raise WeatherAppError(f"Ошибка получения погоды: {response.status_code}.")

    try:
        data = response.json()
        temperature = data["main"]["temp"]
        description = data["weather"][0]["description"]
        city = data.get("name") or ""
        wind_speed = data["wind"]["speed"]
        humidity = data["main"]["humidity"]
        pressure = data["main"]["pressure"]
        cloudiness = data["clouds"]["all"]
    except ValueError:
        raise WeatherAppError("Ошибка: некорректный ответ сервера.") from None
    except (KeyError, TypeError, IndexError):
        raise WeatherAppError("Ошибка: некорректный ответ сервера.") from None

    numeric_values = (
        temperature,
        wind_speed,
        humidity,
        pressure,
        cloudiness,
    )
    if not all(isinstance(value, (int, float)) for value in numeric_values):
        raise WeatherAppError("Ошибка: некорректный ответ сервера.")
    if not isinstance(description, str):
        raise WeatherAppError("Ошибка: некорректный ответ сервера.")

    weather = {
        "temperature": temperature,
        "description": description,
        "city": city,
        "wind_speed": wind_speed,
        "humidity": humidity,
        "pressure": pressure,
        "cloudiness": cloudiness,
    }
    save_cache(
        {
            **weather,
            "lat": lat,
            "lon": lon,
        }
    )
    return weather


def _run_city_mode() -> None:
    city = input("Введите название города: ").strip()
    if not city:
        print("Ошибка: название города не может быть пустым.")
        return

    try:
        lat, lon = get_coordinates(city)
        weather = get_weather_by_coordinates(lat, lon)
    except NetworkError as error:
        print(error)
        _offer_cache()
        return
    except WeatherAppError as error:
        print(error)
        return

    print(
        f"Погода в {city}: {weather['temperature']}°C, "
        f"{weather['description']}"
    )


def _run_coordinates_mode() -> None:
    try:
        lat = float(input("Введите широту: ").strip())
        lon = float(input("Введите долготу: ").strip())
    except ValueError:
        print("Ошибка: координаты должны быть числами.")
        return

    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        print("Ошибка: координаты вне допустимого диапазона.")
        return

    try:
        weather = get_weather_by_coordinates(lat, lon)
    except NetworkError as error:
        print(error)
        _offer_cache()
        return
    except WeatherAppError as error:
        print(error)
        return

    print(
        f"Погода ({lat:.2f}, {lon:.2f}): {weather['temperature']}°C, "
        f"{weather['description']}"
    )


def main() -> None:
    """Запустить интерактивное меню приложения."""
    if not API_KEY:
        print("Ошибка: API-ключ не найден. Проверьте файл .env")
        return

    while True:
        print("\n=== ПРОГНОЗ ПОГОДЫ ===")
        print("1 — Поиск по городу")
        print("2 — Поиск по координатам")
        print("0 — Выход")

        try:
            mode = input("Выберите режим: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nДо свидания!")
            return

        if mode == "1":
            try:
                _run_city_mode()
            except (EOFError, KeyboardInterrupt):
                print("\nОперация отменена.")
        elif mode == "2":
            try:
                _run_coordinates_mode()
            except (EOFError, KeyboardInterrupt):
                print("\nОперация отменена.")
        elif mode == "0":
            print("До свидания!")
            return
        else:
            print("Ошибка: выберите режим 1, 2 или 0.")


if __name__ == "__main__":
    try:
        main()
    except WeatherAppError as error:
        print(error)
    except (EOFError, KeyboardInterrupt):
        print("\nДо свидания!")
    except Exception:
        print("Ошибка: непредвиденная ошибка приложения.")
