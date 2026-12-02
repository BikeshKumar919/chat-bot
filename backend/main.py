from fastapi import Depends
from backend.dependencies.auth import (
    get_current_user,
    verify_csrf_token
)
from backend.schemas.candidate_evaluation_request_schema import CandidateEvaluationRequest
from backend.services.candidate_evaluator import evaluate_candidate
from backend.schemas.candidate_decision_schema import CandidateDecisionRequest
from backend.repositories.resume_repository import update_candidate_decision
from fastapi.middleware.cors import CORSMiddleware
from backend.services.batch_evaluator import evaluate_all_candidates
from typing import List
from fastapi import UploadFile, File
from pathlib import Path
from typing import List
import uuid
from fastapi.openapi.utils import get_openapi
from backend.services.resume_parser import extract_resume_text
from pydantic import BaseModel
from fastapi import HTTPException
from pydantic import BaseModel
from backend.services.candidate_search import search_and_rank_candidates
from backend.repositories.resume_repository import get_candidate_by_id

from backend.services.job_analyzer import analyze_job_description

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi import Form
from backend.services.resume_processor import process_resume
from backend.repositories.resume_repository import (
    create_candidate_and_chunks
)
from backend.config.database import get_db_connection
import uuid

from backend.schemas.job_schema import JobCreateRequest
from backend.routers.auth import router as auth_router

# --------------------------------
# 1. Initialize FastAPI
# --------------------------------

app = FastAPI(
    title="AI Resume Screening System",
    description="Upload and manage candidate resumes",
    version="1.0.0"
)
app.include_router(auth_router)

# app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------
# Custom OpenAPI schema compatibility
# --------------------------------

from fastapi.openapi.utils import get_openapi

def custom_openapi():

    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes
    )

    request_schema = (
        openapi_schema["paths"]["/resumes/upload"]
        ["post"]["requestBody"]["content"]["multipart/form-data"]["schema"]
    )

    # Resolve the schema reference
    if "$ref" in request_schema:

        schema_name = request_schema["$ref"].split("/")[-1]

        request_schema = openapi_schema["components"]["schemas"][schema_name]

    # Configure multiple file upload
    request_schema["properties"]["files"] = {
        "type": "array",
        "items": {
            "type": "string",
            "format": "binary"
        },
        "title": "Files"
    }

    app.openapi_schema = openapi_schema

    return app.openapi_schema


app.openapi = custom_openapi



# --------------------------------
# 2. Configure upload directory
# --------------------------------

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB per file


# --------------------------------
# 3. Health API
# --------------------------------

@app.get("/health")
def health_check():

    return {
        "status": "UP",
        "message": "Resume Screening API is running"
    }


# --------------------------------
# 4. Resume Upload API
# --------------------------------


@app.post(
    "/resumes/upload",
    dependencies=[Depends(verify_csrf_token)]
)
async def upload_resumes(
    job_id: str = Form(...),
    files: List[UploadFile] = File(...)
):
    if len(files) > 100:
        raise HTTPException(
            status_code=400,
            detail="Maximum 100 resumes can be uploaded at once"
        )

    # Verify that the job exists
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT job_id FROM jobs WHERE job_id = %s",
            (job_id,)
        )
        job = cursor.fetchone()
    finally:
        cursor.close()
        connection.close()

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job not found: {job_id}"
        )

    results = []

    for file in files:
        file_path = None

        try:
            extension = Path(file.filename or "").suffix.lower()

            if extension not in ALLOWED_EXTENSIONS:
                raise ValueError("Only PDF and DOCX files are supported")

            content = await file.read()

            if not content:
                raise ValueError("Uploaded file is empty")

            if len(content) > MAX_FILE_SIZE:
                raise ValueError("File exceeds 5 MB limit")

            # Generate unique filename
            unique_id = uuid.uuid4().hex
            saved_filename = f"{unique_id}{extension}"
            file_path = UPLOAD_DIR / saved_filename

            # Save original resume locally
            file_path.write_bytes(content)

            # Extract text
            resume_text = extract_resume_text(file_path)

            if not resume_text.strip():
                raise ValueError("No readable text found in resume")

            # Extract information, chunk and generate embeddings
            processed = process_resume(
                resume_text=resume_text,
                job_id=job_id,
                candidate_id="pending"
            )

            # Save candidate and chunks in one transaction
            saved = create_candidate_and_chunks(
                job_id=job_id,
                resume_filename=file.filename or saved_filename,
                resume_information=processed["resume_information"],
                chunks=processed["chunks"]
            )

            results.append({
                "candidate_id": saved["candidate_id"],
                "filename": file.filename,
                "status": "success",
                "chunks_saved": saved["chunks_saved"]
            })

        except Exception as error:
            results.append({
                "filename": file.filename,
                "status": "failed",
                "message": str(error)
            })

        finally:
            await file.close()

    successful = sum(
        1 for item in results if item["status"] == "success"
    )

    return {
        "job_id": job_id,
        "total_processed": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "candidates": results
    }



