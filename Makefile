test: test-app test-remote test-extensions

test-app:
	cd app && uv run pytest

test-remote:
	cd remote && pnpm test

# test-extensions:

# 	cd extensions/sdk &&

# Démonstration : télécharge la médiathèque libre (environ 750 Mo, une seule fois) dans
# media/demo, puis lance l'application sur cette médiathèque (scan au démarrage).
DEMO_DIR := $(CURDIR)/media/demo

demo-download:
	python3 scripts/demo_library.py --dest "$(DEMO_DIR)"

demo:
	@test -d "$(DEMO_DIR)/Films" || { echo "Médiathèque absente : lancez d'abord make demo-download"; exit 1; }
	cd app && uv run mediacenter --demo "$(DEMO_DIR)"

# Paquet Linux : build/appimage/MediaMix-<version>-x86_64.AppImage
appimage:
	scripts/build-appimage.sh

.PHONY: test test-app test-remote test-extensions demo-download demo appimage
