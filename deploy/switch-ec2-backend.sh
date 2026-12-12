#!/bin/bash
set -euo pipefail
umask 077

bucket=resume-screening-files-248369845420-ap-south-2
app=resume-screening-backend
backup=resume-screening-backend-pre-s3
image=resume-screening-backend:s3
base_image=248369845420.dkr.ecr.ap-south-2.amazonaws.com/ai-resume-screening-backend:2026-12-12
image_context=${1:?Image patch context required}

if docker inspect "$backup" >/dev/null 2>&1; then
    echo "Backup container already exists. Check current deployment before retrying." >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -f "$work/backend.env"; rm -rf "$work/uploads"; rmdir "$work"' EXIT

docker inspect "$app" --format '{{json .Config.Env}}' |
    python3 -c 'import json,sys; allowed={"DB_HOST","DB_PORT","DB_NAME","DB_USER","DB_PASSWORD","DB_SSLMODE","DB_SSLROOTCERT","GROQ_API_KEY","SESSION_ENCRYPTION_KEY","UPLOAD_TOKEN_SECRET"}; print("\n".join(x for x in json.load(sys.stdin) if x.split("=",1)[0] in allowed))' > "$work/backend.env"
cat >> "$work/backend.env" <<EOF
HR_AUTH_PROVIDER=cognito
RESUME_STORAGE=s3
S3_RESUME_BUCKET=$bucket
AWS_REGION=ap-south-2
COGNITO_USER_POOL_ID=ap-south-2_qWkg8JmdB
COGNITO_CLIENT_ID=k3sjrq7o7t5m73ouutq9j4pif
COGNITO_CLIENT_SECRET_ARN=arn:aws:secretsmanager:ap-south-2:248369845420:secret:cognito-idp!k3sjrq7o7t5m73ouutq9j4pif-ACTn8V
COGNITO_DOMAIN=https://ap-south-2qwkg8jmdb.auth.ap-south-2.amazoncognito.com
COGNITO_CALLBACK_URL=http://localhost:8000/auth/callback
COGNITO_LOGOUT_URL=http://localhost:8000/auth/login
FRONTEND_URL=http://localhost:5173/
CANDIDATE_PORTAL_URL=http://localhost:5174
CSRF_TRUSTED_ORIGINS=http://localhost:5173
SESSION_COOKIE_NAME=resume_session
SESSION_COOKIE_SECURE=false
SESSION_COOKIE_SAMESITE=lax
EOF

docker build --pull=false --build-arg "BASE_IMAGE=$base_image" --tag "$image" "$image_context"
test "$(aws sts get-caller-identity --region ap-south-2 --query Account --output text)" = 248369845420

docker stop "$app"
renamed=false
rollback() {
    echo "Restoring the previous backend container." >&2
    if [ "$renamed" = true ]; then
        docker rm -f "$app" >/dev/null 2>&1 || true
        docker rename "$backup" "$app"
    fi
    docker start "$app" >/dev/null
}
trap rollback ERR

mkdir -p "$work/uploads"
docker cp "$app:/app/backend/uploads/." "$work/uploads/"
if test -d "$work/uploads/applications"; then
    aws s3 cp "$work/uploads/applications/" "s3://$bucket/applications/" --recursive \
        --exclude '*' --include '*.pdf' --include '*.docx' --only-show-errors --region ap-south-2
fi

docker rename "$app" "$backup"
renamed=true
docker run -d --name "$app" --network host --env-file "$work/backend.env" \
    --volumes-from "$backup" "$image" uvicorn backend.main:app --host 127.0.0.1 --port 8000
for i in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then break; fi
    sleep 1
done
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/public/jobs | python3 -c 'import json,sys; print("RDS jobs:",json.load(sys.stdin)["total_jobs"])'
docker exec "$app" python -c 'from backend.services.cognito_auth import get_cognito_client_secret; assert get_cognito_client_secret(); print("Cognito secret access verified")'

trap - ERR
if docker inspect resume-screening-hr-test >/dev/null 2>&1; then
    docker stop resume-screening-hr-test >/dev/null
fi
