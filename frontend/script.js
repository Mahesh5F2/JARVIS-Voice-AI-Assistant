(function () {
  const chat = document.getElementById("chat");
  const inputText = document.getElementById("inputText");
  const btnSend = document.getElementById("btnSend");
  const btnMic = document.getElementById("btnMic");
  const btnClear = document.getElementById("btnClear");
  const btnShield = document.getElementById("btnShield");
  const btnNetwork = document.getElementById("btnNetwork");
  const btnPower = document.getElementById("btnPower");
  const statusPill = document.getElementById("statusPill");
  const statusText = document.getElementById("statusText");
  const orbStage = document.getElementById("orbStage");
  const soundWaves = document.getElementById("soundWaves");
  const tempWarning = document.getElementById("temp-warning");
  const thermalStatus = document.getElementById("thermalStatus");

  const leftPanel = document.getElementById("leftPanel");
  const rightPanel = document.getElementById("rightPanel");
  const retTl = document.getElementById("ret-tl");
  const retTr = document.getElementById("ret-tr");
  const retBl = document.getElementById("ret-bl");
  const retBr = document.getElementById("ret-br");
  const brackL = document.getElementById("brack-l");
  const brackR = document.getElementById("brack-r");

  const wsProto = location.protocol === "https:" ? "wss:" : "ws:";
  const host = location.host || "localhost:8000";
  const wsUrl = `${wsProto}//${host}/ws`;

  let socket = null;
  let reconnectTimer = null;

  /* 🔊 Web Audio Synths for Sci-Fi Feedback Tones */
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  let audioCtx = null;

  function initAudioCtx() {
    if (!audioCtx) {
      audioCtx = new AudioContext();
    }
  }

  function playTone(freq, type, duration, vol = 0.05) {
    try {
      initAudioCtx();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(vol, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + duration);
    } catch (e) {
      console.warn("Web Audio failed: ", e);
    }
  }

  function playListenSound() {
    playTone(850, 'sine', 0.1, 0.06);
    setTimeout(() => playTone(1250, 'sine', 0.15, 0.06), 80);
  }
  function playThinkSound() {
    playTone(420, 'square', 0.05, 0.03);
    setTimeout(() => playTone(470, 'square', 0.05, 0.03), 80);
  }
  function playSpeakSound() {
    playTone(620, 'triangle', 0.08, 0.05);
    setTimeout(() => playTone(930, 'triangle', 0.2, 0.03), 80);
  }

  /* Sync Arc Reactor & Wave Visualizer States */
  function syncOrb(state) {
    if (!orbStage) return;

    // Reset styles
    orbStage.classList.remove("idle", "listening", "thinking", "speaking");
    btnMic.classList.remove("listening");

    if (state === "ready") {
      orbStage.dataset.state = "idle";
      orbStage.classList.add("idle");
    } else {
      orbStage.dataset.state = state;
      orbStage.classList.add(state);
      
      if (state === "listening") {
        btnMic.classList.add("listening");
      }
    }
  }

  function syncSoundWaves(state) {
    if (!soundWaves) return;
    soundWaves.classList.toggle("active", state === "speaking");
  }

  /* Status Controller */
  function setStatus(state) {
    const labels = {
      ready: "STANDBY",
      listening: "LISTENING",
      thinking: "THINKING...",
      speaking: "SPEAKING...",
    };

    if (statusPill) statusPill.dataset.state = state;
    if (statusText) statusText.textContent = labels[state] || state;

    syncOrb(state);
    syncSoundWaves(state);
    
    if (state === "listening") playListenSound();
    if (state === "thinking") playThinkSound();
    if (state === "speaking") playSpeakSound();

    // Disable microphone while busy to avoid feedback loop, but keep typing enabled
    const busy = state === "listening" || state === "thinking" || state === "speaking";
    btnMic.disabled = busy;
    btnSend.disabled = false;
    inputText.disabled = false;
  }

  /* Chat Logs with basic markdown support */
  function formatMarkdown(text) {
    let html = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

    // Code blocks: ```python ... ```
    html = html.replace(/```([\s\S]+?)```/g, (match, code) => {
      return `<pre><code>${code.trim()}</code></pre>`;
    });

    // Inline code: `code`
    html = html.replace(/`([^`\n]+?)`/g, "<code>$1</code>");

    // Bold: **text**
    html = html.replace(/\*\*([\s\S]+?)\*\*/g, "<strong>$1</strong>");

    // Bullet lists
    html = html.replace(/^(?:\s*[-*]\s+)(.+)$/gm, "<li>$1</li>");
    html = html.replace(/(<li>[\s\S]+?<\/li>)/g, "<ul>$1</ul>");
    html = html.replace(/<\/ul>\s*<ul>/g, "");

    return html;
  }

  function appendBubble(role, text) {
    if (!chat) return;
    const div = document.createElement("div");
    div.className = "msg " + role;
    if (role === "bot") {
      div.innerHTML = formatMarkdown(text);
    } else {
      div.textContent = text;
    }
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
  }

  /* Real-time scrolling wave-charts for CPU/RAM telemetry */
  class HUDChart {
    constructor(canvasId) {
      this.canvas = document.getElementById(canvasId);
      if (!this.canvas) return;
      this.ctx = this.canvas.getContext("2d");
      this.data = new Array(50).fill(0); // Store 50 history points
      this.resize();
      window.addEventListener("resize", () => this.resize());
    }

    resize() {
      if (!this.canvas) return;
      const rect = this.canvas.getBoundingClientRect();
      this.canvas.width = rect.width * (window.devicePixelRatio || 1);
      this.canvas.height = rect.height * (window.devicePixelRatio || 1);
      this.ctx.scale(window.devicePixelRatio || 1, window.devicePixelRatio || 1);
      this.draw();
    }

    addPoint(value) {
      this.data.push(value);
      this.data.shift();
      this.draw();
    }

    draw() {
      if (!this.canvas) return;
      const ctx = this.ctx;
      const w = this.canvas.width / (window.devicePixelRatio || 1);
      const h = this.canvas.height / (window.devicePixelRatio || 1);

      ctx.clearRect(0, 0, w, h);

      // Draw background grid lines
      ctx.strokeStyle = "rgba(0, 229, 255, 0.05)";
      ctx.lineWidth = 1;
      for (let i = 0; i < w; i += 20) {
        ctx.beginPath();
        ctx.moveTo(i, 0);
        ctx.lineTo(i, h);
        ctx.stroke();
      }
      for (let j = 0; j < h; j += 20) {
        ctx.beginPath();
        ctx.moveTo(0, j);
        ctx.lineTo(w, j);
        ctx.stroke();
      }

      // Draw neon wave line
      ctx.beginPath();
      const step = w / (this.data.length - 1);
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#00e5ff";
      ctx.shadowBlur = 8;
      ctx.shadowColor = "#00e5ff";

      for (let i = 0; i < this.data.length; i++) {
        const val = this.data[i];
        const x = i * step;
        const y = h - (val / 100) * (h - 10) - 5;
        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();

      // Reset shadow for performance
      ctx.shadowBlur = 0;

      // Draw translucent neon gradient fill below the wave
      const grad = ctx.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, "rgba(0, 229, 255, 0.15)");
      grad.addColorStop(1, "rgba(0, 229, 255, 0)");
      ctx.lineTo(w, h);
      ctx.lineTo(0, h);
      ctx.closePath();
      ctx.fillStyle = grad;
      ctx.fill();
    }
  }

  /* Particle System for background Arc Reactor sparks */
  class ParticleSystem {
    constructor(canvasId) {
      this.canvas = document.getElementById(canvasId);
      if (!this.canvas) return;
      this.ctx = this.canvas.getContext("2d");
      this.particles = [];
      this.active = true;
      this.resize();
      window.addEventListener("resize", () => this.resize());
      this.animate();
    }

    resize() {
      if (!this.canvas) return;
      const rect = this.canvas.getBoundingClientRect();
      this.canvas.width = rect.width;
      this.canvas.height = rect.height;
    }

    spawnParticle(emotion) {
      const cx = this.canvas.width / 2;
      const cy = this.canvas.height / 2;

      // Color mapping matching CSS variables
      const colors = {
        nominal: "#00e5ff",
        excited: "#ffb300",
        calm: "#00e676",
        focused: "#d500f9",
        alert: "#ff1744",
      };
      const color = colors[emotion] || "#00e5ff";

      // Customize physics based on emotion
      let speed = Math.random() * 2 + 1;
      let angle = Math.random() * Math.PI * 2;
      let size = Math.random() * 2 + 1;
      let life = Math.random() * 60 + 40;

      if (emotion === "excited") {
        speed = Math.random() * 5 + 3;
        size = Math.random() * 3 + 1.5;
        life = Math.random() * 40 + 20;
      } else if (emotion === "calm") {
        speed = Math.random() * 0.8 + 0.3;
        life = Math.random() * 100 + 80;
      } else if (emotion === "alert") {
        speed = Math.random() * 4 + 2;
        size = Math.random() * 2 + 1;
      }

      this.particles.push({
        x: cx,
        y: cy,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        color: color,
        size: size,
        life: life,
        maxLife: life,
        emotion: emotion,
        angle: angle,
        orbitRad: Math.random() * 40 + 60,
      });
    }

    animate() {
      if (!this.canvas) return;
      const ctx = this.ctx;
      const w = this.canvas.width;
      const h = this.canvas.height;
      const cx = w / 2;
      const cy = h / 2;

      ctx.clearRect(0, 0, w, h);

      // Get current emotion state
      const currentEmotion = document.body.dataset.emotion || "nominal";

      // Spawn rate per frame
      let spawnChance = 0.15;
      if (currentEmotion === "excited") spawnChance = 0.6;
      if (currentEmotion === "calm") spawnChance = 0.08;
      if (currentEmotion === "alert") spawnChance = 0.5;

      if (Math.random() < spawnChance && this.particles.length < 150) {
        this.spawnParticle(currentEmotion);
      }

      // Draw and update particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.life--;

        if (p.life <= 0) {
          this.particles.splice(i, 1);
          continue;
        }

        // Adjust behavior by emotion
        if (p.emotion === "focused" || p.emotion === "alert") {
          // Orbiting particles
          p.angle += p.emotion === "alert" ? 0.05 : 0.02;
          p.orbitRad += p.emotion === "alert" ? 0.4 : 0.1;
          p.x = cx + Math.cos(p.angle) * p.orbitRad;
          p.y = cy + Math.sin(p.angle) * p.orbitRad;
        } else {
          // Radial outward particles
          p.x += p.vx;
          p.y += p.vy;
          if (p.emotion === "excited") {
            p.vy += 0.05; // Slight gravity/fall
          }
        }

        const alpha = p.life / p.maxLife;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = p.color;
        ctx.shadowBlur = 4;
        ctx.shadowColor = p.color;
        ctx.globalAlpha = alpha;
        ctx.fill();
        ctx.globalAlpha = 1;
        ctx.shadowBlur = 0;
      }

      requestAnimationFrame(() => this.animate());
    }
  }

  /* Dynamic Web Audio transition sweeps for emotion shifts */
  let lastEmotion = "nominal";
  function playEmotionChangeSound(emotion) {
    if (emotion === lastEmotion) return;
    lastEmotion = emotion;
    
    try {
      initAudioCtx();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      
      const now = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      gain.gain.setValueAtTime(0.04, now);
      
      if (emotion === "excited") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(400, now);
        osc.frequency.exponentialRampToValueAtTime(1400, now + 0.35);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
        osc.start(now);
        osc.stop(now + 0.35);
      } else if (emotion === "calm") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(320, now);
        osc.frequency.exponentialRampToValueAtTime(120, now + 0.5);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.5);
        osc.start(now);
        osc.stop(now + 0.5);
      } else if (emotion === "focused") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(880, now);
        osc.frequency.setValueAtTime(980, now + 0.08);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
        osc.start(now);
        osc.stop(now + 0.25);
      } else if (emotion === "alert") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(150, now);
        osc.frequency.linearRampToValueAtTime(300, now + 0.15);
        osc.frequency.linearRampToValueAtTime(150, now + 0.3);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.3);
        osc.start(now);
        osc.stop(now + 0.3);
      } else if (emotion === "nominal") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(600, now);
        osc.frequency.exponentialRampToValueAtTime(800, now + 0.1);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
        osc.start(now);
        osc.stop(now + 0.1);
      }
    } catch (e) {
      console.warn("Emotion sound FX failed: ", e);
    }
  }

  let cpuChart = null;
  let ramChart = null;

  // Initialize charts after loading
  window.addEventListener("DOMContentLoaded", () => {
    setTimeout(() => {
      cpuChart = new HUDChart("cpuChartCanvas");
      ramChart = new HUDChart("ramChartCanvas");
    }, 200);
  });

  /* WebSocket Uplink */
  function connect() {
    if (socket && socket.readyState === WebSocket.OPEN) return;

    socket = new WebSocket(wsUrl);

    socket.addEventListener("open", () => {
      if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      appendBubble("system", "[SYS] Secure communication channel established.");
    });

    socket.addEventListener("message", (ev) => {
      let data;
      try {
        data = JSON.parse(ev.data);
      } catch {
        appendBubble("error", "Error parsing WebSocket data frame.");
        return;
      }

      // Handle server status frames
      if (data.type === "status") {
        setStatus(data.state || "ready");
        return;
      }
      
      // Handle telemetry stream (CPU/RAM load)
      if (data.type === "telemetry") {
        const cVal = document.getElementById("cpuVal");
        const rVal = document.getElementById("ramVal");
        
        const cpu = Math.round(data.cpu);
        const ram = Math.round(data.ram);

        if (cVal) cVal.textContent = cpu + "%";
        if (rVal) rVal.textContent = ram + "%";

        if (cpuChart) cpuChart.addPoint(cpu);
        if (ramChart) ramChart.addPoint(ram);

        // Live Safety Monitoring (Lenovo LOQ Temperature Macro)
        const isHot = cpu > 85 || ram > 90;
        const elements = [orbStage, statusText, leftPanel, rightPanel, retTl, retTr, retBl, retBr, brackL, brackR];

        if (isHot) {
          elements.forEach(el => el && el.classList.add("warning"));
          if (tempWarning) tempWarning.classList.remove("hidden");
          if (thermalStatus) {
            thermalStatus.textContent = "OVERLOAD";
            thermalStatus.classList.add("warning-text-static");
          }
        } else {
          elements.forEach(el => el && el.classList.remove("warning"));
          if (tempWarning) tempWarning.classList.add("hidden");
          if (thermalStatus) {
            thermalStatus.textContent = "NOMINAL";
            thermalStatus.classList.remove("warning-text-static");
          }
        }
        return;
      }

      // Voice dictation transcript from server mic
      if (data.type === "transcript") {
        appendBubble("user", data.text || "");
        return;
      }

      // LLM/Gemini Assistant reply
      if (data.type === "reply") {
        appendBubble("bot", data.text || "");
        
        // Sync emotion state
        const emo = data.emotion || "nominal";
        document.body.dataset.emotion = emo;
        if (orbStage) orbStage.dataset.emotion = emo;
        const eLabel = document.getElementById("emotionPill");
        if (eLabel) eLabel.textContent = "MOOD: " + emo;
        
        // Play mood shift SFX
        playEmotionChangeSound(emo);
        return;
      }

      // Server error reports
      if (data.type === "error") {
        appendBubble("error", data.message || "An unknown system error occurred.");
      }
    });

    socket.addEventListener("close", () => {
      setStatus("ready");
      document.body.dataset.emotion = "nominal";
      if (orbStage) orbStage.dataset.emotion = "nominal";
      const eLabel = document.getElementById("emotionPill");
      if (eLabel) eLabel.textContent = "MOOD: NOMINAL";
      appendBubble("system", "[SYS] Comms link interrupted. Retrying uplink...");
      reconnectTimer = setTimeout(connect, 2000);
    });
  }

  /* Message Transmission */
  function send(obj) {
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      appendBubble("error", "Link down. Reconnecting... Please wait.");
      connect();
      return;
    }
    socket.send(JSON.stringify(obj));
  }

  function sendText() {
    const text = inputText.value.trim();
    if (!text) return;

    appendBubble("user", text);
    inputText.value = "";

    setStatus("thinking");
    send({ type: "message", text });
  }


  /* Interactive Elements */
  if (btnSend) {
    btnSend.addEventListener("click", sendText);
  }

  if (inputText) {
    inputText.addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendText();
    });
  }

  if (btnMic) {
    btnMic.addEventListener("click", () => {
      // Initialize audio context on first user click to bypass browser restrictions
      initAudioCtx();
      send({ type: "listen" });
    });
  }

  if (btnClear) {
    btnClear.addEventListener("click", () => {
      send({ type: "clear_memory" });
      document.body.dataset.emotion = "nominal";
      if (orbStage) orbStage.dataset.emotion = "nominal";
      const eLabel = document.getElementById("emotionPill");
      if (eLabel) eLabel.textContent = "MOOD: NOMINAL";
      playEmotionChangeSound("nominal");
    });
  }

  if (btnShield) {
    btnShield.addEventListener("click", () => {
      setStatus("thinking");
      playEmotionChangeSound("focused");
      send({ type: "check_security" });
    });
  }

  if (btnNetwork) {
    btnNetwork.addEventListener("click", () => {
      setStatus("thinking");
      playEmotionChangeSound("focused");
      send({ type: "check_network" });
    });
  }

  if (btnPower) {
    btnPower.addEventListener("click", () => {
      setStatus("thinking");
      playEmotionChangeSound("focused");
      send({ type: "check_power" });
    });
  }

  // Allow clicking on Arc Reactor to wake up JARVIS too
  if (orbStage) {
    orbStage.addEventListener("click", () => {
      if (orbStage.dataset.state === "idle" || orbStage.dataset.state === "ready") {
        initAudioCtx();
        send({ type: "listen" });
      }
    });
  }

  /* Initialization */
  syncOrb("ready");
  syncSoundWaves("ready");
  connect();
})();