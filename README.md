# jsearch agent

Sistema multi-agente autónomo e interactivo para descubrir, filtrar, evaluar y gestionar oportunidades laborales en **Robótica, Physical AI, Sistemas Ciberfísicos, Control Avanzado e IA Agéntica** (con prioridad en **Europa**), cruzando cada oferta contra `data/cv.md` y `data/profile.yaml`.

## Ramas del Repositorio (Git Branches)

- **`v2-gemini` (Actual / Recomendada):** Reescrita desde cero.
  - **100% Google Gemini** (sin modelos locales/Ollama). Soporta `GEMINI_API_KEY` (desde `.env` o desde la interfaz web) y **Google Cloud Vertex AI (ADC)**.
  - **Búsqueda en Internet en vivo** (DuckDuckGo + JobSpy Europa + tableros ATS europeos y globales verificados: Wayve, ANYbotics, 1X, Helsing, Dexory, Figure AI, Agility Robotics, Waymo, Physical Intelligence, Sunday Robotics).
  - **Prioridad Europa & Internships:** Detección automática de países europeos e internships/working student, KPIs en el Dashboard y filtros rápidos.
  - **Integración Telegram & WhatsApp + Reporte Diario Automático:** Scheduler integrado (`APScheduler`) que envía un resumen diario de las mejores ofertas mientras la aplicación está en ejecución (soporta Telegram Bot API, WhatsApp CallMeBot gratis, Twilio WhatsApp y Meta Cloud API).
- **`v1-legacy`:** Versión original con enrutador híbrido local (Ollama) + APIs multi-proveedor.

---

## Inicio Rápido

```bash
cp .env.example .env
# Agrega tu GEMINI_API_KEY en .env (o configúrala luego desde la pestaña "Gemini & Alertas" en la UI)

./start.sh
```

- **Dashboard Web:** `http://localhost:5173`
- **Backend API Docs:** `http://localhost:8000/docs`

---

## Configurar Alertas Diarias (Telegram / WhatsApp)

Abre la pestaña **Gemini & Alertas** en el Dashboard:

1. **Telegram:**
   - Habla con `@BotFather` en Telegram y crea un bot (`/newbot`) para obtener el **Bot Token**.
   - Envía `/start` a tu nuevo bot.
   - Pega el token en el Dashboard y pulsa **Detectar ID** → **Guardar Telegram** → **Enviar Prueba**.
2. **WhatsApp (opción más rápida — CallMeBot gratis):**
   - Guarda `+34 644 91 07 79` en tus contactos (verifica el número vigente en [callmebot.com](https://www.callmebot.com/blog/free-api-whatsapp-messages/)) y envíale por WhatsApp: `I allow callmebot to send me messages`.
   - Ingresa tu número (`+39...`) y la API Key que te responda → **Guardar WhatsApp** → **Enviar Prueba**.
   - *(También soporta Twilio WhatsApp y Meta WhatsApp Cloud API).*
3. **Reporte Diario Automático:**
   - Activa **Envío Diario**, elige la hora (ej. `09:00`, `Europe/Rome`) y guarda. Mientras `./start.sh` esté corriendo, el agente barrerá nuevas ofertas y te enviará el reporte automáticamente.
