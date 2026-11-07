"""Engine-specific launch adapters. Register implementations as they are added."""
from .gufo import server_command as gufo_command

ADAPTERS = {"gufo": gufo_command}


def server_command(binary, directory, model, profile):
    adapter = profile.get("adapter", "gufo")
    if adapter not in ADAPTERS:
        raise ValueError(f"Engine adapter '{adapter}' is not implemented")
    return ADAPTERS[adapter](binary, directory, model, profile)
