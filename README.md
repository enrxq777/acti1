# Clima en tu ciudad

Aplicación web hecha con Python y Flask para consultar el clima por ciudad.

## Funcionalidad

- Escribes el nombre de una ciudad.
- Haces clic en `Obtener detalles clima`.
- Ves la ciudad, temperatura, sensación térmica, humedad, viento, rango diario y la condición meteorológica.
- También muestra un icono visual del clima, pronóstico por horas y pronóstico de varios días.

## Requisitos

- Python 3.11 o superior.
- Conexión a internet para consultar Open-Meteo.

## Instalación

```bash
pip install -r requirements.txt
```

## Ejecución

```bash
python app.py
```

Luego abre en tu navegador:

```bash
http://localhost:8000
```

## Notas

- El proyecto anterior basado en PostgreSQL fue reemplazado por esta interfaz de clima.
- La app queda expuesta en `localhost:8000`.
