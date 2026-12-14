COMPOSE = docker compose --env-file config/pinned-images.env --env-file .env.example
ifeq ($(OS),Windows_NT)
PYTHON ?= py -3
else
PYTHON ?= python3
endif

.PHONY: demo verify test check

demo:
	@$(PYTHON) scripts/run_demo.py

verify: demo

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

check:
	$(COMPOSE) config --quiet
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v
