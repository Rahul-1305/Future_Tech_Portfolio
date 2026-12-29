"""Optional Kafka consumer; durable local ingestion before synchronous offset commit."""
import argparse,os
from app import Event,ingest
def persist_and_commit(consumer,msg):
    event=Event.model_validate_json(msg.value())
    result=ingest([event])
    # A crash after DB commit and before broker commit can redeliver the event.
    # Ingestion idempotency prevents duplicate projection effects.
    partitions=consumer.commit(message=msg,asynchronous=False)
    if partitions and any(p.error for p in partitions):raise RuntimeError("Kafka offset commit failed")
    return result
def main():
    from confluent_kafka import Consumer,KafkaException
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--broker",default=os.getenv("KAFKA_BOOTSTRAP_SERVERS","localhost:9092"));p.add_argument("--topic",default="telemetry");p.add_argument("--group",default="streampulse");args=p.parse_args()
    c=Consumer({"bootstrap.servers":args.broker,"group.id":args.group,"auto.offset.reset":"earliest","enable.auto.commit":False,"enable.auto.offset.store":False})
    c.subscribe([args.topic])
    try:
        while True:
            msg=c.poll(1)
            if msg is None:continue
            if msg.error():raise KafkaException(msg.error())
            print(persist_and_commit(c,msg),flush=True)
    except KeyboardInterrupt:pass
    finally:c.close()
if __name__=="__main__":main()
