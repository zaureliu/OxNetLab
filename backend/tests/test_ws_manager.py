"""Broadcast fan-out: slow or broken clients must not stall healthy ones."""
import asyncio
import json
import time

from app.services.monitor_service import _gather_bounded
from app.ws_manager import ConnectionManager


class FakeWebSocket:
    def __init__(self, delay: float = 0.0, fail: bool = False):
        self.delay = delay
        self.fail = fail
        self.received: list[str] = []
        self.closed_with: int | None = None

    async def accept(self):
        return None

    async def send_text(self, message: str):
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("socket broken")
        self.received.append(message)

    async def close(self, code: int = 1000):
        self.closed_with = code


def test_broadcast_drops_slow_client_and_serves_fast_one():
    async def scenario():
        manager = ConnectionManager(send_timeout_seconds=0.1)
        fast = FakeWebSocket()
        slow = FakeWebSocket(delay=5.0)
        await manager.connect(fast)
        await manager.connect(slow)

        started = time.monotonic()
        await manager.broadcast({"type": "metrics", "data": {"cpu_total": 1.0}})
        elapsed = time.monotonic() - started
        return manager, fast, slow, elapsed

    manager, fast, slow, elapsed = asyncio.run(scenario())
    assert elapsed < 1.0, "broadcast must not wait for the stuck client"
    assert json.loads(fast.received[0])["data"]["cpu_total"] == 1.0
    assert slow.received == []
    assert manager.active_count == 1
    assert slow.closed_with == 1011


def test_broadcast_drops_broken_client():
    async def scenario():
        manager = ConnectionManager(send_timeout_seconds=0.5)
        broken = FakeWebSocket(fail=True)
        healthy = FakeWebSocket()
        await manager.connect(broken)
        await manager.connect(healthy)
        await manager.broadcast({"type": "ping"})
        return manager, healthy

    manager, healthy = asyncio.run(scenario())
    assert len(healthy.received) == 1
    assert manager.active_count == 1


def test_gather_bounded_caps_concurrency_and_preserves_order():
    async def scenario():
        running = 0
        peak = 0

        async def job(index: int) -> int:
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.02)
            running -= 1
            if index == 3:
                raise ValueError("boom")
            return index

        results = await _gather_bounded([job(i) for i in range(10)], limit=3)
        return results, peak

    results, peak = asyncio.run(scenario())
    assert peak <= 3
    assert results[:3] == [0, 1, 2]
    assert isinstance(results[3], ValueError)
    assert results[4:] == [4, 5, 6, 7, 8, 9]
