#!/bin/bash
# Docker Hubにカスタムn8nイメージをプッシュするスクリプト

# Docker Hub のユーザー名を設定（あなたのユーザー名に変更してください）
DOCKER_USERNAME="your-dockerhub-username"
IMAGE_NAME="n8n-with-python"
TAG="latest"

echo "Docker Hubにログイン..."
docker login

echo "イメージをビルド..."
docker build -f Dockerfile.n8n -t ${DOCKER_USERNAME}/${IMAGE_NAME}:${TAG} .

echo "イメージをプッシュ..."
docker push ${DOCKER_USERNAME}/${IMAGE_NAME}:${TAG}

echo "完了！"
echo "docker-compose.yamlで以下のイメージを使用してください:"
echo "  image: ${DOCKER_USERNAME}/${IMAGE_NAME}:${TAG}"