from __future__ import annotations


def foam_command(command: str) -> str:
    return (
        "for f in /opt/openfoam*/etc/bashrc /usr/lib/openfoam/openfoam*/etc/bashrc; "
        'do [ -f "$f" ] && . "$f" && break; done; exec '
        + command
    )
