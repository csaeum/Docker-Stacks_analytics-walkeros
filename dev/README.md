<!-- dev/README.md - walkerOS lokal - START -->
# Lokale Instanz zum Testen

Collector und `walker.js` auf dem eigenen Rechner, **ohne Traefik und ohne https**, nur auf
`127.0.0.1:18080`. Gedacht für Browser-Tests von Websites im DDEV (z. B. Sulu mit
`wsc_sulubundle_walkeros`), bevor irgendetwas auf den Server geht.

Das Repository selbst bleibt unverändert: Alles hier liegt in `dev/` und wird nur als zweite
Compose-Datei dazugeladen.

## Was anders ist als in Produktion

| | Produktion (`docker-compose.yml`) | Lokal (`dev/`) |
|---|---|---|
| Zugang | Traefik, Let's Encrypt, `https` | `http://127.0.0.1:18080` oder `https://walkeros-local.ddev.site` (DDEV-Projekt) |
| `/walker.js` und `/collect` | zwei Container hinter einem Host | beide über denselben Host, nginx leitet `/collect` weiter |
| Platzhalter in `walker.js` | `https://<host>/collect` | `http://<host>/collect` |
| Origin-Schutz | Traefik (`ALLOWED_ORIGIN_REGEX`) | keiner, dafür CORS für die lokale Testseite |
| Projektname, Container, Netzwerk | `walkeros`, `walkeros-walkerOS` | `walkeros-local`, `walkeros-local-walkerOS`, `walkeros-local_net` |
| Body von `/collect` im Log | nein | ja (nur für Tests, siehe unten) |

Ohne `MATOMO_URL` geht nichts an ein Ziel: Der Collector schreibt die Events nur ins Container-Log.
**Setze hier nie echte Ziel-URLs oder Zugangsdaten**, auch nicht in der Shell (siehe `AGENTS.md`).

## Starten

Immer beide `--env-file` und beide `-f` angeben. Ohne sie träfe der Befehl den Projektnamen der Produktion.

```bash
cd ~/Entwicklungsumgebung/Forgejo/Docker-Stacks/analytics-walkeros
C="docker compose -f docker-compose.yml -f dev/docker-compose.local.yml --env-file .env --env-file dev/local.env"

$C build        # beim ersten Mal und nach Änderungen an flow.json oder web/flow.web.json
$C up -d
curl -s http://127.0.0.1:18080/healthz          # ok
curl -s http://127.0.0.1:18080/walker.js | grep -o 'http://127.0.0.1:18080/collect' | head -1
```

Nach `up -d` liefert `walker.js` einige Sekunden 404, bis der Healthcheck grün ist. Der erste Build lädt
`@walkeros/cli` in der Version aus `.env` im Docker-Build (nicht auf den Rechner).

## https für Websites im DDEV (`walkeros-local.ddev.site`)

Module mit Pflicht auf `https` (z. B. `wsc_syliusbundle_walkeros`: `walker_url` nur `https://`) brauchen eine
`https`-Adresse. Dafür gibt es ein kleines DDEV-Projekt, das nur an den Container weiterreicht (Zertifikat und Router
erzeugt DDEV selbst, an `~/.ddev` ändert sich nichts):

```bash
mkdir -p ~/Entwicklungsumgebung/ddev/walkeros-local
cp -r dev/ddev/.ddev ~/Entwicklungsumgebung/ddev/walkeros-local/
cd ~/Entwicklungsumgebung/ddev/walkeros-local && ddev start       # danach: https://walkeros-local.ddev.site/healthz
```

Der Stack muss vorher laufen (`$C up -d`), weil das DDEV-Projekt dem Netz `walkeros-local_net` beitritt. Als
`walker_url` dient dann `https://walkeros-local.ddev.site/walker.js`; der Platzhalter in `walker.js` zeigt auf
`https://walkeros-local.ddev.site/collect`. CORS erlaubt nur `https://sulu-bundles.ddev.site` und
`https://sylius-shop.ddev.site` (Karte `$wcors` in `dev/nginx.local.conf`); weitere Testprojekte dort eintragen.
Der DDEV-Webcontainer meldet sich nur gesund, wenn `/phpstatus` antwortet; die Datei bindet dafür
`/etc/nginx/monitoring.conf` ein, sonst nimmt der Router den Container aus dem Betrieb (404 vom Router).

## Eine Website anbinden

In der Website die Adresse von `walker.js` auf `http://127.0.0.1:18080/walker.js` setzen. Beispiel Sulu mit
`wsc_sulubundle_walkeros`: Admin-Tab „WalkerOS" des Webspaces, Feld „walker.js"
(Spalte `walker_url` in `wsc_walkeros_webspace_settings`). Die Seite muss auf `https://sulu-bundles.ddev.site`
liegen, sonst die Adresse in `dev/nginx.local.conf` (zwei `Access-Control-Allow-Origin`-Zeilen) anpassen.

Chrome erlaubt `http://127.0.0.1` als Ziel einer `https`-Seite. Der Loader lädt `walker.js` trotzdem erst nach der
Einwilligung.

## Kauf-Pfad vom Shop-Backend (`POST /purchase`)

Der Shop sendet das serverseitige `order complete` an `https://walkeros-local.ddev.site/purchase` (Bearer-Token). Der Collector
prüft das Token in `purchaseAuth` (ohne Token `401`, ohne konfiguriertes Token `503`). Lokal:

```bash
printf 'PURCHASE_TOKEN=%s\n' "$(openssl rand -hex 32)" > .env.local      # gitignoriert, nie committen
C="docker compose -f docker-compose.yml -f dev/docker-compose.local.yml --env-file .env --env-file .env.local --env-file dev/local.env"
$C up -d --force-recreate
```

Denselben Wert trägt der Shop als `WSC_WALKEROS_SERVER_TOKEN` in seiner `.env.local` ein (`wsc_sylius_walkeros.server.token`).
Die Anfrage kommt vom Shop-Container im DDEV, nicht vom Browser: Der DDEV-Webcontainer erreicht `walkeros-local.ddev.site`
über den Router, ein CORS-Eintrag ist dafür nicht nötig. Bei Barzahlung wird das Event erst gesendet, wenn die Zahlung
bestätigt ist (Admin oder Zahlungs-Workflow).

## Events ansehen

Das Demo-Ziel des Collectors loggt nur `name`, `data.title` und `timestamp`. Damit auch die Felder sichtbar sind,
protokolliert die lokale nginx-Konfiguration den Body jeder Anfrage an `/collect`:

```bash
python3 dev/events.py "$(date -u -d '10 minutes ago' +%Y-%m-%dT%H:%M:%SZ)"
```

Die Ausgabe zeigt je Event `name`, `data`, verschachtelte Entitäten, `globals` und `consent`. Roh liegt dasselbe in
`docker logs walkeros-local-walker`.

## Stoppen

```bash
$C down
```

## Stolperfallen

- Der Body-Log enthält die vollständigen Events (Seitenadresse, Referrer, Einwilligung). Das ist nur für lokale Tests
  gedacht und gehört **nie** in die Produktion.
- Ein Event im Log heißt nur „angenommen". Ob ein Ziel es erhält, zeigt erst das Ziel.
- Nach Änderungen an `dev/nginx.local.conf` genügt `$C restart walker`, nach Änderungen an den Flows `$C build` und `$C up -d`.
- Das Netzwerk `traefik_proxy_network` aus `docker-compose.yml` wird hier durch ein eigenes, lokales ersetzt
  (`!override`); der Compose-Dienst braucht daher kein laufendes Traefik.
<!-- dev/README.md - walkerOS lokal - ENDE -->
