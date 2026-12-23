import threading


class RenderWorker:
    """Keep only the newest render request so the UI never accumulates work."""

    def __init__(self, animator, store):
        self.animator = animator
        self.store = store
        self.condition = threading.Condition()
        self.animation_lock = threading.Lock()
        self.request = None
        self.stopped = False
        self.error = ""
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def set_layers(self, layers):
        with self.animation_lock:
            self.animator.set_layers(layers)

    def submit(self, settings, level, left, right):
        with self.condition:
            self.request = (settings.copy(), level, left, right)
            self.condition.notify()

    def _run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.stopped or self.request is not None)
                if self.stopped:
                    return
                request, self.request = self.request, None
            try:
                with self.animation_lock:
                    frame = self.animator.render(*request)
                self.store.publish(frame)
                self.error = ""
            except Exception as exc:
                self.error = str(exc)

    def stop(self):
        with self.condition:
            self.stopped = True
            self.condition.notify()
        if self.thread.is_alive():
            self.thread.join(timeout=2)

