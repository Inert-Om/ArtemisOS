import { useState } from 'react'
import heroImg from './assets/hero.png'
import reactLogo from './assets/react.svg'
import viteLogo from './assets/vite.svg'
import './App.css'

const postJSON = (url, payload) =>
  fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then((res) => res.text())
    .then((text) => JSON.parse(text.replace(/\bNaN\b/g, 'null')));

const getJSON = url => fetch(url).then(res => res.text()).then((text) => JSON.parse(text.replace(/\bNaN\b/g, 'null')))

export async function fetchPlotData(pointIndex) {
  const response = await fetch(`/api/${pointIndex}/plotdata`)
  if (!response.ok) {
    throw new Error(`HTTP error: ${response.status}`)
  }

  const [nAngles, nHorizon] = response.headers.get("X-Row-Count").split(",").map(Number)

  const buffer = await response.arrayBuffer()
  let offset = 0

  const datetime_utc = new Float64Array(buffer, 0, nAngles)
  offset += nAngles * 8

  const angles = new Float32Array(buffer, offset, nAngles * 6)
  offset += nAngles * 6 * 4

  const az_deg = new Float32Array(buffer, offset, nHorizon)
  offset += nHorizon * 4

  const critical_deg = new Float32Array(buffer, offset, nHorizon)

  return {
    datetime_utc,
    SUN_Az: angles.subarray(0, nAngles),
    SUN_Elev: angles.subarray(nAngles, 2 * nAngles),
    SUN_Crit: angles.subarray(2 * nAngles, 3 * nAngles),
    EARTH_Az: angles.subarray(3 * nAngles, 4 * nAngles),
    EARTH_Elev: angles.subarray(4 * nAngles, 5 * nAngles),
    EARTH_Crit: angles.subarray(5 * nAngles, 6 * nAngles),
    az_deg,
    critical_deg,
  }
}

async function fetchTerrainData(pointIndex) {
  const response = await fetch(`/api/${pointIndex}/terrain`)
  if (!response.ok) {
    throw new Error(`HTTP error: ${response.status}`)
  }

  const demMeta = JSON.parse(response.headers.get("X-Meta"))
  const buffer = await response.arrayBuffer()
  let offset = 0;

  return demMeta.map(({ res_mpp, size, radius_px, range_m }) => {
    const flat = new Float32Array(buffer, offset, size * size);
    offset += size * size * 4;

    const grid2D = Array.from({ length: size }, (_, r) =>
      flat.subarray(r * size, (r + 1) * size)
    );

    return { res_mpp, size, radius_px, range_m, flat, grid2D };
  });
}

