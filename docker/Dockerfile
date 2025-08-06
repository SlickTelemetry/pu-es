FROM python:3.13.5-slim

WORKDIR /app
COPY . .

RUN pip install -r requirements.txt
RUN apt-get update && apt-get install -y curl

CMD ["python", "-m", "app.gui"]
