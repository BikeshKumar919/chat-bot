# AI Resume Screening System
## 1. Start with the architecture

The project has two React portals. Candidates browse jobs and upload resumes. Recruiters sign in, create jobs, upload resumes in bulk, find relevant applications, inspect AI evidence, and record decisions.

| Component | What it does | Where it runs |
|---|---|---|
| HR Portal and Candidate Portal | React user interfaces | Nginx Docker container on EC2, at / and /candidate/ |
| Nginx | Serves files, terminates HTTPS, forwards allowed API routes | Public EC2 port 443. Port 80 redirects to HTTPS and supports certificate validation. |
| FastAPI | Sessions, business logic, storage, parsing, search, evaluation | Docker on EC2, loopback port 8000 |
| PostgreSQL and pgvector | Jobs, people, applications, sessions, resume chunks, and embeddings | Private RDS |
| S3 | Original PDF and DOCX files | Private bucket in ap-south-2 |
| Cognito and Secrets Manager | Recruiter identity and app client secret | Personal AWS account |
| ECR | Base backend Docker image | Personal AWS account |
| Groq GPT-OSS 20B | Structured extraction and evidence evaluation | Hosted model API |
| MiniLM-L6-v2 | Text embeddings | Local CPU inference in the FastAPI container |

~~~mermaid
flowchart TB
    B["Candidate and recruiter browsers"] --> N["Nginx on EC2"]
    N -->|"API requests"| F["FastAPI on EC2"]
    B -->|"Presigned file transfer"| S["Private S3"]
    F --> S
    F --> D["RDS and pgvector"]
    F --> C["Cognito and Secrets Manager"]
    F --> G["Groq API"]
~~~

The app first ran locally. We also tried S3 website hosting for the React builds and prepared CloudFront, but CloudFront distribution creation was blocked by AWS account verification. S3 website hosting served the React files but had no route to the private API. The final deployment runs both frontends on EC2. The old S3 website has been disabled and its build files removed. S3 still holds resumes.

## 2. Read the source in this order

| Learn about | Start here |
|---|---|
| HR sign-in screen and pages | [HR App](../frontend/src/App.jsx), [auth service](../frontend/src/services/authService.js) |
| Candidate application form | [JobApplyPage](../candidate-portal/src/pages/JobApplyPage.jsx), [publicApi](../candidate-portal/src/services/publicApi.js) |
| API routes | [FastAPI main](../backend/main.py), [candidate router](../backend/routers/public.py) |
| Identity and sessions | [auth router](../backend/routers/auth.py), [Cognito service](../backend/services/cognito_auth.py), [auth dependencies](../backend/dependencies/auth.py) |
| Database and migration | [repository](../backend/repositories/resume_repository.py), [migration](../migrations/001_replace_legacy_resume_schema.sql) |
| Storage and tickets | [storage service](../backend/services/storage_service.py), [upload token service](../backend/services/upload_token.py) |
| AI and search | [resume processor](../backend/services/resume_processor.py), [candidate search](../backend/services/candidate_search.py), [evaluator](../backend/services/candidate_evaluator.py) |
| Local and cloud builds | [local setup](../LOCAL_DEVELOPMENT.md), [backend Dockerfile](../Dockerfile), [Nginx HTTPS configuration](../deploy/frontend-nginx-https.conf) |

## 3. Understand the database

