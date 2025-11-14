setup:
	pip install -r requirements.txt
	playwright install chromium --with-deps

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8555

ngrok:
	@echo "Set NGROK_AUTH_TOKEN in .env or export"
	uvicorn app.main:app --host 0.0.0.0 --port 8555

test:
	curl -X POST http://localhost:8555/v1/chat/completions \
	  -H "Content-Type: application/json" \
	  -d '{"messages":[{"role":"user","content":"Hello"}]}'

docker:
	docker compose up -d --build
