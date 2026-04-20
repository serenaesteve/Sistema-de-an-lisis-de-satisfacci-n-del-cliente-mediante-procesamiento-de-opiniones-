# s.satisfy — Sistema de Análisis de Satisfacción del Cliente

Flask + SQLite + Ollama (LLaMA 3) · Estética dark/pink

## Estructura

```
satisfaccion/
├── app.py
├── requirements.txt
├── satisfaccion.db          ← se crea automáticamente
└── templates/
    ├── base.html
    ├── index.html           ← Dashboard
    ├── nueva.html           ← Formulario de entrada
    ├── lista.html           ← Listado con filtros
    └── opinion.html         ← Detalle de opinión
```

## Instalación

```bash
pip install -r requirements.txt
```

## Ejecución

```bash
# 1. Asegúrate de tener Ollama corriendo con LLaMA 3
ollama serve
ollama pull llama3

# 2. Lanza la app
python app.py
```

Accede en: http://localhost:5000

## Funcionalidades

- **Dashboard**: KPIs, score medio, tendencia 14 días, distribución sentimiento, categorías
- **Nueva opinión**: 4 fuentes (Manual, Email, Formulario, RRSS), análisis inmediato con IA
- **Listado**: Filtros por texto, sentimiento y categoría, eliminación
- **Detalle**: Score visual, resumen IA, keywords, metadatos completos

## Análisis IA (LLaMA 3)

Para cada opinión se extrae:
- **Score** (0–10)
- **Sentimiento**: Muy Positivo / Positivo / Neutro / Negativo / Muy Negativo
- **Categoría**: Producto / Servicio / Soporte / Precio / Entrega / General
- **Keywords**: palabras clave detectadas
- **Resumen**: síntesis en ≤20 palabras
