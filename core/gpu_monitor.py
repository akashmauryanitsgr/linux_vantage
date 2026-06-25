"""
core/gpu_monitor.py

NVIDIA GPU data via py3nvml (a Python wrapper over NVML). Every function
is wrapped so that if py3nvml itself fails to import, no NVML driver is
present, or no NVIDIA GPU is found, the module degrades to returning
None/"N/A" instead of raising — exactly the "graceful fallback" behaviour
required so the dashboard can show "No NVIDIA GPU detected" instead of
crashing on non-NVIDIA machines.

NVML is initialized lazily on first use and only once per process, since
nvmlInit()/nvmlShutdown() are relatively expensive and the QTimer refresh
loop calls these functions every few seconds.
"""

try:
    from py3nvml import py3nvml as nvml
    _NVML_IMPORT_OK = True
except Exception:
    nvml = None
    _NVML_IMPORT_OK = False

_nvml_initialized = False
_gpu_available = None  # tri-state cache: None = not checked yet


def _ensure_init() -> bool:
    """Initialize NVML once. Returns True if NVML is ready to query."""
    global _nvml_initialized, _gpu_available

    if not _NVML_IMPORT_OK:
        _gpu_available = False
        return False

    if _nvml_initialized:
        return _gpu_available

    try:
        nvml.nvmlInit()
        _nvml_initialized = True
        _gpu_available = nvml.nvmlDeviceGetCount() > 0
    except Exception:
        _gpu_available = False

    return _gpu_available


def is_gpu_available() -> bool:
    return _ensure_init()


def _get_handle(index: int = 0):
    return nvml.nvmlDeviceGetHandleByIndex(index)


def get_gpu_name(index: int = 0) -> str:
    if not _ensure_init():
        return "No NVIDIA GPU detected"
    try:
        handle = _get_handle(index)
        name = nvml.nvmlDeviceGetName(handle)
        return name.decode() if isinstance(name, bytes) else name
    except Exception:
        return "No NVIDIA GPU detected"


def get_gpu_usage(index: int = 0) -> float | None:
    """GPU core utilization percentage."""
    if not _ensure_init():
        return None
    try:
        handle = _get_handle(index)
        util = nvml.nvmlDeviceGetUtilizationRates(handle)
        return float(util.gpu)
    except Exception:
        return None


def get_vram_usage(index: int = 0) -> dict:
    """VRAM total/used/free in MB."""
    if not _ensure_init():
        return {"total": None, "used": None, "free": None, "percent": None}
    try:
        handle = _get_handle(index)
        mem = nvml.nvmlDeviceGetMemoryInfo(handle)
        total_mb = mem.total / (1024 ** 2)
        used_mb = mem.used / (1024 ** 2)
        free_mb = mem.free / (1024 ** 2)
        percent = (used_mb / total_mb * 100) if total_mb else None
        return {
            "total": round(total_mb, 0),
            "used": round(used_mb, 0),
            "free": round(free_mb, 0),
            "percent": round(percent, 1) if percent is not None else None,
        }
    except Exception:
        return {"total": None, "used": None, "free": None, "percent": None}


def get_gpu_temperature(index: int = 0) -> float | None:
    if not _ensure_init():
        return None
    try:
        handle = _get_handle(index)
        return float(
            nvml.nvmlDeviceGetTemperature(handle, nvml.NVML_TEMPERATURE_GPU)
        )
    except Exception:
        return None


def get_gpu_fan_speed(index: int = 0) -> float | None:
    """Fan speed as a percentage of max. Some GPUs (esp. laptop dGPUs
    with shared cooling) don't expose this via NVML — returns None then."""
    if not _ensure_init():
        return None
    try:
        handle = _get_handle(index)
        return float(nvml.nvmlDeviceGetFanSpeed(handle))
    except Exception:
        return None


def get_gpu_power_draw(index: int = 0) -> float | None:
    """Current power draw in Watts."""
    if not _ensure_init():
        return None
    try:
        handle = _get_handle(index)
        milliwatts = nvml.nvmlDeviceGetPowerUsage(handle)
        return round(milliwatts / 1000.0, 1)
    except Exception:
        return None


def get_gpu_clock_speed(index: int = 0) -> dict:
    """Graphics and memory clock speeds in MHz."""
    if not _ensure_init():
        return {"graphics": None, "memory": None}
    try:
        handle = _get_handle(index)
        graphics_clock = nvml.nvmlDeviceGetClockInfo(
            handle, nvml.NVML_CLOCK_GRAPHICS
        )
        mem_clock = nvml.nvmlDeviceGetClockInfo(handle, nvml.NVML_CLOCK_MEM)
        return {"graphics": graphics_clock, "memory": mem_clock}
    except Exception:
        return {"graphics": None, "memory": None}


def get_driver_version() -> str | None:
    if not _ensure_init():
        return None
    try:
        version = nvml.nvmlSystemGetDriverVersion()
        return version.decode() if isinstance(version, bytes) else version
    except Exception:
        return None


def get_cuda_version() -> str | None:
    if not _ensure_init():
        return None
    try:
        raw = nvml.nvmlSystemGetCudaDriverVersion()
        # NVML returns CUDA version as an int: major*1000 + minor*10
        major = raw // 1000
        minor = (raw % 1000) // 10
        return f"{major}.{minor}"
    except Exception:
        return None


def set_gpu_boost(enable: bool) -> tuple[bool, str]:
    """Toggle persistence/boost mode via nvidia-smi. This is a privileged
    operation on most systems (requires root), so failures are expected
    and reported back rather than raised."""
    import subprocess

    flag = "1" if enable else "0"
    try:
        proc = subprocess.run(
            ["nvidia-smi", "-pm", flag],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return True, "GPU persistence mode updated."
        return False, proc.stderr.strip() or "nvidia-smi returned non-zero."
    except FileNotFoundError:
        return False, "nvidia-smi not found on this system."
    except subprocess.SubprocessError as exc:
        return False, str(exc)


def get_full_snapshot(index: int = 0) -> dict:
    """Convenience bundle for the dashboard refresh cycle."""
    available = is_gpu_available()
    if not available:
        return {
            "available": False,
            "name": "No NVIDIA GPU detected",
            "usage": None,
            "vram": {"total": None, "used": None, "free": None, "percent": None},
            "temperature": None,
            "fan_speed": None,
            "power_draw": None,
            "clock": {"graphics": None, "memory": None},
        }
    return {
        "available": True,
        "name": get_gpu_name(index),
        "usage": get_gpu_usage(index),
        "vram": get_vram_usage(index),
        "temperature": get_gpu_temperature(index),
        "fan_speed": get_gpu_fan_speed(index),
        "power_draw": get_gpu_power_draw(index),
        "clock": get_gpu_clock_speed(index),
    }
