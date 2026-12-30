"""产生两次真实本地模拟运行，供演示与复算；不冒充用户真实履历。"""
import asyncio
import sys
from pathlib import Path
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.config import ROOT, DB_PATH, OUTPUTS
from backend.store import Store
from backend.event_bus import EventBus
from backend.orchestrator import Orchestrator
from tools.create_examples import create, JD


async def main():
    create()
    store = Store(DB_PATH)
    orch = Orchestrator(EventBus(store), store, OUTPUTS)
    for filename, jd in [("resume_simulated.docx", JD), ("resume_needs_input.docx", (ROOT / "examples/jd_gap.txt").read_text(encoding="utf-8"))]:
        run_id = str(uuid4()); store.create(run_id); store.claim(run_id)
        await orch.run(run_id, (ROOT / "examples" / filename).read_bytes(), filename, jd, False)
        run = store.get(run_id)
        result = run["result"]
        print(run_id, run["status"], "ATS=", result["ats"]["rate"], "density=", result["review"]["quantification"]["density"], "STAR=", result["review"]["star"]["rate"])


if __name__ == "__main__":
    asyncio.run(main())
