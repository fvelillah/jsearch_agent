import asyncio
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus
import httpx
from backend.config import mask_secret, save_runtime_overrides, settings

logger = logging.getLogger(__name__)


class NotificationDispatcher:
    """
    Unified delivery service for Telegram and WhatsApp daily job reports.
    Telegram: Official Telegram Bot API.
    WhatsApp: CallMeBot (free instant personal), Twilio WhatsApp API, or Meta WhatsApp Cloud API.
    """

    def get_config_status(self) -> Dict[str, Any]:
        return {
            "telegram": {
                "enabled": bool(settings.TELEGRAM_ENABLED),
                "has_bot_token": bool(settings.TELEGRAM_BOT_TOKEN),
                "bot_token_masked": mask_secret(settings.TELEGRAM_BOT_TOKEN),
                "chat_id": settings.TELEGRAM_CHAT_ID or "",
                "configured": bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID),
            },
            "whatsapp": {
                "enabled": bool(settings.WHATSAPP_ENABLED),
                "provider": settings.WHATSAPP_PROVIDER or "callmebot",
                "callmebot_phone": settings.WHATSAPP_CALLMEBOT_PHONE or "",
                "has_callmebot_apikey": bool(settings.WHATSAPP_CALLMEBOT_APIKEY),
                "twilio_sid_masked": mask_secret(settings.WHATSAPP_TWILIO_SID),
                "has_twilio_token": bool(settings.WHATSAPP_TWILIO_TOKEN),
                "twilio_from": settings.WHATSAPP_TWILIO_FROM or "whatsapp:+14155238886",
                "twilio_to": settings.WHATSAPP_TWILIO_TO or "",
                "meta_phone_id": settings.WHATSAPP_META_PHONE_ID or "",
                "has_meta_token": bool(settings.WHATSAPP_META_TOKEN),
                "meta_to": settings.WHATSAPP_META_TO or "",
                "configured": self.is_whatsapp_configured(),
            },
        }

    def is_telegram_configured(self) -> bool:
        return bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID)

    def is_whatsapp_configured(self) -> bool:
        provider = (settings.WHATSAPP_PROVIDER or "callmebot").lower()
        if provider == "callmebot":
            return bool(settings.WHATSAPP_CALLMEBOT_PHONE and settings.WHATSAPP_CALLMEBOT_APIKEY)
        if provider == "twilio":
            return bool(settings.WHATSAPP_TWILIO_SID and settings.WHATSAPP_TWILIO_TOKEN and settings.WHATSAPP_TWILIO_TO)
        if provider == "meta":
            return bool(settings.WHATSAPP_META_PHONE_ID and settings.WHATSAPP_META_TOKEN and settings.WHATSAPP_META_TO)
        return False

    def update_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        mapping = {
            "telegram_enabled": "TELEGRAM_ENABLED",
            "telegram_bot_token": "TELEGRAM_BOT_TOKEN",
            "telegram_chat_id": "TELEGRAM_CHAT_ID",
            "whatsapp_enabled": "WHATSAPP_ENABLED",
            "whatsapp_provider": "WHATSAPP_PROVIDER",
            "whatsapp_callmebot_phone": "WHATSAPP_CALLMEBOT_PHONE",
            "whatsapp_callmebot_apikey": "WHATSAPP_CALLMEBOT_APIKEY",
            "whatsapp_twilio_sid": "WHATSAPP_TWILIO_SID",
            "whatsapp_twilio_token": "WHATSAPP_TWILIO_TOKEN",
            "whatsapp_twilio_from": "WHATSAPP_TWILIO_FROM",
            "whatsapp_twilio_to": "WHATSAPP_TWILIO_TO",
            "whatsapp_meta_phone_id": "WHATSAPP_META_PHONE_ID",
            "whatsapp_meta_token": "WHATSAPP_META_TOKEN",
            "whatsapp_meta_to": "WHATSAPP_META_TO",
        }
        secret_fields = {
            "telegram_bot_token",
            "whatsapp_callmebot_apikey",
            "whatsapp_twilio_sid",
            "whatsapp_twilio_token",
            "whatsapp_meta_token",
        }
        updates: Dict[str, Any] = {}
        for k, setting_key in mapping.items():
            if k not in payload or payload[k] is None:
                continue
            val = payload[k]
            # Do not overwrite stored secrets with blank strings
            if k in secret_fields and isinstance(val, str) and val.strip() == "":
                continue
            updates[setting_key] = val.strip() if isinstance(val, str) else val

        if updates:
            save_runtime_overrides(updates)
        # Auto-enable channel if user just saved credentials and didn't explicitly disable it
        auto_updates: Dict[str, Any] = {}
        if "whatsapp_enabled" not in payload and self.is_whatsapp_configured():
            auto_updates["WHATSAPP_ENABLED"] = True
        if "telegram_enabled" not in payload and self.is_telegram_configured():
            auto_updates["TELEGRAM_ENABLED"] = True
        if auto_updates:
            save_runtime_overrides(auto_updates)
        return self.get_config_status()

    async def detect_telegram_chat_id(self, bot_token_override: Optional[str] = None) -> Dict[str, Any]:
        """Helper to discover the user's Telegram Chat ID after they send /start to their bot."""
        token = (bot_token_override or settings.TELEGRAM_BOT_TOKEN or "").strip()
        if not token:
            return {"ok": False, "error": "Primero ingresa tu Telegram Bot Token (obtenido en @BotFather)."}

        url = f"https://api.telegram.org/bot{token}/getUpdates"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url)
                data = res.json()
                if not data.get("ok"):
                    return {"ok": False, "error": data.get("description", "Token inválido")}
                updates = data.get("result", [])
                for upd in reversed(updates):
                    msg = upd.get("message") or upd.get("channel_post") or {}
                    chat = msg.get("chat") or {}
                    if chat.get("id"):
                        chat_id = str(chat["id"])
                        username = chat.get("username") or chat.get("first_name") or "Usuario"
                        save_runtime_overrides({"TELEGRAM_BOT_TOKEN": token, "TELEGRAM_CHAT_ID": chat_id})
                        return {"ok": True, "chat_id": chat_id, "user": username}
                return {
                    "ok": False,
                    "error": "No se encontraron mensajes recientes. Envía /start a tu bot en Telegram y vuelve a pulsar Detectar.",
                }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    async def send_telegram(self, message: str) -> Dict[str, Any]:
        token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
        chat_id = (settings.TELEGRAM_CHAT_ID or "").strip()
        if not token or not chat_id:
            return {"ok": False, "channel": "telegram", "error": "Telegram Bot Token o Chat ID no configurado."}

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        # Telegram max message length is 4096 chars
        chunks = self._split_message(message, max_len=3900)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                for chunk in chunks:
                    res = await client.post(
                        url,
                        json={
                            "chat_id": chat_id,
                            "text": chunk,
                            "disable_web_page_preview": True,
                        },
                    )
                    data = res.json()
                    if res.status_code != 200 or not data.get("ok"):
                        return {
                            "ok": False,
                            "channel": "telegram",
                            "error": data.get("description") or f"HTTP {res.status_code}",
                        }
            return {"ok": True, "channel": "telegram", "chunks_sent": len(chunks)}
        except Exception as e:
            logger.error(f"Telegram delivery error: {e}")
            return {"ok": False, "channel": "telegram", "error": str(e)}

    async def send_whatsapp(self, message: str) -> Dict[str, Any]:
        provider = (settings.WHATSAPP_PROVIDER or "callmebot").lower()
        if provider == "callmebot":
            return await self._send_whatsapp_callmebot(message)
        if provider == "twilio":
            return await self._send_whatsapp_twilio(message)
        if provider == "meta":
            return await self._send_whatsapp_meta(message)
        return {"ok": False, "channel": "whatsapp", "error": f"Proveedor WhatsApp no soportado: {provider}"}

    async def _send_whatsapp_callmebot(self, message: str) -> Dict[str, Any]:
        phone = (settings.WHATSAPP_CALLMEBOT_PHONE or "").strip().replace(" ", "")
        apikey = (settings.WHATSAPP_CALLMEBOT_APIKEY or "").strip()
        if not phone or not apikey:
            return {"ok": False, "channel": "whatsapp", "provider": "callmebot", "error": "Falta teléfono o API key de CallMeBot."}

        # Keep each GET query safely under URL length limits (~750 raw chars -> ~1500 encoded bytes)
        # and pause between chunks so CallMeBot does not drop/rate-limit back-to-back messages.
        chunks = self._split_message(message, max_len=750)
        responses: List[str] = []
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                for idx, chunk in enumerate(chunks):
                    if idx > 0:
                        await asyncio.sleep(4.5)
                    header = f"[{idx + 1}/{len(chunks)}]\n" if len(chunks) > 1 else ""
                    payload_text = f"{header}{chunk}"
                    url = (
                        f"https://api.callmebot.com/whatsapp.php"
                        f"?phone={quote_plus(phone)}&text={quote_plus(payload_text)}&apikey={quote_plus(apikey)}"
                    )
                    res = await client.get(url)
                    body_preview = res.text.strip()[:220]
                    logger.info(f"CallMeBot chunk {idx + 1}/{len(chunks)} -> HTTP {res.status_code}: {body_preview}")
                    responses.append(body_preview)
                    body_l = body_preview.lower()
                    if res.status_code >= 400 or "apikey is invalid" in body_l or "error:" in body_l or "not authorized" in body_l:
                        return {
                            "ok": False,
                            "channel": "whatsapp",
                            "provider": "callmebot",
                            "error": body_preview,
                        }
            return {
                "ok": True,
                "channel": "whatsapp",
                "provider": "callmebot",
                "chunks_sent": len(chunks),
                "provider_response": responses[-1] if responses else "OK",
            }
        except Exception as e:
            logger.error(f"CallMeBot delivery exception: {e}")
            return {"ok": False, "channel": "whatsapp", "provider": "callmebot", "error": str(e)}

    async def _send_whatsapp_twilio(self, message: str) -> Dict[str, Any]:
        sid = (settings.WHATSAPP_TWILIO_SID or "").strip()
        token = (settings.WHATSAPP_TWILIO_TOKEN or "").strip()
        from_num = (settings.WHATSAPP_TWILIO_FROM or "whatsapp:+14155238886").strip()
        to_num = (settings.WHATSAPP_TWILIO_TO or "").strip()
        if not sid or not token or not to_num:
            return {"ok": False, "channel": "whatsapp", "provider": "twilio", "error": "Faltan credenciales de Twilio WhatsApp."}

        if not to_num.startswith("whatsapp:"):
            to_num = f"whatsapp:{to_num}"
        if not from_num.startswith("whatsapp:"):
            from_num = f"whatsapp:{from_num}"

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        chunks = self._split_message(message, max_len=1500)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                for chunk in chunks:
                    res = await client.post(
                        url,
                        auth=(sid, token),
                        data={"From": from_num, "To": to_num, "Body": chunk},
                    )
                    if res.status_code >= 400:
                        return {
                            "ok": False,
                            "channel": "whatsapp",
                            "provider": "twilio",
                            "error": res.text[:220],
                        }
            return {"ok": True, "channel": "whatsapp", "provider": "twilio", "chunks_sent": len(chunks)}
        except Exception as e:
            return {"ok": False, "channel": "whatsapp", "provider": "twilio", "error": str(e)}

    async def _send_whatsapp_meta(self, message: str) -> Dict[str, Any]:
        phone_id = (settings.WHATSAPP_META_PHONE_ID or "").strip()
        token = (settings.WHATSAPP_META_TOKEN or "").strip()
        to_num = (settings.WHATSAPP_META_TO or "").strip().replace("+", "").replace(" ", "")
        if not phone_id or not token or not to_num:
            return {"ok": False, "channel": "whatsapp", "provider": "meta", "error": "Faltan credenciales de Meta WhatsApp Cloud API."}

        url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
        chunks = self._split_message(message, max_len=3800)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                for chunk in chunks:
                    res = await client.post(
                        url,
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                        json={
                            "messaging_product": "whatsapp",
                            "to": to_num,
                            "type": "text",
                            "text": {"preview_url": False, "body": chunk},
                        },
                    )
                    if res.status_code >= 400:
                        return {
                            "ok": False,
                            "channel": "whatsapp",
                            "provider": "meta",
                            "error": res.text[:220],
                        }
            return {"ok": True, "channel": "whatsapp", "provider": "meta", "chunks_sent": len(chunks)}
        except Exception as e:
            return {"ok": False, "channel": "whatsapp", "provider": "meta", "error": str(e)}

    async def dispatch_report(self, report_text: str) -> Dict[str, Any]:
        """Sends the report to all enabled & configured messaging channels."""
        results: Dict[str, Any] = {}
        attempted = 0
        succeeded = 0

        if settings.TELEGRAM_ENABLED and self.is_telegram_configured():
            attempted += 1
            r = await self.send_telegram(report_text)
            results["telegram"] = r
            if r.get("ok"):
                succeeded += 1

        if settings.WHATSAPP_ENABLED and self.is_whatsapp_configured():
            attempted += 1
            r = await self.send_whatsapp(report_text)
            results["whatsapp"] = r
            if r.get("ok"):
                succeeded += 1

        if attempted == 0:
            status = "preview_only"
        elif succeeded == attempted:
            status = "sent"
        elif succeeded > 0:
            status = "partial"
        else:
            status = "failed"

        return {"status": status, "channels": results}

    @staticmethod
    def _split_message(text: str, max_len: int) -> List[str]:
        if len(text) <= max_len:
            return [text]
        chunks: List[str] = []
        current = ""
        for line in text.splitlines(keepends=True):
            if len(current) + len(line) > max_len:
                if current:
                    chunks.append(current.strip())
                current = line
            else:
                current += line
        if current.strip():
            chunks.append(current.strip())
        return chunks


dispatcher = NotificationDispatcher()
