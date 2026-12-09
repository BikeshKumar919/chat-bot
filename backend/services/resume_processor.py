
from backend.schemas.resume_schema import ResumeInformation
from backend.services.embedding_service import generate_embeddings
from backend.services.resume_chunker import chunk_resume_text
from backend.services.resume_information_extractor import (
    extract_resume_information
)

EXPECTED_EMBEDDING_DIMENSIONS = 384


def process_resume(
    resume_text: str,
    application_id: int,
    resume_information: ResumeInformation | dict | None = None
):
    """
    Chunk resume text, generate 384-dim embeddings, and optionally extract
    structured resume information if not already provided.
    """
    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text cannot be empty")

    # 1. Reuse pre-extracted resume information when supplied to avoid duplicate LLM calls
    if resume_information is None:
        extracted = extract_resume_information(resume_text)
        info_dict = extracted.model_dump()
    elif isinstance(resume_information, ResumeInformation):
        info_dict = resume_information.model_dump()
    elif isinstance(resume_information, dict):
        info_dict = ResumeInformation.model_validate(resume_information).model_dump()
    else:
        raise TypeError("resume_information must be ResumeInformation, dict, or None")

    # 2. Split resume text into chunks
    chunks = chunk_resume_text(resume_text)
    if not chunks:
        raise ValueError("Resume text could not be split into chunks")

    # 3. Generate embeddings
    texts = [chunk["chunk_text"] for chunk in chunks]
    embeddings = generate_embeddings(texts)

    if len(embeddings) != len(chunks):
        raise ValueError("Embedding count does not match chunk count")

    # 4. Prepare chunks with application metadata and embeddings
    processed_chunks = []

    for chunk, embedding in zip(chunks, embeddings):
        vector = embedding.tolist()
        if len(vector) != EXPECTED_EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"Expected {EXPECTED_EMBEDDING_DIMENSIONS}-dimensional embedding, "
                f"got {len(vector)}"
            )

        processed_chunks.append({
            "application_id": application_id,
            "chunk_index": chunk["chunk_index"],
            "chunk_text": chunk["chunk_text"],
            "embedding": vector
        })

    # 5. Return both outputs
    return {
        "application_id": application_id,
        "resume_information": info_dict,
        "chunks": processed_chunks
    }
