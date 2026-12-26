#!/bin/sh
# Zweistil-Wächter (NAS) – läuft alle 15 Minuten als root über den DSM-Aufgabenplaner.
#
# Prüft: Docker, die drei Zweistil-Container, Sync-Server, verschlüsselten Ordner, Zertifikat, Tailscale,
#        Speicherplatz, Festplattenverbund, Hyper Backup, Time Machine, Benachrichtiger, Kalender-Abgleich und Mac mini.
# Ändert: startet höchstens die unten genannten Container neu (max. 3 Mal in 24 Stunden je Container).
#        Er löscht nichts, entsperrt nichts und ändert keine Einstellungen.
# Ergebnis: bericht.txt (aktueller Stand), protokoll.txt (Verlauf), Push an Pascal bei Problemen,
#        dazu der Datensatz ki/waechter auf dem Sync-Server.
# Der Sync-Token wird nur zur Laufzeit aus dem Container gelesen und nirgends gespeichert oder ausgegeben.
#
# Reparaturen abschalten: im selben Ordner eine leere Datei „pause“ anlegen.

VER=1.1.0
PATH=${W_PATH:-/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/syno/bin:/var/packages/Tailscale/target/bin}
export PATH
umask 077

# ------------------------------------------------------------ Einstellungen
SYNC_C=zweistil-sync
CONTAINER="zweistil-sync zweistil-ntfy zweistil-notify"
PORT=${W_PORT:-8787}
NTFY=${W_NTFY:-http://127.0.0.1:8090}
VOLL_WARN=90          # Prozent belegt
VOLL_BAD=96
BACKUP_TAGE=8         # so alt darf die letzte erfolgreiche Hyper-Backup-Sicherung sein
TM_TAGE=3             # so alt darf ein Time-Machine-Backup sein
ZERT_TAGE=14
MAX_REPARATUR=3       # je Container in 24 Stunden
NACHT_VON=22; NACHT_BIS=7   # in dieser Zeit kein Push, er kommt am Morgen

DIR=${W_DIR:-$(cd "$(dirname "$0")" && pwd)}
ROOT=${W_ROOT:-}      # nur für Tests
WARTE=${W_WARTE:-10}
STAND=$DIR/stand
LISTE=$STAND/liste
JETZT=$(date +%s)
mkdir -p "$STAND" || exit 1

LOCK=$STAND/lock
if ! mkdir "$LOCK" 2>/dev/null; then
  [ -n "$(find "$LOCK" -maxdepth 0 -mmin +30 2>/dev/null)" ] || exit 0
fi
trap 'rm -rf "$LOCK" "$STAND"/tmp.*' EXIT
: > "$LISTE"

# ------------------------------------------------------------ Hilfen
TAB=$(printf '\t')
# melde STUFE KENNUNG NAME TEXT [ABHILFE]   Stufe: ok | info | warn | bad
melde() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$LISTE"; }
protokoll() { printf '%s %s\n' "$(date '+%d.%m.%Y %H:%M')" "$1" >> "$DIR/protokoll.txt"; }
hat() { command -v "$1" >/dev/null 2>&1; }
alter() { # Sekunden -> lesbar
  if [ "$1" -lt 7200 ]; then echo "$(($1 / 60)) Minuten"
  elif [ "$1" -lt 172800 ]; then echo "$(($1 / 3600)) Stunden"
  else echo "$(($1 / 86400)) Tagen"; fi
}

darf_reparieren() { # $1 = Container
  [ ! -e "$DIR/pause" ] || return 1
  f=$STAND/reparatur.$1; touch "$f"
  awk -v g=$((JETZT - 86400)) '$1 > g' "$f" > "$STAND/tmp.r" && cat "$STAND/tmp.r" > "$f"
  [ "$(wc -l < "$f")" -lt $MAX_REPARATUR ] || return 1
  echo "$JETZT" >> "$f"
}

sichere_log() { # letzte Zeilen des Containers nur lokal aufheben, Token geschwärzt
  docker logs --tail 40 "$1" > "$STAND/tmp.log" 2>&1
  T="$TOKEN" awk '{t=ENVIRON["T"]; if (t != "") while ((i = index($0, t)) > 0) $0 = substr($0, 1, i-1) "***" substr($0, i+length(t)); print}' \
    "$STAND/tmp.log" > "$DIR/letzter-fehler-$1.txt"
}

# Aufruf am Sync-Server. Token über die Standardeingabe, damit er nicht in der Prozessliste steht.
SCHEMA=https
sync_ruf() { # Pfad Ausgabedatei [Datei zum Hochladen] -> HTTP-Code
  { printf 'header = "Authorization: Bearer %s"\n' "$TOKEN"
    [ -z "$3" ] || printf 'request = "PUT"\nheader = "Content-Type: application/json"\ndata-binary = "@%s"\n' "$3"
  } | curl -sk -m 45 -o "$2" -w '%{http_code}' -K - "$SCHEMA://127.0.0.1:$PORT$1" 2>/dev/null
}
ping_sync() { # setzt CODE; 000 = keine Antwort
  for SCHEMA in https http; do
    CODE=$(sync_ruf /ping "$STAND/tmp.ping"); [ "$CODE" = 000 ] || return
  done
}
ping_geduldig() { # $1 = Versuche
  n=0
  while :; do
    ping_sync; [ "$CODE" != 200 ] && [ "$CODE" != 401 ] || return
    n=$((n + 1)); [ $n -lt "$1" ] || return
    sleep "$WARTE"
  done
}

# ------------------------------------------------------------ Docker und Container
TOKEN=; GESPERRT=; DOCKER=1
if ! hat docker || ! docker info >/dev/null 2>&1; then
  DOCKER=
  melde bad docker "Container Manager" "Docker antwortet nicht. Sync, Push und Beleg-Dienst stehen dadurch still." \
    "DSM → Paketzentrum → Container Manager öffnen und starten. Startet er nicht, NAS neu starten."
else
  TOKEN=$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $SYNC_C 2>/dev/null | sed -n 's/^TOKEN=//p' | head -n 1)

  # Verschlüsselte Ordner: /volume1/@name@ ist da, /volume1/name aber nicht eingehängt
  for q in $(docker inspect -f '{{range .Mounts}}{{println .Source}}{{end}}' $SYNC_C 2>/dev/null); do
    vol=$(echo "$q" | cut -d/ -f2); share=$(echo "$q" | cut -d/ -f3)
    [ -d "$ROOT/$vol/@$share@" ] || continue
    grep -q " /$vol/$share " "$ROOT/proc/mounts" || GESPERRT=$share
  done
  if [ -n "$GESPERRT" ]; then
    melde bad ordner "Verschlüsselter Ordner" "Der Ordner „${GESPERRT}“ ist gesperrt, meist nach einem Neustart des NAS. Die App kann nicht synchronisieren." \
      "DSM → Systemsteuerung → Freigegebener Ordner → „${GESPERRT}“ → Verschlüsselung → Laden. Den Sync startet der Wächter danach selbst neu."
  fi

  for c in $CONTAINER; do
    z=$(docker inspect -f '{{.State.Status}}' "$c" 2>/dev/null)
    case "$z" in
      running) melde ok "c-$c" "$c" "Läuft." ;;
      '') melde bad "c-$c" "$c" "Der Container ist nicht vorhanden." \
            "Er muss neu angelegt werden: Container Manager → Projekt oder die Aufgabe mit „docker run“ im Aufgabenplaner." ;;
      restarting) sichere_log "$c"
        melde bad "c-$c" "$c" "Startet immer wieder neu, stürzt also direkt nach dem Start ab." "Ursache steht in letzter-fehler-$c.txt." ;;
      *)
        grund=$(docker inspect -f '{{.State.ExitCode}}{{if .State.OOMKilled}} (zu wenig Arbeitsspeicher){{end}}' "$c" 2>/dev/null)
        sichere_log "$c"
        if [ "$c" = $SYNC_C ] && [ -n "$GESPERRT" ]; then
          melde warn "c-$c" "$c" "Gestoppt, weil der Ordner gesperrt ist." "Zuerst den Ordner laden."
        elif darf_reparieren "$c"; then
          docker start "$c" >/dev/null 2>&1; sleep "$WARTE"
          if [ "$(docker inspect -f '{{.State.Status}}' "$c" 2>/dev/null)" = running ]; then
            protokoll "Repariert: $c war gestoppt (Code $grund) und wurde gestartet."
            melde info "c-$c" "$c" "War gestoppt (Code $grund), der Wächter hat ihn wieder gestartet."
          else
            protokoll "Startversuch fehlgeschlagen: $c (Code $grund)."
            melde bad "c-$c" "$c" "Gestoppt (Code $grund) und lässt sich nicht starten." "Ursache steht in letzter-fehler-$c.txt."
          fi
        else
          melde bad "c-$c" "$c" "Gestoppt (Code $grund). Der Wächter startet ihn nicht mehr selbst: Pause ist gesetzt oder es gab schon $MAX_REPARATUR Versuche in 24 Stunden." \
            "Ursache steht in letzter-fehler-$c.txt."
        fi ;;
    esac
  done
