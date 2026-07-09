# LLM RAG

RAG build scripts create `knowledge_base.bin`, embedding metadata, and retrieval validation reports.

The binary format is:

```text
AMKB1
uint32 chunk_count
uint32 embedding_dimension
repeated chunk records:
  uint32 id_length + UTF-8 id
  uint32 title_length + UTF-8 title
  uint32 source_length + UTF-8 source
  uint32 text_length + UTF-8 text
  384 float32 values
```
