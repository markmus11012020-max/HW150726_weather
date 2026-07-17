"""Веб-интерфейс прогноза погоды на Streamlit."""

from datetime import datetime

import streamlit as st

from weather_app import (
    API_KEY,
    WeatherAppError,
    get_coordinates,
    get_weather_by_coordinates,
)


MMHG_PER_HPA = 0.750061683

WEATHER_EMOJI = {
    "гроза": "⛈️",
    "дожд": "🌧️",
    "морось": "🌦️",
    "снег": "🌨️",
    "туман": "🌫️",
    "дым": "🌫️",
    "мгла": "🌫️",
    "облач": "☁️",
    "пасмур": "☁️",
    "ясно": "☀️",
}


@st.cache_data(ttl=1800, show_spinner=False)
def get_weather_for_city(cache_key: str, city: str) -> dict:
    """Получить погоду по городу; cache_key однозначно задаёт запрос."""
    del cache_key
    lat, lon = get_coordinates(city)
    weather = get_weather_by_coordinates(lat, lon)
    return {
        **weather,
        "lat": lat,
        "lon": lon,
        "requested_city": city,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }


@st.cache_data(ttl=1800, show_spinner=False)
def get_weather_for_coordinates(cache_key: str, lat: float, lon: float) -> dict:
    """Получить погоду по координатам; cache_key однозначно задаёт запрос."""
    del cache_key
    weather = get_weather_by_coordinates(lat, lon)
    return {
        **weather,
        "lat": lat,
        "lon": lon,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }


def get_weather_emoji(description: str) -> str:
    """Подобрать эмодзи по русскому описанию погоды."""
    normalized_description = description.casefold()
    for word, emoji in WEATHER_EMOJI.items():
        if word in normalized_description:
            return emoji
    return "🌤️"


def format_temperature(value: int | float) -> str:
    """Подготовить температуру для st.metric без лишнего .0."""
    if float(value).is_integer():
        return f"{int(value)} °C"
    return f"{value:.1f} °C"


def show_weather_card(weather: dict) -> None:
    """Показать карточку результата и время обновления."""
    required_fields = {
        "temperature",
        "description",
        "wind_speed",
        "humidity",
        "pressure",
        "cloudiness",
        "updated_at",
    }
    if not required_fields.issubset(weather):
        st.error("Не удалось отобразить погоду: получены неполные данные.")
        return

    city = str(weather.get("city") or weather.get("requested_city") or "").strip()
    if city:
        st.subheader(f"Погода в {city}")

    st.metric("Температура", format_temperature(weather["temperature"]))

    description = str(weather["description"])
    emoji = get_weather_emoji(description)
    st.markdown(f"### {emoji} {description.capitalize()}")

    wind_column, humidity_column, pressure_column, clouds_column = st.columns(4)
    wind_column.metric("💨 Ветер", f"{weather['wind_speed']} м/с")
    humidity_column.metric("💧 Влажность", f"{weather['humidity']} %")

    pressure_mmhg = round(float(weather["pressure"]) * MMHG_PER_HPA)
    pressure_column.metric("🔽 Давление", f"{pressure_mmhg} мм рт. ст.")
    clouds_column.metric("☁️ Облачность", f"{weather['cloudiness']} %")

    try:
        updated_at = datetime.fromisoformat(str(weather["updated_at"]))
        st.caption(f"Обновлено: {updated_at:%H:%M}")
    except ValueError:
        st.caption("Время обновления неизвестно")


def remember_result(weather: dict) -> None:
    """Сохранить результат между перезапусками Streamlit-сценария."""
    st.session_state["weather_result"] = weather
    st.session_state.pop("weather_error", None)


def remember_error(message: str) -> None:
    """Сохранить понятную ошибку без traceback."""
    st.session_state["weather_error"] = message
    st.session_state.pop("weather_result", None)


def request_weather_by_city(city: str) -> None:
    """Проверить ввод и выполнить поиск по городу."""
    normalized_city = city.strip()
    if not normalized_city:
        remember_error("Введите название города.")
        return

    cache_key = f"{normalized_city.casefold()}_None_None"
    try:
        with st.spinner("Получаем данные о погоде..."):
            weather = get_weather_for_city(cache_key, normalized_city)
    except WeatherAppError as error:
        remember_error(str(error))
    except Exception:
        remember_error("Не удалось получить погоду. Попробуйте ещё раз позже.")
    else:
        remember_result(weather)


def request_weather_by_coordinates(lat: float, lon: float) -> None:
    """Выполнить поиск по координатам."""
    cache_key = f"coordinates_{lat:.6f}_{lon:.6f}"
    try:
        with st.spinner("Получаем данные о погоде..."):
            weather = get_weather_for_coordinates(cache_key, lat, lon)
    except WeatherAppError as error:
        remember_error(str(error))
    except Exception:
        remember_error("Не удалось получить погоду. Попробуйте ещё раз позже.")
    else:
        remember_result(weather)


def main() -> None:
    """Отрисовать Streamlit-приложение."""
    st.set_page_config(page_title="Прогноз погоды", page_icon="🌤️")
    st.title("🌤 Прогноз погоды")

    mode = st.sidebar.radio(
        "Режим поиска",
        ["По городу", "По координатам"],
    )
    st.sidebar.info(
        "Данные OpenWeatherMap\n\n"
        "[Открыть сайт OpenWeatherMap](https://openweathermap.org/)"
    )

    if not API_KEY:
        st.error("API-ключ не найден. Добавьте API_KEY в файл .env.")
        return

    if mode == "По городу":
        city = st.text_input("Введите город")
        button_pressed = st.button("Узнать погоду", type="primary")
        if button_pressed:
            request_weather_by_city(city)
    else:
        latitude_column, longitude_column = st.columns(2)
        latitude = latitude_column.number_input(
            "Широта",
            min_value=-90.0,
            max_value=90.0,
            value=53.1959,
            format="%.6f",
        )
        longitude = longitude_column.number_input(
            "Долгота",
            min_value=-180.0,
            max_value=180.0,
            value=50.1002,
            format="%.6f",
        )
        button_pressed = st.button("Узнать погоду", type="primary")
        if button_pressed:
            request_weather_by_coordinates(latitude, longitude)

    if "weather_error" in st.session_state:
        st.error(st.session_state["weather_error"])
    elif "weather_result" in st.session_state:
        show_weather_card(st.session_state["weather_result"])


if __name__ == "__main__":
    main()
