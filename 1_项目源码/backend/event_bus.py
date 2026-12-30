import asyncio
from collections import defaultdict
from contextlib import contextmanager


class EventBus:
    """队列按 run_id 分桶，持久事件作为 SSE 断线重放的唯一依据。"""
    def __init__(self, store):
        self.store = store
        self.subscribers = defaultdict(set)

    @contextmanager
    def subscribe(self, run_id):
        queue = asyncio.Queue(maxsize=128)
        self.subscribers[run_id].add(queue)
        try:
            yield queue
        finally:
            self.subscribers[run_id].discard(queue)
            if not self.subscribers[run_id]:
                self.subscribers.pop(run_id, None)

    def connected(self, run_id):
        return bool(self.subscribers.get(run_id))

    async def publish(self, run_id, event_type, **payload):
        event = self.store.add_event(run_id, {"type": event_type, **payload})
        for queue in tuple(self.subscribers.get(run_id, ())):
            if queue.full():
                queue.get_nowait()  # 仅唤醒通知可合并，事件正文已经写入 SQLite。
            queue.put_nowait(event["seq"])
        return event
