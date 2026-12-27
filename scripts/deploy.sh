#!/bin/bash
# Despliegue desde la máquina de prácticas
# Opciones: MOCK_AI=0 GEMINI_API_KEY=... / MAX_CONCURRENCY=10 / LAMBDA_TIMEOUT=90 VISIBILITY=120
set -e
cd "$(dirname "$0")/.."
export AWS_DEFAULT_REGION=us-east-1
CODE_BUCKET=alucloud$ID-dafit-code
KEY=lambda-$(date +%s).zip

aws s3 mb s3://$CODE_BUCKET 2>/dev/null || true
aws s3 cp dist/lambda.zip s3://$CODE_BUCKET/$KEY

aws cloudformation deploy --stack-name dafit-batch-stack-$ID --template-file dafit-batch.yaml \
  --no-fail-on-empty-changeset --parameter-overrides \
  Id=$ID CodeBucket=$CODE_BUCKET CodeKey=$KEY \
  MockAi=${MOCK_AI:-1} GeminiApiKey=${GEMINI_API_KEY:-} \
  MaxConcurrency=${MAX_CONCURRENCY:-2} \
  LambdaTimeout=${LAMBDA_TIMEOUT:-300} QueueVisibilityTimeout=${VISIBILITY:-1800}

aws cloudformation describe-stacks --stack-name dafit-batch-stack-$ID \
  --query 'Stacks[0].Outputs' --output table
