"""Caramel Studio — the Night Train. A local web interface for Caramel-2.

Run: .venv/bin/python studio.py [--port 7860]
Open http://127.0.0.1:7860 — everything stays on this Mac, fully offline.
Design notes: STUDIO_DESIGN.md. The original minimal page is web.py.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import soundfile as sf

from caramel import OUT_DIR, VOICES, CaramelEngine

MAX_REQUEST_BYTES = 1_000_000
TONES = ("normal", "thinking", "happy", "excited", "serious", "shout")

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Night Train — Caramel Studio</title>
<style>
  :root{
    --night:#141E33; --night-2:#0D1526; --paper:#FBF3E2; --paper-2:#F3E9CF;
    --ink:#2A2118; --ink-soft:#6B5B45; --sky:#B9C7DE; --sky-dim:#8FA3C0;
    --amber:#E9A13B; --brass:#C9973F; --red:#E0584F;
    --cab:#1E332B; --cab-line:#33544A;
    --serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;
    --sans:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,Arial,sans-serif;
  }
  *{box-sizing:border-box}
  html{background:var(--night-2)}
  body{margin:0;background:var(--night);color:#EEF2F8;font-family:var(--sans);
    -webkit-font-smoothing:antialiased;overflow-x:hidden}
  #stars{position:fixed;inset:0;z-index:0;pointer-events:none}
  #stars i{position:absolute;border-radius:50%;background:#DCE7F5}
  .page{position:relative;z-index:1;max-width:1060px;margin:0 auto;padding:54px 26px 90px}
  button{font-family:inherit}
  button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible{
    outline:3px solid var(--amber);outline-offset:3px}
  ::selection{background:var(--amber);color:var(--night-2)}

  /* ---------- Destination board header ---------- */
  header{position:relative}
  .moon{position:absolute;top:-14px;right:6px;width:96px;height:96px;border-radius:50%;
    background:#F5EBC8;box-shadow:0 0 60px rgba(245,235,200,.35);pointer-events:none}
  .moon::before,.moon::after{content:"";position:absolute;border-radius:50%;background:rgba(180,160,110,.35)}
  .moon::before{width:20px;height:20px;left:20px;top:28px}
  .moon::after{width:13px;height:13px;left:54px;top:56px}
  h1{font-family:var(--serif);font-weight:600;font-size:clamp(52px,9vw,92px);
    line-height:.98;letter-spacing:-.02em;margin:0;max-width:9ch}
  h1 em{font-weight:400}
  .intro{color:var(--sky);font-size:18px;line-height:1.65;max-width:56ch;margin:20px 0 0}
  .board{margin-top:30px;border:1.5px solid rgba(201,151,63,.55);background:rgba(13,21,38,.72);
    padding:16px 20px;display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;max-width:640px}
  .board .dest{font-family:var(--serif);font-size:21px;color:#F5EBC8}
  .board .dots{flex:1;border-bottom:2px dotted rgba(201,151,63,.6);min-width:40px;transform:translateY(-4px)}
  .board .when{font-family:var(--serif);font-style:italic;color:var(--sky);font-size:16px}
  .herocta{display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin-top:26px}
  .bigplay{background:var(--amber);color:#2A1A03;border:0;border-radius:8px;cursor:pointer;
    padding:18px 34px;font-size:19px;font-weight:800;letter-spacing:.01em;
    box-shadow:0 10px 28px rgba(233,161,59,.35)}
  .bigplay:hover{background:#F2B25C}
  .herocta .hint{color:var(--sky);font-size:15px;line-height:1.55;max-width:38ch}
  .loco-wrap{margin-top:34px;max-width:760px}
  .loco-wrap svg{display:block;width:100%;height:auto}

  /* ---------- The track & stations ---------- */
  .trackwrap{position:relative;margin-top:26px;padding:18px 0 10px}
  .spine{position:absolute;top:0;bottom:0;left:50%;width:0;border-left:3px dashed rgba(233,161,59,.45);
    transform:translateX(-50%);z-index:0}
  .trainmarker{position:absolute;left:50%;top:40px;width:58px;z-index:4;pointer-events:none;
    transform:translate(-50%,-50%);transition:opacity .4s}
  .trainmarker svg{display:block;width:100%;height:auto;filter:drop-shadow(0 4px 10px rgba(0,0,0,.5))}
  .trainmarker .steam{position:absolute;left:8px;top:-6px;width:10px;height:10px;border-radius:50%;
    background:rgba(245,235,200,.0)}
  .trainmarker.moving .steam{animation:puff 1.6s ease-out infinite}
  @keyframes puff{0%{transform:translate(0,0) scale(.5);opacity:0}
    25%{opacity:.85}100%{transform:translate(-26px,-34px) scale(1.9);opacity:0}}
  .station{position:relative;width:50%;padding:10px 58px 20px 0}
  .station:nth-child(even){margin-left:50%;padding:10px 0 20px 58px}
  .sdot{position:absolute;top:34px;width:28px;height:28px;border-radius:50%;z-index:3;
    background:var(--brass);border:3px solid var(--night);color:#2A1A03;font-weight:800;
    font-size:13px;display:flex;align-items:center;justify-content:center;font-family:var(--serif)}
  .station:nth-child(odd) .sdot{right:-14px}
  .station:nth-child(even) .sdot{left:-14px}
  .station.active .sdot{background:var(--amber);box-shadow:0 0 0 6px rgba(233,161,59,.25)}
  .bubble{position:relative;background:var(--paper);color:var(--ink);border-radius:4px;
    padding:24px 26px 18px;box-shadow:0 16px 36px rgba(3,7,17,.45)}
  .station:nth-child(odd) .bubble{transform:rotate(-1.1deg)}
  .station:nth-child(even) .bubble{transform:rotate(.9deg)}
  .station.active .bubble{transform:rotate(0) scale(1.02);outline:3px solid var(--amber)}
  .bubble::before{content:"";position:absolute;top:-13px;left:50%;width:92px;height:24px;
    background:rgba(233,161,59,.5);transform:translateX(-50%) rotate(-2deg)}
  .station:nth-child(even) .bubble::before{transform:translateX(-50%) rotate(2deg)}
  .speaker{font-size:12.5px;font-weight:700;letter-spacing:.22em;text-transform:uppercase;color:#9A6314}
  .line{font-family:var(--serif);font-size:22px;line-height:1.45;margin:9px 0 6px}
  .said{font-family:var(--serif);font-style:italic;color:var(--ink-soft);font-size:15px}
  .wavec{width:100%;height:36px;display:block;margin:12px 0 4px}
  .actions{display:flex;gap:20px;align-items:center;margin-top:8px;flex-wrap:wrap}
  .playstop{background:none;border:0;color:#9A4A08;font-weight:800;font-size:15px;
    padding:4px 2px;cursor:pointer;text-decoration:underline;text-underline-offset:4px}
  .playstop:hover{color:#C25E02}
  .actions a{color:var(--ink-soft);font-size:13.5px}
  .actions a:hover{color:var(--ink)}

  /* ---------- Engine cab composer ---------- */
  .cab{position:relative;margin-top:44px;background:var(--cab);border:2px solid var(--brass);
    border-radius:16px;padding:34px 34px 28px;box-shadow:inset 0 0 0 6px rgba(0,0,0,.18),0 24px 50px rgba(3,7,17,.5)}
  .cab h2{font-family:var(--serif);font-weight:600;font-size:34px;margin:0 0 6px;color:#F5EBC8}
  .cab .sub{color:#A9C4B6;font-size:15.5px;line-height:1.6;max-width:58ch;margin:0 0 20px}
  .ticket{width:100%;min-height:118px;resize:vertical;background:var(--paper);color:var(--ink);
    border:0;border-radius:3px;box-shadow:0 10px 26px rgba(0,0,0,.35);transform:rotate(-.4deg);
    font-family:var(--serif);font-size:21px;line-height:1.55;padding:22px 24px}
  .ticket::placeholder{color:#9A8A6E}
  .meta{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;
    color:#A9C4B6;font-size:13.5px;margin-top:12px}
  .meta .warn{color:var(--amber)}
  .insertrow{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
  .chip{background:transparent;color:#CFE0D4;border:1px solid rgba(201,151,63,.6);border-radius:999px;
    padding:6px 14px;font-size:13.5px;cursor:pointer}
  .chip:hover{border-color:var(--amber);color:#fff}
  .cabgrid{display:grid;grid-template-columns:250px 1fr 1fr;gap:26px;margin-top:26px;align-items:start}
  .cabgrid .cap{display:block;color:#A9C4B6;font-size:14.5px;margin-bottom:12px}
  /* Points switch */
  .switch{position:relative;width:238px;height:56px;border:2px solid var(--brass);border-radius:999px;
    background:var(--night-2);overflow:hidden}
  .switch button{position:absolute;top:0;width:50%;height:100%;background:none;border:0;cursor:pointer;
    color:var(--sky);font-family:var(--serif);font-size:16.5px;z-index:2;padding:0 6px}
  .switch button:first-child{left:0}.switch button:last-child{right:0}
  .switch button.sel{color:#2A1A03;font-weight:700}
  .knob{position:absolute;top:4px;left:4px;width:calc(50% - 8px);height:44px;border-radius:999px;
    background:var(--amber);z-index:1;transition:transform .35s cubic-bezier(.6,-.2,.3,1.4)}
  .switch.right .knob{transform:translateX(100%)}
  .switchnote{color:#A9C4B6;font-size:13.5px;margin-top:10px;line-height:1.5;max-width:26ch}
  /* Tone dial */
  .dialrow{display:flex;align-items:center;gap:18px}
  .dial{position:relative;width:94px;height:94px;border-radius:50%;flex:none;cursor:pointer;
    background:radial-gradient(circle at 35% 30%,#3A5A4C,#16281F 72%);border:3px solid var(--brass);
    box-shadow:inset 0 0 0 5px rgba(0,0,0,.25),0 8px 20px rgba(0,0,0,.4)}
  .needle{position:absolute;left:calc(50% - 2px);bottom:50%;width:4px;height:36px;border-radius:2px;
    background:var(--amber);transform-origin:50% 100%;transition:transform .35s cubic-bezier(.6,-.2,.3,1.4)}
  .dial::after{content:"";position:absolute;left:50%;top:50%;width:14px;height:14px;border-radius:50%;
    background:var(--brass);transform:translate(-50%,-50%)}
  .tonename{font-family:var(--serif);font-style:italic;font-size:31px;color:#F5EBC8;line-height:1.1;text-transform:capitalize}
  .tonehint{color:#A9C4B6;font-size:13px;margin-top:4px}
  /* Quality / seed */
  input[type=number]{font:inherit;font-size:14.5px;color:#EEF2F8;background:var(--night-2);
    border:1px solid rgba(185,199,222,.4);border-radius:6px;padding:9px 11px;width:112px}
  .qbtn{background:none;border:0;color:#A9C4B6;font-size:14.5px;padding:8px 3px;cursor:pointer}
  .qbtn.sel{color:var(--amber);font-weight:700;text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:6px}
  .leverrow{display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin-top:30px}
  .lever{background:var(--amber);color:#2A1A03;border:0;border-radius:8px;cursor:pointer;
    padding:17px 32px;font-size:18px;font-weight:800;transform-origin:12% 90%;
    box-shadow:0 12px 26px rgba(0,0,0,.4)}
  .lever:hover:not(:disabled){background:#F2B25C}
  .lever.pulling{transform:rotate(-7deg)}
  .lever:disabled{opacity:.6;cursor:wait}
  #status{color:#CFE0D4;font-size:15px;line-height:1.55;max-width:52ch}
  #status.error{color:#FF9A94}
  #status.ok{color:#8FE3B8}
  .spin{display:inline-block;width:13px;height:13px;border-radius:50%;border:2px solid rgba(207,224,212,.4);
    border-top-color:var(--amber);animation:sp .8s linear infinite;vertical-align:-2px;margin-right:7px}
  @keyframes sp{to{transform:rotate(360deg)}}

  /* ---------- Parcels office ---------- */
  .parcels{margin-top:70px}
  .parcels h2{font-family:var(--serif);font-weight:600;font-size:36px;margin:0 0 8px}
  .parcels .sub{color:var(--sky);line-height:1.6;max-width:58ch;margin:0 0 8px}
  .parcels input[type=search]{width:100%;font:inherit;font-size:15px;color:#EEF2F8;background:var(--night-2);
    border:1px solid rgba(185,199,222,.35);border-radius:6px;padding:11px 14px;margin:14px 0 24px}
  .tags{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:22px}
  .tag{position:relative;background:var(--paper-2);color:var(--ink);border-radius:4px;padding:26px 18px 15px;
    box-shadow:0 12px 26px rgba(3,7,17,.4)}
  .tag:nth-child(3n+1){transform:rotate(-1.6deg)}
  .tag:nth-child(3n+2){transform:rotate(1.1deg)}
  .tag:nth-child(3n){transform:rotate(-.5deg)}
  .tag::before{content:"";position:absolute;top:9px;left:50%;width:13px;height:13px;border-radius:50%;
    background:var(--night);box-shadow:inset 0 0 0 2px var(--brass);transform:translateX(-50%)}
  .tag.sel{outline:3px solid var(--amber);transform:rotate(0)}
  .tagtitle{font-family:var(--serif);font-size:17.5px;line-height:1.4;min-height:48px;margin-top:6px}
  .tagmeta{display:flex;justify-content:space-between;align-items:center;margin-top:10px}
  .tagmeta .dur{color:var(--ink-soft);font-size:13px;font-variant-numeric:tabular-nums}
  .tagmeta button{background:none;border:0;color:#9A4A08;font-weight:800;font-size:14px;cursor:pointer;
    text-decoration:underline;text-underline-offset:4px;padding:2px}
  .tagmeta a{color:var(--ink-soft);font-size:13px}
  .empty{color:var(--sky-dim);font-size:15px;line-height:1.6}
  footer{margin-top:76px;border-top:2px dashed rgba(201,151,63,.5);padding-top:22px;
    color:var(--sky-dim);font-size:14px;line-height:1.65;max-width:62ch}
  footer b{color:var(--sky);font-family:var(--serif);font-weight:600}
  audio{display:none}
  @media (max-width:820px){
    .cabgrid{grid-template-columns:1fr}
    .moon{width:64px;height:64px}
  }
  @media (max-width:700px){
    .page{padding:38px 18px 70px}
    .spine{left:24px}
    .trainmarker{left:24px;width:44px}
    .station,.station:nth-child(even){width:100%;margin-left:0;padding:10px 0 24px 54px}
    .station .sdot,.station:nth-child(odd) .sdot,.station:nth-child(even) .sdot{left:11px;right:auto}
    .station:nth-child(odd) .bubble,.station:nth-child(even) .bubble{transform:rotate(-.6deg)}
    .station.active .bubble{transform:scale(1.01)}
    .cab{padding:26px 20px 22px}
    .switch{width:100%;max-width:300px}
  }
  @media (prefers-reduced-motion:reduce){
    *,*::before,*::after{animation:none!important;transition:none!important}
  }
</style>
</head>
<body>
<div id="stars" aria-hidden="true"></div>
<div class="page">
  <header>
    <div class="moon" aria-hidden="true"></div>
    <h1>The Night <em>Train</em></h1>
    <p class="intro">Caramel Studio, where a typed line becomes a stop on a story.
      The narrator tells it, the Moon answers it, and the little train runs the whole line.</p>
    <div class="board" aria-label="Journey details">
      <span class="dest">Milo and the Night Train</span>
      <span class="dots"></span>
      <span class="when" id="boardwhen">ten stops, being counted</span>
    </div>
    <div class="herocta">
      <button type="button" class="bigplay" id="journeybtn">Play the whole story</button>
      <p class="hint">Ten short lines, two voices. The train follows along, stop by stop.
        Or play any single stop on the line below.</p>
    </div>
    <div class="loco-wrap" aria-hidden="true">
      <svg viewBox="0 0 760 130" role="img">
        <g fill="#24344F">
          <rect x="70" y="52" width="300" height="46" rx="21"/>
          <rect x="372" y="34" width="92" height="64" rx="8"/>
          <rect x="398" y="44" width="34" height="26" rx="3" fill="#E9A13B"/>
          <rect x="96" y="22" width="16" height="34" rx="3"/>
          <rect x="168" y="30" width="30" height="16" rx="8"/>
          <rect x="250" y="30" width="30" height="16" rx="8"/>
          <rect x="44" y="70" width="34" height="30" rx="6"/>
          <rect x="472" y="66" width="86" height="32" rx="6"/>
          <rect x="566" y="66" width="86" height="32" rx="6"/>
          <rect x="660" y="66" width="70" height="32" rx="6"/>
        </g>
        <g fill="#141E33" stroke="#E9A13B" stroke-width="3">
          <circle cx="120" cy="106" r="15"/><circle cx="210" cy="106" r="15"/>
          <circle cx="305" cy="106" r="15"/><circle cx="415" cy="106" r="17"/>
          <circle cx="510" cy="106" r="12"/><circle cx="610" cy="106" r="12"/><circle cx="695" cy="106" r="12"/>
        </g>
        <path d="M8 122 H752" stroke="#C9973F" stroke-width="3"/>
        <g stroke="#C9973F" stroke-width="4" opacity=".8">
          <path d="M60 122v8M130 122v8M200 122v8M270 122v8M340 122v8M410 122v8M480 122v8M550 122v8M620 122v8M690 122v8"/>
        </g>
        <g fill="#F5EBC8" opacity=".85">
          <circle cx="104" cy="12" r="6"/><circle cx="82" cy="2" r="4"/><circle cx="128" cy="4" r="5"/>
        </g>
      </svg>
    </div>
  </header>

  <section aria-label="The story, stop by stop">
    <div class="trackwrap" id="trackwrap">
      <div class="spine" aria-hidden="true"></div>
      <div class="trainmarker" id="train" aria-hidden="true">
        <span class="steam"></span>
        <svg viewBox="0 0 64 34">
          <g fill="#E9A13B">
            <rect x="6" y="12" width="30" height="13" rx="6"/>
            <rect x="37" y="7" width="15" height="18" rx="3"/>
            <rect x="41" y="10" width="7" height="6" fill="#141E33"/>
            <rect x="10" y="4" width="5" height="10" rx="1"/>
            <rect x="1" y="17" width="9" height="9" rx="2"/>
          </g>
          <g fill="#141E33"><circle cx="14" cy="28" r="4.5"/><circle cx="27" cy="28" r="4.5"/><circle cx="45" cy="28" r="4.5"/></g>
        </svg>
      </div>
      <div id="stations"></div>
    </div>
  </section>

  <section class="cab" aria-label="Engine cab, add a line">
    <h2>The engine cab</h2>
    <p class="sub">The end of the line is where new stops are built. Write the next line
      of the story, choose who speaks it, turn the dial, and pull the lever.
      It will join the track and play.</p>

    <textarea class="ticket" id="text" placeholder="Quote the line here, exactly as it should be spoken&hellip;">Um... hello, moon? <p:200> Are you awake up there too?</textarea>
    <div class="meta"><span id="count">0 words</span><span id="longwarn" class="warn"></span></div>

    <div class="insertrow" id="inserts">
      <button type="button" class="chip" data-insert=" <p:200> ">pause 200ms</button>
      <button type="button" class="chip" data-insert=" <p:500> ">pause 500ms</button>
      <button type="button" class="chip" data-insert=" <p:900> ">pause 900ms</button>
      <button type="button" class="chip" data-insert="um, ">um,</button>
      <button type="button" class="chip" data-insert="...">...</button>
      <button type="button" class="chip" data-insert="I... I ">I... I</button>
      <button type="button" class="chip" data-sample="moon">try the Moon&rsquo;s line</button>
      <button type="button" class="chip" data-sample="bedtime">try the opening line</button>
    </div>

    <div class="cabgrid">
      <div>
        <span class="cap">Who is speaking</span>
        <div class="switch" id="voices">
          <div class="knob" aria-hidden="true"></div>
          <button type="button" class="sel" data-voice="caramel-2-female" aria-pressed="true">Narrator</button>
          <button type="button" data-voice="caramel-2-male" aria-pressed="false">The Moon</button>
        </div>
        <p class="switchnote" id="voicenote">The female voice tells the story.</p>
      </div>
      <div>
        <span class="cap">How they say it</span>
        <div class="dialrow">
          <button type="button" class="dial" id="dial" aria-label="Tone dial. Activate to change tone.">
            <span class="needle" id="needle"></span>
          </button>
          <div>
            <div class="tonename" id="tonename">Normal</div>
            <div class="tonehint">Turn the brass dial</div>
          </div>
        </div>
      </div>
      <div>
        <span class="cap">Care taken</span>
        <div>
          <button type="button" class="qbtn" data-best="1">Fast, one take</button>
          <button type="button" class="qbtn sel" data-best="4">Cleanest of four</button>
        </div>
        <span class="cap" style="margin-top:16px">Seed</span>
        <span style="display:inline-flex;gap:8px;align-items:center">
          <input type="number" id="seed" value="697" min="0" max="4294967295">
          <button type="button" class="chip" id="randseed">new seed</button>
        </span>
      </div>
    </div>

    <div class="leverrow">
      <button type="button" class="lever" id="go">Pull the lever — generate voice</button>
      <span id="status" role="status" aria-live="polite">Ready at the cab.</span>
    </div>
  </section>

  <section class="parcels" aria-label="Library of recordings">
    <h2>The parcels office</h2>
    <p class="sub">Every other recording on this Mac, tied up as luggage tags.
      Choose a tag and it plays here, on its own journey.</p>
    <input type="search" id="search" placeholder="Search the parcels" aria-label="Search recordings">
    <div class="tags" id="list"><p class="empty">Loading your recordings.</p></div>
  </section>

  <footer><b>Keep this ticket.</b> Recordings are WAV files in the generations folder
    on this Mac and nothing is uploaded anywhere. If a line sounds wrong, pull the lever again —
    a new seed gives a new take, and the old one stays in the parcels office.</footer>
</div>
<audio id="player" preload="metadata"></audio>

<script>
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const STORY = [
  {file:'story_01.wav', voice:'caramel-2-female', tone:'normal',   text:"Once upon a time... <p:500> well, just last Tuesday, actually, Milo couldn't fall asleep."},
  {file:'story_02.wav', voice:'caramel-2-male',   tone:'thinking', text:"Um... hello, moon? <p:200> Are you awake up there too?"},
  {file:'story_03.wav', voice:'caramel-2-female', tone:'happy',    text:"And right on cue, the moon answered with a tiny, silvery hum."},
  {file:'story_04.wav', voice:'caramel-2-male',   tone:'happy',    text:"Hop aboard then, Milo. <p:500> We're collecting lost sleepy dreams tonight."},
  {file:'story_05.wav', voice:'caramel-2-female', tone:'normal',   text:"So Milo tiptoed past the hallway clock, which was ticking... very, very quietly."},
  {file:'story_06.wav', voice:'caramel-2-male',   tone:'thinking', text:"Hold on... <p:200> I think I hear a dream hiding behind that star."},
  {file:'story_07.wav', voice:'caramel-2-female', tone:'normal',   text:"It was a small dream, shaped like a warm bunny, dreaming of a carrot-shaped moon."},
  {file:'story_08.wav', voice:'caramel-2-male',   tone:'happy',    text:"Come here, little dream. <p:500> Time to take you home."},
  {file:'story_09.wav', voice:'caramel-2-female', tone:'normal',   text:"And Milo carried it all the way back to bed, <p:900> tucked it in, and closed his eyes."},
  {file:'story_10.wav', voice:'caramel-2-female', tone:'normal',   text:"Goodnight, Milo. Goodnight, little dream. <p:900> Sweet dreams... to you too."},
];
const TONES = ['normal','thinking','happy','excited','serious','shout'];
const SAID = {normal:'in a normal voice', thinking:'thinking aloud', happy:'happily', excited:'in excitement', serious:'seriously', shout:'calling out'};
const NUMWORDS = ['one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen','twenty'];

let additions = [];
try { additions = JSON.parse(localStorage.getItem('caramel-journey-additions') || '[]'); } catch(e) { additions = []; }
function saveAdditions(){ try { localStorage.setItem('caramel-journey-additions', JSON.stringify(additions)); } catch(e){} }
function journey(){ return STORY.concat(additions); }

let voice = 'caramel-2-female', toneIdx = 0, bestOf = 4;
let durations = {}, peakCache = new Map(), items = [];
let mode = 'idle', activeIdx = -1, currentFile = null;
const player = $('#player');

function esc(s){ return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function displayText(t){ return t.replace(/<p:\d+>/g, ' ... ').replace(/\s+/g,' ').trim(); }
function speakerName(v){ return v === 'caramel-2-male' ? 'The Moon' : 'The Narrator'; }
function fmt(s){ if (!isFinite(s) || s < 0) s = 0; return Math.floor(s/60) + ':' + String(Math.floor(s%60)).padStart(2,'0'); }

/* Stars */
(function(){
  const box = $('#stars'), frag = document.createDocumentFragment();
  for (let i=0;i<110;i++){
    const s = document.createElement('i');
    const sz = Math.random() < .85 ? 2 : 3;
    s.style.cssText = 'left:'+(Math.random()*100)+'%;top:'+(Math.random()*100)+'%;width:'+sz+'px;height:'+sz+'px;opacity:'+(0.25+Math.random()*0.6);
    frag.appendChild(s);
  }
  box.appendChild(frag);
})();

/* Stations */
function stationHTML(st, i){
  return `<article class="station" data-idx="${i}">
    <span class="sdot" aria-hidden="true">${i+1}</span>
    <div class="bubble">
      <div class="speaker">${esc(speakerName(st.voice))}</div>
      <p class="line">&ldquo;${esc(displayText(st.text))}&rdquo;</p>
      <span class="said">— said ${esc(SAID[st.tone] || 'just said')}</span>
      <canvas class="wavec" aria-hidden="true"></canvas>
      <div class="actions">
        <button type="button" class="playstop" data-station="${i}">Play this stop</button>
        <a href="/generations/${encodeURIComponent(st.file)}" download="${esc(st.file)}">Download</a>
      </div>
    </div>
  </article>`;
}
function drawStation(i, prog){
  const el = document.querySelector('.station[data-idx="'+i+'"] canvas');
  if (!el) return;
  const st = journey()[i]; if (!st) return;
  const dpr = window.devicePixelRatio || 1;
  const w = el.clientWidth, h = el.clientHeight; if (!w) return;
  if (el.width !== Math.round(w*dpr)) { el.width = Math.round(w*dpr); el.height = Math.round(h*dpr); }
  const c = el.getContext('2d'); c.setTransform(dpr,0,0,dpr,0,0); c.clearRect(0,0,w,h);
  const peaks = peakCache.get(st.file), mid = h/2, x = prog*w;
  c.fillStyle = 'rgba(42,33,24,.25)'; c.fillRect(0, mid, w, 1);
  if (!peaks) { c.beginPath(); c.arc(w/2, mid, 2.5, 0, 7); c.fillStyle = '#9A6314'; c.fill(); return; }
  const n = peaks.length, bw = w/n;
  for (let k=0;k<n;k++){
    const bh = Math.max(1.5, peaks[k]*(h*0.46));
    c.fillStyle = (k*bw <= x) ? '#B45309' : 'rgba(42,33,24,.38)';
    c.fillRect(k*bw + bw*0.2, mid-bh, Math.max(1.2, bw*0.6), bh*2);
  }
}
async function loadPeaks(file){
  if (peakCache.has(file) || !file) return;
  try {
    const res = await fetch('/api/peaks/' + encodeURIComponent(file));
    if (!res.ok) return;
    const data = await res.json();
    peakCache.set(file, data.peaks || []);
  } catch(e){ return; }
  const idx = journey().findIndex(s => s.file === file);
  if (idx >= 0) drawStation(idx, (mode !== 'idle' && activeIdx === idx && player.duration) ? player.currentTime/player.duration : 0);
}
function renderStations(){
  $('#stations').innerHTML = journey().map(stationHTML).join('');
  journey().forEach((st, i) => { loadPeaks(st.file); });
  markActive(); positionTrain(0);
  requestAnimationFrame(() => journey().forEach((_, i) => drawStation(i, stationProgress(i))));
}
function stationProgress(i){
  if (activeIdx !== i) return (mode === 'journey' && i < activeIdx) ? 1 : 0;
  return player.duration ? Math.min(1, player.currentTime/player.duration) : 0;
}
function markActive(){
  $$('.station').forEach(el => el.classList.toggle('active', Number(el.dataset.idx) === activeIdx && mode !== 'parcel'));
  $$('.playstop').forEach(b => {
    const i = Number(b.dataset.station);
    b.textContent = (mode !== 'idle' && i === activeIdx && !player.paused) ? 'Pause this stop' : 'Play this stop';
  });
  $('#journeybtn').textContent = (mode === 'journey' && !player.paused) ? 'Pause the story' : 'Play the whole story';
  $$('.tag').forEach(t => t.classList.toggle('sel', mode === 'parcel' && t.dataset.file === currentFile));
}
function stationCenter(i){
  const el = document.querySelector('.station[data-idx="'+i+'"]');
  const wrap = $('#trackwrap');
  if (!el || !wrap) return 40;
  return el.offsetTop + 48;
}
function positionTrain(progWithin){
  const train = $('#train'), J = journey();
  if (mode === 'parcel' || !J.length) { train.style.opacity = '0'; return; }
  train.style.opacity = '1';
  let i = Math.max(0, activeIdx), y = stationCenter(i);
  if (mode === 'journey' && i < J.length - 1) y = y + (stationCenter(i+1) - y) * (progWithin || 0);
  train.style.top = y + 'px';
  train.classList.toggle('moving', !player.paused && mode !== 'idle');
}
function scrollToStation(i){
  const el = document.querySelector('.station[data-idx="'+i+'"]');
  if (el) el.scrollIntoView({behavior: reduced ? 'auto' : 'smooth', block:`center`});
}
function setSource(file){
  const url = '/generations/' + encodeURIComponent(file);
  if (player.dataset.file !== file) { player.src = url; player.dataset.file = file; }
  loadPeaks(file);
}
function playStation(i, scroll){
  const J = journey(), st = J[i]; if (!st) return;
  if (mode === 'station' && activeIdx === i && !player.paused) { player.pause(); return; }
  if (mode === 'station' && activeIdx === i && player.paused && player.dataset.file === st.file) { player.play().catch(()=>{}); return; }
  mode = 'station'; activeIdx = i; currentFile = st.file;
  setSource(st.file); player.currentTime = 0; player.play().catch(()=>{});
  markActive(); positionTrain(0);
  if (scroll !== false) scrollToStation(i);
}
function playJourney(){
  if (mode === 'journey' && !player.paused) { player.pause(); return; }
  if (mode === 'journey' && player.paused) { player.play().catch(()=>{}); return; }
  const J = journey(); if (!J.length) return;
  mode = 'journey'; activeIdx = 0; currentFile = J[0].file;
  setSource(J[0].file); player.currentTime = 0; player.play().catch(()=>{});
  markActive(); positionTrain(0); scrollToStation(0);
}
$('#journeybtn').onclick = playJourney;
$('#stations').addEventListener('click', e => {
  const b = e.target.closest('[data-station]');
  if (b) playStation(Number(b.dataset.station));
});
player.addEventListener('play', () => { markActive(); positionTrain(player.duration ? player.currentTime/player.duration : 0); });
player.addEventListener('pause', () => { markActive(); positionTrain(0); });
player.addEventListener('ended', () => {
  if (mode === 'journey') {
    const done = activeIdx;
    drawStation(done, 1);
    if (activeIdx < journey().length - 1) {
      activeIdx++; currentFile = journey()[activeIdx].file;
      setSource(currentFile); player.currentTime = 0; player.play().catch(()=>{});
      markActive(); scrollToStation(activeIdx);
    } else { mode = 'idle'; activeIdx = -1; markActive(); }
  } else { markActive(); }
});
player.addEventListener('timeupdate', () => {
  if (activeIdx >= 0 && mode !== 'parcel') drawStation(activeIdx, stationProgress(activeIdx));
  if (mode !== 'idle' && mode !== 'parcel') positionTrain(player.duration ? player.currentTime/player.duration : 0);
});
window.addEventListener('resize', () => { journey().forEach((_,i) => drawStation(i, stationProgress(i))); positionTrain(0); });

function totalJourney(){ return journey().reduce((a,s) => a + (durations[s.file] || 0), 0); }
function updateBoard(){
  const n = journey().length, t = totalJourney();
  const stops = NUMWORDS[n-1] || n;
  $('#boardwhen').textContent = stops + (n === 1 ? ' stop' : ' stops') + (t ? ', ' + fmt(t) + ' of listening' : '');
}
function prettyTitle(name){
  if (name === 'milo_and_the_night_train.wav') return ['The whole story', 'Every stop, joined into one recording.'];
  const m = name.match(/^story_(\d+)\.wav$/);
  if (m) return ['Story stop ' + Number(m[1]), ''];
  const g = name.match(/^caramel-2-(female|male)_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})\.wav$/);
  if (g) {
    const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    return [(g[1]==='female'?'Female voice':'Male voice') + ', ' + Number(g[4]) + ' ' + months[Number(g[3])-1] + ' at ' + g[5] + ':' + g[6], ''];
  }
  return [name.replace(/\.wav$/,''), ''];
}
function renderParcels(){
  const q = $('#search').value.toLowerCase();
  const storyFiles = new Set(STORY.map(s => s.file));
  const shown = items.filter(it => !storyFiles.has(it.name) && it.name.toLowerCase().includes(q));
  if (!shown.length) { $('#list').innerHTML = '<p class="empty">No parcels match. Pull the lever in the engine cab and a new recording will be tied up here.</p>'; return; }
  $('#list').innerHTML = shown.map(it => {
    const [t] = prettyTitle(it.name);
    return `<div class="tag${mode==='parcel' && currentFile===it.name ? ' sel':''}" data-file="${esc(it.name)}">
      <div class="tagtitle">${esc(t)}</div>
      <div class="tagmeta">
        <button type="button" data-parcel="${esc(it.name)}">${mode==='parcel' && currentFile===it.name && !player.paused ? 'Pause' : 'Play'}</button>
        <span class="dur">${it.duration.toFixed(1)}s</span>
        <a href="/generations/${encodeURIComponent(it.name)}" download="${esc(it.name)}">Download</a>
      </div></div>`;
  }).join('');
}
$('#list').addEventListener('click', e => {
  const b = e.target.closest('[data-parcel]'); if (!b) return;
  const file = b.dataset.parcel;
  if (mode === 'parcel' && currentFile === file && !player.paused) { player.pause(); return; }
  mode = 'parcel'; activeIdx = -1; currentFile = file;
  setSource(file);
  if (player.dataset.file === file && player.paused && player.currentTime > 0 && player.currentTime < (player.duration||0)) { player.play().catch(()=>{}); }
  else { player.currentTime = 0; player.play().catch(()=>{}); }
  renderParcels(); markActive(); positionTrain(0);
});
async function loadList(){
  try {
    const res = await fetch('/api/list'); const data = await res.json();
    items = data.items || []; durations = {};
    items.forEach(it => durations[it.name] = it.duration);
    additions = additions.filter(a => durations[a.file]);
    saveAdditions();
    renderStations(); renderParcels(); updateBoard();
  } catch { $('#list').innerHTML = '<p class="empty">The parcels office could not be loaded. Check that the studio server is running.</p>'; }
}
$('#search').addEventListener('input', renderParcels);

/* Engine cab */
const textEl = $('#text');
function updateCount(){
  const words = textEl.value.trim().split(/\s+/).filter(Boolean).length;
  $('#count').textContent = words + (words === 1 ? ' word' : ' words');
  $('#longwarn').textContent = words > 35 ? 'That is a long line. Split it in two and it will be spoken more reliably.' : '';
}
textEl.addEventListener('input', updateCount); updateCount();

$('#voices').addEventListener('click', e => {
  const b = e.target.closest('[data-voice]'); if (!b) return;
  voice = b.dataset.voice;
  const male = voice === 'caramel-2-male';
  $('#voices').classList.toggle('right', male);
  $$('#voices button').forEach(x => { const on = x===b; x.classList.toggle('sel', on); x.setAttribute('aria-pressed', on); });
  $('#voicenote').textContent = male ? 'The male voice answers from the Moon.' : 'The female voice tells the story.';
});
function setTone(i){
  toneIdx = ((i % TONES.length) + TONES.length) % TONES.length;
  $('#needle').style.transform = 'rotate(' + (-60 + toneIdx*24) + 'deg)';
  $('#tonename').textContent = TONES[toneIdx];
}
$('#dial').onclick = e => setTone(toneIdx + (e.shiftKey ? -1 : 1));
setTone(0);
$$('.qbtn').forEach(b => b.onclick = () => { bestOf = Number(b.dataset.best); $$('.qbtn').forEach(x => x.classList.toggle('sel', x===b)); });
$('#randseed').onclick = () => { $('#seed').value = Math.floor(Math.random()*100000); };

const SAMPLE_NEW = {
  moon:    {voice:'caramel-2-male',   tone:'happy',    text:"Hop aboard then, Milo. <p:500> We're collecting lost sleepy dreams tonight."},
  bedtime: {voice:'caramel-2-female', tone:'normal',   text:"Once upon a time... <p:500> well, just last Tuesday, actually, Milo couldn't fall asleep."},
};
function applySample(s){
  textEl.value = s.text; updateCount();
  const vb = document.querySelector('[data-voice="'+s.voice+'"]'); if (vb) vb.click();
  setTone(TONES.indexOf(s.tone));
  textEl.focus();
}
$('#inserts').addEventListener('click', e => {
  const ins = e.target.closest('[data-insert]'), sam = e.target.closest('[data-sample]');
  if (sam && SAMPLE_NEW[sam.dataset.sample]) { applySample(SAMPLE_NEW[sam.dataset.sample]); return; }
  if (!ins) return;
  const pos = textEl.selectionEnd ?? textEl.value.length;
  textEl.setRangeText(ins.dataset.insert, pos, pos, 'end');
  textEl.focus(); updateCount();
});

let timer = null;
$('#go').onclick = async () => {
  const text = textEl.value.trim();
  const status = $('#status'), btn = $('#go');
  if (!text) { status.className = 'error'; status.textContent = 'Write a line on the ticket first, then pull the lever.'; return; }
  btn.disabled = true; btn.classList.add('pulling'); status.className = '';
  const t0 = Date.now();
  const tick = () => { status.innerHTML = '<span class="spin"></span>The engine is warming up… ' + (Math.round((Date.now()-t0)/100)/10) + ' seconds'; };
  tick(); timer = setInterval(tick, 300);
  try {
    const res = await fetch('/api/generate', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({text, voice, style: TONES[toneIdx],
        seed: Number($('#seed').value) || 697, best_of: bestOf, steps: 16, schedule: 'cosine125_180'})});
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Generation failed.');
    const st = {file: data.name, voice, tone: TONES[toneIdx], text};
    additions.push(st); saveAdditions();
    status.className = 'ok';
    status.textContent = 'Generated ' + data.name + ' (' + data.duration.toFixed(1) + ' seconds of audio in ' + data.elapsed.toFixed(1) + ' seconds). The new stop is on the line behind you, playing now.';
    await loadList();
    playStation(journey().length - 1);
  } catch (err) {
    status.className = 'error';
    status.textContent = err.message + ' Keep the line short, then pull the lever again.';
  } finally {
    clearInterval(timer); btn.disabled = false; btn.classList.remove('pulling');
  }
};

renderStations();
loadList();
</script>
</body>
</html>
"""


