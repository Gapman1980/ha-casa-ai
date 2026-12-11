"""Constants for Casa AI."""
from __future__ import annotations

DOMAIN = "casa_ai"
VERSION = "1.0.0"
URL_BASE = "/casa_ai_static"
PANEL_URL = "casa-ai"

# --- entry.data: the API keys
CONF_GEMINI = "gemini_key"
CONF_GROQ = "groq_key"
CONF_OPENROUTER = "openrouter_key"
CONF_CUSTOM_URL = "custom_url"
CONF_CUSTOM_KEY = "custom_key"
CONF_CUSTOM_MODEL = "custom_model"
KEY_FIELDS = (CONF_GEMINI, CONF_GROQ, CONF_OPENROUTER, CONF_CUSTOM_URL, CONF_CUSTOM_KEY, CONF_CUSTOM_MODEL)

# --- entry.options
CONF_NAME_AI = "assistant_name"
CONF_PERSONA = "persona"
CONF_PEOPLE = "people"
CONF_RULES = "rules"
CONF_MODE = "access_mode"
CONF_AREAS = "areas"
CONF_INCLUDE = "include"
CONF_EXCLUDE = "exclude"
CONF_READ_ONLY = "read_only"
CONF_CONFIRM = "confirm"
CONF_TRUSTED = "trusted"
CONF_STT = "stt_engine"
CONF_TTS = "tts_engine"
CONF_VOICE = "voice"
CONF_PREFERRED = "preferred"
CONF_PANEL = "sidebar_panel"
CONF_DASHBOARD = "dashboard"
CONF_MODELS = "models"
CONF_SNAPSHOT = "snapshot_limit"
CONF_QUICK = "quick_commands"
CONF_INTERNET = "internet"
CONF_TABLETS = "shared_tablets"
CONF_VOICE_URL = "voice_id_url"

REPOSITORY = "https://github.com/Gapman1980/ha-casa-ai"

MODE_ASSIST = "assist"
MODE_ALL = "all"
MODE_MANUAL = "manual"

DEFAULT_NAME = "Casa AI"
DEFAULT_SNAPSHOT = 120
DEFAULT_VOICE = "Despina"
VOICES = [
    "Achernar", "Achird", "Algenib", "Algieba", "Alnilam", "Aoede", "Autonoe", "Callirrhoe", "Charon", "Despina",
    "Enceladus", "Erinome", "Fenrir", "Gacrux", "Iapetus", "Kore", "Laomedeia", "Leda", "Orus", "Puck",
    "Pulcherrima", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar", "Sulafat", "Umbriel", "Vindemiatrix",
    "Zephyr", "Zubenelgenubi",
]

# Languages offered by the Gemini voice entities
LANGUAGES = [
    "it-IT", "en-US", "en-GB", "de-DE", "fr-FR", "es-ES", "pt-PT", "pt-BR", "nl-NL", "pl-PL", "ro-RO", "cs-CZ",
    "da-DK", "el-GR", "fi-FI", "hu-HU", "nb-NO", "sk-SK", "sl-SI", "sv-SE", "tr-TR", "uk-UA", "hr-HR", "bg-BG",
    "ca-ES", "ru-RU", "ja-JP", "ko-KR", "zh-CN", "hi-IN", "ar-EG",
]