fi

# ------------------------------------------------------------ Sync-Server
CODE=000
if [ -n "$DOCKER" ] && [ "$(docker inspect -f '{{.State.Status}}' $SYNC_C 2>/dev/null)" = running ]; then
  ping_geduldig 3
  if [ -z "$GESPERRT" ]; then case "$CODE" in 200|401) ;; *)
    alt=$CODE; sichere_log $SYNC_C
    if darf_reparieren $SYNC_C; then
      docker restart $SYNC_C >/dev/null 2>&1; sleep "$WARTE"; ping_geduldig 4
      if [ "$CODE" = 200 ]; then
        protokoll "Repariert: Sync-Server (Antwort vorher: $alt) neu gestartet."
        melde info sync-neu "Sync-Neustart" "Der Sync-Server antwortete nicht richtig (Code $alt). Nach dem Neustart läuft er wieder."
      else protokoll "Neustart des Sync-Servers hat nicht geholfen (Code $CODE)."; fi
    fi ;;
  esac; fi
  case "$CODE" in
    200) melde ok sync "Sync-Server" "Antwortet." ;;
    401) melde bad sync "Sync-Server" "Antwortet, nimmt aber den eigenen Token nicht an." \
           "Container zweistil-sync → Details → Umgebung: TOKEN prüfen und mit der App vergleichen." ;;
    503) if [ -n "$GESPERRT" ]; then melde warn sync "Sync-Server" "Wartet auf den gesperrten Ordner."
         else melde bad sync "Sync-Server" "Kommt nicht an seinen Datenordner (Code 503), obwohl der Ordner offen ist." \
           "In letzter-fehler-$SYNC_C.txt nachsehen, danach Rechte des Datenordners prüfen."; fi ;;
    000) melde bad sync "Sync-Server" "Der Container läuft, antwortet auf Port $PORT aber nicht." "Ursache steht in letzter-fehler-$SYNC_C.txt." ;;
    *) melde bad sync "Sync-Server" "Meldet Fehler $CODE." "Ursache steht in letzter-fehler-$SYNC_C.txt." ;;
  esac

  # Zertifikat: läuft es ab, zeigt das iPhone nur noch „nicht erreichbar“
  if [ "$CODE" != 000 ] && [ "$SCHEMA" = https ] && hat openssl; then
    ende=$(openssl s_client -connect "127.0.0.1:$PORT" </dev/null 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
    e=$(date -d "$ende" +%s 2>/dev/null)
    if [ -n "$ende" ] && [ -n "$e" ]; then
      t=$(((e - JETZT) / 86400))
      hilfe="Zertifikat für synolozgs erneuern (tailscale cert) und zweistil-sync neu starten."
      if [ "$e" -le "$JETZT" ]; then melde bad zert "Zertifikat" "Abgelaufen. Die App erreicht den Sync deshalb nicht mehr." "$hilfe"
      elif [ $t -lt $ZERT_TAGE ]; then melde warn zert "Zertifikat" "Läuft in $t Tagen ab." "$hilfe"
      else melde ok zert "Zertifikat" "Noch $t Tage gültig."; fi
    fi
  fi
fi

# ------------------------------------------------------------ Dienste, die sich über den Sync melden
frische() { # Schlüssel Kennung Name Höchstalter(s) Abhilfe
  u=$(jq -r --arg k "$1" '.recs[$k] | if . == null or .del then "" else (.u | floor) end' "$STAND/tmp.man" 2>/dev/null)
  if [ -z "$u" ]; then melde info "$2" "$3" "Hat sich noch nie gemeldet. Ist er nicht eingerichtet, ist das in Ordnung."; return 1; fi
  a=$((JETZT - u / 1000)); [ $a -ge 0 ] || a=0
  if [ $a -gt "$4" ]; then melde bad "$2" "$3" "Letztes Lebenszeichen vor $(alter $a)." "$5"; return 1; fi
  melde ok "$2" "$3" "Letztes Lebenszeichen vor $(alter $a)."
}
if [ "$CODE" = 200 ]; then
  if ! hat jq; then melde warn jq "Lebenszeichen" "Auf dem NAS fehlt das Programm jq. Benachrichtiger, Kalender und Mac mini sind nicht prüfbar."
  elif [ "$(sync_ruf /manifest "$STAND/tmp.man")" != 200 ] || ! jq -e .recs "$STAND/tmp.man" >/dev/null 2>&1; then
    melde bad manifest "App-Daten" "Der Sync-Server antwortet, liefert aber das Verzeichnis der App-Daten nicht." "In letzter-fehler-$SYNC_C.txt nachsehen."
    sichere_log $SYNC_C
  else
    melde ok manifest "App-Daten" "$(jq '.recs | length' "$STAND/tmp.man") Einträge lesbar."
    frische kv/ntf_hb notify "Benachrichtiger" 2700 "Container zweistil-notify → Protokoll ansehen."
    # Der Abgleich lädt nur bei Änderungen hoch, spätestens aber alle 12 Stunden
    frische kv/cal kalender "Kalender-Abgleich" 50400 "Mac mini an? Sonst dort im iCloud-Ordner Zweistil-Kalender in status.txt nachsehen."
    if frische ki/waechter_mac mac "Mac mini" 3600 "Mac mini einschalten und anmelden. Läuft er, dort bericht.txt unter ~/Library/Application Support/Zweistil-Waechter ansehen."; then
      if [ "$(sync_ruf /rec/ki/waechter_mac "$STAND/tmp.mac")" = 200 ]; then
        jq -r '(.data // .).pruefungen[]? | [.stufe, "mac-" + .id, "Mac: " + .name, .text, (.hilfe // "")] | map(gsub("[\t\n]"; " ")) | join("\t")' \
          "$STAND/tmp.mac" >> "$LISTE" 2>/dev/null
      fi
    fi
    # Push-Themen merken, damit eine Meldung auch bei ausgefallenem Sync ankommt
    if [ "$(sync_ruf /rec/kv/ntf_cfg "$STAND/tmp.cfg")" = 200 ]; then
      jq -r '(.data.v // .v).people.P | select(.on) | .topic // empty' "$STAND/tmp.cfg" > "$STAND/tmp.thema" 2>/dev/null &&
        cat "$STAND/tmp.thema" > "$STAND/thema"
    fi
  fi
fi

# ------------------------------------------------------------ Tailscale
if hat tailscale; then
  if tailscale status >/dev/null 2>&1; then melde ok tailscale "Tailscale" "Verbunden."
  else melde bad tailscale "Tailscale" "Nicht verbunden. Unterwegs und bei Dennis geht der Sync dann nicht." \
    "DSM → Paketzentrum → Tailscale öffnen, starten und bei Bedarf neu anmelden."; fi
else melde warn tailscale "Tailscale" "Programm nicht gefunden." "DSM → Paketzentrum → Tailscale prüfen."; fi

# ------------------------------------------------------------ Speicher und Platten
df -P 2>/dev/null | awk '$6 ~ /^\/volume[0-9]+$/ {sub("%", "", $5); print $6, $5}' > "$STAND/tmp.df"
while read -r v p; do
  if [ "$p" -ge $VOLL_BAD ]; then melde bad "platz$v" "Speicher $v" "$p % belegt." "Bald Platz schaffen, sonst schlagen Sync und Backups fehl."
  elif [ "$p" -ge $VOLL_WARN ]; then melde warn "platz$v" "Speicher $v" "$p % belegt." "In den nächsten Tagen Platz schaffen."
  else melde ok "platz$v" "Speicher $v" "$p % belegt."; fi
done < "$STAND/tmp.df"

if [ -r "$ROOT/proc/mdstat" ]; then # md0 und md1 sind Systembereiche und bei leeren Schächten immer „unvollständig“
  kaputt=$(awk '/^md/ {m = $1} /\[[U_]+\]/ && m != "md0" && m != "md1" && /_[U_]*\]/ {printf "%s ", m}' "$ROOT/proc/mdstat")
  if [ -n "$kaputt" ]; then melde bad raid "Festplatten" "Der Verbund ist nicht vollständig: Eine Platte fehlt oder ist defekt." \
    "DSM → Speicher-Manager öffnen und die Platte prüfen. Bis dahin nichts Wichtiges nur auf dem NAS lassen."
  else melde ok raid "Festplatten" "Verbund vollständig."; fi
fi

# ------------------------------------------------------------ Hyper Backup
if [ -d "$ROOT/var/packages/HyperBackup" ]; then
  HL=$ROOT/var/packages/HyperBackup/var/log/synolog/synobackup.log
  [ -f "$HL" ] || HL=$ROOT/var/log/synolog/synobackup.log
  # je Aufgabe: letzter Erfolg und letztes Ergebnis
  awk -F "$TAB" '
    { m = $4; if (!match(m, /^(\[[^]]*\])+/)) next
      a = substr(m, 1, RLENGTH); r = tolower(substr(m, RLENGTH + 1))
      if (r ~ /integrity/) { if (r ~ /broken|corrupt/) { l[a] = "defekt"; d[a] = $2 } else next }
      else if (r ~ /backup task finished successfully/) { ok[a] = $2; l[a] = "ok"; d[a] = $2 }
      else if (r ~ /partially/) { l[a] = "teilweise"; d[a] = $2 }
      else if (r ~ /fail/) { l[a] = "fehler"; d[a] = $2 } }
    END { for (a in l) printf "%s\t%s\t%s\t%s\n", a, l[a], d[a], (a in ok ? ok[a] : "-") }' "$HL" 2>/dev/null | sort > "$STAND/tmp.hb"
  if [ ! -s "$STAND/tmp.hb" ]; then
    melde info hb "Hyper Backup" "Installiert, im Protokoll steht aber keine gelaufene Sicherung." "In Hyper Backup nachsehen, ob eine Aufgabe eingerichtet ist."
  fi
  while IFS="$TAB" read -r a l d o; do
    s=0; [ "$o" = - ] || s=$(date -d "$o" +%s 2>/dev/null || echo 0)
    hilfe="Hyper Backup öffnen, Aufgabe wählen, Protokoll ansehen. Ist das Ziel eine externe Platte: Ist sie angesteckt?"
    case "$l" in
      fehler) melde bad "hb$a" "Backup $a" "Die letzte Sicherung ist am $d fehlgeschlagen." "$hilfe" ;;
      defekt) melde bad "hb$a" "Backup $a" "Die Prüfung am $d hat das Sicherungsziel als beschädigt gemeldet." "$hilfe" ;;
      teilweise) melde warn "hb$a" "Backup $a" "Die letzte Sicherung am $d war unvollständig." "$hilfe" ;;
      *) if [ $((JETZT - s)) -gt $((BACKUP_TAGE * 86400)) ]; then melde bad "hb$a" "Backup $a" "Letzte erfolgreiche Sicherung vor $(alter $((JETZT - s)))." "$hilfe"
         else melde ok "hb$a" "Backup $a" "Letzte Sicherung erfolgreich ($o)."; fi ;;
    esac
  done < "$STAND/tmp.hb"
