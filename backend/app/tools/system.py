"""System monitoring tools for Jarvis AI Assistant."""

import platform
import subprocess
import psutil
from langchain_core.tools import tool


@tool
def get_battery_status() -> str:
    """Get the current battery status including percentage and charging state."""
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "No battery detected. This might be a desktop computer."
        
        percent = battery.percent
        plugged = battery.power_plugged
        status = "charging" if plugged else "discharging"
        
        if battery.secsleft == psutil.POWER_TIME_UNLIMITED:
            time_info = "fully charged" if plugged else "calculating..."
        elif battery.secsleft == psutil.POWER_TIME_UNKNOWN:
            time_info = "unknown"
        else:
            hours = battery.secsleft // 3600
            minutes = (battery.secsleft % 3600) // 60
            time_info = f"{hours}h {minutes}m remaining"
        
        return f"Battery: {percent}% | Status: {status} | Time: {time_info}"
    except Exception as e:
        return f"Error getting battery status: {str(e)}"


@tool
def get_cpu_usage() -> str:
    """Get current CPU usage statistics."""
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        per_core = psutil.cpu_percent(interval=0.1, percpu=True)
        freq = psutil.cpu_freq()
        freq_info = f"{freq.current:.0f}MHz" if freq else "N/A"
        physical_cores = psutil.cpu_count(logical=False)
        logical_cores = psutil.cpu_count(logical=True)
        
        return f"CPU: {cpu_percent}% | Cores: {physical_cores}/{logical_cores} | Freq: {freq_info}"
    except Exception as e:
        return f"Error getting CPU usage: {str(e)}"


@tool
def get_memory_info() -> str:
    """Get current memory (RAM) usage statistics."""
    try:
        memory = psutil.virtual_memory()
        
        def format_gb(bytes_val):
            return f"{bytes_val / (1024 ** 3):.1f}GB"
        
        return f"RAM: {format_gb(memory.used)}/{format_gb(memory.total)} ({memory.percent}% used)"
    except Exception as e:
        return f"Error getting memory info: {str(e)}"


@tool
def get_os_info() -> str:
    """Get operating system information."""
    try:
        uname = platform.uname()
        result = f"{uname.system} {uname.release}"
        
        if uname.system == "Darwin":
            mac_ver = platform.mac_ver()
            result = f"macOS {mac_ver[0]}"
        
        return result
    except Exception as e:
        return f"Error getting OS info: {str(e)}"


@tool
def get_installed_apps() -> str:
    """Get a list of installed applications on the system."""
    try:
        system = platform.system()
        apps = []
        
        if system == "Darwin":
            result = subprocess.run(
                ["ls", "/Applications"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                apps = [app.replace(".app", "") for app in result.stdout.strip().split("\n") if app.endswith(".app")]
        
        if apps:
            total = len(apps)
            apps_list = ", ".join(apps[:15])
            more = f" (+{total - 15} more)" if total > 15 else ""
            return f"Installed apps: {apps_list}{more}"
        else:
            return "Could not retrieve installed applications."
            
    except Exception as e:
        return f"Error getting installed apps: {str(e)}"


@tool
def get_disk_usage() -> str:
    """Get disk usage information."""
    try:
        usage = psutil.disk_usage('/')
        
        def format_gb(bytes_val):
            return f"{bytes_val / (1024 ** 3):.0f}GB"
        
        return f"Disk: {format_gb(usage.used)}/{format_gb(usage.total)} ({usage.percent}% used)"
    except Exception as e:
        return f"Error getting disk usage: {str(e)}"