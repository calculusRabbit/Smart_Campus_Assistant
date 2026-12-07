"""Tests for the in-memory chat notification hub."""

import asyncio

from services.chat_live import ChatLiveHub


def test_publish_to_same_conversation():
    hub = ChatLiveHub()
    first = hub.subscribe(12)
    second = hub.subscribe(12)

    event = {"type": "message", "message_id": 42}
    hub.publish(12, event)

    assert first.get_nowait() == event
    assert second.get_nowait() == event


def test_different_conversation_does_not_receive_event():
    hub = ChatLiveHub()
    other = hub.subscribe(99)

    hub.publish(12, {"type": "message"})

    assert other.empty()


def test_unsubscribed_connection_does_not_receive_event():
    hub = ChatLiveHub()
    subscriber = hub.subscribe(12)

    hub.unsubscribe(12, subscriber)
    hub.publish(12, {"type": "message"})

    assert subscriber.empty()


def test_full_queue_is_removed():
    hub = ChatLiveHub()
    subscriber = hub.subscribe(12)

    for index in range(100):
        subscriber.put_nowait({"number": index})

    hub.publish(12, {"type": "message"})

    assert 12 not in hub._subscribers


def test_new_subscriber_has_bounded_queue():
    hub = ChatLiveHub()
    subscriber = hub.subscribe(12)

    assert isinstance(subscriber, asyncio.Queue)
    assert subscriber.maxsize == 100


def test_publish_from_worker_thread():
    """A worker thread can wake an async WebSocket subscriber."""

    async def scenario():
        hub = ChatLiveHub()
        subscriber = hub.subscribe(12)
        event = {"type": "message", "message_id": 99}

        await asyncio.to_thread(hub.publish, 12, event)

        received = await asyncio.wait_for(
            subscriber.get(),
            timeout=2,
        )

        hub.unsubscribe(12, subscriber)
        assert received == event

    asyncio.run(scenario())