else
  melde info hb "Hyper Backup" "Auf diesem NAS nicht installiert, Sicherungen auf andere Ziele sind hier nicht prüfbar."
fi

# ------------------------------------------------------------ Time Machine (Macs sichern auf eine Freigabe des NAS)
find "$ROOT"/volume[0-9]*/ -maxdepth 3 -name '@*' -prune -o -type d \( -name '*.sparsebundle' -o -name '*.backupbundle' \) -print 2>/dev/null > "$STAND/tmp.tm"
while IFS= read -r b; do
  # bands ändert sich bei jeder Sicherung; die plist-Dateien schreibt Time Machine am Ende
  s=$(for f in "$b/bands" "$b"/com.apple.TimeMachine.*.plist; do [ -e "$f" ] && stat -c %Y "$f"; done | sort -n | tail -n 1)
  [ -n "$s" ] || continue
  n=$(basename "$b"); n=${n%.*}; a=$((JETZT - s))
  if [ $a -gt $((60 * 86400)) ]; then melde info "tm-$n" "Time Machine $n" "Seit $(alter $a) nicht mehr benutzt, vermutlich ein altes Backup."
  elif [ $a -gt $((TM_TAGE * 86400)) ]; then melde bad "tm-$n" "Time Machine $n" "Letzte Sicherung vor $(alter $a)." \
    "Am Mac: Systemeinstellungen → Allgemein → Time Machine → „Backup jetzt erstellen“."
  else melde ok "tm-$n" "Time Machine $n" "Zuletzt geschrieben vor $(alter $a)."; fi
