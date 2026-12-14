"""Non-queuing, session-local admission for resource-heavy workers.

A slot is held until the worker returns, including on exceptions. No Tk calls
from worker threads; callers still own result delivery and cancellation.
"""
import threading, gc

class TaskGate:
    def __init__(self):
        self._lock=threading.Lock();self._active=None;self._rejected=0;self._started=0
    def snapshot(self):
        with self._lock:return {'active':self._active,'started':self._started,'rejected':self._rejected}
    def available(self):
        with self._lock:return self._active is None
    def require(self):
        with self._lock:
            if self._active is not None:
                self._rejected+=1
                raise ValueError('Operação pesada em andamento: '+self._active+'. Tente novamente após concluir ou cancelar.')
    def start(self,label,worker):
        with self._lock:
            if self._active is not None:
                self._rejected+=1;raise ValueError('Operação pesada em andamento: '+self._active)
            self._active=label
        def run():
            try:worker()
            finally:
                with self._lock:self._active=None
        try:
            # Collect unreachable dialog/trace cycles on the GUI thread before
            # spawning the worker. Tk Variable finalizers must not be triggered
            # by allocations in that worker. Do not disable automatic GC.
            if threading.current_thread() is threading.main_thread():gc.collect()
            thread=threading.Thread(target=run,daemon=True);thread.start()
        except BaseException:
            with self._lock:self._active=None
            raise
        with self._lock:self._started+=1
        return thread