~~~mermaid
erDiagram
    CANDIDATES ||--o{ APPLICATIONS : submits
    JOBS ||--o{ APPLICATIONS : receives
    APPLICATIONS ||--o{ RESUME_CHUNKS : contains
~~~

- **Jobs** store the description, required skills, preferred skills, and minimum experience.
- **Candidates** store identity. A generated unique normalized email uses the lowercased, trimmed email. This lets one person apply to several jobs.
- **Applications** join the candidate and job. A unique candidate/job pair permits one application for each person and job. The application holds the resume filename and storage key, extracted information, processing status, review status, and recruiter notes.
- **Resume chunks** hold indexed text fragments and vector(384) embeddings. Each chunk references an application ID.
- **Auth login transactions and sessions** keep recruiter authentication data separate from candidate applications.

Processing and review are independent. Processing includes PENDING_UPLOAD, PROCESSING, COMPLETED, and FAILED. Review starts at PENDING and may become SHORTLISTED, REJECTED, or ON_HOLD. A completed upload can still await review.

The legacy schema put resume and job information in candidates, and stored candidate and job IDs on each chunk. The RDS migration archived the legacy test tables in resume_legacy and created the current tables in public. It preserved jobs and HR authentication tables. Use these psql commands to inspect the schema:

~~~text
\dn
\dt public.*
\d public.applications
\d public.resume_chunks
\dx
~~~

## 4. Follow a request to the backend

1. Nginx serves the HTML, JavaScript, and CSS. The React code then runs in the browser.
2. The production bundle uses VITE_API_BASE_URL=/api, so the browser calls the same HTTPS host for API requests.
3. Nginx allows only the configured method and path combinations. It strips the /api prefix and proxies to FastAPI on 127.0.0.1:8000.
4. FastAPI authenticates recruiter operations and handles public operations separately. For a public jobs request it reads RDS and returns JSON through Nginx.
5. Nginx also supports React deep links by returning the correct index.html for each portal. Candidate assets use /candidate/assets/ because that bundle is built with a /candidate/ base path.

A successful HTTPS page load confirms Nginx is serving assets. A successful GET /api/public/jobs additionally checks FastAPI and its RDS read path. FastAPI's /health is available on EC2 loopback for service checks.

## 5. Candidate upload and confirmation

~~~mermaid
sequenceDiagram
    participant B as Candidate browser
    participant A as FastAPI
    participant S as Private S3
    participant D as PostgreSQL
    B->>A: Submit contact details and job
    A->>D: Find or create candidate and create application
    A-->>B: Application ID and app upload token
    B->>A: Request upload URL with file metadata
    A-->>B: Presigned PUT URL, key, and ticket
    B->>S: PUT resume bytes
    S-->>B: Upload result
    B->>A: Confirm upload with key and tokens
    A->>S: Verify existence and size, then read bytes
    A->>D: Persist results and vector chunks
    A-->>B: Confirm processing completed
~~~

1. **Create.** POST /public/applications accepts name, email, optional phone, and job ID. FastAPI finds or creates the candidate, then inserts an application in PENDING_UPLOAD. A repeated email and job returns a duplicate conflict.
2. **Prepare.** POST /public/applications/{id}/upload-url validates the app token, application state, filename, and MIME type. The allowed files are PDF and DOCX. FastAPI creates an object key, such as applications/JOB-101/42/example-generated-id.pdf, and signs a PUT URL for that key and content type.
3. **Upload.** The browser sends the raw file to S3 using the presigned URL. It sends an OPTIONS preflight because the S3 hostname differs from the app origin. The bucket CORS rule allows the portal origin, PUT, and Content-Type. The backend explicitly signs the regional S3 hostname in ap-south-2 with SigV4. This addressed a browser upload failure with the global endpoint.
4. **Confirm.** The browser calls POST /public/applications/{id}/confirm-upload after S3 accepts the file. FastAPI verifies the app token, upload ticket, key, and filename. It checks size and existence, claims the application for processing, and stores the key and filename. S3 does not call FastAPI when the upload succeeds in this implementation.
5. **Process.** FastAPI reads the object, parses the resume, calls the model, creates chunks and embeddings, and saves the results. The browser receives the processing result. If the browser closes after PUT but before confirmation, S3 can contain an object while the application remains pending. The current portal holds its retry token in memory while the form stays open.

| Value | What it means |
|---|---|
| Application upload token | FastAPI signs it with UPLOAD_TOKEN_SECRET. It authorizes upload operations for one application. The default lifetime is 15 minutes. |
| Upload ticket | FastAPI signs it with the same app secret. It binds the file metadata and key to that application. The default lifetime is five minutes. |
| Object key | The unique path within the bucket. FastAPI saves it in the application's s3_key field, rather than saving a temporary URL. |
| Presigned PUT URL | A five-minute upload URL signed by the AWS SDK with EC2 role credentials. It carries permission for a particular operation on a particular bucket and key. |

The server verifies a 5 MB limit. For direct S3 PUT, the browser checks size first and the server verifies size after upload. The current presigned URL does not itself enforce that limit before S3 accepts bytes.

**Local mode** issues a ticket-protected FastAPI upload URL and saves files under backend/uploads/applications/<job>/<application>/<generated-file>. A key can exist in the s3_key column even when the file was stored locally.

**Recruiter bulk upload** sends a multipart batch to the authenticated POST /resumes/upload endpoint. FastAPI handles the file transfer to storage in this path. It extracts the candidate email from each resume and validates duplicate applications independently. Different filenames can resolve to the same person. One duplicate does not cause the other files in the batch to fail.

[S3 CORS reference](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cors.html) · [Boto3 presigned URLs](https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html)


## 6. What the AI does during upload

1. **Parse bytes into text.** PyMuPDF extracts text from PDFs. python-docx reads paragraphs and table cells from Word files. Scanned PDFs without a text layer can fail. The current parser does not provide OCR.
2. **Extract structured information.** The project sends resume text to **openai/gpt-oss-20b hosted on Groq**. LangChain's ChatOpenAI client calls Groq's OpenAI-compatible endpoint. The model is prompted to extract supported fields and use null for missing facts. The Pydantic ResumeInformation schema is passed to LangChain with method="function_calling". The shared client uses temperature 0 and max_tokens 4096. The model is authored by OpenAI and inference requests go to Groq.
3. **Split the text.** LangChain RecursiveCharacterTextSplitter targets **1,000 characters with 150 characters of overlap**, preferring paragraph or line boundaries where possible. These are characters, while the embedding model's limit is in tokens. Check token lengths when tuning the splitter because dense text can be truncated.
4. **Create embeddings.** Sentence Transformers runs **sentence-transformers/all-MiniLM-L6-v2** on the backend CPU. Each text chunk becomes a normalized 384-dimensional vector. The system stores the vector together with the original text and chunk position.
5. **Save and update the state.** FastAPI saves the application fields and chunks in PostgreSQL and marks the application COMPLETED. Processing errors can mark it FAILED. Upload success only proves S3 accepted the bytes. COMPLETED means the processing and persistence steps finished.

The bulk workflow can reuse its extraction results when processing the chunks, avoiding a second extraction call. The public workflow uses contact details submitted in the form for the candidate identity. Resume extraction supplies the job-specific application fields.

[Groq GPT-OSS 20B model](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

## 7. How Find Candidates ranks applications

1. FastAPI loads the selected job's description, skills, and minimum experience from PostgreSQL.
2. MiniLM embeds the job description in the same vector space used for resume chunks.
3. pgvector compares that query vector with chunks for the selected job. The cosine-distance operator is <=>. The app calculates similarity as 1 minus distance and skips undefined distances.
4. Python groups the matching chunks by application and uses the strongest similarity. The response includes the three strongest excerpts for each result.
5. Python scores the candidate's qualifications and combines them with semantic similarity.

~~~text
Qualification = 0.50 × required skills score
              + 0.15 × preferred skills score
              + 0.35 × experience score

Final score   = 0.30 × semantic score
              + 0.70 × qualification score
~~~

For example, if semantic similarity is 80 out of 100, required skills score is 100, preferred skills score is 50, and experience score is 75, qualification is 83.75. The final score rounds to 82.62 in Python. If candidate experience is missing, the qualification and final score are unavailable. Results without a final score are placed after scored results.

**Find Candidates makes no Groq generation call.** The first search after a restart can be slow because MiniLM loads on first use. Current search retrieves matching chunks before ranking, so changing the frontend Top 5 display setting does not reduce that work. Profile the embedding, SQL query, and ranking separately before adding query limits or an approximate index.

[pgvector operators and indexing](https://github.com/pgvector/pgvector)

## 8. What Evaluate does differently

**Evaluate** selects one application. FastAPI loads the job requirements, candidate summary, and relevant chunks for that application. It sends that context to GPT-OSS 20B on Groq and asks for a structured review with evidence, strengths, gaps, and limitations.

The backend checks a claim marked SUPPORTED against the cited chunk. If the quote is absent or the chunk cannot be found, it removes the citation, marks the claim UNCLEAR, and adds a warning. A valid quote proves the phrase occurs in the text. A recruiter still needs to judge whether that phrase supports the interpretation. The app is decision support. The recruiter makes and records the decision.

## 9. Recruiter login, session, and download

### Sign-in flow

1. The HR frontend calls GET /api/auth/me. A valid session opens the dashboard. A signed-out visitor sees the sign-in page.
2. The browser opens /api/auth/login. FastAPI creates an expiring login transaction with state, nonce, and a PKCE verifier and challenge. The browser is redirected to Cognito.
3. Cognito authenticates the user and redirects them to the registered /api/auth/callback URL with an authorization code and state. Nginx proxies the callback to FastAPI.
4. FastAPI consumes the matching transaction, obtains the Cognito app client secret from Secrets Manager, and exchanges the code and PKCE verifier for tokens. It verifies the ID token signature and claims, including the nonce.
5. FastAPI encrypts the token data, saves a session in RDS, and sends an opaque session ID in an HttpOnly cookie. The deployed cookie uses Secure and SameSite=Lax. The database stores the session ID hash. The browser is redirected to the HR portal.
6. Browser requests carry the cookie. FastAPI checks the session, and state-changing HR requests additionally require a trusted Origin and CSRF token. Logout clears the session and cookie and uses Cognito's configured logout URL.

Cognito tokens are held server-side. React checks the application session through the backend and does not store those tokens in browser storage.

[Cognito app clients and callback URLs](https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-settings-client-apps.html)

### Download flow

1. HR opens **Jobs → View applications → Download resume**.
2. FastAPI verifies the recruiter session and reads the filename and s3_key from the application row.
3. It creates a new **presigned GET URL** for the same bucket and key. The browser downloads from S3. In local storage mode, FastAPI serves the file through its authenticated endpoint.
4. A plain S3 object link normally returns 403 because the bucket is private. Opening a presigned PUT link in the address bar does not download anything because the address bar sends GET.

## 10. Reproduce the deployment in order

| Step | What to do | What it verifies |
|---|---|---|
| 1. Run locally | Follow [LOCAL_DEVELOPMENT.md](../LOCAL_DEVELOPMENT.md) using PostgreSQL with pgvector, local login, and local uploads. | Both portals and the processing flow work before adding AWS. |
| 2. Build the backend image | Build the root Dockerfile for linux/amd64, which matches this EC2 instance. It installs CPU PyTorch and runtime dependencies and uses a non-root user. | Image architecture matches the target. Secrets and resumes are excluded from the build context. |
| 3. Push to ECR | Check the account with aws sts get-caller-identity --profile aws-personal. Log in to the personal registry with aws ecr get-login-password, then tag and push. | The image exists in ECR and you can record its digest. |
| 4. Pull on EC2 | Use the EC2 instance role for ECR. Check Docker, memory, and free disk before starting the containers. | Pull works with a role rather than a developer access key. |
| 5. Verify RDS | Connect from EC2 with psql, inspect the schema, and apply the legacy migration only when its preconditions match. | Applications and application-based chunks exist, and vector is installed. |
| 6. Start FastAPI | Pass a protected environment file using Docker's --env-file. Bind the backend to EC2 loopback. | /health works locally and /public/jobs returns jobs from RDS. |
| 7. Configure S3 | Use a private bucket, scoped EC2 object permissions, regional signing, and browser CORS for the exact app origin. | Browser OPTIONS and PUT work for the intended origin and plain object links remain private. |
| 8. Configure Cognito | Register the exact callback and logout URLs for the app client. Make the app client secret readable by the EC2 role through Secrets Manager. | FastAPI can start the login redirect and validate the callback. |
| 9. Build and serve the portals | Build HR for root and Candidate Portal with base /candidate/. Both builds use /api. Load the outputs into the Nginx frontend image. | Assets and deep links load, and Nginx forwards API calls privately. |
| 10. Enable HTTPS | Install an IP certificate on Nginx, configure HTTP-to-HTTPS redirects and ACME validation, and allow inbound Nginx traffic. | The browser trusts the certificate, the app uses secure cookies, and recruiter requests without a session return 401. |
| 11. Test the real workflow | Submit a synthetic application, confirm processing, search, evaluate, update a review status, and download the resume. | All subsystems work together. |

The base deployed ECR tag was ai-resume-screening-backend:2026-12-12. The running backend received follow-up EC2 image layers for Cognito configuration and regional S3 signing. Rebuild from the current source and publish a **new immutable tag and digest** for a repeatable release. Pulling the original dated tag alone does not reproduce the follow-up fixes.

### Runtime settings to understand

| Setting | Why it exists |
|---|---|
| DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD | PostgreSQL connection. RDS uses port 5432 and database resume_screening. Local Docker exposed PostgreSQL on host port 5433. |
| DB_SSLMODE and DB_SSLROOTCERT | TLS connection settings. Use verified-server mode with the RDS CA for production. |
| HR_AUTH_PROVIDER | Use local for loopback development or cognito for the deployed app. |
| COGNITO_USER_POOL_ID, COGNITO_CLIENT_ID, COGNITO_DOMAIN | Select the user pool, app client, and hosted sign-in domain. |
| COGNITO_CLIENT_SECRET_ARN | Pointer to the app client secret. Backend retrieves the secret with the EC2 role. |
| COGNITO_CALLBACK_URL, COGNITO_LOGOUT_URL, FRONTEND_URL | Control redirects. Callback and logout addresses must match the Cognito app client settings. |
| SESSION_ENCRYPTION_KEY, UPLOAD_TOKEN_SECRET | Separate secrets for encrypted session data and signed upload tokens. |
| SESSION_COOKIE_SECURE, SESSION_COOKIE_SAMESITE, CSRF_TRUSTED_ORIGINS | Control session and request protections. |
| RESUME_STORAGE, S3_RESUME_BUCKET, AWS_REGION | Configure local or S3 storage and the region. |
| GROQ_API_KEY | Runtime credential for LLM calls. |
| VITE_API_BASE_URL | Frontend **build-time** setting. Rebuilding is required if the API base changes. |

The EC2 service uses a Let's Encrypt public-IP certificate. Port 80 serves the ACME challenge and redirects site traffic to HTTPS. A renewal dry run succeeded and a systemd timer was enabled. EC2 public IPs can change after a stop/start. If yours changes, update the certificate, Nginx host, Cognito URLs, frontend origin, and S3 upload CORS. RDS can restart automatically after seven consecutive stopped days, and retained resources such as storage may still incur charges. Stopping or deleting resources is a separate operational choice.

[Let’s Encrypt IP certificates](https://letsencrypt.org/2026/03/11/shorter-certs-certbot/) · [EC2 instance lifecycle](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html) · [Stopping RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html)


## 11. Production model selection

Start with the current model pair as a measured baseline. Choose a model separately for each workload. Candidate search does not need to become an LLM call.

| Workload | Current model | What to evaluate for production |
|---|---|---|
| Structured resume extraction | Groq openai/gpt-oss-20b | Keep 20B if it meets extraction quality, latency, and cost targets on your documents. Measure correct fields, unsupported fields, and how often valid unknowns are returned as null. |
| Recruiter evidence evaluation | Groq openai/gpt-oss-20b | Compare with Groq openai/gpt-oss-120b on the same retrieved chunks. Use the larger model only if it improves verified evidence or handles difficult cases enough to justify latency and cost. |
| Local English semantic retrieval | sentence-transformers/all-MiniLM-L6-v2, 384 dimensions | Keep MiniLM if recall and CPU latency meet your requirements. Compare BAAI/bge-small-en-v1.5 as a local 384-dimensional alternative with model-appropriate preprocessing. |
| Managed semantic retrieval | No managed embedding API | Evaluate text-embedding-3-small if approved text may be sent to a managed provider. Its default output is 1,536 dimensions. The API supports reduced dimensions, which still means re-embedding the corpus. |
| Scanned resumes | No OCR model | Evaluate an OCR stage for scanned PDFs before the text extraction pipeline. Validate reading order and field accuracy for multi-column layouts. |

Groq documents strict JSON-schema output for GPT-OSS 20B and 120B. The current project uses LangChain function calling. Moving to native strict output is an integration change to test. Schema compliance confirms output structure. Field correctness and evidence quality still require evaluation.

[Groq structured outputs](https://console.groq.com/docs/structured-outputs) · [GPT-OSS 120B on Groq](https://console.groq.com/docs/model/openai/gpt-oss-120b) · [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) · [OpenAI embedding guide](https://developers.openai.com/api/docs/guides/embeddings)

### A practical benchmark

1. Build a representative test set with synthetic or appropriately anonymized resumes. Include two-column DOCX, scan-only PDFs, short documents, missing experience, technical vocabulary, and the languages the app must serve.
2. Label expected extraction fields, relevant applications for each job, and quotes that support evaluated claims.
3. Compare models on extraction precision and recall, schema success, retrieval recall@K, unsupported evidence rate, p95 latency, peak memory, and cost per document. Report results for search, upload, and evaluation separately.
4. Check failure examples with recruiters. Keep reviews and decisions with humans. Model output should support a decision rather than automatically select or reject a candidate.
5. Pin the deployed model identifier and revision where available. Record the embedding model version with its dataset so that you can roll back.

### Why an embedding change requires a data migration

Two models can output 384 dimensions and still use different vector spaces. Query and document vectors need the same embedding model and compatible preprocessing. To change models, create a new versioned dataset, re-embed existing chunks, run the same retrieval tests, and switch queries after verifying the results. If the dimension changes, update the vector schema and validation alongside the migration. A generative model change alters extraction and evaluation output but does not invalidate embeddings when the embedding model and chunk text are unchanged.

### What to strengthen before real production

- **Access.** Use a dedicated database role with only application permissions, validate the RDS certificate, and explicitly restrict HR access to the intended recruiter population. Rotate any credentials shared during demo setup.
- **Privacy.** Approve the data sent to a model provider, minimize identifiers in prompts, document retention, and apply deletion policies to S3 and PostgreSQL together. Avoid logging presigned URLs, full resumes, and session tokens.
- **Public submissions.** Set rate limits, scan untrusted files, and handle abandoned application uploads. Consider a storage design that enforces upload size before writing an object where appropriate.
- **Processing reliability.** The demo processes confirmation synchronously. At higher load, queue the expensive parsing and model work, make jobs retryable, and track failures without creating duplicate chunks.
- **Performance.** Measure model warm-up, concurrent processing, network time, RDS queries, and memory. Consider bounded retrieval or pgvector indexes when measurements justify them.
- **Releases.** Publish reproducible backend and frontend images with immutable tags. Test migrations and backups, set up monitoring, and test that restores and rollback procedures work.

## 12. Troubleshoot from what you see

| Symptom | Start here |
|---|---|
| HR shows sign-in unavailable | Inspect /api/auth/me and check that Nginx can reach FastAPI. Confirm the frontend was built with /api. |
| Cognito rejects the callback | Compare the exact scheme, host, port, and path with the allowed app client callback. Check the logout URL separately. |
| Browser reports S3 CORS during upload | Check preflight, region hostname, origin, method, Content-Type, and URL expiration. A failed or redirected S3 response can also look like CORS in the browser. |
| Plain S3 object link returns 403 | Use the recruiter Download resume action to get a presigned GET URL. |
| Second file in a bulk batch fails as a duplicate | Compare the email extracted from the files and the selected job. Different filenames do not change candidate identity. |
| No search candidates | Check the selected job's application rows, processing status, resume chunks, and vector data. Archived legacy data is outside the active schema. |
| Search is slow | Measure first-request MiniLM loading, embedding latency, SQL retrieval, and Python ranking. Top 5 is a frontend display limit today. |
| Search returns 500 and DevTools says CORS | Look for the final backend exception. A non-finite number formerly broke JSON serialization. The current response normalizes NaN and infinity to null. |
| psql reports database resume_user missing | Specify -d resume_screening. With no database argument, psql commonly defaults to the username. |
| Portal stopped opening after an EC2 restart | Check EC2 state and public IP, Nginx, certificate validity, and redirects or CORS settings bound to the old address. |

## 13. Walk through it yourself

1. Open the [HR Portal](https://98.130.124.146/) and [Candidate Portal](https://98.130.124.146/candidate/) while the demo is online.
2. Browse jobs with DevTools open. Find GET /api/public/jobs and trace it to Nginx, FastAPI, and RDS.
3. Submit a synthetic resume with an unused test email. Follow create, upload-url, PUT to S3, and confirm-upload. Inspect the object key and the application's processing status. Keep temporary URLs and tokens private.
4. Sign in as HR. Identify the Cognito redirect, callback, and session cookie without copying any credential values.
5. Search the selected job. Compare the matched chunks and the final score. Run Evaluate separately and check one evidence quote.
6. Download the original resume. Explain why the recruiter receives a GET URL and the candidate used a PUT URL.
7. Update the review status. If the candidate applied for another job, confirm the second application still has its own status.

Useful read-only checks on EC2:

~~~bash
sudo docker ps
sudo docker logs --tail 80 resume-screening-backend
sudo docker logs --tail 80 resume-screening-frontend-https
systemctl status resume-screening-cert-renew.timer
~~~

To see the happy path broken into smaller checks, first verify the HTTPS page. Then check the public jobs route. Finally submit a synthetic resume and observe COMPLETED. These checks progressively exercise Nginx, FastAPI, RDS, S3, parsing, Groq, MiniLM, and persistence.