done < "$STAND/tmp.tm"
[ -s "$STAND/tmp.tm" ] || melde info tm "Time Machine" "Kein Mac-Backup auf dem NAS gefunden."

# ------------------------------------------------------------ Bericht
nb=$(grep -c "^bad$TAB" "$LISTE"); nw=$(grep -c "^warn$TAB" "$LISTE")
if [ "$nb" -gt 0 ]; then KOPF="$nb Störung(en), $nw Hinweis(e)"; elif [ "$nw" -gt 0 ]; then KOPF="Läuft, $nw Hinweis(e)"; else KOPF="Alles läuft"; fi
{
  echo "Zweistil-Wächter $VER – $(date '+%d.%m.%Y %H:%M')"; echo "$KOPF"; echo
  for s in bad warn info ok; do
    awk -F "$TAB" -v s=$s 'BEGIN {n["bad"]="STÖRUNG"; n["warn"]="ACHTUNG"; n["info"]="INFO"; n["ok"]="OK"}
      $1 == s {printf "[%s] %s: %s\n", n[s], $3, $4; if ($5 != "") printf "          Was tun: %s\n", $5}' "$LISTE"
  done
} > "$STAND/tmp.bericht"
cat "$STAND/tmp.bericht" > "$DIR/bericht.txt"
chmod 644 "$DIR"/bericht.txt "$DIR"/protokoll.txt "$DIR"/letzter-fehler-*.txt 2>/dev/null   # in File Station lesbar
cat "$DIR/bericht.txt"

