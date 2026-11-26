PYTHON ?= python
LANG ?= am

.PHONY: setup smoke validate script radio-cut keyframes shots music film film-all costs clean

setup:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pipeline.validate

smoke:
	$(PYTHON) -m pipeline.smoke_test

validate:
	$(PYTHON) -m pipeline.validate

script:
	$(PYTHON) -m pipeline.script

radio-cut:
	$(PYTHON) -m pipeline.validate
	$(PYTHON) -m pipeline.script --langs $(LANG)
	$(PYTHON) -m pipeline.narration --lang $(LANG)
	$(PYTHON) -m pipeline.assemble --lang $(LANG) --radio-cut

keyframes:
	$(PYTHON) -m pipeline.keyframes

shots:
	$(PYTHON) -m pipeline.shots --no-video

music:
	$(PYTHON) -m pipeline.music

film:
	$(PYTHON) -m pipeline.validate
	$(PYTHON) -m pipeline.script --langs $(LANG)
	$(PYTHON) -m pipeline.narration --lang $(LANG)
	$(PYTHON) -m pipeline.keyframes
	$(PYTHON) -m pipeline.shots --no-video
	$(PYTHON) -m pipeline.music
	$(PYTHON) -m pipeline.assemble --lang $(LANG)
	$(PYTHON) -m pipeline.costs

film-all:
	$(PYTHON) -m pipeline.validate
	$(PYTHON) -m pipeline.script
	$(PYTHON) -m pipeline.narration --all
	$(PYTHON) -m pipeline.keyframes
	$(PYTHON) -m pipeline.shots --no-video
	$(PYTHON) -m pipeline.music
	$(PYTHON) -m pipeline.assemble --all
	$(PYTHON) -m pipeline.costs

costs:
	$(PYTHON) -m pipeline.costs

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('outputs/tmp'), pathlib.Path('out')]]"
