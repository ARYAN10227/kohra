#!/bin/zsh
# Run Kohra locally on AWS open-source tooling: SAM CLI + DynamoDB Local (Docker).
# Then open http://127.0.0.1:3000
set -e
cd "$(dirname "$0")/.."

export AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local AWS_DEFAULT_REGION=ap-south-1
export SAM_CLI_TELEMETRY=0
# Docker Desktop on macOS may not create /var/run/docker.sock; point SAM at the user socket.
if [ -z "$DOCKER_HOST" ] && [ -S "$HOME/.docker/run/docker.sock" ]; then
  export DOCKER_HOST="unix://$HOME/.docker/run/docker.sock"
fi
DDB=http://127.0.0.1:8000

if ! docker ps --format '{{.Names}}' | grep -q '^kohra-ddb$'; then
  docker rm -f kohra-ddb >/dev/null 2>&1 || true
  docker run -d --name kohra-ddb -p 8000:8000 amazon/dynamodb-local:latest -jar DynamoDBLocal.jar -sharedDb -inMemory >/dev/null
  echo "DynamoDB Local started on $DDB"
  sleep 2
fi

if ! aws dynamodb describe-table --table-name kohra-local --endpoint-url $DDB >/dev/null 2>&1; then
  aws dynamodb create-table --table-name kohra-local --endpoint-url $DDB \
    --attribute-definitions AttributeName=PK,AttributeType=S AttributeName=SK,AttributeType=S \
    --key-schema AttributeName=PK,KeyType=HASH AttributeName=SK,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST >/dev/null
  echo "Created table kohra-local"
fi

exec sam local start-api --template template.local.yaml --port 3000 --warm-containers EAGER
