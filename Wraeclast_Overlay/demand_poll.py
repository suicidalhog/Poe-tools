"""Tk-thread-only result polling. No idle timer and no callback after destruction."""
class DemandPoll:
    def __init__(self,widget,callback,active,interval=100):
        self.widget=widget;self.callback=callback;self.active=active;self.interval=interval
        self.pending=None;self.closed=False
        widget.bind('<Destroy>',self._destroy,add='+')
    def _destroy(self,event):
        if event.widget is self.widget:self.close()
    def start(self):
        if not self.closed and self.pending is None and self.active():
            self.pending=self.widget.after(self.interval,self._tick)
    def _tick(self):
        self.pending=None
        if self.closed:return
        try:self.callback()
        finally:self.start()
    def close(self):
        self.closed=True
        if self.pending is not None:
            self.widget.after_cancel(self.pending);self.pending=None
