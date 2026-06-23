from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from flask import Flask, render_template_string, request
import requests


app = Flask(__name__)
APP_PORT = 8000

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT = 12

WEATHER_CODE_MAP = {
    0: "Despejado",
    1: "Principalmente despejado",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Niebla",
    48: "Niebla con escarcha",
    51: "Llovizna ligera",
    53: "Llovizna moderada",
    55: "Llovizna densa",
    56: "Llovizna helada ligera",
    57: "Llovizna helada densa",
    61: "Lluvia ligera",
    63: "Lluvia moderada",
    65: "Lluvia intensa",
    66: "Lluvia helada ligera",
    67: "Lluvia helada intensa",
    71: "Nieve ligera",
    73: "Nieve moderada",
    75: "Nieve intensa",
    77: "Copos de nieve",
    80: "Chubascos ligeros",
    81: "Chubascos moderados",
    82: "Chubascos intensos",
    85: "Chubascos de nieve ligeros",
    86: "Chubascos de nieve intensos",
    95: "Tormenta",
    96: "Tormenta con granizo leve",
    99: "Tormenta con granizo fuerte",
}

# Código corto de estación para el sello (3 letras, estilo código de boletín)
WEATHER_STATION_CODE = {
    0: "CLR", 1: "CLR", 2: "PNB", 3: "NUB",
    45: "NBL", 48: "NBL",
    51: "LLV", 53: "LLV", 55: "LLV", 56: "LLV", 57: "LLV",
    61: "LLU", 63: "LLU", 65: "LLU", 66: "LLU", 67: "LLU",
    80: "CHB", 81: "CHB", 82: "CHB",
    71: "NIE", 73: "NIE", 75: "NIE", 77: "NIE", 85: "NIE", 86: "NIE",
    95: "TRM", 96: "TRM", 99: "TRM",
}


@dataclass
class WeatherDetails:
    city: str
    country: str
    admin1: str | None
    latitude: float
    longitude: float
    temperature: float
    feels_like: float
    humidity: float | None
    wind_speed: float | None
    weather_code: int
    weather_description: str
    updated_at: str
    temp_min: float | None
    temp_max: float | None
    icon: str
    station_code: str
    scene_uri: str
    hourly_forecast: list[tuple[str, float, str, str]]
    daily_forecast: list[tuple[str, float, float, str]]


def _request_json(url: str, params: dict) -> dict:
    response = requests.get(
        url,
        params=params,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": "weather-flask-app/1.0"},
    )
    response.raise_for_status()
    return response.json()


def geocode_city(city_name: str) -> dict:
    data = _request_json(
        GEOCODING_URL,
        {
            "name": city_name,
            "count": 1,
            "language": "es",
            "format": "json",
        },
    )
    results = data.get("results") or []
    if not results:
        raise ValueError("No se encontró la ciudad indicada.")
    return results[0]


def weather_icon(weather_code: int) -> str:
    if weather_code == 0:
        return "☀"
    if weather_code in {1, 2}:
        return "⛅"
    if weather_code == 3:
        return "☁"
    if weather_code in {45, 48}:
        return "🌫"
    if weather_code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        return "🌧"
    if weather_code in {71, 73, 75, 77, 85, 86}:
        return "❄"
    if weather_code in {95, 96, 99}:
        return "⛈"
    return "🌡"


def _sky_for_code(weather_code: int) -> tuple[str, str, str]:
    """Devuelve (cielo_arriba, cielo_abajo, color_acento) según la familia climática."""
    if weather_code == 0:
        return "#5FA8D3", "#BEE3F8", "#F2A93B"           # despejado, día soleado
    if weather_code in {1, 2}:
        return "#6FAEDB", "#CFE7F7", "#F2A93B"            # parcialmente nublado
    if weather_code == 3:
        return "#8C97A0", "#C7CDD2", "#5B6660"            # nublado
    if weather_code in {45, 48}:
        return "#A8AEAE", "#D7DAD8", "#7A8A86"            # niebla
    if weather_code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        return "#516B85", "#9FB7C9", "#2E5C4D"            # lluvia
    if weather_code in {71, 73, 75, 77, 85, 86}:
        return "#7691AC", "#E4EEF5", "#3D6B8C"            # nieve
    if weather_code in {95, 96, 99}:
        return "#3A3F52", "#6B7390", "#C9A227"            # tormenta
    return "#8C97A0", "#C7CDD2", "#5B6660"


