FROM python:3.12-slim
WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt
COPY server server
COPY content content
COPY web/dist web/dist
COPY Scam_Dojo.html Scam_Dojo.html
ENV SCAM_DOJO_HTML=/app/Scam_Dojo.html
ENV SCAM_DOJO_WEB_DIST=/app/web/dist
EXPOSE 8000
CMD ["uvicorn", "app:app", "--app-dir", "server", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
