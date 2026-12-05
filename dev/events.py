#!/usr/bin/env python3
# events.py - walkerOS lokal - START
#
# This file is part of analytics-walkeros.
#
# (c) Christian Säum <Christian.Saeum@Web-SEO-Consulting.eu> - Web-SEO-Consulting.eu
#
# This source file is subject to the GNU Affero General Public License v3
# that is bundled with this source code in the file LICENSE.
"""Zeigt die Events, die die lokale Instanz seit einem Zeitpunkt erhalten hat, mit allen Feldern.

Aufruf:  python3 dev/events.py "2026-12-05T16:00:00Z" [Container]
Der Container heisst standardmaessig walkeros-local-walker (dort steht der protokollierte Body).
"""
import json
import re
import subprocess
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    since = sys.argv[1]
    container = sys.argv[2] if len(sys.argv) > 2 else "walkeros-local-walker"
    out = subprocess.run(["docker", "logs", "--since", since, container],
                         capture_output=True, text=True, check=False)
    log = out.stdout + out.stderr
    count = 0
    for line in log.splitlines():
        match = re.match(r"(\S+) (\{.*\})$", line)
        if not match:
            continue
        raw = match.group(2)
        # nginx escapes quotes in $request_body as \x22.
        body = raw.encode().decode("unicode_escape") if "\\x22" in raw else raw
        try:
            event = json.loads(body)
        except ValueError:
            print(match.group(1), "UNPARSEABLE", body[:200])
            continue
        count += 1
        nested = [(x.get("entity"), x.get("data")) for x in event.get("nested", [])]
        print("{} {} | data={} | nested={} | globals={} | consent={}".format(
            match.group(1)[11:19],
            event.get("name"),
            json.dumps(event.get("data", {}), ensure_ascii=False),
            json.dumps(nested, ensure_ascii=False),
            json.dumps(event.get("globals", {}), ensure_ascii=False),
            event.get("consent")))
    print(count, "Events")
    return 0


if __name__ == "__main__":
    sys.exit(main())
# events.py - walkerOS lokal - ENDE
