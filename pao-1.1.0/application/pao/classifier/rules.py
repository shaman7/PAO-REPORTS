"""Расширяемый словарь проектов. Новые проекты добавляются без изменения ядра."""

from __future__ import annotations

PROJECT_RULES: list[dict] = [
    {
        "name": "BMS", "title": "BMS", "description": "Системы управления и мониторинга аккумуляторными батареями.",
        "strong": ["battery management system", "battery management", "smart bms", "jk bms", "jbd bms", "bms monitor", "bms контроллер"],
        "terms": {"bms": 4, "balancer": 2, "балансир": 2},
        "content": ["cell voltage", "напряжение ячеек", "battery pack", "заряд аккумулятора", "pylontech", "victron", "jbd", "jk-bms"],
        "libraries": ["pylontech", "victron"], "combos": [["bms", "battery"], ["bms", "аккумулятор"]],
        "patterns": ["*bms*"],
    },
    {
        "name": "SMART_MIRROR", "title": "Smart Mirror", "description": "Умное зеркало: HTML-интерфейс, погода, часы и модули.",
        "strong": ["smart mirror", "smartmirror", "magic mirror", "magicmirror", "умное зеркало"],
        "terms": {"mirror": 2, "зеркало": 2},
        "content": ["weather widget", "complementary mirror", "mirror module", "виджет погоды", "часы и погода"],
        "libraries": [], "combos": [["mirror", "weather"], ["mirror", "module"]], "patterns": ["*smart*mirror*", "*smartmirror*"],
    },
    {
        "name": "THERMOSTAT", "title": "Thermostat / Ferroli", "description": "Термостаты и управление отоплением, включая Ferroli.",
        "strong": ["ferroli", "room thermostat", "термостат", "thermostat", "boiler control", "управление котлом"],
        "terms": {"boiler": 3, "котел": 3, "котёл": 3, "setpoint": 2, "heating": 2},
        "content": ["room temperature", "target temperature", "temperature sensor", "температура в комнате", "целевая температура", "ot bus", "opentherm"],
        "libraries": ["opentherm"], "combos": [["temperature", "relay"], ["термостат", "реле"]],
        "patterns": ["*thermostat*", "*ferroli*", "*термостат*"],
    },
    {
        "name": "AUNA_RADIO", "title": "AUNA Radio", "description": "Интернет-радио и аудиоплеер AUNA.",
        "strong": ["auna radio", "internet radio", "web radio", "интернет радио", "auna"],
        "terms": {"radio": 2, "радио": 2, "auna": 4},
        "content": ["radio station", "volume control", "playlist", "радиостанция", "громкость", "icy metadata"],
        "libraries": [], "combos": [["radio", "station"], ["radio", "volume"]], "patterns": ["*auna*", "*radio*"],
    },
    {
        "name": "SKIPPER", "title": "Skipper", "description": "Проект Skipper: навигация, лодка, автопилот.",
        "strong": ["skipper"],
        "terms": {"skipper": 5, "autopilot": 2, "штурман": 2},
        "content": ["boat", "yacht", "navigation", "лодка", "яхта", "навигация", "course"],
        "libraries": [], "combos": [["skipper", "boat"], ["skipper", "navigation"]], "patterns": ["*skipper*"],
    },
    {
        "name": "EUF", "title": "EUF", "description": "Проект EUF (по характерным именам файлов и содержимому).",
        "strong": ["euf project", "project euf", "euf firmware", "euf controller"],
        "terms": {"euf": 4, "eufy": 3},
        "content": ["euf_", "euf-", "euf device"],
        "libraries": [], "combos": [["euf", "controller"], ["euf", "firmware"]], "patterns": ["*euf*"],
    },
    {
        "name": "TUYA2MQTT", "title": "TUYA2MQTT", "description": "Мост Tuya → MQTT для устройств умного дома.",
        "strong": ["tuya2mqtt", "tuya 2 mqtt", "tuya-mqtt", "tuya mqtt bridge"],
        "terms": {"tuya2mqtt": 5, "tuya": 4, "tuyapi": 3, "localtuya": 3, "mqtt": 2},
        "content": ["tuya cloud", "local key", "device id", "mqtt topic", "tuya device", "dps"],
        "libraries": ["tuya"], "combos": [["tuya", "mqtt"], ["tuya", "device"]], "patterns": ["*tuya*"],
    },
    {
        "name": "BLE_AMAZFIT", "title": "BLE Amazfit", "description": "BLE-мост и приложения для Amazfit / Zepp / Mi Band.",
        "strong": ["ble amazfit", "amazfit ble", "ble_amazfit", "amazfit bridge", "zepp bridge"],
        "terms": {"amazfit": 4, "zepp": 3, "gadgetbridge": 3, "mi band": 3},
        "content": ["bluetooth le", "gatt", "heart rate", "mi band", "ble characteristic", "ble notify"],
        "libraries": ["ble"], "combos": [["amazfit", "ble"], ["zepp", "ble"], ["amazfit", "bluetooth"]],
        "patterns": ["*amazfit*", "*ble*amazfit*"],
    },
    {
        "name": "UNKNOWN", "title": "Неизвестные", "description": "Файлы без надёжных признаков проекта; требуют ручного разбора.",
        "strong": [], "terms": {}, "content": [], "libraries": [], "combos": [], "patterns": [],
    },
]

KNOWN_PROJECT_NAMES = [rule["name"] for rule in PROJECT_RULES]
RULE_BY_NAME = {rule["name"]: rule for rule in PROJECT_RULES}


def known_project_name(value: str) -> str | None:
    """Сопоставляет пользовательское/автоматическое имя с известным проектом."""
    lowered = value.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "bms": "BMS", "smart_mirror": "SMART_MIRROR", "smartmirror": "SMART_MIRROR", "magic_mirror": "SMART_MIRROR",
        "thermostat": "THERMOSTAT", "ferroli": "THERMOSTAT", "thermostat_ferroli": "THERMOSTAT",
        "auna_radio": "AUNA_RADIO", "auna": "AUNA_RADIO", "radio": "AUNA_RADIO", "skipper": "SKIPPER",
        "euf": "EUF", "tuya2mqtt": "TUYA2MQTT", "tuya_2_mqtt": "TUYA2MQTT",
        "ble_amazfit": "BLE_AMAZFIT", "amazfit": "BLE_AMAZFIT", "bleamazfit": "BLE_AMAZFIT",
    }
    return aliases.get(lowered)
