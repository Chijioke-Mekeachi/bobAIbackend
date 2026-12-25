from app.schemas import MessageCreate

def test_message_requires_client_message_id():
 import pytest
 with pytest.raises(Exception): MessageCreate(content="hello")

def test_idempotency_returns_existing_run():
 from app.protocol import idempotent_run_response
 first={"runId":"run-123"}; run={"status":"completed","output":{"message":"done"}}
 replay=idempotent_run_response(first,run)
 assert replay["runId"]=="run-123" and replay["duplicate"] is True
 assert replay["output"]==run["output"]

def test_sse_event_format():
 from app.protocol import sse_event
 frame=sse_event({"event":"token","data":{"text":"hello"}})
 assert frame.startswith("event: token\ndata: ") and frame.endswith("\n\n")
 assert '"hello"' in frame
 assert "contractVersion" in frame

import asyncio
import pytest

@pytest.mark.asyncio
async def test_sse_queue_streaming():
 from app.protocol import stream_queue
 queue=asyncio.Queue()
 await queue.put({"event":"token","data":{"text":"a"}})
 await queue.put({"event":"final","data":{"runId":"r1"}})
 await queue.put(None)
 frames=[frame async for frame in stream_queue(queue)]
 assert len(frames)==2
 assert frames[0].startswith("event: token")
 assert frames[1].startswith("event: final")
