# Alerta Salud Perú

Plataforma ciudadana georreferenciada que traduce datos abiertos epidemiológicos en información clara, accionable y sin jerga médica según la ubicación exacta del usuario y su ámbito de influencia vecinal.

## Arquitectura
- **Motor Invisible (`engine/`):** Procesa la base semanal de Datos Abiertos MINSA (Canal Endémico y tasas ajustadas) y el pulso diario de las 08:00 a. m. del CDC Perú (*Nowcasting*, derivadas polinómicas de velocidad/aceleración, decaimiento espacial por vecindad y proyección amortiguada a 7 días).
- **Automatización (`.github/workflows/`):** Ejecución programada en GitHub Actions (L-V 11:15 a. m. hora Lima y actualización semanal MINSA).
- **PWA Ciudadana (`public/`):** Instalable en iOS y Android, actualización silenciosa en segundo plano, mapa de polígonos y vecindad, y ubicación del establecimiento de salud más cercano.
