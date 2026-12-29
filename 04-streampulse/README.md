# StreamPulse — Durable real-time telemetry analytics
Ingest, process and visualize request telemetry with idempotency, atomic checkpoints, event-time windows and replay. Designed as a small event-driven system rather than a static chart.

## Architecture
```text
REST events OR optional Kafka consumer -> SQLite append-only event log
        -> independent projection worker -> minute/service aggregates
        -> transactional checkpoint -> REST metrics / SSE live dashboard
```
Each event has a unique ID, timestamp, HTTP status and latency. Identical redelivery is ignored; conflicting reuse is rejected. The worker updates aggregate windows and its checkpoint in one transaction. Late events update the appropriate event-time window. Replay rebuilds the projection from the immutable event log; it does not delete events. Failed batch ingestion rolls back.

## Run and demo
```bash
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -v
```
Open http://127.0.0.1:8000.
1. Generate 100 synthetic events.
2. Process pending events in two batches or launch `python worker.py` in a second terminal in the same directory.
3. Open http://127.0.0.1:8000/live for live requests and error rates. Generate another batch with a different seed and watch the worker update telemetry.
4. Repeat the original seed and count; verify duplicates are not counted again.
5. Reset/replay the projection, process any remainder and compare aggregate counts.
The local DB is `events.sqlite3`; override `STREAM_DB`. Server, bridge and worker must point to the same database.

Optional Kafka bridge: With an existing local broker and a topic named telemetry, install `pip install -r requirements-kafka.txt`, then run `python kafka_bridge.py --broker localhost:9092 --topic telemetry`. Produce JSON event messages using the event schema in /docs. Run the projection worker alongside the bridge. Each Kafka offset is committed synchronously after durable ingestion; redelivery is tolerated by event-ID deduplication. Invalid or conflicting messages stop the consumer without committing the bad message. The integration was checked with a mock consumer, not a real broker. Broker security/configuration is not provided.

## Improve
- Add a dead-letter queue, event-schema registry, consumer lag metrics, backpressure, partitions and producer scripts.
- Benchmark ingest and projection rates with a documented load test; report actual hardware and event count.
- Move high-volume storage to Kafka + PostgreSQL/ClickHouse and implement distributed checkpointing.
- Integrate Prometheus/OpenTelemetry, service-level alerts and proper retention policies.
- The SQLite implementation is single-node; do not claim distributed exactly-once delivery.

Interview: What makes event ingestion idempotent? Why commit a Kafka offset after persistence? How are late events handled? Why use event time instead of processing time?

Resume draft after running: Built an event-stream analytics service with durable ingestion, deduplication, event-time aggregations, replayable projections and SSE monitoring.
