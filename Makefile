.PHONY: install test run docker-build docker-run clean

install:
	python -m pip install --upgrade pip==24.3.1
	pip install -e ".[dev]"

test:
	PYTHONPATH=src pytest -v

run:
	PYTHONPATH=src pytest -q && PYTHONPATH=src python -m src.main --calls 100000 --concurrency 256

docker-build:
	docker build -t yubi-voice-safety:latest .

docker-run: docker-build
	docker run --rm yubi-voice-safety:latest

clean:
	rm -rf build dist *.egg-info .pytest_cache .hypothesis __pycache__ artifacts