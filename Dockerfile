
FROM python:3.9-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000 8501

# Create a startup script
RUN echo '#!/bin/bash

if [ "$1" = "api" ]; then
    echo "Starting API server..."
    python deploy_server.py
elif [ "$1" = "streamlit" ]; then
    echo "Starting Streamlit UI..."
    streamlit run main.py --server.port=8501 --server.address=0.0.0.0
else
    echo "Usage: docker run <image> [api|streamlit]"
fi' > /app/start.sh && \
    sed -i 's/\r$//' /app/start.sh && \
    chmod +x /app/start.sh

CMD ["./start.sh", "streamlit"]