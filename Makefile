.PHONY: validate test check build dry-run-apollo doctor

validate:
	PYTHONPATH=src python -m tracecrumb_acquisition --root . validate

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

check: validate test
	python -m compileall -q src tests

build:
	python -m pip wheel --no-deps . -w dist

doctor:
	PYTHONPATH=src python -m tracecrumb_acquisition --root . doctor

dry-run-apollo:
	PYTHONPATH=src python -m tracecrumb_acquisition --root . apollo run --all --dry-run
