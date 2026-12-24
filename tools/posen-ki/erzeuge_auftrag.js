// Schreibt auftrag.json aus dem Posen-Katalog in index.html (Grundlage für probe.py)
const fs=require('fs'),path=require('path'),h=fs.readFileSync(path.join(__dirname,'../../index.html'),'utf8');
const job=new Function(h.slice(h.indexOf('const PB=['),h.indexOf('/* Briefkasten auf dem NAS'))+';return pkiJob()')();
fs.writeFileSync(path.join(__dirname,'auftrag.json'),JSON.stringify(job,null,1));
