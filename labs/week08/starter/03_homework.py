import sys
from select import select
from unittest.mock import patch

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

import tools
from faults import FaultPlan
from graph import build, initial


provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
tracer = provider.get_tracer("week08")

search = tools.search
fallback = tools.keyword_fallback
attempts = 0


def traced_search(plan, topic):
    global attempts
    attempts += 1
    name = "search.first_attempt" if attempts == 1 else "search.retry"
    with tracer.start_as_current_span(name) as span:
        span.set_attribute("attempt", attempts)
        return search(plan, topic)


def traced_fallback(plan, topic):
    with tracer.start_as_current_span("search.fallback"):
        return fallback(plan, topic)


plan = FaultPlan.parse("search:timeout@1.0", seed=42)
graph = build(plan, InMemorySaver())
config = {"configurable": {"thread_id": "week08-homework"}}

with tracer.start_as_current_span("week08.homework"):
    with patch.object(tools, "search", traced_search), \
         patch.object(tools, "keyword_fallback", traced_fallback):
        paused = graph.invoke(initial("week08-homework", "parking vignette"), config)

    with tracer.start_as_current_span("approval.gate") as span:
        payload = paused["__interrupt__"][0].value
        span.set_attribute("action", payload["action"])
        span.set_attribute("approval.timeout_seconds", 3)
        print("Approval required. Type approve or reject within 3 seconds:", flush=True)

        ready, _, _ = select([sys.stdin], [], [], 3)
        choice = sys.stdin.readline().strip().lower() if ready else "timeout"
        verdict = choice if choice in {"approve", "reject", "timeout"} else "reject"
        result = graph.invoke(
            Command(resume={"verdict": verdict, "by": "homework-demo"}),
            config,
        )
        span.set_attribute("approval.verdict", result["decision"])
        span.set_attribute("submitted", result["submitted"])

    print("Events:", result["events"])
    print("Decision:", result["decision"])
    print("Submitted:", result["submitted"])

provider.shutdown()