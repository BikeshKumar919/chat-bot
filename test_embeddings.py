from sentence_transformers import SentenceTransformer, util

# Load our embedding model
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

sentences = [
    "Developed RESTful web services using Spring Boot.",
    "Designed and implemented REST APIs using Java.",
    "Designed responsive user interfaces using React."
]

# Convert sentences into embeddings
embeddings = model.encode(sentences)

print("\nEMBEDDING INFORMATION")
print("-" * 50)

for index, embedding in enumerate(embeddings):

    print(f"\nSentence: {sentences[index]}")
    print(f"Embedding dimensions: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")

# Calculate cosine similarity
similarity = util.cos_sim(
    embeddings,
    embeddings
)

print("\nCOSINE SIMILARITY")
print("-" * 50)

print(similarity)