def _list_generations():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(OUT_DIR.glob("*.wav"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            info = sf.info(str(p))
            items.append({"name": p.name, "duration": info.duration})
        except Exception:
            continue
    return items


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code: int, mime: str, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == "/":
            self._send(200, "text/html; charset=utf-8", HTML.encode("utf-8"))
        elif self.path == "/api/health":
            self._send(200, "application/json", b'{"ready":true}')
        elif self.path == "/api/list":
            self._send(200, "application/json", json.dumps({"items": _list_generations()}).encode("utf-8"))
        elif self.path.startswith("/api/peaks/"):
            name = Path(unquote(self.path[len("/api/peaks/"):])).name
            f = OUT_DIR / name
            if f.is_file() and f.suffix == ".wav":
                data, _sr = sf.read(str(f))
                if data.ndim > 1:
                    data = data.mean(axis=1)
                n = 180
                peaks = []
                edges = np.linspace(0, len(data), n + 1).astype(int)
                for i in range(n):
                    seg = data[edges[i]:edges[i + 1]]
                    peaks.append(round(float(np.max(np.abs(seg))) if len(seg) else 0.0, 4))
                self._send(200, "application/json", json.dumps({"peaks": peaks}).encode("utf-8"))
            else:
                self.send_error(404)
        elif self.path.startswith("/generations/"):
            name = Path(unquote(self.path[len("/generations/"):])).name
            f = OUT_DIR / name
            if f.is_file() and f.suffix == ".wav":
                self._send(200, "audio/wav", f.read_bytes())
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._from_local_page():
            self._send(403, "application/json", b'{"error":"Use the local page."}')
            return
        if self.path != "/api/generate":
            self._send(404, "application/json", b'{"error":"Not found"}')
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= MAX_REQUEST_BYTES:
                raise ValueError("The text is empty or too long.")
            req = json.loads(self.rfile.read(n))
            text = str(req.get("text", "")).strip()
            if not text:
                raise ValueError("The text is empty.")
            voice = req.get("voice", VOICES[0])
            if voice not in VOICES:
                raise ValueError(f"Unknown voice {voice!r}.")
            style = req.get("style", "normal")
            if style not in TONES:
                raise ValueError(f"Unknown tone {style!r}.")
            schedule = req.get("schedule", "cosine125_180")
            steps = int(req.get("steps", 16))
            seed = int(req.get("seed", 697))
            best_of = max(1, min(4, int(req.get("best_of", 4))))
            path, duration, elapsed = self.server.model.submit(
                self.server.engine.generate,
                text, voice=voice, seed=seed, steps=steps, style=style,
                schedule=schedule, best_of=best_of,
            ).result()
            body = json.dumps({"name": path.name, "duration": duration, "elapsed": elapsed}).encode("utf-8")
            self._send(200, "application/json", body)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr, flush=True)
            self._send(400, "application/json", json.dumps({"error": str(exc)}).encode("utf-8"))

    def _from_local_page(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        return (host in (f"127.0.0.1:{port}", f"localhost:{port}")
                and self.headers.get("Origin") in (None, f"http://{host}")
                and self.headers.get_content_type() == "application/json")


def main():
    parser = argparse.ArgumentParser(description="The Night Train — local web interface for Caramel-2.")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        parser.error(f"can't use port {args.port} ({exc.strerror}). Try another one with --port.")

    print("Loading Caramel-2...", flush=True)
    t0 = time.perf_counter()
    model = ThreadPoolExecutor(max_workers=1)
    engine = model.submit(CaramelEngine).result()
    print(f"Ready in {time.perf_counter() - t0:.2f}s. Open http://127.0.0.1:{args.port}", flush=True)

    server.engine = engine
    server.model = model
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
