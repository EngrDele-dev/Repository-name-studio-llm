FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt && \
    playwright install chromium --with-deps && \
    playwright install-deps
EXPOSE 8555
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8555"]
