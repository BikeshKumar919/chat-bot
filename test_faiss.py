from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

# 1. Load embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

# 2. Sample resume paragraphs
resume_paragraphs = [
    "Developed REST APIs using Java and Spring Boot.",
    "Designed React components for frontend dashboards.",
    "Implemented microservices using Java and Kafka.",
    "Optimized MySQL database queries.",
    "Built responsive user interfaces using React."
]

# 3. Convert paragraphs into embeddings
embeddings = model.encode(
    resume_paragraphs,
    convert_to_numpy=True
)

# 4. Normalize vectors for cosine similarity
faiss.normalize_L2(embeddings)

# 5. Create FAISS index
dimension = embeddings.shape[1]

index = faiss.IndexFlatIP(dimension)

# 6. Store vectors in FAISS
index.add(embeddings)

print("Total vectors stored:", index.ntotal)

# 7. Search using a job requirement
job_requirement = "Experience developing REST APIs using Java."

query_embedding = model.encode(
    [job_requirement],
    convert_to_numpy=True
)

faiss.normalize_L2(query_embedding)

# 8. Retrieve top 3 matching paragraphs
scores, indices = index.search(query_embedding, 3)

print("\nFAISS SEARCH RESULTS")
print("-" * 50)

for score, idx in zip(scores[0], indices[0]):

    print(f"\nSimilarity: {score:.4f}")
    print(f"Paragraph: {resume_paragraphs[idx]}")