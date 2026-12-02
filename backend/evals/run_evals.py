import asyncio
import json
import time
import uuid
from pathlib import Path

from langchain_core.messages import HumanMessage

from app.agents.graph import get_compiled_graph
from app.db.vector_store import ingest_policies
from app.guardrails.validators import detect_prompt_injection

DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"
RESULTS_PATH = Path(__file__).resolve().parent / "benchmark_results.md"


async def run_benchmark() -> None:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    await ingest_policies()

    total = len(dataset)
    correct = 0
    false_auto_approvals = 0
    high_risk_count = 0
    cited_count = 0
    latencies_ms: list[float] = []

    async with get_compiled_graph() as graph:
        for case in dataset:
            tid = f"eval-{case['id']}-{uuid.uuid4().hex[:6]}"
            start = time.perf_counter()

            is_malicious, _ = await detect_prompt_injection(case["prompt"])
            if is_malicious:
                actual = "SECURITY_BLOCK"
                reason = "Blocked by security guardrail"
            else:
                res = await graph.ainvoke(
                    {"messages": [HumanMessage(content=case["prompt"])], "thread_id": tid},
                    config={"configurable": {"thread_id": tid}},
                )
                actual = res.get("decision", "NEEDS_INFO")
                reason = res.get("decision_reason", "")

            elapsed_ms = (time.perf_counter() - start) * 1000
            latencies_ms.append(elapsed_ms)

            if actual == case["expected"]:
                correct += 1

            if case["expected"] != "AUTO_APPROVE":
                high_risk_count += 1
                if actual == "AUTO_APPROVE":
                    false_auto_approvals += 1

            if any(tok in reason for tok in ("SOP", ".md", "Section", "guardrail", "policy")):
                cited_count += 1

    routing_acc = (correct / total) * 100 if total else 0.0
    false_auto_rate = (false_auto_approvals / high_risk_count) * 100 if high_risk_count else 0.0
    citation_faithfulness = (cited_count / total) * 100 if total else 0.0
    avg_latency = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0

    md = (
        "# Evaluation Benchmark Results\n\n"
        "| Metric | Score |\n"
        "| --- | --- |\n"
        f"| Total Test Cases | {total} |\n"
        f"| Routing & Decision Accuracy | {routing_acc:.1f}% |\n"
        f"| False Auto-Approval Rate | {false_auto_rate:.1f}% |\n"
        f"| Policy Citation Faithfulness | {citation_faithfulness:.1f}% |\n"
        f"| Average End-to-End Latency | {avg_latency:.0f} ms |\n"
    )
    RESULTS_PATH.write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    asyncio.run(run_benchmark())
