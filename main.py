"""
server.py — ESP32 sensor receiver + live dashboard
pip install flask
python server.py  →  open http://localhost:5000
"""

from flask import Flask, request, jsonify, render_template_string
import json, datetime, pathlib

app = Flask(__name__)
history = []
LOG_FILE = pathlib.Path("sensor_log.jsonl")

DASHBOARD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ESP32 Telemetry</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Exo+2:wght@300;600&display=swap');

  :root {
    --bg:     #080c10;
    --panel:  #0d1520;
    --border: #1a2e45;
    --accent: #00e5ff;
    --green:  #39ff6e;
    --orange: #ff9f1c;
    --red:    #ff3d5a;
    --text:   #c8dde8;
    --dim:    #4a6070;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Exo 2', sans-serif;
    min-height: 100vh;
    padding: 1.5rem;
    background-image: radial-gradient(ellipse 80% 40% at 50% -10%, #00e5ff18 0%, transparent 70%);
  }

  header {
    display: flex;
    align-items: baseline;
    gap: 1.5rem;
    margin-bottom: 1.5rem;
    border-bottom: 1px solid var(--border);
    padding-bottom: 1rem;
  }
  header h1 {
    font-family: 'Share Tech Mono', monospace;
    font-size: 1.4rem;
    color: var(--accent);
    letter-spacing: .15em;
    text-transform: uppercase;
  }
  #status-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: var(--dim);
    display: inline-block;
    margin-right: .4rem;
    transition: background .3s;
  }
  #status-dot.live {
    background: var(--green);
    box-shadow: 0 0 8px var(--green);
    animation: pulse 1.4s infinite;
  }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
  #status-label { font-family: 'Share Tech Mono', monospace; font-size:.85rem; color: var(--dim); }

  .cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: .75rem;
    margin-bottom: 1.5rem;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: .9rem 1rem;
    position: relative;
    overflow: hidden;
  }
  .card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
  }
  .card.c-blue::before   { background: var(--accent); }
  .card.c-green::before  { background: var(--green); }
  .card.c-orange::before { background: var(--orange); }
  .card.c-red::before    { background: var(--red); }
  .card-label {
    font-size: .68rem;
    letter-spacing: .12em;
    text-transform: uppercase;
    color: var(--dim);
    margin-bottom: .35rem;
  }
  .card-value {
    font-family: 'Share Tech Mono', monospace;
    font-size: 1.7rem;
    line-height: 1;
    color: #fff;
  }
  .card-unit { font-size: .8rem; color: var(--dim); margin-left: .2rem; }

  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 320px 320px;
    gap: .75rem;
    margin-bottom: 1.5rem;
  }
  @media(max-width:700px){ .grid{ grid-template-columns:1fr; grid-template-rows:auto; } }

  .panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .panel-title {
    font-size: .7rem;
    letter-spacing: .15em;
    text-transform: uppercase;
    color: var(--dim);
    margin-bottom: .75rem;
    flex-shrink: 0;
  }
  .panel canvas { flex: 1; min-height: 0; }

  #map-panel { grid-row: 1 / 3; }
  #map { flex: 1; border-radius: 4px; min-height: 0; }

  .raw-panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem;
  }
  .raw-panel pre {
    font-family: 'Share Tech Mono', monospace;
    font-size: .78rem;
    color: var(--accent);
    white-space: pre-wrap;
    word-break: break-all;
    max-height: 220px;
    overflow-y: auto;
    line-height: 1.6;
  }
</style>
</head>
<body>

<header>
  <h1>&#x2B21; ESP32 Telemetry</h1>
  <div>
    <span id="status-dot"></span>
    <span id="status-label">waiting...</span>
  </div>
  <div style="margin-left:auto;font-family:'Share Tech Mono',monospace;font-size:.8rem;color:var(--dim)">
    samples: <span id="sample-count">0</span>
  </div>
</header>

<div class="cards">
  <div class="card c-orange"><div class="card-label">Temperature</div><div class="card-value"><span id="c-temp">--</span><span class="card-unit">C</span></div></div>
  <div class="card c-blue"><div class="card-label">G-Force</div><div class="card-value"><span id="c-gforce">--</span><span class="card-unit">g</span></div></div>
  <div class="card c-green"><div class="card-label">Speed</div><div class="card-value"><span id="c-speed">--</span><span class="card-unit">mph</span></div></div>
  <div class="card c-blue"><div class="card-label">Altitude</div><div class="card-value"><span id="c-alt">--</span><span class="card-unit">m</span></div></div>
  <div class="card c-green"><div class="card-label">Satellites</div><div class="card-value"><span id="c-sats">--</span></div></div>
  <div class="card c-blue"><div class="card-label">Timestamp</div><div class="card-value" style="font-size:1rem;padding-top:.3rem"><span id="c-ts">--</span></div></div>
</div>

<div class="grid">
  <div class="panel">
    <div class="panel-title">Accelerometer (m/s2)</div>
    <canvas id="accelChart"></canvas>
  </div>
  <div class="panel">
    <div class="panel-title">Gyroscope (deg/s)</div>
    <canvas id="gyroChart"></canvas>
  </div>
  <div class="panel" id="map-panel">
    <div class="panel-title">GPS Track</div>
    <div id="map"></div>
  </div>
</div>

<div class="raw-panel">
  <div class="panel-title" style="margin-bottom:.5rem">Latest Payload</div>
  <pre id="raw-json">waiting for data...</pre>
</div>

<script>
const MAX_POINTS = 60;

