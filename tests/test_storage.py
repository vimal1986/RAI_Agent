from discovery_agent.models import AnalysisRecord, ProgressEvent
from discovery_agent.storage import AnalysisStore


def test_store_round_trip_and_ordered_events(tmp_path):
    store = AnalysisStore(tmp_path / "test.db")
    record = AnalysisRecord(request="A sufficiently detailed engineering request", provider="demo")
    store.save(record)

    restored = store.get(record.thread_id)
    assert restored is not None
    assert restored.request == record.request

    first = store.append_event(record.thread_id, ProgressEvent(event="one", message="first"))
    second = store.append_event(record.thread_id, ProgressEvent(event="two", message="second"))
    assert (first.sequence, second.sequence) == (1, 2)
    assert [item.event for item in store.events(record.thread_id)] == ["one", "two"]

