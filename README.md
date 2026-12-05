# Roku Web Remote

A tiny web remote for Roku TVs, for when the real remote's batteries are dead.
Open it on your laptop or phone and control the TV over your Wi-Fi.

- Power, Home, Back, Play/Pause, volume, mute, and a D-pad
- One-tap hotkeys for **YouTube**, **Netflix** and **Prime Video**
- Keyboard shortcuts on desktop, big touch buttons on mobile
- Press-and-hold repeat for volume and the D-pad
- No dependencies: Python 3 standard library plus a single HTML file

## How it works

Roku devices expose the **External Control Protocol (ECP)**, an HTTP API on
port `8060` that can do anything the physical remote can:

```
POST http://<TV_IP>:8060/keypress/Home     # press a button
POST http://<TV_IP>:8060/launch/12         # open an app (12 = Netflix)
GET  http://<TV_IP>:8060/query/device-info # device details
```

```
 browser / phone  ──►  server.py (:8080)  ──►  Roku TV (:8060)
    index.html          proxy + whitelist         ECP API
```

`server.py` serves the page and forwards button presses to the TV. A proxy is
needed because ECP sends no CORS headers: a page calling the TV directly can't
see whether a command succeeded, and the TV may reject browser requests.

## Quick start

**1. Find your TV's IP address.** On the TV, go to
*Settings → Network → About*. Or discover it from a terminal:

```sh
python3 -c '
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(3)
s.sendto(b"M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: roku:ecp\r\n\r\n", ("239.255.255.250", 1900))
print(s.recvfrom(1024)[1][0])'
```

**2. Allow network control on the TV** (one-time setup, see below).

**3. Run the server:**

```sh
ROKU_IP=192.168.x.x python3 server.py
# or: python3 server.py --ip 192.168.x.x --port 8080
```

**4. Open the remote:**

- On the same computer: <http://localhost:8080>
- From your phone (same Wi-Fi): `http://<your-computer-ip>:8080`
  (on macOS: `ipconfig getifaddr en0`)

## TV setup: allow network control

Out of the box, many Roku TVs run ECP in **Limited** mode, which rejects
keypresses with `403 Forbidden` (the remote shows red buttons and a hint).
On the TV:

**Settings → System → Advanced system settings → Control by mobile apps →
Network access → Permissive**

The change takes effect right away, with no server restart needed. You can check the
current mode with:

```sh
curl -s http://<TV_IP>:8060/query/device-info | grep ecp-setting-mode
```

For **Power On** to work while the TV is off, enable
*Settings → System → Power → Fast TV start*, so the TV keeps its network on
in standby.

## Keyboard shortcuts

| Key              | Action            |
| ---------------- | ----------------- |
| Arrow keys       | D-pad             |
| Enter            | OK / Select       |
| Backspace        | Back              |
| H                | Home              |
| `+` / `=` / `-`  | Volume up / down  |
| M                | Mute              |
| Y / N / P        | YouTube / Netflix / Prime Video |

Holding an arrow or volume key repeats it. Shortcuts are ignored when Cmd,
Ctrl or Alt is held, so browser shortcuts still work.

## Adding apps or buttons

App IDs are the same on every Roku. List the ones installed on your TV:

```sh
curl -s http://<TV_IP>:8060/query/apps
```

To add one:

1. Add the ID to `ALLOWED_APPS` in `server.py`.
2. Add a button in `index.html`:
   `<button data-action="launch" data-app="2285">Hulu</button>`

Remote buttons work the same way: add the ECP key name (for example `Rev`, `Fwd`,
`InstantReplay`, `Info`) to `ALLOWED_KEYS` and add a button with
`data-action="keypress" data-key="..."`. Requests for keys or apps not on the
whitelist are rejected with `400`.

## Testing without a TV

`fake_tv.py` simulates the ECP API on `127.0.0.1:8060`:

```sh
python3 fake_tv.py &
ROKU_IP=127.0.0.1 python3 server.py
curl -X POST http://localhost:8080/api/keypress/Home   # {"ok": true}
```

## API

| Endpoint                     | Forwards to                         |
| ---------------------------- | ----------------------------------- |
| `GET  /`                     | serves `index.html`                 |
| `GET  /api/device-info`      | `GET /query/device-info`            |
| `POST /api/keypress/<Key>`   | `POST /keypress/<Key>`              |
| `POST /api/launch/<AppID>`   | `POST /launch/<AppID>`              |

Responses are JSON: `{"ok": true}` or `{"ok": false, "error": "..."}`.

## Troubleshooting

| Symptom | Cause / fix |
| ------- | ----------- |
| Buttons flash red, error mentions `403` | TV is in Limited mode, so set Network access to **Permissive** |
| "Roku unreachable" | Wrong IP, TV off without Fast TV start, or the IP changed (set a DHCP reservation in your router) |
| Phone can't load the page | Phone and computer must be on the same Wi-Fi; check the computer's firewall allows port 8080 |
| `ERR_ADDRESS_UNREACHABLE` in Chrome on macOS | Grant the app access in *System Settings → Privacy & Security → Local Network* |

## Security note

The server listens on all interfaces (`0.0.0.0`) so phones can reach it,
which means anyone on your local network can use the remote. That's no new
exposure, since ECP itself is unauthenticated on the same network. To restrict it to
your computer only, change `0.0.0.0` to `127.0.0.1` in `server.py`. Don't
expose port 8080 to the internet.

## License

[MIT](LICENSE)