def weather_scene_uri(weather_code: int) -> str:
    """Escena ilustrada del clima (cielo + fenómeno) en lugar de un ícono plano."""
    sky_top, sky_bottom, accent = _sky_for_code(weather_code)
    uid = f"sky{abs(weather_code)}"

    sky = f"""
      <defs>
        <linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{sky_top}"/>
          <stop offset="100%" stop-color="{sky_bottom}"/>
        </linearGradient>
      </defs>
      <rect width="320" height="220" fill="url(#{uid})"/>
    """

    hill = """<path d="M0 188 Q80 160 170 182 T320 178 V220 H0 Z" fill="#2E5C4D" opacity=".9"/>
              <path d="M0 200 Q100 178 220 196 T320 192 V220 H0 Z" fill="#1F2421" opacity=".18"/>"""

    if weather_code == 0:
        scene = f"""
          <circle cx="160" cy="92" r="40" fill="#FFD66B"/>
          <circle cx="160" cy="92" r="40" fill="none" stroke="#F2A93B" stroke-width="2" opacity=".6"/>
          <g stroke="#F2A93B" stroke-width="5" stroke-linecap="round" opacity=".85">
            <line x1="160" y1="22" x2="160" y2="6"/>
            <line x1="160" y1="178" x2="160" y2="162"/>
            <line x1="90" y1="92" x2="74" y2="92"/>
            <line x1="246" y1="92" x2="230" y2="92"/>
            <line x1="111" y1="43" x2="100" y2="32"/>
            <line x1="209" y1="141" x2="220" y2="152"/>
            <line x1="111" y1="141" x2="100" y2="152"/>
            <line x1="209" y1="43" x2="220" y2="32"/>
          </g>
          {hill}
        """
    elif weather_code in {1, 2}:
        scene = f"""
          <circle cx="118" cy="76" r="30" fill="#FFD66B"/>
          <g stroke="#F2A93B" stroke-width="4" stroke-linecap="round" opacity=".8">
            <line x1="118" y1="34" x2="118" y2="22"/>
            <line x1="83" y1="76" x2="71" y2="76"/>
            <line x1="91" y1="49" x2="83" y2="41"/>
          </g>
          <ellipse cx="200" cy="108" rx="58" ry="30" fill="#FFFFFF"/>
          <ellipse cx="158" cy="118" rx="40" ry="24" fill="#FFFFFF"/>
          <ellipse cx="232" cy="120" rx="34" ry="20" fill="#FFFFFF"/>
          <ellipse cx="200" cy="108" rx="58" ry="30" fill="none" stroke="#C7CDD2" stroke-width="1.5"/>
          {hill}
        """
    elif weather_code == 3:
        scene = f"""
          <ellipse cx="160" cy="100" rx="70" ry="34" fill="#E7EAEC"/>
          <ellipse cx="108" cy="116" rx="46" ry="26" fill="#D6DADD"/>
          <ellipse cx="216" cy="118" rx="42" ry="24" fill="#D6DADD"/>
          <ellipse cx="160" cy="100" rx="70" ry="34" fill="none" stroke="#AEB6BA" stroke-width="1.5"/>
          {hill}
        """
    elif weather_code in {45, 48}:
        scene = f"""
          <ellipse cx="160" cy="86" rx="62" ry="28" fill="#E2E6E6" opacity=".9"/>
          <g stroke="#9CA6A4" stroke-width="5" stroke-linecap="round" opacity=".7">
            <line x1="50" y1="128" x2="270" y2="128"/>
            <line x1="70" y1="146" x2="250" y2="146"/>
            <line x1="50" y1="164" x2="270" y2="164"/>
            <line x1="90" y1="182" x2="230" y2="182"/>
          </g>
        """
    elif weather_code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        scene = f"""
          <ellipse cx="160" cy="78" rx="66" ry="30" fill="#D7DDE2"/>
          <ellipse cx="108" cy="94" rx="42" ry="22" fill="#C3CBD2"/>
          <ellipse cx="214" cy="96" rx="40" ry="20" fill="#C3CBD2"/>
          <g fill="#5FA0C9" opacity=".9">
            <path d="M104 134 q-7 10 -7 18 q0 9 8 9 q8 0 8 -9 q0 -8 -9 -18 Z"/>
            <path d="M150 142 q-7 10 -7 18 q0 9 8 9 q8 0 8 -9 q0 -8 -9 -18 Z"/>
            <path d="M196 134 q-7 10 -7 18 q0 9 8 9 q8 0 8 -9 q0 -8 -9 -18 Z"/>
            <path d="M218 158 q-6 9 -6 16 q0 8 7 8 q7 0 7 -8 q0 -7 -8 -16 Z"/>
          </g>
          {hill}
        """
    elif weather_code in {71, 73, 75, 77, 85, 86}:
        scene = f"""
          <ellipse cx="160" cy="78" rx="64" ry="28" fill="#EDF2F6"/>
          <ellipse cx="110" cy="92" rx="40" ry="20" fill="#E1E9EE"/>
          <ellipse cx="210" cy="94" rx="38" ry="18" fill="#E1E9EE"/>
          <g fill="#FFFFFF" stroke="#9FB7C9" stroke-width="1">
            <circle cx="104" cy="148" r="5"/>
            <circle cx="138" cy="168" r="6"/>
            <circle cx="166" cy="142" r="4"/>
            <circle cx="196" cy="170" r="5.5"/>
            <circle cx="226" cy="150" r="4.5"/>
            <circle cx="246" cy="178" r="5"/>
          </g>
          {hill}
        """
    elif weather_code in {95, 96, 99}:
        scene = f"""
          <ellipse cx="160" cy="80" rx="68" ry="30" fill="#52596E"/>
          <ellipse cx="108" cy="96" rx="42" ry="22" fill="#454B5E"/>
          <ellipse cx="212" cy="98" rx="40" ry="20" fill="#454B5E"/>
          <path d="M168 124 L138 168 L162 168 L142 206 L196 152 L168 152 Z" fill="#F2C84B"/>
          {hill}
        """
    else:
        scene = f"""
          <circle cx="160" cy="100" r="34" fill="#C7CDD2"/>
          {hill}
        """

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 220" preserveAspectRatio="xMidYMid slice">
      {sky}
      {scene}
    </svg>
    """
    return f"data:image/svg+xml;charset=UTF-8,{quote(svg)}"


def weather_mini_scene_uri(weather_code: int) -> str:
    """Versión compacta y circular de la escena, para usar en filas de pronóstico pequeñas."""
    sky_top, sky_bottom, accent = _sky_for_code(weather_code)
    uid = f"mini{abs(weather_code)}"

    if weather_code == 0:
        glyph = """
          <circle cx="50" cy="50" r="17" fill="#FFD66B"/>
          <g stroke="#F2A93B" stroke-width="3" stroke-linecap="round">
            <line x1="50" y1="26" x2="50" y2="19"/><line x1="50" y1="81" x2="50" y2="74"/>
            <line x1="26" y1="50" x2="19" y2="50"/><line x1="81" y1="50" x2="74" y2="50"/>
            <line x1="33" y1="33" x2="28" y2="28"/><line x1="67" y1="67" x2="72" y2="72"/>
            <line x1="33" y1="67" x2="28" y2="72"/><line x1="67" y1="33" x2="72" y2="28"/>
          </g>
        """
    elif weather_code in {1, 2}:
        glyph = """
          <circle cx="38" cy="38" r="11" fill="#FFD66B"/>
          <ellipse cx="58" cy="56" rx="24" ry="13" fill="#FFFFFF"/>
          <ellipse cx="44" cy="60" rx="16" ry="10" fill="#FFFFFF"/>
        """
    elif weather_code == 3:
        glyph = """
          <ellipse cx="50" cy="50" rx="28" ry="15" fill="#E7EAEC"/>
          <ellipse cx="34" cy="56" rx="17" ry="10" fill="#D6DADD"/>
        """
    elif weather_code in {45, 48}:
        glyph = """
          <g stroke="#9CA6A4" stroke-width="3" stroke-linecap="round">
            <line x1="20" y1="42" x2="80" y2="42"/>
            <line x1="28" y1="54" x2="72" y2="54"/>
            <line x1="20" y1="66" x2="80" y2="66"/>
          </g>
        """
    elif weather_code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        glyph = """
          <ellipse cx="50" cy="38" rx="26" ry="14" fill="#D7DDE2"/>
          <g fill="#5FA0C9">
            <path d="M38 60 q-4 6 -4 10 q0 5 5 5 q5 0 5 -5 q0 -4 -6 -10 Z"/>
            <path d="M62 60 q-4 6 -4 10 q0 5 5 5 q5 0 5 -5 q0 -4 -6 -10 Z"/>
          </g>
        """
    elif weather_code in {71, 73, 75, 77, 85, 86}:
        glyph = """
          <ellipse cx="50" cy="36" rx="25" ry="13" fill="#EDF2F6"/>
          <g fill="#FFFFFF" stroke="#9FB7C9" stroke-width="0.8">
            <circle cx="36" cy="62" r="4"/><circle cx="50" cy="70" r="4.5"/><circle cx="64" cy="62" r="4"/>
          </g>
        """
    elif weather_code in {95, 96, 99}:
        glyph = """
          <ellipse cx="50" cy="38" rx="26" ry="14" fill="#52596E"/>
          <path d="M54 56 L40 76 L50 76 L42 92 L66 64 L54 64 Z" fill="#F2C84B"/>
        """
    else:
        glyph = """<circle cx="50" cy="50" r="14" fill="#C7CDD2"/>"""

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
      <defs>
        <linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{sky_top}"/>
          <stop offset="100%" stop-color="{sky_bottom}"/>
        </linearGradient>
      </defs>
      <circle cx="50" cy="50" r="48" fill="url(#{uid})"/>
      {glyph}
    </svg>
    """
    return f"data:image/svg+xml;charset=UTF-8,{quote(svg)}"


