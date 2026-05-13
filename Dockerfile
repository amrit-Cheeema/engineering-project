FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r req.txt
CMD ["python", "main.py"]