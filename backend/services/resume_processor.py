
from backend.services.resume_chunker import chunk_resume_text
from backend.services.embedding_service import generate_embeddings

from backend.services.resume_information_extractor import (
    extract_resume_information
)


def process_resume(
    resume_text: str,
    application_id: int
):
    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text cannot be empty")

    # 1. Extract structured resume information
    resume_information = extract_resume_information(resume_text)

    # 2. Split resume text into chunks
    chunks = chunk_resume_text(resume_text)

    # 3. Generate embeddings
    texts = [chunk["chunk_text"] for chunk in chunks]

    embeddings = generate_embeddings(texts)

    # 4. Prepare chunks with application metadata and embeddings
    processed_chunks = []

    for chunk, embedding in zip(chunks, embeddings):
        processed_chunks.append({
            "application_id": application_id,
            "chunk_index": chunk["chunk_index"],
            "chunk_text": chunk["chunk_text"],
            "embedding": embedding.tolist()
        })

    # 5. Return both outputs
    return {
        "application_id": application_id,
        "resume_information": resume_information.model_dump(),
        "chunks": processed_chunks
    }
