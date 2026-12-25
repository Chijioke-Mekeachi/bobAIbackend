import json

def sse_event(item: dict) -> str:
    data={**item["data"],"contractVersion":"1.0"} if isinstance(item["data"],dict) else {"contractVersion":"1.0","data":item["data"]}
    return "event: " + item["event"] + "\ndata: " + json.dumps(data, default=str) + "\n\n"

def idempotent_run_response(existing: dict, run: dict | None) -> dict:
    return {"runId": existing.get("runId"), "status": run.get("status") if run else "running",
            "duplicate": True, "output": run.get("output") if run else None}

async def stream_queue(queue):
    while True:
        item = await queue.get()
        if item is None:
            break
        yield sse_event(item)