function App() {
  const [count, setCount] = useState(0)
  const [status, setstatus] = useState('Not Calculated')
  const [formData, setformData] = useState({
    starttime: '',
    endtime: '',
    lat: -90.0,
    long: 0.0
  })
  const [pointinfo, setpointinfo] = useState({})
  const [landingWindows, setlandingWindows] = useState([])
  const [plotangles, setplotangles] = useState({})
  const [terrains, setterrains] = useState([])

  const handleChange = (e) => {
    const { name, value } = e.target;
    setformData((prev) => ({ ...prev, [name]: value }))
  }
  const handleSubmit = async (e) => {
    e.preventDefault()
    setstatus("Calculating...")

    const pointData = await postJSON('/api/1/setpoint', formData)
    setpointinfo(pointData)

    const windowsData = await getJSON('/api/1/landingwindows')
    setlandingWindows(windowsData)

    const angleData = await fetchPlotData(1)
    setplotangles(angleData)

    const terraindata = await fetchTerrainData(1)
    setterrains(terraindata)

    setstatus("Calculated")
  }

  return (
    <>
      <section id="center">
        <div className="hero">
          <img src={heroImg} className="base" width="170" height="179" alt="" />
          <img src={reactLogo} className="framework" alt="React logo" />
          <img src={viteLogo} className="vite" alt="Vite logo" />
        </div>
        <div>
          <h1>Get started, {status}</h1>
          <p>
            Edit <code>src/App.jsx</code> and save to test <code>HMR</code>
          </p>
        </div>
        <div>
          <form onSubmit={handleSubmit}>
            <label>
              Start Date:
              <input type="date" name='starttime' value={formData.starttime} onChange={handleChange} required />
            </label>
            <label>
              End Date:
              <input type="date" name='endtime' value={formData.endtime} onChange={handleChange} required />
            </label>
            <label>
              Latitude -87 to -90:
              <input type="number" name="lat" step='any' min='-90' max='-65' value={formData.lat} onChange={handleChange} required />
            </label>
            <label>
              Longitude -180 to 180:
              <input type="number" name="long" step='any' min='-180' max='180' value={formData.long} onChange={handleChange} required />
            </label>
            <button type='submit'>Calculate</button>
          </form>
          <button onClick={() => getJSON('/api/1/deletepoint').then((res_text) => setstatus(res_text.status))}>Delete Point</button>
        </div>
        <div>
          <h3>Information about point</h3>
          <pre>{JSON.stringify(pointinfo, null, 2)}</pre>
        </div>
        <div>
          <h3>Information about landing windows on that point in given time</h3>
          <pre>{JSON.stringify(landingWindows, null, 2)}</pre>
        </div>
        <div>
          <h3>Plotting information like angles and horizon profile</h3>
          {plotangles.datetime_utc && (
            <pre>
              {JSON.stringify(
                {
                  totalTimeRows: plotangles.datetime_utc.length,
                  firstTime: new Date(plotangles.datetime_utc[0]).toISOString(),
                  SUN_Elev_sample: Array.from(plotangles.SUN_Elev.slice(0, 5)),
                  horizonPoints: plotangles.az_deg.length,
                  critical_deg_sample: Array.from(plotangles.critical_deg.slice(0, 5)),
                },
                null,
                2
              )}
            </pre>
          )}
        </div>
        <div>
          <h3>Terrain Data</h3>
          {terrains.length > 0 && (
            <pre>
              {JSON.stringify(
                terrains.map(({ res_mpp, size, radius_px, range_m, flat }) => ({
                  res_mpp,
                  size,
                  radius_px,
                  range_m,
                  totalPixels: flat.length,
                  sample: Array.from(flat.slice(0, 5)),
                })),
                null,
                2
              )}
            </pre>
          )}
        </div>
      </section>

      <div className="ticks"></div>

      <section id="next-steps">
        <div id="docs">
          <svg className="icon" role="presentation" aria-hidden="true">
            <use href="/icons.svg#documentation-icon"></use>
          </svg>
          <h2>Documentation</h2>
          <p>Your questions, answered</p>
          <ul>
            <li>
              <a href="https://vite.dev/" target="_blank">
                <img className="logo" src={viteLogo} alt="" />
                Explore Vite
              </a>
            </li>
            <li>
              <a href="https://react.dev/" target="_blank">
                <img className="button-icon" src={reactLogo} alt="" />
                Learn more
              </a>
            </li>
          </ul>
        </div>
        <div id="social">
          <svg className="icon" role="presentation" aria-hidden="true">
            <use href="/icons.svg#social-icon"></use>
          </svg>
          <h2>Connect with us</h2>
          <p>Join the Vite community</p>
          <ul>
            <li>
              <a href="https://github.com/vitejs/vite" target="_blank">
                <svg
                  className="button-icon"
                  role="presentation"
                  aria-hidden="true"
                >
                  <use href="/icons.svg#github-icon"></use>
                </svg>
                GitHub
              </a>
            </li>
            <li>
              <a href="https://chat.vite.dev/" target="_blank">
                <svg
                  className="button-icon"
                  role="presentation"
                  aria-hidden="true"
                >
                  <use href="/icons.svg#discord-icon"></use>
                </svg>
                Discord
              </a>
            </li>
            <li>
              <a href="https://x.com/vite_js" target="_blank">
                <svg
                  className="button-icon"
                  role="presentation"
                  aria-hidden="true"
                >
                  <use href="/icons.svg#x-icon"></use>
                </svg>
                X.com
              </a>
            </li>
            <li>
              <a href="https://bsky.app/profile/vite.dev" target="_blank">
                <svg
                  className="button-icon"
                  role="presentation"
                  aria-hidden="true"
                >
                  <use href="/icons.svg#bluesky-icon"></use>
                </svg>
                Bluesky
              </a>
            </li>
          </ul>
        </div>
      </section>

      <div className="ticks"></div>
      <section id="spacer"></section>
    </>
  )
}

export default App
