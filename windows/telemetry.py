"""Windows host telemetry via Win32 and PDH; no background PowerShell processes."""
import ctypes as c
from ctypes import wintypes as w
import os
import re


class MemoryStatus(c.Structure):
    _fields_ = [("length", w.DWORD), ("load", w.DWORD)] + [
        (name, c.c_ulonglong) for name in ("total", "available", "page_total", "page_available",
                                         "virtual_total", "virtual_available", "extended_available")]


class CounterUnion(c.Union):
    _fields_ = [("double", c.c_double), ("large", c.c_longlong)]


class CounterValue(c.Structure):
    _anonymous_ = ("value",)
    _fields_ = [("status", w.DWORD), ("value", CounterUnion)]


class CounterItem(c.Structure):
    _fields_ = [("name", w.LPWSTR), ("value", CounterValue)]


class HostTelemetry:
    def __init__(self):
        self.kernel = c.WinDLL("kernel32", use_last_error=True)
        self.kernel.GlobalMemoryStatusEx.argtypes = [c.POINTER(MemoryStatus)]
        self.kernel.GetSystemTimes.argtypes = [c.POINTER(w.FILETIME)] * 3
        self.kernel.GetPhysicallyInstalledSystemMemory.argtypes = [c.POINTER(c.c_ulonglong)]
        self.previous = None
        self.pdh = c.WinDLL("pdh")
        self.pdh.PdhOpenQueryW.argtypes = [w.LPCWSTR, c.c_size_t, c.POINTER(c.c_void_p)]
        self.pdh.PdhAddEnglishCounterW.argtypes = [c.c_void_p, w.LPCWSTR, c.c_size_t, c.POINTER(c.c_void_p)]
        self.pdh.PdhCollectQueryData.argtypes = [c.c_void_p]
        self.pdh.PdhCloseQuery.argtypes = [c.c_void_p]
        self.pdh.PdhGetFormattedCounterArrayW.argtypes = [c.c_void_p, w.DWORD,
            c.POINTER(w.DWORD), c.POINTER(w.DWORD), c.c_void_p]
        self.query = c.c_void_p()
        self.counters = {}
        if self.pdh.PdhOpenQueryW(None, 0, c.byref(self.query)) == 0:
            for name, path in {
                "engine": r"\GPU Engine(*)\Utilization Percentage",
                "dedicated": r"\GPU Adapter Memory(*)\Dedicated Usage",
                "shared": r"\GPU Adapter Memory(*)\Shared Usage",
            }.items():
                handle = c.c_void_p()
                if self.pdh.PdhAddEnglishCounterW(self.query, path, 0, c.byref(handle)) == 0:
                    self.counters[name] = handle
            self.pdh.PdhCollectQueryData(self.query)

    def counter(self, name):
        if name not in self.counters:
            return []
        size, count = w.DWORD(), w.DWORD()
        self.pdh.PdhGetFormattedCounterArrayW(self.counters[name], 0x200, c.byref(size), c.byref(count), None)
        if not size.value:
            return []
        buffer = c.create_string_buffer(size.value)
        result = self.pdh.PdhGetFormattedCounterArrayW(self.counters[name], 0x200,
            c.byref(size), c.byref(count), buffer)
        if result != 0:
            return []
        items = c.cast(buffer, c.POINTER(CounterItem))
        return [(items[i].name, items[i].value.double) for i in range(count.value)
                if items[i].value.status in (0, 1)]

    def sample(self):
        idle, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME()
        cpu = None
        if self.kernel.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
            ticks = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
            current = (ticks(idle), ticks(kernel) + ticks(user))
            if self.previous:
                total = current[1] - self.previous[1]
                if total > 0:
                    cpu = max(0, min(100, 100 * (1 - (current[0] - self.previous[0]) / total)))
            self.previous = current
        memory = MemoryStatus()
        memory.length = c.sizeof(memory)
        memory_ok = self.kernel.GlobalMemoryStatusEx(c.byref(memory))
        physical = c.c_ulonglong()
        physical_ok = self.kernel.GetPhysicallyInstalledSystemMemory(c.byref(physical))
        self.pdh.PdhCollectQueryData(self.query)
        engines = {}
        for name, value in self.counter("engine"):
            # Sum processes on the same hardware engine, then use the busiest
            # engine. Summing different engines would exceed 100%.
            match = re.search(r"(luid_.+?_phys_\d+_eng_\d+)_engtype_(.+)$", name)
            if match:
                key = (match[1], match[2])
                engines[key] = engines.get(key, 0) + value
        busiest = max(engines, key=engines.get) if engines else None
        dedicated = self.counter("dedicated")
        shared = self.counter("shared")
        return {
            "cpu_percent": cpu, "cpu_threads": os.cpu_count(),
            "memory_total": memory.total if memory_ok else None,
            "memory_available": memory.available if memory_ok else None,
            "memory_physical": physical.value * 1024 if physical_ok else None,
            "gpu_percent": min(100, max(0, engines[busiest])) if busiest else None,
            "gpu_engine": busiest[1] if busiest else None,
            "gpu_dedicated_used": sum(v for _, v in dedicated) if dedicated else None,
            "gpu_shared_used": sum(v for _, v in shared) if shared else None,
            "gpu_source": "Windows PDH · busiest engine",
        }

    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
