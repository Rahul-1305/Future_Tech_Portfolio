# Five-minute interview demo

## 0. Start
Double-click Start_EvidenceLens.bat on Windows. Open http://127.0.0.1:8001. In the default local mode no API key or model download is needed.

## 1. Demonstrate retrieval and evidence
Click **Load example documents**. Ask:

> How quickly should severity 1 incidents be acknowledged?

Expected: 15 minutes, with a citation and exact source passage. Click the citation, then Open source. Inspect the document title, section and version.

## 2. Show refusal rather than invented answers
Ask:

> What is the severity 3 incident acknowledgement time?

Expected: abstain because the example playbook covers severity 1/2 only.
Try an obvious prompt-override instruction; the local filter blocks it. Explain that this is only one defense against injection.

## 3. Demonstrate PDF provenance
Open Document library, upload `examples/Field_Operations_Handbook.pdf`, then ask:

> When are equipment inspection reports submitted?

Expected: within 24 hours. Open evidence and show Page 2.
Upload the supplied DOCX and inspect extracted table/heading sections. The PDF and DOCX were created from synthetic content specifically for this demo.

## 4. Demonstrate document lifecycle
Use Add text:
Title: Service maintenance handbook
Text: # Schedule
Network maintenance occurs every Saturday.

Ask "When does network maintenance occur?" Then edit the document and change Saturday to Wednesday. Ask again and show updated version/citation. The old related saved answer is removed. Delete the document after the demo.

## 5. Run an evaluation
Open Evaluation. Show BM25 and local hybrid comparisons with Recall@k, MRR, answer accuracy, abstention and p95 latency.
Select the development or transfer corpus and run a benchmark; export JSON. Mention explicitly that both synthetic suites were used while tuning, not independent held-out data.

## 6. Real LLM demo (after local model setup)
Install Ollama, pull qwen2.5:3b and nomic-embed-text, choose Dense hybrid + LLM synthesis in Retrieval settings, then click Test selected model provider. Ask the incident question and inspect the model output, token counts and validated quote. Ask again to demonstrate cached embeddings. Real model quality and latency depend on hardware and model; record your actual results rather than using the synthetic benchmark as LLM accuracy.

## Suggested 90-second explanation
"I built a document-grounded knowledge assistant using FastAPI and SQLite FTS5. It extracts text from multiple document types, preserves page and section provenance and indexes overlapping chunks. A question can use BM25, a local hybrid reranker or dense model embeddings combined with lexical ranking. In model mode a structured response includes citation IDs and exact quotes, which are checked before display. I also added versioned document lifecycle, feedback, cache invalidation and a repeatable evaluation suite. The demo runs locally and does not require a paid LLM for extractive search."

Only say you personally implemented a component if you have actually understood and contributed to it. Describe this as an AI-assisted portfolio project until you have made and documented your own improvements.