def _format_hour_label(time_value: str) -> str:
    parsed = datetime.fromisoformat(time_value.replace("Z", "+00:00"))
    return parsed.strftime("%H:%M")


def _format_day_label(time_value: str) -> str:
    parsed = datetime.fromisoformat(time_value.replace("Z", "+00:00"))
    return parsed.strftime("%a %d")


def fetch_weather(city_name: str) -> WeatherDetails:
    location = geocode_city(city_name)

    weather_data = _request_json(
        WEATHER_URL,
        {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
            "hourly": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,weather_code",
            "forecast_days": 5,
            "timezone": "auto",
        },
    )

    current = weather_data.get("current") or {}
    hourly = weather_data.get("hourly") or {}
    daily = weather_data.get("daily") or {}
    codes = int(current.get("weather_code") or 0)
    description = WEATHER_CODE_MAP.get(codes, "Condición no disponible")
    station_code = WEATHER_STATION_CODE.get(codes, "N/D")

    daily_max = None
    daily_min = None
    if daily.get("temperature_2m_max"):
        daily_max = daily["temperature_2m_max"][0]
    if daily.get("temperature_2m_min"):
        daily_min = daily["temperature_2m_min"][0]

    hourly_forecast: list[tuple[str, float, str, str]] = []
    hourly_times = hourly.get("time") or []
    hourly_temps = hourly.get("temperature_2m") or []
    hourly_codes = hourly.get("weather_code") or []
    for index, time_value in enumerate(hourly_times[:6]):
        code = int(hourly_codes[index]) if index < len(hourly_codes) else 0
        temp = float(hourly_temps[index]) if index < len(hourly_temps) else 0.0
        hourly_forecast.append((
            _format_hour_label(time_value),
            temp,
            f"{weather_icon(code)} {WEATHER_CODE_MAP.get(code, 'Sin dato')}",
            weather_mini_scene_uri(code),
        ))

    daily_forecast: list[tuple[str, float, float, str]] = []
    daily_times = daily.get("time") or []
    daily_max_values = daily.get("temperature_2m_max") or []
    daily_min_values = daily.get("temperature_2m_min") or []
    daily_codes = daily.get("weather_code") or []
    for index, day_value in enumerate(daily_times[:5]):
        code = int(daily_codes[index]) if index < len(daily_codes) else 0
        daily_forecast.append((
            _format_day_label(day_value),
            float(daily_min_values[index]) if index < len(daily_min_values) else 0.0,
            float(daily_max_values[index]) if index < len(daily_max_values) else 0.0,
            f"{weather_icon(code)} {WEATHER_CODE_MAP.get(code, 'Sin dato')}",
        ))

    return WeatherDetails(
        city=location.get("name", city_name),
        country=location.get("country", ""),
        admin1=location.get("admin1"),
        latitude=float(location["latitude"]),
        longitude=float(location["longitude"]),
        temperature=float(current.get("temperature_2m", 0.0)),
        feels_like=float(current.get("apparent_temperature", 0.0)),
        humidity=current.get("relative_humidity_2m"),
        wind_speed=current.get("wind_speed_10m"),
        weather_code=codes,
        weather_description=description,
        updated_at=str(current.get("time", "")),
        temp_min=daily_min,
        temp_max=daily_max,
        icon=weather_icon(codes),
        station_code=station_code,
        scene_uri=weather_scene_uri(codes),
        hourly_forecast=hourly_forecast,
        daily_forecast=daily_forecast,
    )


