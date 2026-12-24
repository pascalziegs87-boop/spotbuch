# Posen-Erkennung (lokal auf dem Mac mini)

1. Die App legt ein kleines Bild (max. 896 px) mit Auftrag und Antwort-Schema in einen Briefkasten auf dem NAS: `/rec/ki/pai_q`.
2. Der n8n-Ablauf `n8n-posen.json` schaut alle 10 Sekunden nach, fragt Ollama (`qwen2.5vl:7b`) und schreibt das Ergebnis zurück. Das Bild wird dabei überschrieben, n8n speichert keine Ausführungsdaten.
3. Das Modell wählt nur eine Pose aus dem Katalog. Texte, Katalog und Auftrag stehen in `index.html` (`PKX`, `PKH`, `pkiJob`), Verbesserungen brauchen deshalb keine Änderung in n8n.

Vor dem Import in n8n ersetzen: `NAS_URL` (Adresse des Sync-Servers) und `NAS_CRED_ID` (Zugangsdaten „Zweistil NAS“). Nie mit echten Zugangsdaten ins Repo legen.

Probe ohne App: `python3 probe.py BILD …` nutzt `auftrag.json`. Nach Änderungen am Katalog neu erzeugen: `node erzeuge_auftrag.js`.
