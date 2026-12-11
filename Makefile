# telegram-lead-alert-bot — common tasks. Requires Python 3.10+ (stdlib only).
PYTHON ?= python3

.PHONY: help demo test build install clean

help:
	@echo "make demo     Run the fictional-data demo (no install, no token)"
	@echo "make test     Run the unittest suite"
	@echo "make build    Build executable dist/telegram-lead-alert-bot.pyz"
	@echo "make install  pip install -e . (console script: telegram-lead-alert-bot)"
	@echo "make clean    Remove dist/, build/, caches"

demo:
	./telegram-lead-alert-bot demo

test:
	$(PYTHON) -m unittest discover -s tests -t . -v

build:
	$(PYTHON) scripts/build_zipapp.py

install:
	$(PYTHON) -m pip install -e .

clean:
	rm -rf dist build *.egg-info src/*.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
