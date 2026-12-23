FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY flows ./flows
COPY main.py ./main.py
COPY data ./data

RUN addgroup --system flows && adduser --system --ingroup flows flows
USER flows

ENTRYPOINT ["python", "main.py"]
CMD ["--input", "data/sample_fleet.json"]
