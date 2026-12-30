from abc import ABC, abstractmethod


class BaseAgent(ABC):
    name = "base"

    def __init__(self, bus, store, llm):
        self.bus, self.store, self.llm = bus, store, llm

    async def execute(self, run_id, payload, iteration=0):
        await self.bus.publish(run_id, "agent_started", agent=self.name, iteration=iteration)
        result = await self.run(payload)
        self.store.record(run_id, self.name, iteration, result)
        await self.bus.publish(run_id, "agent_completed", agent=self.name, iteration=iteration)
        return result

    @abstractmethod
    async def run(self, payload):
        raise NotImplementedError
