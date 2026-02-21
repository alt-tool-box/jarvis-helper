# Tools package for Jarvis AI Assistant
from app.tools.system import (
    get_battery_status,
    get_cpu_usage,
    get_memory_info,
    get_os_info,
    get_installed_apps,
    get_disk_usage,
)
from app.tools.web import search_web, scrape_webpage
from app.tools.file_processor import file_processor, preload_whisper_model
from app.tools.image_generator import image_generator

__all__ = [
    "get_battery_status",
    "get_cpu_usage",
    "get_memory_info",
    "get_os_info",
    "get_installed_apps",
    "get_disk_usage",
    "search_web",
    "scrape_webpage",
    "file_processor",
    "preload_whisper_model",
    "image_generator",
]
