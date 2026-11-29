
import boto3
import json

AWS_PROFILE = "aws-personal"
AWS_REGION = "ap-south-2"

SECRET_ARN = (
    "arn:aws:secretsmanager:ap-south-2:"
    "248369845420:secret:"
    "cognito-idp!k3sjrq7o7t5m73ouutq9j4pif-ACTn8V"
)

# Create an AWS session using the selected profile
session = boto3.Session(
    profile_name=AWS_PROFILE,
    region_name=AWS_REGION
)

# Create Secrets Manager client
secrets_client = session.client("secretsmanager")

# Retrieve the current secret version
response = secrets_client.get_secret_value(
    SecretId=SECRET_ARN,
    VersionStage="AWSCURRENT"
)

# Parse the secret without printing its contents
secret_data = json.loads(response["SecretString"])

print("Secret retrieved successfully!")
print("Secret type:", type(secret_data).__name__)
print("Secret fields:", list(secret_data.keys()))
print("Secret value: [HIDDEN]")
