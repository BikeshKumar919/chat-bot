-- Run in psql against resume_screening as the owner of the existing tables.
-- Preserve the old test tables and IDs in resume_legacy.
\set ON_ERROR_STOP on

BEGIN;
SET LOCAL lock_timeout = '5s';

DO $$
BEGIN
    IF current_database() <> 'resume_screening' THEN
        RAISE EXCEPTION 'Expected database resume_screening';
    END IF;
    IF to_regclass('public.applications') IS NOT NULL
        OR NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'candidates'
                AND column_name = 'job_id'
        )
        OR NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'resume_chunks'
                AND column_name = 'candidate_id'
        ) THEN
        RAISE EXCEPTION 'Expected the legacy candidate and chunk schema';
    END IF;
END
$$;

CREATE SCHEMA resume_legacy;
ALTER TABLE public.resume_chunks SET SCHEMA resume_legacy;
ALTER TABLE public.candidates SET SCHEMA resume_legacy;

CREATE TABLE public.candidates (
    candidate_id bigserial PRIMARY KEY,
    candidate_name varchar(255) NOT NULL,
    email varchar(255) NOT NULL,
    normalized_email varchar(255) GENERATED ALWAYS AS (lower(trim(email))) STORED UNIQUE,
    phone varchar(50),
    created_at timestamp DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE public.applications (
    application_id bigserial PRIMARY KEY,
    candidate_id bigint NOT NULL REFERENCES public.candidates(candidate_id),
    job_id varchar(50) NOT NULL REFERENCES public.jobs(job_id),
    resume_filename varchar(255),
    s3_key text,
    extracted_experience numeric(4,1),
    extracted_skills text[],
    education jsonb,
    projects jsonb,
    processing_status varchar(30) NOT NULL DEFAULT 'PENDING_UPLOAD'
        CHECK (processing_status IN ('PENDING_UPLOAD', 'UPLOADED', 'PROCESSING', 'COMPLETED', 'FAILED')),
    review_status varchar(20) NOT NULL DEFAULT 'PENDING'
        CHECK (review_status IN ('PENDING', 'SHORTLISTED', 'REJECTED', 'ON_HOLD')),
    recruiter_notes text,
    applied_at timestamp DEFAULT CURRENT_TIMESTAMP,
    uploaded_at timestamp,
    reviewed_at timestamp,
    UNIQUE (candidate_id, job_id)
);

CREATE TABLE public.resume_chunks (
    chunk_id bigserial PRIMARY KEY,
    application_id bigint NOT NULL REFERENCES public.applications(application_id) ON DELETE CASCADE,
    chunk_index integer NOT NULL,
    chunk_text text NOT NULL,
    embedding public.vector(384) NOT NULL,
    created_at timestamp DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (application_id, chunk_index)
);

CREATE INDEX applications_job_id_idx ON public.applications(job_id);
CREATE INDEX applications_processing_status_idx ON public.applications(processing_status);
CREATE INDEX applications_review_status_idx ON public.applications(review_status);

COMMIT;

SELECT
    (SELECT count(*) FROM public.jobs) AS jobs,
    (SELECT count(*) FROM public.applications) AS applications,
    (SELECT count(*) FROM resume_legacy.candidates) AS archived_candidate_rows,
    (SELECT count(*) FROM resume_legacy.resume_chunks) AS archived_chunk_rows;
