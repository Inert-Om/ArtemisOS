import { useState } from 'react'
import heroImg from './assets/hero.png'
import reactLogo from './assets/react.svg'
import viteLogo from './assets/vite.svg'
import './App.css'

const postJSON = (url, payload) => fetch(
  url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload)
  }
).then(res => res.json())

const getJSON = url => fetch(url).then(res => res.json())


function App() {
  const [count, setCount] = useState(0)
  const [status, setstatus] = useState('Not Calculated')
  const [formData, setformData] = useState({
    starttime: '',
    endtime: '',
    lat: -89.9,
    long: 0.0
  })
  const handleChange = (e) => {
    const {name, value} = e.target;
    setformData((prev) => ({...prev, [name]:value}))
  }
  const handleSubmit = (e) => {
    e.preventDefault()
    postJSON('/api/data', formData).then(() => setstatus("Calculated"))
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
              <input type="date" name='starttime' value={formData.starttime} onChange={handleChange} required/>
            </label>
            <label>
              End Date:
              <input type="date" name='endtime' value={formData.endtime} onChange={handleChange} required/>
            </label>
            <label>
              Latitude -87 to -90:
              <input type="number" name="lat" step='any' min='-90' max='-87' value={formData.lat} onChange={handleChange} required/>
            </label>
            <label>
              Longitude -180 to 180:
              <input type="number" name="long" step='any' min='-180' max='180' value={formData.long} onChange={handleChange} required/>
            </label>
            <button type='submit'>Calculate</button>
          </form>
        </div>
        <button
          type="button"
          className="counter"
          onClick={() => setCount((count) => count + 1)}
        >
          Count is {count}
        </button>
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