PAGE_TEMPLATE = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Boletín de estación — Clima</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,300;9..144,500;9..144,700&family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
    :root {
      --paper: #F3EEE3;
      --paper-deep: #EAE2D2;
      --ink: #1F2421;
      --ink-soft: #4B5550;
      --rule: rgba(31, 36, 33, .16);
      --terracotta: #B5482E;
      --forest: #2E5C4D;
      --amber: #C9A227;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'Inter', ui-sans-serif, system-ui, sans-serif;
      color: var(--ink);
      background:
        repeating-linear-gradient(0deg, rgba(31,36,33,.025) 0px, rgba(31,36,33,.025) 1px, transparent 1px, transparent 3px),
        var(--paper);
      min-height: 100vh;
    }
    .wrap { max-width: 1080px; margin: 0 auto; padding: 28px 22px 60px; }

    .masthead {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-bottom: 3px solid var(--ink);
      padding-bottom: 14px;
      margin-bottom: 6px;
      flex-wrap: wrap;
      gap: 8px;
    }
    .masthead .title-block h1 {
      font-family: 'Fraunces', serif;
      font-weight: 700;
      font-size: clamp(30px, 5vw, 46px);
      letter-spacing: -.01em;
      margin: 0;
    }
    .masthead .title-block .sub {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      letter-spacing: .12em;
      text-transform: uppercase;
      color: var(--ink-soft);
    }
    .masthead .meta {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      text-align: right;
      color: var(--ink-soft);
      line-height: 1.6;
    }
    .masthead .meta strong { color: var(--ink); }

    .search-strip {
      display: flex;
      gap: 10px;
      padding: 16px 0 22px;
      border-bottom: 1px solid var(--rule);
      margin-bottom: 26px;
    }
    .search-strip form { flex: 1; display: flex; gap: 10px; }
    input[type=text] {
      flex: 1;
      padding: 14px 16px;
      border: 2px solid var(--ink);
      background: var(--paper);
      border-radius: 2px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 14px;
      color: var(--ink);
      outline: none;
    }
    input[type=text]::placeholder { color: rgba(31,36,33,.45); }
    input[type=text]:focus { background: #fff; }
    button {
      border: 2px solid var(--ink);
      background: var(--ink);
      color: var(--paper);
      border-radius: 2px;
      padding: 14px 22px;
      font-family: 'JetBrains Mono', monospace;
      font-weight: 700;
      font-size: 12px;
      letter-spacing: .08em;
      text-transform: uppercase;
      cursor: pointer;
      transition: background .15s, color .15s;
    }
    button:hover { background: var(--terracotta); border-color: var(--terracotta); color: #fff; }

    .status-line {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: var(--ink-soft);
      margin: -14px 0 24px;
    }
    .status-line .dot {
      display: inline-block;
      width: 7px; height: 7px;
      border-radius: 50%;
      background: var(--forest);
      margin-right: 7px;
      vertical-align: middle;
    }

    .error {
      border: 2px solid var(--terracotta);
      background: rgba(181, 72, 46, .07);
      color: var(--terracotta);
      padding: 14px 16px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 13px;
      margin-bottom: 24px;
    }

    .bulletin {
      border: 3px solid var(--ink);
      background: var(--paper-deep);
      padding: 0;
      margin-bottom: 22px;
    }
    .bulletin-head {
      display: grid;
      grid-template-columns: 230px 1fr auto;
      gap: 0;
      border-bottom: 2px solid var(--ink);
      align-items: stretch;
    }
    .scene-box {
      position: relative;
      border-right: 2px solid var(--ink);
      overflow: hidden;
      min-height: 170px;
    }
    .scene-box img {
      width: 100%;
      height: 100%;
      display: block;
      object-fit: cover;
    }
    .scene-box .scene-tag {
      position: absolute;
      bottom: 8px;
      left: 8px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 10px;
      letter-spacing: .1em;
      font-weight: 700;
      padding: 3px 8px;
      background: rgba(243,238,227,.88);
      color: var(--ink);
      border: 1px solid var(--ink);
    }

    .place-box {
      padding: 20px 24px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 4px;
    }
    .place-box .eyebrow {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: var(--ink-soft);
    }
    .place-box h2 {
      font-family: 'Fraunces', serif;
      font-weight: 600;
      font-size: clamp(24px, 3.4vw, 34px);
      margin: 2px 0;
    }
    .place-box .coords {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12.5px;
      color: var(--ink-soft);
    }

    .temp-box {
      padding: 18px 28px;
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      justify-content: center;
      border-left: 2px solid var(--ink);
      background: var(--ink);
      color: var(--paper);
      min-width: 190px;
    }
    .temp-box .reading {
      font-family: 'Fraunces', serif;
      font-weight: 700;
      font-size: 52px;
      line-height: 1;
    }
    .temp-box .reading sup { font-size: 22px; font-weight: 500; }
    .temp-box .desc {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      letter-spacing: .04em;
      color: rgba(243,238,227,.78);
      margin-top: 4px;
      text-align: right;
    }

    .ledger {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
    }
    .ledger .cell {
      padding: 16px 18px;
      border-right: 1px solid var(--rule);
    }
    .ledger .cell:last-child { border-right: none; }
    .ledger .cell label {
      display: block;
      font-family: 'JetBrains Mono', monospace;
      font-size: 10.5px;
      letter-spacing: .1em;
      text-transform: uppercase;
      color: var(--ink-soft);
      margin-bottom: 6px;
    }
    .ledger .cell strong {
      font-family: 'JetBrains Mono', monospace;
      font-size: 19px;
      font-weight: 700;
    }
    .ledger .cell.max strong { color: var(--terracotta); }
    .ledger .cell.min strong { color: var(--forest); }

    .section-label {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: var(--ink-soft);
      margin: 30px 0 12px;
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .section-label::after {
      content: '';
      flex: 1;
      height: 1px;
      background: var(--rule);
    }

    .hourly-strip {
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      border: 1px solid var(--ink);
      border-radius: 2px;
      overflow: hidden;
      margin-bottom: 6px;
    }
    .hourly-strip .tick {
      padding: 14px 8px;
      text-align: center;
      border-right: 1px solid var(--rule);
      background: var(--paper);
    }
    .hourly-strip .tick:last-child { border-right: none; }
    .hourly-strip .tick .time {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--ink-soft);
    }
    .hourly-strip .tick .mini-scene {
      width: 44px;
      height: 44px;
      margin: 8px auto 6px;
      display: block;
      border-radius: 50%;
      border: 1.5px solid var(--ink);
    }
    .hourly-strip .tick .temp {
      font-family: 'Fraunces', serif;
      font-weight: 600;
      font-size: 19px;
    }

    .daily-list { display: flex; flex-direction: column; gap: 1px; background: var(--ink); border: 1px solid var(--ink); }
    .daily-row {
      display: grid;
      grid-template-columns: 90px 1fr 150px;
      align-items: center;
      gap: 14px;
      padding: 11px 16px;
      background: var(--paper);
    }
    .daily-row .day {
      font-family: 'JetBrains Mono', monospace;
      font-weight: 700;
      font-size: 13px;
      text-transform: uppercase;
    }
    .daily-row .cond {
      font-family: 'Inter', sans-serif;
      font-size: 13.5px;
      color: var(--ink-soft);
    }
    .daily-row .range {
      font-family: 'JetBrains Mono', monospace;
      font-size: 13px;
      text-align: right;
    }
    .daily-row .range .lo { color: var(--forest); }
    .daily-row .range .hi { color: var(--terracotta); font-weight: 700; }

    .footer-note {
      margin-top: 36px;
      padding-top: 16px;
      border-top: 1px solid var(--rule);
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--ink-soft);
      display: flex;
      justify-content: space-between;
    }

    @media (max-width: 720px) {
      .bulletin-head { grid-template-columns: 1fr; }
      .scene-box, .place-box, .temp-box { border-right: none; border-left: none; }
      .scene-box { min-height: 140px; border-bottom: 2px solid var(--ink); }
      .temp-box { align-items: flex-start; border-top: none; }
      .ledger { grid-template-columns: repeat(2, 1fr); }
      .ledger .cell:nth-child(2) { border-right: none; }
      .hourly-strip { grid-template-columns: repeat(3, 1fr); }
      .hourly-strip .tick:nth-child(3n) { border-right: none; }
      .daily-row { grid-template-columns: 70px 1fr; }
      .daily-row .range { grid-column: 1 / -1; text-align: left; }
      .search-strip form { flex-direction: column; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="masthead">
      <div class="title-block">
        <h1>Boletín de Estación</h1>
        <div class="sub">Observación atmosférica · edición ciudad</div>
      </div>
      <div class="meta">
        Fuente: <strong>Open-Meteo</strong><br>
        Servidor: <strong>localhost:8000</strong>
      </div>
    </div>

    <div class="search-strip">
      <form method="get" action="/">
        <input type="text" name="city" value="{{ city_query }}" placeholder="Nombre de la ciudad — ej. Madrid, Bogotá, Mexicali" required>
        <button type="submit">Consultar</button>
      </form>
    </div>

    <div class="status-line"><span class="dot"></span>{{ status_message }}</div>

    {% if error_message %}
    <div class="error">⚠ {{ error_message }}</div>
    {% endif %}

    {% if weather %}
    <div class="bulletin">
      <div class="bulletin-head">
        <div class="scene-box">
          <img src="{{ weather.scene_uri }}" alt="Ilustración del clima: {{ weather.weather_description }}">
          <span class="scene-tag">{{ weather.station_code }}</span>
        </div>
        <div class="place-box">
          <div class="eyebrow">Estación de observación</div>
          <h2>{{ weather.city }}{% if weather.admin1 %}, {{ weather.admin1 }}{% endif %}</h2>
          <div class="coords">{{ '%.4f'|format(weather.latitude) }}° / {{ '%.4f'|format(weather.longitude) }}°{% if weather.country %} · {{ weather.country }}{% endif %}</div>
        </div>
        <div class="temp-box">
          <div class="reading">{{ weather.temperature|round(1) }}<sup>°C</sup></div>
          <div class="desc">{{ weather.weather_description }}</div>
        </div>
      </div>
      <div class="ledger">
        <div class="cell">
          <label>Sensación</label>
          <strong>{{ weather.feels_like|round(1) }}°</strong>
        </div>
        <div class="cell">
          <label>Humedad</label>
          <strong>{{ weather.humidity if weather.humidity is not none else '—' }}{% if weather.humidity is not none %}%{% endif %}</strong>
        </div>
        <div class="cell min">
          <label>Mínima del día</label>
          <strong>{% if weather.temp_min is not none %}{{ weather.temp_min|round(1) }}°{% else %}—{% endif %}</strong>
        </div>
        <div class="cell max">
          <label>Máxima del día</label>
          <strong>{% if weather.temp_max is not none %}{{ weather.temp_max|round(1) }}°{% else %}—{% endif %}</strong>
        </div>
      </div>
    </div>

    <div class="section-label">Próximas horas</div>
    <div class="hourly-strip">
      {% for time_label, temp, cond, mini_uri in weather.hourly_forecast %}
      <div class="tick">
        <div class="time">{{ time_label }}</div>
        <img class="mini-scene" src="{{ mini_uri }}" alt="{{ cond }}">
        <div class="temp">{{ temp|round(1) }}°</div>
      </div>
      {% endfor %}
    </div>

    <div class="section-label">Próximos días</div>
    <div class="daily-list">
      {% for day_label, lo, hi, cond in weather.daily_forecast %}
      <div class="daily-row">
        <div class="day">{{ day_label }}</div>
        <div class="cond">{{ cond }}</div>
        <div class="range"><span class="lo">{{ lo|round(0)|int }}°</span> &nbsp;/&nbsp; <span class="hi">{{ hi|round(0)|int }}°</span></div>
      </div>
      {% endfor %}
    </div>

    <div class="footer-note">
      <span>Actualizado: {{ weather.updated_at or 'no disponible' }}</span>
      <span>Viento: {% if weather.wind_speed is not none %}{{ weather.wind_speed|round(1) }} km/h{% else %}no disponible{% endif %}</span>
    </div>
    {% endif %}
  </div>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def home():
    city_query = request.args.get("city", "").strip()
    weather = None
    error_message = None
    status_message = "Listo para buscar."

    if city_query:
        try:
            weather = fetch_weather(city_query)
            status_message = f"Clima cargado para {weather.city}."
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
            status_message = "No se pudo obtener el clima."

    return render_template_string(
        PAGE_TEMPLATE,
        city_query=city_query,
        weather=weather,
        error_message=error_message,
        status_message=status_message,
    )


@app.route("/api/weather", methods=["GET"])
def api_weather():
    city_query = request.args.get("city", "").strip()
    if not city_query:
        return {"error": "city es requerido"}, 400
    try:
        weather = fetch_weather(city_query)
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}, 400

    return {
        "city": weather.city,
        "country": weather.country,
        "admin1": weather.admin1,
        "latitude": weather.latitude,
        "longitude": weather.longitude,
        "temperature": weather.temperature,
        "feels_like": weather.feels_like,
        "humidity": weather.humidity,
        "wind_speed": weather.wind_speed,
        "weather_code": weather.weather_code,
        "weather_description": weather.weather_description,
        "updated_at": weather.updated_at,
        "temp_min": weather.temp_min,
        "temp_max": weather.temp_max,
        "icon": weather.icon,
        "hourly_forecast": weather.hourly_forecast,
        "daily_forecast": weather.daily_forecast,
    }


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=APP_PORT, debug=True)