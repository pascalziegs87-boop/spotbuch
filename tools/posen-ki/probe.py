#!/usr/bin/env python3
"""Probe der Posen-Erkennung auf dem Mac mini: python3 probe.py BILD [BILD …]
Schickt verkleinerte Bilder nur an das lokale Ollama und zeigt, welche Pose erkannt wird."""
import base64, json, os, subprocess, sys, tempfile, time, urllib.request
JOB = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'auftrag.json'), encoding='utf-8'))
URL, MODEL = os.environ.get('OLLAMA', 'http://127.0.0.1:11434') + '/api/chat', os.environ.get('MODEL', 'qwen2.5vl:7b')
for src in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'bild.jpg')
        subprocess.run(['sips', '-s', 'format', 'jpeg', '-Z', '896', src, '--out', out], check=True, stdout=subprocess.DEVNULL)
        img = base64.b64encode(open(out, 'rb').read()).decode()
    body = {'model': MODEL, 'stream': False, 'format': JOB['schema'], 'options': {'temperature': 0, 'num_ctx': 8192},
            'messages': [{'role': 'user', 'content': JOB['prompt'], 'images': [img]}]}
    t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), {'Content-Type': 'application/json'}), timeout=300))
    print(os.path.basename(src), f'{time.time() - t:.1f} s', r['message']['content'].replace('\n', ' '), flush=True)