if [ "$CODE" = 200 ] && hat jq; then
  jq -Rn --arg kopf "$KOPF" --arg ver "$VER" --argjson u "${JETZT}000" \
    '{u: $u, data: {id: "waechter", updated: $u, at: $u, ver: $ver, kopf: $kopf,
      pruefungen: [inputs | split("\t") | {stufe: .[0], id: .[1], name: .[2], text: .[3], hilfe: .[4]}]}}' < "$LISTE" > "$STAND/tmp.json" &&
    sync_ruf /rec/ki/waechter "$STAND/tmp.put" "$STAND/tmp.json" >/dev/null
fi

# ------------------------------------------------------------ Push nur bei Änderung, sonst einmal am Tag
probleme=$(awk -F "$TAB" '$1 == "bad" || $1 == "warn" {print $2}' "$LISTE" | sort | tr '\n' ' ')
alt=$(cat "$STAND/gemeldet" 2>/dev/null); seit=$(cat "$STAND/gemeldet.zeit" 2>/dev/null || echo 0)
vorher=$(cat "$STAND/zuletzt" 2>/dev/null); printf '%s' "$probleme" > "$STAND/zuletzt"
if [ "$probleme" != "$vorher" ]; then protokoll "${KOPF}${probleme:+: $probleme}"; fi
tail -n 2000 "$DIR/protokoll.txt" > "$STAND/tmp.p" 2>/dev/null && cat "$STAND/tmp.p" > "$DIR/protokoll.txt"