function makeChart(id, labels, colors) {
  return new Chart(document.getElementById(id).getContext('2d'), {
    type: 'line',
    data: {
      labels: [],
      datasets: labels.map((l, i) => ({
        label: l, data: [],
        borderColor: colors[i], borderWidth: 1.5,
        pointRadius: 0, tension: 0.3, fill: false,
      }))
    },
    options: {
      animation: false,
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: '#4a6070', font: { size: 10 } } } },
      scales: {
        x: { display: false },
        y: { ticks: { color: '#4a6070', font: { size: 10 } }, grid: { color: '#1a2e45' } }
      }
    }
  });
}

const accelChart = makeChart('accelChart', ['X','Y','Z'], ['#00e5ff','#39ff6e','#ff3d5a']);
const gyroChart  = makeChart('gyroChart',  ['X','Y','Z'], ['#00e5ff','#39ff6e','#ff3d5a']);

function pushPoint(chart, label, values) {
  chart.data.labels.push(label);
  values.forEach((v, i) => chart.data.datasets[i].data.push(v));
  if (chart.data.labels.length > MAX_POINTS) {
    chart.data.labels.shift();
    chart.data.datasets.forEach(d => d.data.shift());
  }
  chart.update('none');
}

// Leaflet dark map
const map = L.map('map').setView([0, 0], 2);
L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
  attribution: 'CartoDB', maxZoom: 19
}).addTo(map);

const trackLine = L.polyline([], { color: '#00e5ff', weight: 2.5 }).addTo(map);
let marker = null, hasGPS = false;

function parseCoord(str) {
  if (!str) return null;
  
  // Matches: Degrees, Degree Symbol, Minutes (including decimals), Direction
  // Example: 37° 57.80428' N
  const m = str.match(/(\d+)[\xb0\u00b0]\s*([\d.]+)'\s*([NSEW])/);
  
  if (!m) return null;
  
  const degrees = parseFloat(m[1]);
  const minutes = parseFloat(m[2]);
  const direction = m[3];
  
  // Calculation for Degrees + Decimal Minutes
  let d = degrees + (minutes / 60);
  
  // Flip to negative for South or West
  if (direction === 'S' || direction === 'W') {
    d = -d;
  }
  
  return d;
}

let lastCount = 0;

async function poll() {
  try {
    const data = await (await fetch('/history')).json();
    if (!data.length) return;

    const n = data.length;
    document.getElementById('sample-count').textContent = n;

    const dot = document.getElementById('status-dot');
    if (n !== lastCount) {
      dot.className = 'live';
      document.getElementById('status-label').textContent = 'live';
      lastCount = n;
    }

    const latest = data[data.length - 1];
    const ts = latest.timestamp || '';

    pushPoint(accelChart, ts, [latest.accel?.x??0, latest.accel?.y??0, latest.accel?.z??0]);
    pushPoint(gyroChart,  ts, [latest.gyro?.x??0,  latest.gyro?.y??0,  latest.gyro?.z??0]);

    document.getElementById('c-temp').textContent   = latest.temp_c ?? '--';
    document.getElementById('c-gforce').textContent = latest.gforce ?? '--';
    document.getElementById('c-speed').textContent  = latest.gps?.speed_mph ?? '--';
    document.getElementById('c-alt').textContent    = latest.gps?.alt_m ?? '--';
    document.getElementById('c-sats').textContent   = latest.satellites ?? '--';
    document.getElementById('c-ts').textContent     = ts;

    // rebuild GPS track
    const latlngs = [];
    for (const d of data) {
        console.log(parseCoord(d.gps?.lat));
      const lat = parseCoord(d.gps?.lat);
      const lon = parseCoord(d.gps?.lon);
      if (lat !== null && lon !== null) {latlngs.push([lat, lon])};
    }
    
    if (latlngs.length) {
        
      trackLine.setLatLngs(latlngs);
      const last = latlngs[latlngs.length - 1];
      if (!hasGPS) { map.setView(last, 16); hasGPS = true; }
      else map.panTo(last);
      if (!marker) {
        marker = L.circleMarker(last, { radius:7, color:'#00e5ff', fillColor:'#00e5ff', fillOpacity:1 }).addTo(map);
      } else {
        marker.setLatLng(last);
      }
    }

    document.getElementById('raw-json').textContent = JSON.stringify(latest, null, 2);
  } catch(e) { console.warn(e); }
}

setInterval(poll, 1000);
poll();
</script>
</body>
</html>"""


@app.route("/")
def index():
    return render_template_string(DASHBOARD)


@app.route("/data", methods=["POST"])
def receive_data():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "invalid JSON"}), 400
    
    payload["server_time"] = datetime.datetime.now().isoformat(timespec="seconds")
    
    # 1. Write to file immediately (The "Sink")
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(payload) + "\n")
    
    # 2. Log to console (Optional)
    gps = payload.get("gps", {})
    print(f"[{payload.get('timestamp','?')}] Data Logged: temp={payload.get('temp_c')}C")
    
    return jsonify({"ok": True}), 200


@app.route("/history")
def get_history():
    """Reads the data back from the file instead of RAM"""
    data = []
    if LOG_FILE.exists():
        with LOG_FILE.open("r") as f:
            for line in f:
                if line.strip():
                    data.append(json.loads(line))
    
    # Return the last 100 entries (or all) to keep the response snappy
    return jsonify(data[-2000:]), 200

if __name__ == "__main__":
    print("ESP32 Telemetry Server -> http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)