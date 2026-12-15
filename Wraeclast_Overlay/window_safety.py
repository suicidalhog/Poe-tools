"""Session-only safe window policy and bounded, event-driven diagnostic logging."""
import logging
import tkinter as tk


def effective_pin(requested, safe):
    return bool(requested) and not safe


class WindowTrace:
    """Ignore child events and duplicate states. No polling or user text logged."""
    def __init__(self, role, limit=40, logger=None):
        self.role = role
        self.limit = limit
        self.logger = logger or logging.getLogger('wraeclast.windows')
        self.last = None
        self.count = 0

    def observe(self, event, state):
        key = (event, state)
        if key == self.last or self.count >= self.limit:
            return False
        self.last = key
        self.count += 1
        self.logger.info('Janela %s: %s estado=%s', self.role, event, state)
        if self.count == self.limit:
            self.logger.info('Janela %s: limite de eventos atingido', self.role)
        return True


def attach(window, role):
    trace = WindowTrace(role)
    def event(kind, e):
        if e.widget is not window:
            return
        try:
            state = window.state() if kind != 'destroy' else 'destroyed'
        except tk.TclError:
            return
        trace.observe(kind, state)
    for seq, kind in (('<Map>', 'map'), ('<Unmap>', 'unmap'), ('<Destroy>', 'destroy')):
        window.bind(seq, lambda e, k=kind: event(k, e), add='+')
    return trace
