"""Linux host telemetry from procfs and amdgpu sysfs, without root access."""
import os
from pathlib import Path


class HostTelemetry:
    def __init__(self):
        self.previous = None
        self.device = None
        for card in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
            if self.read(card / "vendor") == "0x1002":
                self.device = card
                break

    @staticmethod
    def read(path):
        try:
            return Path(path).read_text().strip()
        except OSError:
            return None

    def number(self, name):
        value = self.read(self.device / name) if self.device else None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    def sample(self):
        times = [int(v) for v in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
        current = (times[3] + times[4], sum(times))
        cpu = None
        if self.previous and current[1] > self.previous[1]:
            cpu = max(0, min(100, 100 * (1 - (current[0] - self.previous[0]) /
                                         (current[1] - self.previous[1]))))
        self.previous = current
        memory = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            memory[key] = int(value.split()[0]) * 1024
        return {
            "cpu_percent": cpu, "cpu_threads": os.cpu_count(),
            "memory_total": memory.get("MemTotal"), "memory_available": memory.get("MemAvailable"),
            "memory_physical": None, "gpu_percent": self.number("gpu_busy_percent"),
            "gpu_engine": "amdgpu" if self.device else None,
            "gpu_dedicated_used": self.number("mem_info_vram_used"),
            "gpu_shared_used": self.number("mem_info_gtt_used"),
            "gpu_source": "Linux amdgpu sysfs" if self.device else "amdgpu sysfs unavailable",
        }

    def close(self):
        pass
