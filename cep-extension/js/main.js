(function () {
  var cs = new CSInterface();
  var bridgeBase = localStorage.getItem("agy_bridge_url") || "http://127.0.0.1:8765";
  var ws = null;
  var reconnectTimer = null;
  var currentScriptText = "";
  var currentScriptName = "";
  var chatHistory = [];
  var projectClips = [];

  function $(id) { return document.getElementById(id); }

  function escapeForExtendScript(str) {
    return String(str)
      .replace(/\\/g, "\\\\")
      .replace(/'/g, "\\'")
      .replace(/\r/g, "\\r")
      .replace(/\n/g, "\\n");
  }

  function callHost(action, payload) {
    return new Promise(function (resolve) {
      if (!cs.isInPremiere()) {
        resolve({ ok: false, error: "Premiere Pro CEP host not detected (preview mode)." });
        return;
      }
      var jsCall = "";
      if (action === "getProjectSummary") {
        jsCall = "AGY_PPRO.getProjectSummary()";
      } else if (action === "getTimelineState") {
        jsCall = "AGY_PPRO.getTimelineState()";
      } else if (action === "getSelectedTimelineClips") {
        jsCall = "AGY_PPRO.getSelectedTimelineClips()";
      } else if (action === "setPlayhead") {
        jsCall = "AGY_PPRO.setPlayhead(" + Number((payload && payload.seconds) || 0) + ")";
      } else if (action === "runCustomScript") {
        jsCall = "AGY_PPRO.runCustomScript('" + escapeForExtendScript((payload && payload.code) || "") + "')";
      } else {
        var jsonStr = JSON.stringify(payload || {});
        jsCall = "AGY_PPRO." + action + "('" + escapeForExtendScript(jsonStr) + "')";
      }
      cs.evalScript(jsCall, function (raw) {
        try {
          resolve(JSON.parse(raw));
        } catch (e) {
          resolve({ ok: false, error: "ExtendScript parse error", raw: raw });
        }
      });
    });
  }

  /* ================= WebSocket Bridge (for MCP + AI Tool Calls) ================= */
  function connectWS() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    var wsUrl = bridgeBase.replace(/^http/, "ws") + "/ws/premiere";
    try {
      ws = new WebSocket(wsUrl);
    } catch (e) {
      setBridgeStatus(false);
      scheduleReconnect();
      return;
    }

    ws.onopen = function () {
      setBridgeStatus(true);
      refreshHealth();
      syncProjectBadge();
    };

    ws.onclose = function () {
      setBridgeStatus(false);
      scheduleReconnect();
    };

    ws.onerror = function () {
      setBridgeStatus(false);
    };

    ws.onmessage = async function (evt) {
      try {
        var msg = JSON.parse(evt.data);
        if (msg.type === "exec" && msg.id && msg.action) {
          var res = await callHost(msg.action, msg.payload || {});
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "result", id: msg.id, result: res }));
          }
        }
      } catch (err) {
        console.error("WS message error:", err);
      }
    };
  }

  function scheduleReconnect() {
    if (!reconnectTimer) {
      reconnectTimer = setTimeout(connectWS, 3000);
    }
  }

  function setBridgeStatus(connected) {
    var el = $("bridgeStatus");
    el.textContent = connected ? "Bridge: Live" : "Bridge: Off";
    el.className = "pill " + (connected ? "pill-on" : "pill-off");
  }

  async function apiFetch(path, options) {
    var res = await fetch(bridgeBase + path, options || {});
    var data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.error || ("HTTP " + res.status));
    return data;
  }

  async function refreshHealth() {
    try {
      var h = await apiFetch("/api/health");
      $("gpuBadge").textContent = h.cuda ? ("GPU: " + (h.gpu_name || "CUDA").replace("NVIDIA GeForce ", "")) : "CPU";
      $("gpuBadge").className = "pill " + (h.cuda ? "pill-on" : "pill-muted");
      $("healthDump").textContent = JSON.stringify(h, null, 2);
      if (h.gemini_model) $("geminiModelSelect").value = h.gemini_model;
      if (h.sfx_library_dir) $("sfxLibDirInput").value = h.sfx_library_dir;
    } catch (e) {
      $("healthDump").textContent = "Chưa kết nối được Local Bridge tại " + bridgeBase + "\nHãy chạy start_bridge.bat.";
    }
  }

  async function syncProjectBadge() {
    var res = await callHost("getProjectSummary", {});
    if (res.ok && res.data) {
      $("projectBadge").textContent = res.data.projectName + (res.data.activeSequence ? (" • " + res.data.activeSequence.name) : "");
    }
  }

  /* ================= Tabs ================= */
  document.querySelectorAll(".tab").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".tab").forEach(function (b) { b.classList.remove("active"); });
      document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
      btn.classList.add("active");
      $("tab-" + btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "settings") refreshHealth();
    });
  });

  /* ================= Tab 1: Chat & Script ================= */
  function appendMessage(role, text, toolLogs) {
    var feed = $("chatMessages");
    var wrap = document.createElement("div");
    wrap.className = "msg " + (role === "user" ? "msg-user" : "msg-ai");
    var html = "";
    if (toolLogs && toolLogs.length) {
      toolLogs.forEach(function (t) {
        html += '<div class="tool-badge">⚡ ' + escapeHtml(t) + "</div> ";
      });
    }
    html += '<div class="msg-body">' + escapeHtml(text).replace(/\n/g, "<br/>") + "</div>";
    wrap.innerHTML = html;
    feed.appendChild(wrap);
    feed.scrollTop = feed.scrollHeight;
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  $("scriptFileInput").addEventListener("change", async function (e) {
    var file = e.target.files[0];
    if (!file) return;
    var fd = new FormData();
    fd.append("file", file);
    try {
      var res = await apiFetch("/api/upload-script", { method: "POST", body: fd });
      currentScriptText = res.text || "";
      currentScriptName = res.filename || file.name;
      $("scriptFileName").textContent = "✅ " + currentScriptName + " (" + currentScriptText.length + " ký tự)";
      $("clearScriptBtn").classList.remove("hidden");
      appendMessage("ai", "Đã nạp kịch bản \"" + currentScriptName + "\" (" + currentScriptText.length + " ký tự). Bạn có thể bảo mình dựng nháp hoặc khớp footage theo kịch bản này!");
    } catch (err) {
      appendMessage("ai", "Lỗi đọc file kịch bản: " + err.message);
    }
  });

  $("clearScriptBtn").addEventListener("click", function () {
    currentScriptText = "";
    currentScriptName = "";
    $("scriptFileInput").value = "";
    $("scriptFileName").textContent = "Chưa nạp kịch bản";
    $("clearScriptBtn").classList.add("hidden");
  });

  async function sendChat(promptText) {
    var text = (promptText || $("chatInput").value || "").trim();
    if (!text) return;
    $("chatInput").value = "";
    appendMessage("user", text);
    $("sendChatBtn").disabled = true;

    try {
      var contextObj = null;
      if ($("includeContextChk").checked) {
        var proj = await callHost("getProjectSummary", {});
        var tl = await callHost("getTimelineState", {});
        contextObj = { project: proj.ok ? proj.data : null, timeline: tl.ok ? tl.data : null };
      }

      var data = await apiFetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          history: chatHistory.slice(-10),
          script_name: currentScriptName,
          script_text: currentScriptText,
          premiere_context: contextObj
        })
      });

      chatHistory.push({ role: "user", text: text });
      chatHistory.push({ role: "model", text: data.reply || "" });
      appendMessage("ai", data.reply || "(Không có phản hồi)", data.tool_logs || []);
      syncProjectBadge();
    } catch (err) {
      appendMessage("ai", "⚠️ Lỗi: " + err.message + "\n(Kiểm tra Local Bridge đã chạy và cấu hình API Key ở tab Cài đặt, hoặc điều khiển trực tiếp qua Antigravity MCP!)");
    } finally {
      $("sendChatBtn").disabled = false;
    }
  }

  $("sendChatBtn").addEventListener("click", function () { sendChat(); });
  $("chatInput").addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat();
    }
  });
  $("clearChatBtn").addEventListener("click", function () {
    chatHistory = [];
    $("chatMessages").innerHTML = "";
    appendMessage("ai", "Đã làm mới hội thoại.");
  });

  document.querySelectorAll(".chip").forEach(function (chip) {
    chip.addEventListener("click", function () { sendChat(chip.dataset.prompt); });
  });

  /* ================= Tab 2: Silent Video Analyzer ================= */
  $("refreshClipsBtn").addEventListener("click", async function () {
    $("analyzeStatus").textContent = "Đang đọc danh sách clip từ Premiere Pro...";
    var res = await callHost("getProjectSummary", {});
    if (!res.ok) {
      $("analyzeStatus").textContent = "Lỗi: " + res.error;
      return;
    }
    var videoExts = /\.(mp4|mov|mkv|avi|mxf|mts|m2ts|webm)$/i;
    projectClips = (res.data.items || []).filter(function (it) {
      return it.type !== "SEQUENCE" && it.mediaPath && videoExts.test(it.mediaPath);
    });
    $("analyzeStatus").textContent = "Tìm thấy " + projectClips.length + " clip video trong Project.";
    var list = $("clipsList");
    list.innerHTML = "";
    projectClips.forEach(function (clip, idx) {
      var div = document.createElement("div");
      div.className = "clip-item";
      div.innerHTML =
        '<div class="clip-head">' +
        '  <label class="chk"><input type="checkbox" class="clip-chk" data-idx="' + idx + '" checked /> <span class="clip-name">' + escapeHtml(clip.name) + "</span></label>" +
        '  <span class="clip-meta">' + (clip.duration ? clip.duration.toFixed(1) + "s" : "") + "</span>" +
        "</div>" +
        '<div class="clip-meta">' + escapeHtml(clip.bin) + " • " + escapeHtml(clip.mediaPath) + "</div>";
      list.appendChild(div);
    });
  });

  $("analyzeAllBtn").addEventListener("click", async function () {
    var selected = [];
    document.querySelectorAll(".clip-chk:checked").forEach(function (chk) {
      var c = projectClips[Number(chk.dataset.idx)];
      if (c && c.mediaPath) selected.push(c.mediaPath);
    });
    if (selected.length === 0) {
      $("analyzeStatus").textContent = "Chưa chọn clip nào. Hãy bấm Quét Clip trong Bin trước.";
      return;
    }
    $("analyzeStatus").textContent = "Đang tách cảnh & phân tích " + selected.length + " video không lời...";
    $("analyzeAllBtn").disabled = true;
    try {
      var res = await apiFetch("/api/analyze-footage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_paths: selected,
          use_gemini: $("useVisionChk").checked
        })
      });
      $("analyzeStatus").textContent = "✅ Phân tích xong " + res.results.length + " clip! Bấm Gắn Marker để đồng bộ vào Premiere.";
      renderAnalysisResults(res.results || []);
    } catch (err) {
      $("analyzeStatus").textContent = "⚠️ Lỗi phân tích: " + err.message;
    } finally {
      $("analyzeAllBtn").disabled = false;
    }
  });

  function renderAnalysisResults(results) {
    var wrap = $("analysisResults");
    wrap.innerHTML = "";
    results.forEach(function (item) {
      var card = document.createElement("div");
      card.className = "card";
      var shotsHtml = (item.scenes || []).map(function (sc) {
        return '<div class="shot-row">' +
          "<b>[" + sc.start.toFixed(1) + "s → " + sc.end.toFixed(1) + "s]</b> " +
          escapeHtml(sc.title || ("Scene " + sc.scene_index)) +
          '<div class="clip-meta">' + escapeHtml(sc.description || ("Độ sáng: " + sc.brightness + " | Chuyển động: " + sc.motion_level)) + "</div>" +
          "</div>";
      }).join("");

      card.innerHTML =
        '<div class="clip-head"><span class="card-title">' + escapeHtml(item.filename) + '</span>' +
        '<button class="btn-secondary mark-btn">🏷️ Gắn Marker</button></div>' +
        '<div class="clip-meta">' + escapeHtml(item.summary || "") + "</div>" +
        shotsHtml;

      card.querySelector(".mark-btn").addEventListener("click", async function () {
        var markers = (item.scenes || []).map(function (sc) {
          return {
            start: sc.start,
            end: sc.end,
            name: sc.title || ("Shot " + sc.scene_index),
            comments: sc.description || ("Motion=" + sc.motion_level + ", Sharpness=" + sc.sharpness)
          };
        });
        var r = await callHost("addClipMarkers", { mediaPath: item.video_path, markers: markers });
        $("analyzeStatus").textContent = r.ok
          ? ("✅ Đã gắn " + r.data.markersAdded + " marker vào clip " + r.data.clip)
          : ("Lỗi gắn marker: " + r.error);
      });
      wrap.appendChild(card);
    });
  }

  /* ================= Tab 3: Auto SFX ================= */
  $("pickSelectedClipBtn").addEventListener("click", async function () {
    var res = await callHost("getSelectedTimelineClips", {});
    if (!res.ok) {
      $("sfxStatus").textContent = "Lỗi: " + res.error;
      return;
    }
    var list = (res.data && res.data.selected) || [];
    if (list.length === 0) {
      $("sfxStatus").textContent = "Chưa có clip video nào được bôi chọn trên Timeline.";
      return;
    }
    var c = list[0];
    $("sfxVideoPath").value = c.mediaPath || "";
    $("sfxInSec").value = c.inPoint.toFixed(2);
    $("sfxOutSec").value = c.outPoint.toFixed(2);
    $("sfxTimelineStart").value = c.start.toFixed(2);
    $("sfxStatus").textContent = "🎯 Đã lấy clip: " + c.name + " (" + c.duration.toFixed(2) + "s tại " + c.start.toFixed(2) + "s)";
  });

  $("generateSfxBtn").addEventListener("click", async function () {
    var videoPath = $("sfxVideoPath").value.trim();
    var inSec = Number($("sfxInSec").value || 0);
    var outSec = Number($("sfxOutSec").value || 8);
    var tlStart = Number($("sfxTimelineStart").value || 0);
    var audioTrack = Number($("sfxAudioTrack").value || 1);
    var prompt = $("sfxPrompt").value.trim();
    var engine = $("sfxEngine").value;

    if (!videoPath && !prompt) {
      $("sfxStatus").textContent = "Hãy chọn 1 clip video hoặc nhập mô tả SFX.";
      return;
    }

    $("generateSfxBtn").disabled = true;
    $("sfxStatus").textContent = "🔊 Đang tạo SFX (MMAudio GPU)... lần đầu tải model có thể mất 1-2 phút.";
    try {
      var data = await apiFetch("/api/generate-sfx", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_path: videoPath,
          in_sec: inSec,
          out_sec: outSec,
          prompt: prompt,
          engine: engine,
          insert_to_premiere: true,
          timeline_start_sec: tlStart,
          audio_track: audioTrack
        })
      });

      $("sfxStatus").textContent = "✅ Đã tạo SFX: " + data.filename + (data.inserted ? (" & chèn vào track A" + (audioTrack + 1) + "!") : "");
      var hist = $("sfxHistory");
      var div = document.createElement("div");
      div.className = "clip-item";
      div.innerHTML =
        '<div class="clip-head"><span class="clip-name">🔊 ' + escapeHtml(data.filename) + "</span>" +
        '<button class="btn-secondary reinsert-btn">Chèn lại</button></div>' +
        '<div class="clip-meta">' + escapeHtml(data.audio_path) + "</div>";
      div.querySelector(".reinsert-btn").addEventListener("click", async function () {
        await callHost("insertAudioClip", { filePath: data.audio_path, startSec: tlStart, audioTrack: audioTrack, binName: "AI_SFX" });
        $("sfxStatus").textContent = "✅ Đã chèn lại " + data.filename;
      });
      hist.prepend(div);
    } catch (err) {
      $("sfxStatus").textContent = "⚠️ Lỗi tạo SFX: " + err.message;
    } finally {
      $("generateSfxBtn").disabled = false;
    }
  });

  /* ================= Tab 4: Settings ================= */
  $("bridgeUrlInput").value = bridgeBase;
  $("saveSettingsBtn").addEventListener("click", async function () {
    bridgeBase = $("bridgeUrlInput").value.trim().replace(/\/+$/, "");
    localStorage.setItem("agy_bridge_url", bridgeBase);
    try {
      await apiFetch("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          gemini_api_key: $("geminiKeyInput").value.trim() || undefined,
          gemini_model: $("geminiModelSelect").value,
          sfx_library_dir: $("sfxLibDirInput").value.trim()
        })
      });
      $("geminiKeyInput").value = "";
      $("settingsStatus").textContent = "✅ Đã lưu cấu hình vào .env!";
      refreshHealth();
    } catch (err) {
      $("settingsStatus").textContent = "⚠️ Lỗi lưu cấu hình: " + err.message;
    }
  });

  $("reconnectBtn").addEventListener("click", function () {
    bridgeBase = $("bridgeUrlInput").value.trim().replace(/\/+$/, "");
    localStorage.setItem("agy_bridge_url", bridgeBase);
    if (ws) try { ws.close(); } catch (e) {}
    connectWS();
  });

  // Boot
  connectWS();
})();