melden=
if [ "$probleme" != "$alt" ]; then
  # Neues erst melden, wenn es zwei Läufe hintereinander besteht (kein Alarm bei DSM-Neustart oder kurzem Aussetzer)
  [ "$probleme" != "$vorher" ] || melden=1
elif [ -n "$probleme" ] && [ $((JETZT - seit)) -gt 86400 ]; then melden=1; fi
h=${W_STUNDE:-$(date +%H)}; h=${h#0}
if [ "$h" -ge $NACHT_VON ] || [ "$h" -lt $NACHT_BIS ]; then melden=; fi
[ -n "$melden" ] || exit 0

if [ -z "$probleme" ]; then titel="Zweistil: Alles läuft wieder"; text="Die gemeldeten Störungen sind behoben."; prio=3
else
  titel="Zweistil-Wächter: $KOPF"; prio=4
  text=$(awk -F "$TAB" '$1 == "bad" || $1 == "warn" {printf "%s: %s", $3, $4; if ($5 != "") printf " Was tun: %s", $5; print ""}' "$LISTE" | head -n 6)
fi
thema=$(cat "$STAND/thema" 2>/dev/null)
gesendet=
if [ -n "$thema" ] && hat jq; then
  jq -n --arg t "$thema" --arg a "$titel" --arg m "$text" --argjson p $prio '{topic: $t, title: $a, message: $m, priority: $p}' > "$STAND/tmp.push"
  [ "$(curl -s -m 20 -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' --data-binary "@$STAND/tmp.push" "$NTFY/")" = 200 ] && gesendet=1
fi
printf '%s' "$probleme" > "$STAND/gemeldet"; echo "$JETZT" > "$STAND/gemeldet.zeit"
if [ -z "$gesendet" ]; then
  protokoll "Push nicht möglich, Meldung geht über die DSM-Mail."
  exit 1   # DSM schickt bei Fehlercode die Ausgabe per Mail, wenn das in der Aufgabe aktiviert ist
fi
exit 0
