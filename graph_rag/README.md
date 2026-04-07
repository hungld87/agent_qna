## Nguyên lý
1. GraphRAG không chỉ làm vector retrieval như baseline RAG.
2. Nó biến corpus thành một knowledge graph có cấu trúc, rồi dùng graph plus community summaries để cấp ngữ cảnh cho LLM khi trả lời.
3. Mục tiêu là xử lý tốt câu hỏi cần tổng hợp đa điểm thông tin, không chỉ tìm đoạn giống nghĩa nhất.
## Thuật toán cốt lõi trong indexing
1. Chunking văn bản thành TextUnits.
2. LLM extraction để lấy entities, relationships, claims từ từng TextUnit.
3. Hợp nhất và chuẩn hóa graph.
4. Community detection phân cấp bằng Leiden clustering.
5. Sinh community reports và summaries theo kiểu bottom-up.
6. Tạo embeddings cho nhiều trường dữ liệu để phục vụ query.
## Thuật toán truy vấn
1. Global Search: map reduce trên community reports để trả lời câu hỏi toàn cục.
2. Local Search: neo vào entity liên quan, mở rộng theo quan hệ hàng xóm, text units, cộng đồng.
3. DRIFT Search: kết hợp local và global, lặp nhiều vòng để tăng chiều sâu suy luận.
4. Basic Search: fallback kiểu top-k vector retrieval truyền thống.
## Cách implement trong repo
1. Cấu hình tập trung ở settings.yaml.
2. Mọi workflow đều tham chiếu completion_model_id và embedding_model_id.
3. Model orchestration đi qua LiteLLM nên đổi provider được, miễn model trả structured output theo JSON schema đủ ổn định.
4. Output thường lưu parquet plus vector store như LanceDB hoặc Azure AI Search.
5. Có cache để giảm chi phí rerun indexing.
## Điểm khó thực chiến
1. Chi phí indexing cao do nhiều bước gọi LLM.
2. Chất lượng graph extraction phụ thuộc mạnh vào prompt tuning.
3. Khi đổi model phải cân bằng cost, latency, và chất lượng extraction/community report.

## Flow chuẩn:
1. Ingest + Index bằng GraphRAG
2. Input docs -> chunk -> extract entity/relation/claims -> cluster communities -> tạo summaries.
3. GraphRAG xuất artifacts dạng parquet (và có embeddings nếu bật).
4. Đồng bộ sang 2 DB
- Neo4j:
Nodes: Document, TextUnit, Entity, Community
Edges: MENTIONS, RELATES_TO, BELONGS_TO, IN_COMMUNITY
Lưu cả thuộc tính: source, weight, claim, timestamp...
- Qdrant:
Collection cho embeddings text unit/entity/community summary
Payload chứa id để join ngược Neo4j: text_unit_id, entity_id, community_id, doc_id
5. Query runtime (hybrid)
User question -> Embed query -> retrieve top-k từ Qdrant (semantic candidates)
Map candidate IDs -> mở rộng neighborhood trong Neo4j (1-2 hop + community context)
Build context pack (snippets + graph facts + community summaries)
LLM generate final answer + citations
Optional re-rank
Re-rank candidates bằng cross-encoder hoặc LLM before final prompt để tăng precision.

## Ví dụ:
- Input text:
FPT công bố doanh thu quý 1 tăng 18%. Mảng AI Cloud tăng mạnh nhờ hợp tác với NVIDIA.
CEO Trương Gia Bình cho biết FPT sẽ mở rộng trung tâm dữ liệu tại Đà Nẵng trong năm 2026.

Bước 1: Chunking

Text ngắn nên thành 1 TextUnit:
text_unit_id = tu_001
Bước 2: Extract graph (LLM)

Entities:
FPT (Organization)
NVIDIA (Organization)
Trương Gia Bình (Person)
Đà Nẵng (Location)
AI Cloud (BusinessUnit)
2026 (Time)
Relationships (ví dụ):
FPT - PARTNERS_WITH -> NVIDIA
Trương Gia Bình - CEO_OF -> FPT
FPT - EXPANDS_DATACENTER_IN -> Đà Nẵng
FPT - INVESTS_IN -> AI Cloud
Claims/facts:
doanh thu Q1 tăng 18%
mở rộng data center tại Đà Nẵng năm 2026
Bước 3: Community + summary

Community C1 (FPT ecosystem): FPT, CEO, AI Cloud, NVIDIA, Đà Nẵng
Summary C1:
“FPT tăng trưởng doanh thu, đẩy mạnh AI Cloud, mở rộng hạ tầng data center và hợp tác công nghệ với NVIDIA.”
Bước 4: Embedding -> Qdrant
Bạn embed các phần sau bằng intfloat/multilingual-e5-large-instruct (1024 dim):

text unit
entity descriptions
community summary
Qdrant point mẫu:
{
  "id": "tu_001",
  "vector": [ ...1024 floats... ],
  "payload": {
    "type": "text_unit",
    "doc_id": "doc_001",
    "text_unit_id": "tu_001",
    "entity_ids": ["ent_fpt", "ent_nvidia", "ent_ceo", "ent_dn", "ent_aicloud"],
    "community_id": "com_001",
    "source": "news_fpt_q1.txt"
  }
}

Bước 5: Graph -> Neo4j

Nodes:

(:Entity {id:'ent_fpt', name:'FPT', type:'Organization'})

(:Entity {id:'ent_nvidia', name:'NVIDIA', type:'Organization'})

...

(:TextUnit {id:'tu_001', text:'...'})

(:Community {id:'com_001', summary:'...'})

Edges:

(fpt)-[:PARTNERS_WITH]->(nvidia)

(ceo)-[:CEO_OF]->(fpt)

(fpt)-[:MENTIONED_IN]->(tu_001)

(tu_001)-[:IN_COMMUNITY]->(com_001)

Bước 6: Query runtime hybrid
User hỏi:

“FPT đang mở rộng AI theo hướng nào?”
Flow trả lời:

Embed query -> search Qdrant -> lấy top-k points (tu_001, com_001)
Dùng IDs từ payload query Neo4j -> lấy subgraph liên quan FPT (partners, investments, location, timeline)
Build context pack:
snippets từ text unit
facts từ claims
community summary
quan hệ graph
Gọi LLM (Azure OpenAI) để tạo final answer có dẫn chứng

- Output mẫu
“FPT đang mở rộng AI theo 3 hướng chính: tăng trưởng mảng AI Cloud, hợp tác công nghệ với NVIDIA, và mở rộng hạ tầng data center tại Đà Nẵng trong 2026. Ngoài ra, doanh thu quý 1 tăng 18% cho thấy chiến lược đang có hiệu quả ban đầu.”