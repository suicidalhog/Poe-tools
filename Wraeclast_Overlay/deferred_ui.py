"""Static on-demand panel callbacks. No runtime downloads or dynamic plugin discovery."""
from importlib import import_module


def action(module,name):
    # Only call sites in trusted application source supply module/name.
    def open_panel(*args,**kwargs):
        return getattr(import_module(module),name)(*args,**kwargs)
    open_panel.__name__=name
    return open_panel
