# Kostenloser GPU-Render mit Kaggle

## Ziel

Render PR #6 auf einer kostenlosen, vom Nutzer gestarteten NVIDIA-GPU-Notebook-Sitzung. Es werden keine API-Schlüssel oder kostenpflichtigen Dienste benötigt. Das Notebook liegt unter [notebooks/street_star_kaggle_gpu.ipynb](../notebooks/street_star_kaggle_gpu.ipynb).

## Warum Kaggle zuerst

- Kaggle dokumentiert kostenlose GPU-Beschleuniger in Notebooks, eine mögliche Warteschlange bei hoher Nachfrage und Sitzungen bis zu 12 Stunden. GPU-Verfügbarkeit und Quoten sind kontobezogen und nicht garantiert: [Kaggle Notebook Docs](https://www.kaggle.com/docs/notebooks), [Kaggle GPU tips](https://www.kaggle.com/page/GPU-tips-and-tricks).
- Blender 4.5.17 ist eine aktive LTS-Version; offizielle Downloads: [Blender 4.5 LTS](https://www.blender.org/download/lts/), [Linux x64 Archiv](https://download.blender.org/release/Blender4.5/blender-4.5.17-linux-x64.tar.xz).
- Google Colab Free ist keine bevorzugte Ausweichlösung: Google garantiert keine GPU-Zuteilung und weist darauf hin, dass rechenintensive Content-Generation-Sitzungen vorzeitig beendet werden können: [Colab FAQ](https://research.google.com/colaboratory/intl/en-GB/faq.html).

## Ausführung

1. In Kaggle **Create → New Notebook → File → Import Notebook → Load from URL** wählen und die [Raw-IPYNB-URL](https://raw.githubusercontent.com/hajikamiran30-web/street-star/feature/fluid-character-animation/notebooks/street_star_kaggle_gpu.ipynb) einfügen. Kaggle dokumentiert den URL-Import in seiner Community-Antwort: https://www.kaggle.com/product-feedback/188453. Danach **Internet** aktivieren und unter **Settings → Accelerator** GPU wählen.
2. Setup-Zelle installiert FFmpeg, espeak-ng, Projektabhängigkeiten und Blender 4.5.17. Das Repo wird öffentlich und ohne Token vom Branch `feature/fluid-character-animation` geklont.
3. Vorschauzelle rendert Szene 1 in 540×960 / 8 Samples und prüft MP4-Metadaten sowie 30 fps.
4. Erst nach echter Sichtprüfung setzt der Nutzer `RUN_PRODUCTION = True` und startet den Vollrender.
5. Produktionsprofil bleibt 900×1600 / 48 Eevee Samples, 30 fps; Master 1080×1920, H.264 CRF16 / slow. Dry-run bleibt aktiv, Publishing bleibt deaktiviert.
6. Technischer QA-Report und Kontaktbogen werden erzeugt. `visual_review_status` bleibt pending, bis die tatsächlichen Bilder angesehen wurden.

## Grenzen

- Kaggle-Quota, GPU-Typ, Warteschlange und Sitzungsende sind nicht kontrollierbar. Der vollständige Render wird nicht automatisch gestartet.
- Das Notebook benötigt Internetzugriff zum Klonen des öffentlichen Repos und Laden von Blender/Modellen.
- Kein GitHub-Token, Kaggle-API-Token oder sonstiges Geheimnis wird im Notebook gespeichert.
- Kein Merge, Deployment, Publishing oder bezahlter Dienst wird ausgelöst.
- Die GPU wird vorab erkannt, aber die tatsächliche Eevee-GPU-Nutzung muss anhand der Preview-Logs und der GPU-Auslastung im konkreten Kaggle-Lauf verifiziert werden. Bei fehlendem NVIDIA/EGL-Context wird gestoppt; kein stiller CPU-Fallback.