@app.post(
    "/resumes/extract",
    dependencies=[Depends(verify_csrf_token)]
)
async def extract_resumes():

    results = []

    for file_path in UPLOAD_DIR.iterdir():

        if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        try:
            # Extract resume text
            extracted_text = extract_resume_text(file_path)

            if not extracted_text:
                results.append({
                    "candidate_id": file_path.stem,
                    "filename": file_path.name,
                    "status": "failed",
                    "message": "No text found in resume"
                })
                continue

            results.append({
                "candidate_id": file_path.stem,
                "filename": file_path.name,
                "status": "success",
                "character_count": len(extracted_text),
                "extracted_text": extracted_text
            })

        except Exception as error:

            results.append({
                "candidate_id": file_path.stem,
                "filename": file_path.name,
                "status": "failed",
                "message": str(error)
            })

    return {
        "total_processed": len(results),
        "successful": sum(
            1 for result in results
            if result["status"] == "success"
        ),
        "failed": sum(
            1 for result in results
            if result["status"] == "failed"
        ),
        "candidates": results
    }

class JobDescriptionRequest(BaseModel):
    job_description: str


@app.post(
    "/jobs/analyze",
    dependencies=[Depends(verify_csrf_token)]
)
async def analyze_job(request: JobDescriptionRequest):

    try:
        result = analyze_job_description(
            request.job_description
        )

        return {
            "message": "Job description analyzed successfully",
            "job": result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

@app.post(
    "/candidates/evaluate",
    dependencies=[Depends(verify_csrf_token)]
)
async def evaluate_candidates(request: JobDescriptionRequest):

    try:
        job = analyze_job_description(
            request.job_description
        )

        result = evaluate_all_candidates(
            upload_dir=UPLOAD_DIR,
            job=job
        )

        return {
            "message": "Candidate evaluation completed",
            "job": job,
            "evaluation": result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )    



class CandidateSearchRequest(BaseModel):
    job_id: str
    
@app.post(
    "/candidates/search",
    dependencies=[Depends(verify_csrf_token)]
)
def search_candidates(request: CandidateSearchRequest):

    results = search_and_rank_candidates(
        job_id=request.job_id
    )

    return results



@app.get(
    "/jobs",
    dependencies=[Depends(get_current_user)]
)
def get_all_jobs():

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience,
                created_at
            FROM jobs
            ORDER BY created_at DESC;
        """

        cursor.execute(sql)
        rows = cursor.fetchall()

        jobs = []

        for row in rows:
            jobs.append({
                "job_id": row[0],
                "title": row[1],
                "description": row[2],
                "required_skills": row[3] or [],
                "preferred_skills": row[4] or [],
                "minimum_experience": (
                    float(row[5]) if row[5] is not None else None
                ),
                "created_at": row[6]
            })

        return {
            "total_jobs": len(jobs),
            "jobs": jobs
        }

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()






@app.get(
    "/dashboard/stats",
    dependencies=[Depends(get_current_user)]
)
def get_dashboard_stats():
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                (SELECT COUNT(*) FROM jobs) AS total_jobs,
                (SELECT COUNT(*) FROM candidates) AS total_candidates,
                (SELECT COUNT(*) FROM candidates) AS total_resumes,
                (
                    SELECT COUNT(*)
                    FROM candidates
                    WHERE uploaded_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
                ) AS recent_uploads;
        """

        cursor.execute(sql)
        row = cursor.fetchone()

        return {
            "total_jobs": row[0],
            "total_candidates": row[1],
            "total_resumes": row[2],
            "recent_uploads": row[3]
        }

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.get(
    "/candidates/{candidate_id}",
    dependencies=[Depends(get_current_user)]
)
def get_candidate(candidate_id: int):

    candidate = get_candidate_by_id(candidate_id)

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found"
        )

    return candidate





@app.post("/jobs",dependencies=[Depends(verify_csrf_token)], status_code=201)
def create_job(request: JobCreateRequest):
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        # Generate a unique Job ID
        job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"

        sql = """
            INSERT INTO jobs (
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience,
                created_at;
        """

        cursor.execute(
            sql,
            (
                job_id,
                request.title,
                request.description,
                request.required_skills,
                request.preferred_skills,
                request.minimum_experience
            )
        )

        row = cursor.fetchone()
        connection.commit()

        return {
            "message": "Job created successfully",
            "job": {
                "job_id": row[0],
                "title": row[1],
                "description": row[2],
                "required_skills": row[3] or [],
                "preferred_skills": row[4] or [],
                "minimum_experience": (
                    float(row[5]) if row[5] is not None else None
                ),
                "created_at": row[6]
            }
        }

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create job"
        )

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


@app.put(
    "/candidates/{candidate_id}/decision",
    dependencies=[Depends(verify_csrf_token)]
)
def update_candidate_review(
    candidate_id: int,
    request: CandidateDecisionRequest
):
    result = update_candidate_decision(
        candidate_id=candidate_id,
        review_status=request.review_status,
        recruiter_notes=request.recruiter_notes
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found"
        )

    return {
        "message": "Candidate decision updated successfully",
        "candidate_id": result[0],
        "review_status": result[1],
        "recruiter_notes": result[2],
        "reviewed_at": result[3]
    }


@app.post(
    "/candidates/{candidate_id}/evaluate",
    dependencies=[Depends(verify_csrf_token)]
)
def evaluate_candidate_api(
    candidate_id: int,
    request: CandidateEvaluationRequest
):
    try:
        result = evaluate_candidate(
            candidate_id=candidate_id,
            job_id=request.job_id
        )

        return result

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Candidate evaluation service is temporarily unavailable."
        )