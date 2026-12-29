.PHONY: list controller-test

# Plain "make" runs "make list".
.DEFAULT_GOAL := list

PYTHON ?= python

# List every target (the default target).
list:
	@echo "Usage: make <target>"
	@echo ""
	@echo "  make list               Show this list (default target)"
	@echo "  make controller-test    Show live Xbox controller input in a window (no ESP32 needed)"

controller-test:
	$(PYTHON) pc/visualizer.py
