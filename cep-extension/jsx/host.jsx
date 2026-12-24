/* Antigravity AI Studio - ExtendScript Host v2.0 (ES3 compatible for Premiere Pro 2023+) */

if (typeof JSON !== "object") {
  JSON = {};
}
(function () {
  function escStr(s) {
    return '"' + String(s)
      .replace(/\\/g, "\\\\")
      .replace(/"/g, '\\"')
      .replace(/\r/g, "\\r")
      .replace(/\n/g, "\\n")
      .replace(/\t/g, "\\t") + '"';
  }
  if (typeof JSON.stringify !== "function") {
    JSON.stringify = function (val) {
      if (val === null || val === undefined) return "null";
      var t = typeof val;
      if (t === "number") return isFinite(val) ? String(val) : "null";
      if (t === "boolean") return val ? "true" : "false";
      if (t === "string") return escStr(val);
      if (val instanceof Array) {
        var arr = [];
        for (var i = 0; i < val.length; i++) {
          arr.push(JSON.stringify(val[i]));
        }
        return "[" + arr.join(",") + "]";
      }
      if (t === "object") {
        var pairs = [];
        for (var k in val) {
          if (val.hasOwnProperty(k) && typeof val[k] !== "function" && typeof val[k] !== "undefined") {
            pairs.push(escStr(k) + ":" + JSON.stringify(val[k]));
          }
        }
        return "{" + pairs.join(",") + "}";
      }
      return "null";
    };
  }
  if (typeof JSON.parse !== "function") {
    JSON.parse = function (text) {
      return eval("(" + text + ")");
    };
  }
})();

var AGY_PPRO = (function () {
  var TICKS_PER_SEC = 254016000000;
  var DEFAULT_ZERO_DB_LEVEL = 0.1778279410038923; // 10^(-15/20) fallback for Premiere Volume Level

  function ok(data) {
    return JSON.stringify({ ok: true, data: data });
  }

  function fail(msg) {
    return JSON.stringify({ ok: false, error: String(msg) });
  }

  function normPath(p) {
    if (!p) return "";
    return String(p).replace(/\\/g, "/").toLowerCase();
  }

  function safeSeconds(timeObj) {
    if (!timeObj) return 0;
    try {
      if (typeof timeObj.seconds === "number") return Math.round(timeObj.seconds * 1000) / 1000;
      if (timeObj.ticks) return Math.round((Number(timeObj.ticks) / TICKS_PER_SEC) * 1000) / 1000;
    } catch (e) {}
    return 0;
  }

  function makeTime(sec) {
    var t = new Time();
    t.seconds = Number(sec || 0);
    return t;
  }

  function getItemTypeName(t) {
    if (t === 1) return "CLIP";
    if (t === 2) return "BIN";
    if (t === 3) return "ROOT";
    if (t === 4) return "FILE";
    return "UNKNOWN_" + String(t);
  }

  function findComponentProp(clip, compNames, propNames) {
    if (!clip || !clip.components) return null;
    for (var c = 0; c < clip.components.numItems; c++) {
      var comp = clip.components[c];
      if (!comp) continue;
      var cName = String(comp.displayName || "").toLowerCase();
      var cMatch = String(comp.matchName || "").toLowerCase();
      var matchedComp = false;
      for (var i = 0; i < compNames.length; i++) {
        var target = compNames[i].toLowerCase();
        if (cName === target || cMatch.indexOf(target) !== -1) {
          matchedComp = true;
          break;
        }
      }
      if (!matchedComp || !comp.properties) continue;
      for (var p = 0; p < comp.properties.numItems; p++) {
        var prop = comp.properties[p];
        if (!prop) continue;
        var pName = String(prop.displayName || "").toLowerCase();
        for (var j = 0; j < propNames.length; j++) {
          if (pName === propNames[j].toLowerCase()) {
            return prop;
          }
        }
      }
    }
    return null;
  }

  function findClipAtTime(track, startSec, tolSec) {
    if (!track || !track.clips) return null;
    var tol = typeof tolSec === "number" ? tolSec : 0.08;
    for (var i = track.clips.numItems - 1; i >= 0; i--) {
      var cl = track.clips[i];
      if (!cl) continue;
      var st = safeSeconds(cl.start);
      if (Math.abs(st - startSec) <= tol) return cl;
    }
    return null;
  }

  function removeOrMuteAudioAtTime(seq, startSec, mode) {
    var affected = 0;
    if (!seq || !seq.audioTracks) return 0;
    for (var a = 0; a < seq.audioTracks.numTracks; a++) {
      var at = seq.audioTracks[a];
      if (!at || !at.clips) continue;
      for (var c = at.clips.numItems - 1; c >= 0; c--) {
        var aclip = at.clips[c];
        if (!aclip) continue;
        if (Math.abs(safeSeconds(aclip.start) - startSec) <= 0.08) {
          try {
            if (mode === "mute") {
              aclip.disabled = true;
            } else {
              aclip.remove(false, false);
            }
            affected++;
          } catch (e) {
            try { aclip.disabled = true; affected++; } catch (e2) {}
          }
        }
      }
    }
    return affected;
  }

  function applyAudioVolumeAndFades(aclip, volumeDb, fadeInSec, fadeOutSec, baseZeroLevel) {
    if (!aclip) return false;
    var levelProp = findComponentProp(aclip, ["Volume", "AE.ADBE Volume"], ["Level"]);
    if (!levelProp) return false;

    var base0 = typeof baseZeroLevel === "number" && baseZeroLevel > 0.0001
      ? baseZeroLevel
      : DEFAULT_ZERO_DB_LEVEL;

    try {
      var curVal = levelProp.getValue();
      if (typeof curVal === "number" && curVal > 0.01 && curVal <= 1.0 && typeof baseZeroLevel !== "number") {
        // Freshly inserted clips start at 0 dB, so curVal is the exact 0dB reference for this Premiere build
        base0 = curVal;
      }
    } catch (e) {}

    var db = typeof volumeDb === "number" ? volumeDb : 0;
    var targetLin = base0 * Math.pow(10, db / 20.0);
    if (targetLin > 1.0) targetLin = 1.0;
    if (targetLin < 0.0) targetLin = 0.0;

    var fIn = typeof fadeInSec === "number" && fadeInSec > 0 ? fadeInSec : 0;
    var fOut = typeof fadeOutSec === "number" && fadeOutSec > 0 ? fadeOutSec : 0;

    if (fIn <= 0 && fOut <= 0) {
      try { levelProp.setTimeVarying(false); } catch (e) {}
      levelProp.setValue(targetLin, true);
      return true;
    }

    // Premiere keyframe times on clip components use clip-internal media time (inPoint -> outPoint)
    var inS = safeSeconds(aclip.inPoint);
    var outS = safeSeconds(aclip.outPoint);
    var durS = outS - inS;
    if (durS <= 0.05) {
      levelProp.setValue(targetLin, true);
      return true;
    }
    if (fIn + fOut > durS * 0.9) {
      var scaleF = (durS * 0.9) / (fIn + fOut);
      fIn = fIn * scaleF;
      fOut = fOut * scaleF;
    }

    try {
      levelProp.setTimeVarying(true);
      if (fIn > 0) {
        levelProp.addKey(inS);
        levelProp.setValueAtKey(inS, 0.0001, true);
        levelProp.addKey(inS + fIn);
        levelProp.setValueAtKey(inS + fIn, targetLin, true);
      } else {
        levelProp.addKey(inS);
        levelProp.setValueAtKey(inS, targetLin, true);
      }
      if (fOut > 0) {
        levelProp.addKey(outS - fOut);
        levelProp.setValueAtKey(outS - fOut, targetLin, true);
        levelProp.addKey(outS);
        levelProp.setValueAtKey(outS, 0.0001, true);
      } else {
        levelProp.addKey(outS);
        levelProp.setValueAtKey(outS, targetLin, true);
      }
      return true;
    } catch (e) {
      try { levelProp.setValue(targetLin, true); } catch (e2) {}
      return false;
    }
  }

  function applyVideoTransformAndFades(vclip, opts) {
    if (!vclip || !opts) return;
    if (typeof opts.scalePct === "number") {
      var scaleProp = findComponentProp(vclip, ["Motion", "AE.ADBE Motion"], ["Scale"]);
      if (scaleProp) {
        try { scaleProp.setValue(opts.scalePct, true); } catch (e) {}
      }
    }
    if (typeof opts.posX === "number" && typeof opts.posY === "number") {
      var posProp = findComponentProp(vclip, ["Motion", "AE.ADBE Motion"], ["Position"]);
      if (posProp) {
        try { posProp.setValue([opts.posX, opts.posY], true); } catch (e) {}
      }
    }

    var fIn = typeof opts.fadeInSec === "number" && opts.fadeInSec > 0 ? opts.fadeInSec : 0;
    var fOut = typeof opts.fadeOutSec === "number" && opts.fadeOutSec > 0 ? opts.fadeOutSec : 0;
    if (fIn > 0 || fOut > 0 || typeof opts.opacityPct === "number") {
      var opProp = findComponentProp(vclip, ["Opacity", "AE.ADBE Opacity"], ["Opacity"]);
      if (opProp) {
        var targetOp = typeof opts.opacityPct === "number" ? opts.opacityPct : 100.0;
        if (fIn <= 0 && fOut <= 0) {
          try { opProp.setTimeVarying(false); } catch (e) {}
          try { opProp.setValue(targetOp, true); } catch (e) {}
        } else {
          var inS = safeSeconds(vclip.inPoint);
          var outS = safeSeconds(vclip.outPoint);
          var durS = outS - inS;
          if (durS > 0.05) {
            if (fIn + fOut > durS * 0.9) {
              var sf = (durS * 0.9) / (fIn + fOut);
              fIn = fIn * sf;
              fOut = fOut * sf;
            }
            try {
              opProp.setTimeVarying(true);
              if (fIn > 0) {
                opProp.addKey(inS);
                opProp.setValueAtKey(inS, 0.0, true);
                opProp.addKey(inS + fIn);
                opProp.setValueAtKey(inS + fIn, targetOp, true);
              } else {
                opProp.addKey(inS);
                opProp.setValueAtKey(inS, targetOp, true);
              }
              if (fOut > 0) {
                opProp.addKey(outS - fOut);
                opProp.setValueAtKey(outS - fOut, targetOp, true);
                opProp.addKey(outS);
                opProp.setValueAtKey(outS, 0.0, true);
              }
            } catch (e) {}
          }
        }
      }
    }
  }

  function collectItems(bin, binPath, results) {
    if (!bin || !bin.children) return;
    var count = bin.children.numItems;
    for (var i = 0; i < count; i++) {
      var item = bin.children[i];
      if (!item) continue;
      if (item.type === 2) {
        collectItems(item, binPath ? (binPath + "/" + item.name) : item.name, results);
      } else {
        var mediaPath = "";
        try { mediaPath = item.getMediaPath() || ""; } catch (e) {}
        var isSeq = false;
        try { isSeq = item.isSequence(); } catch (e) {}
        var markerList = [];
        try {
          var markers = item.getMarkers();
          if (markers && markers.numMarkers > 0) {
            var m = markers.getFirstMarker();
            while (m) {
              markerList.push({
                name: m.name || "",
                comments: m.comments || "",
                start: safeSeconds(m.start),
                end: safeSeconds(m.end)
              });
              m = markers.getNextMarker(m);
            }
          }
        } catch (e) {}

        var durationSec = 0;
        try {
          var outPt = item.getOutPoint(4);
          var inPt = item.getInPoint(4);
          if (outPt && inPt) {
            durationSec = Math.max(0, safeSeconds(outPt) - safeSeconds(inPt));
          }
        } catch (e) {}

        results.push({
          name: item.name || "",
          bin: binPath || "Root",
          type: isSeq ? "SEQUENCE" : getItemTypeName(item.type),
          nodeId: item.nodeId || "",
          mediaPath: mediaPath,
          duration: durationSec,
          markers: markerList
        });
      }
    }
  }

  function findItemByMediaPathOrName(bin, targetPath, targetName) {
    if (!bin || !bin.children) return null;
    var normTarget = normPath(targetPath);
    var lowerName = targetName ? String(targetName).toLowerCase() : "";
    for (var i = 0; i < bin.children.numItems; i++) {
      var item = bin.children[i];
      if (!item) continue;
      if (item.type === 2) {
        var found = findItemByMediaPathOrName(item, targetPath, targetName);
        if (found) return found;
      } else {
        var mp = "";
        try { mp = item.getMediaPath() || ""; } catch (e) {}
        if (normTarget && mp && normPath(mp) === normTarget) return item;
        if (lowerName && item.name && item.name.toLowerCase() === lowerName) return item;
      }
    }
    return null;
  }

  function findOrCreateBin(binName) {
    var root = app.project.rootItem;
    if (!binName) return root;
    for (var i = 0; i < root.children.numItems; i++) {
      var c = root.children[i];
      if (c && c.type === 2 && c.name === binName) {
        return c;
      }
    }
    return root.createBin(binName);
  }

  function getProjectSummary() {
    try {
      if (!app.project) return fail("No active Premiere Pro project.");
      var items = [];
      collectItems(app.project.rootItem, "", items);

      var seq = app.project.activeSequence;
      var activeSeq = null;
      if (seq) {
        var fW = 0;
        var fH = 0;
        try {
          var sSet = seq.getSettings();
          if (sSet) {
            fW = sSet.videoFrameWidth || 0;
            fH = sSet.videoFrameHeight || 0;
          }
        } catch (e) {}
        activeSeq = {
          name: seq.name,
          id: seq.sequenceID,
          width: fW,
          height: fH,
          end: safeSeconds(seq.end),
          videoTracks: seq.videoTracks ? seq.videoTracks.numTracks : 0,
          audioTracks: seq.audioTracks ? seq.audioTracks.numTracks : 0,
          playhead: safeSeconds(seq.getPlayerPosition())
        };
      }

      return ok({
        projectName: app.project.name,
        projectPath: app.project.path,
        activeSequence: activeSeq,
        itemCount: items.length,
        items: items
      });
    } catch (e) {
      return fail("getProjectSummary error: " + e.toString());
    }
  }

  function getTimelineState() {
    try {
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence open in Premiere Pro.");

      var videoTracks = [];
      for (var v = 0; v < seq.videoTracks.numTracks; v++) {
        var vt = seq.videoTracks[v];
        var vClips = [];
        for (var c = 0; c < vt.clips.numItems; c++) {
          var clip = vt.clips[c];
          var mp = "";
          try { if (clip.projectItem) mp = clip.projectItem.getMediaPath() || ""; } catch (e) {}
          vClips.push({
            index: c,
            name: clip.name,
            mediaPath: mp,
            start: safeSeconds(clip.start),
            end: safeSeconds(clip.end),
            duration: safeSeconds(clip.duration),
            inPoint: safeSeconds(clip.inPoint),
            outPoint: safeSeconds(clip.outPoint),
            disabled: Boolean(clip.disabled),
            selected: clip.isSelected ? clip.isSelected() : false
          });
        }
        videoTracks.push({ trackIndex: v, name: vt.name || ("V" + (v + 1)), clips: vClips });
      }

      var audioTracks = [];
      for (var a = 0; a < seq.audioTracks.numTracks; a++) {
        var at = seq.audioTracks[a];
        var aClips = [];
        for (var ac = 0; ac < at.clips.numItems; ac++) {
          var aclip = at.clips[ac];
          var amp = "";
          try { if (aclip.projectItem) amp = aclip.projectItem.getMediaPath() || ""; } catch (e) {}
          aClips.push({
            index: ac,
            name: aclip.name,
            mediaPath: amp,
            start: safeSeconds(aclip.start),
            end: safeSeconds(aclip.end),
            duration: safeSeconds(aclip.duration),
            inPoint: safeSeconds(aclip.inPoint),
            outPoint: safeSeconds(aclip.outPoint),
            disabled: Boolean(aclip.disabled),
            selected: aclip.isSelected ? aclip.isSelected() : false
          });
        }
        audioTracks.push({ trackIndex: a, name: at.name || ("A" + (a + 1)), clips: aClips });
      }

      var seqMarkers = [];
      try {
        var ms = seq.markers;
        if (ms && ms.numMarkers > 0) {
          var m = ms.getFirstMarker();
          while (m) {
            seqMarkers.push({
              name: m.name || "",
              comments: m.comments || "",
              start: safeSeconds(m.start),
              end: safeSeconds(m.end)
            });
            m = ms.getNextMarker(m);
          }
        }
      } catch (e) {}

      return ok({
        sequenceName: seq.name,
        playhead: safeSeconds(seq.getPlayerPosition()),
        end: safeSeconds(seq.end),
        videoTracks: videoTracks,
        audioTracks: audioTracks,
        markers: seqMarkers
      });
    } catch (e) {
      return fail("getTimelineState error: " + e.toString());
    }
  }

  function addClipMarkers(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var item = findItemByMediaPathOrName(app.project.rootItem, payload.mediaPath, payload.clipName);
      if (!item) return fail("Clip not found in Project: " + (payload.mediaPath || payload.clipName));

      var markers = item.getMarkers();
      if (!markers) return fail("Clip does not support markers.");

      var list = payload.markers || [];
      var added = 0;
      for (var i = 0; i < list.length; i++) {
        var md = list[i];
        var st = Number(md.start || 0);
        var en = Number(md.end || st);
        var m = markers.createMarker(st);
        m.name = String(md.name || ("Shot " + (i + 1)));
        m.comments = String(md.comments || "");
        if (en > st) {
          m.end = en;
        }
        if (typeof md.colorIndex === "number") {
          try { m.setColorByIndex(md.colorIndex); } catch (e) {}
        }
        added++;
      }
      return ok({ clip: item.name, markersAdded: added });
    } catch (e) {
      return fail("addClipMarkers error: " + e.toString());
    }
  }

  function addSequenceMarkers(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var list = payload.markers || [];
      var added = 0;
      for (var i = 0; i < list.length; i++) {
        var md = list[i];
        var st = Number(md.start || 0);
        var en = Number(md.end || st);
        var m = seq.markers.createMarker(st);
        m.name = String(md.name || ("AI Marker " + (i + 1)));
        m.comments = String(md.comments || "");
        if (en > st) m.end = en;
        if (typeof md.colorIndex === "number") {
          try { m.setColorByIndex(md.colorIndex); } catch (e) {}
        }
        added++;
      }
      return ok({ sequence: seq.name, markersAdded: added });
    } catch (e) {
      return fail("addSequenceMarkers error: " + e.toString());
    }
  }

  function importFilesToBin(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var files = payload.files || [];
      if (files.length === 0) return fail("No files provided.");
      var bin = findOrCreateBin(payload.binName || "AI_Assets");
      var imported = app.project.importFiles(files, true, bin, false);
      return ok({ imported: Boolean(imported), bin: bin.name, count: files.length });
    } catch (e) {
      return fail("importFilesToBin error: " + e.toString());
    }
  }

  function buildRoughCut(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var edits = payload.edits || [];
      if (edits.length === 0) return fail("Empty edit list.");

      var seq = app.project.activeSequence;
      if (!seq) {
        return fail("Please create or open an active Sequence in Premiere Pro first (File > New > Sequence).");
      }

      var videoTrackIdx = typeof payload.videoTrack === "number" ? payload.videoTrack : 0;
      var cursor = typeof payload.startAt === "number" ? payload.startAt : 0;
      if (payload.appendToEnd) {
        cursor = safeSeconds(seq.end);
      }

      var muteOriginalAudio = Boolean(payload.muteOriginalAudio);
      var audioStripMode = payload.audioStripMode || "remove"; // "remove" or "mute"
      var defaultScalePct = typeof payload.defaultScalePct === "number" ? payload.defaultScalePct : null;

      var vTrack = seq.videoTracks[videoTrackIdx];
      if (!vTrack) return fail("Video track index " + videoTrackIdx + " does not exist.");

      if (payload.clearTrackBeforeBuild) {
        for (var cl = vTrack.clips.numItems - 1; cl >= 0; cl--) {
          try { vTrack.clips[cl].remove(false, false); } catch (e) {}
        }
      }

      var placed = [];
      var strippedAudioCount = 0;

      for (var i = 0; i < edits.length; i++) {
        var ed = edits[i];
        var item = findItemByMediaPathOrName(app.project.rootItem, ed.mediaPath, ed.clipName);
        if (!item && ed.mediaPath) {
          var bin = findOrCreateBin(payload.binName || "AI_Footage");
          app.project.importFiles([ed.mediaPath], true, bin, false);
          item = findItemByMediaPathOrName(app.project.rootItem, ed.mediaPath, ed.clipName);
        }
        if (!item) {
          placed.push({ index: i, ok: false, error: "Item not found: " + (ed.clipName || ed.mediaPath) });
          continue;
        }

        var inSec = Number(ed.inSec || 0);
        var outSec = Number(ed.outSec || 0);
        var segDur = outSec > inSec ? (outSec - inSec) : 3.0;

        try {
          item.clearInPoint();
          item.clearOutPoint();
        } catch (e) {}

        var inTicks = String(Math.round(inSec * TICKS_PER_SEC));
        var outTicks = String(Math.round((inSec + segDur) * TICKS_PER_SEC));
        try {
          item.setInPoint(inTicks, 4);
          item.setOutPoint(outTicks, 4);
        } catch (e) {
          try {
            item.setInPoint(inSec, 4);
            item.setOutPoint(inSec + segDur, 4);
          } catch (e2) {}
        }

        var placeTime = makeTime(cursor);
        vTrack.overwriteClip(item, placeTime);

        // Strip or mute raw camera audio (e.g. director calling "1.1 dien!")
        var stripThis = typeof ed.muteOriginalAudio === "boolean" ? ed.muteOriginalAudio : muteOriginalAudio;
        if (stripThis) {
          strippedAudioCount += removeOrMuteAudioAtTime(seq, cursor, audioStripMode);
        }

        // Apply optional scale / punch-in / Dip to Black fades
        var placedVClip = findClipAtTime(vTrack, cursor, 0.08);
        var fxOpts = {
          scalePct: typeof ed.scalePct === "number" ? ed.scalePct : defaultScalePct,
          posX: ed.posX,
          posY: ed.posY,
          opacityPct: ed.opacityPct,
          fadeInSec: ed.fadeInSec,
          fadeOutSec: ed.fadeOutSec
        };
        if (placedVClip && (fxOpts.scalePct !== null || typeof fxOpts.fadeInSec === "number" || typeof fxOpts.fadeOutSec === "number" || typeof fxOpts.posX === "number")) {
          applyVideoTransformAndFades(placedVClip, fxOpts);
        }

        if (ed.label || ed.scriptLine) {
          try {
            var sm = seq.markers.createMarker(cursor);
            sm.name = String(ed.label || ("Scene " + (i + 1)));
            sm.comments = String(ed.scriptLine || "");
            sm.end = cursor + segDur;
            if (typeof ed.colorIndex === "number") {
              try { sm.setColorByIndex(ed.colorIndex); } catch (e3) {}
            }
          } catch (e) {}
        }

        placed.push({
          index: i,
          ok: true,
          clip: item.name,
          timelineStart: Math.round(cursor * 1000) / 1000,
          timelineEnd: Math.round((cursor + segDur) * 1000) / 1000
        });
        cursor += segDur;
      }

      return ok({
        sequence: seq.name,
        totalPlaced: placed.length,
        strippedRawAudio: strippedAudioCount,
        totalDuration: Math.round(cursor * 1000) / 1000,
        placements: placed
      });
    } catch (e) {
      return fail("buildRoughCut error: " + e.toString());
    }
  }

  function insertSingleAudioInternal(seq, spec) {
    var filePath = spec.filePath;
    if (!filePath) return { ok: false, error: "Missing filePath." };

    var bin = findOrCreateBin(spec.binName || "AI_Audio");
    var item = findItemByMediaPathOrName(app.project.rootItem, filePath, null);
    if (!item) {
      app.project.importFiles([filePath], true, bin, false);
      item = findItemByMediaPathOrName(app.project.rootItem, filePath, null);
    }
    if (!item) return { ok: false, error: "Failed to import audio file: " + filePath };

    try {
      item.clearInPoint();
      item.clearOutPoint();
    } catch (e) {}

    if (typeof spec.inSec === "number" && typeof spec.outSec === "number" && spec.outSec > spec.inSec) {
      try {
        item.setInPoint(String(Math.round(spec.inSec * TICKS_PER_SEC)), 2);
        item.setOutPoint(String(Math.round(spec.outSec * TICKS_PER_SEC)), 2);
      } catch (e) {
        try {
          item.setInPoint(String(Math.round(spec.inSec * TICKS_PER_SEC)), 4);
          item.setOutPoint(String(Math.round(spec.outSec * TICKS_PER_SEC)), 4);
        } catch (e2) {}
      }
    }

    var trackIdx = typeof spec.audioTrack === "number" ? spec.audioTrack : 1;
    if (trackIdx < 0) trackIdx = 0;
    if (trackIdx >= seq.audioTracks.numTracks) {
      trackIdx = seq.audioTracks.numTracks - 1;
    }
    var aTrack = seq.audioTracks[trackIdx];
    var startSec = typeof spec.startSec === "number" ? spec.startSec : safeSeconds(seq.getPlayerPosition());

    aTrack.overwriteClip(item, makeTime(startSec));

    var placedClip = findClipAtTime(aTrack, startSec, 0.08);
    var levelApplied = false;
    if (placedClip && (typeof spec.volumeDb === "number" || typeof spec.fadeInSec === "number" || typeof spec.fadeOutSec === "number")) {
      levelApplied = applyAudioVolumeAndFades(placedClip, spec.volumeDb, spec.fadeInSec, spec.fadeOutSec, null);
    }

    return {
      ok: true,
      audioTrack: "A" + (trackIdx + 1),
      file: item.name,
      startSec: startSec,
      volumeDb: typeof spec.volumeDb === "number" ? spec.volumeDb : 0,
      levelApplied: levelApplied
    };
  }

  function insertAudioClip(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var res = insertSingleAudioInternal(seq, payload);
      if (!res.ok) return fail(res.error);
      res.sequence = seq.name;
      return ok(res);
    } catch (e) {
      return fail("insertAudioClip error: " + e.toString());
    }
  }

  function batchInsertAudio(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var clips = payload.clips || [];
      if (clips.length === 0) return fail("Empty audio clip list.");

      var results = [];
      var okCount = 0;
      for (var i = 0; i < clips.length; i++) {
        var r = insertSingleAudioInternal(seq, clips[i]);
        r.index = i;
        if (r.ok) okCount++;
        results.push(r);
      }
      return ok({
        sequence: seq.name,
        requested: clips.length,
        inserted: okCount,
        results: results
      });
    } catch (e) {
      return fail("batchInsertAudio error: " + e.toString());
    }
  }

  function applyAutoDucking(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");

      var voiceIdx = typeof payload.voiceTrack === "number" ? payload.voiceTrack : 0;
      var bgmIdx = typeof payload.bgmTrack === "number" ? payload.bgmTrack : 3;
      var normalDb = typeof payload.normalDb === "number" ? payload.normalDb : -14.0;
      var duckedDb = typeof payload.duckedDb === "number" ? payload.duckedDb : -21.0;
      var fadeSec = typeof payload.fadeSec === "number" ? payload.fadeSec : 0.25;
      var mergeGap = typeof payload.mergeGapSec === "number" ? payload.mergeGapSec : 0.6;

      if (voiceIdx >= seq.audioTracks.numTracks || bgmIdx >= seq.audioTracks.numTracks) {
        return fail("Audio track index out of range (sequence has " + seq.audioTracks.numTracks + " audio tracks).");
      }

      var vTrack = seq.audioTracks[voiceIdx];
      var bTrack = seq.audioTracks[bgmIdx];

      // 1. Collect and merge speech intervals on voiceTrack
      var rawSpans = [];
      for (var i = 0; i < vTrack.clips.numItems; i++) {
        var vc = vTrack.clips[i];
        if (!vc || vc.disabled) continue;
        rawSpans.push({ s: safeSeconds(vc.start), e: safeSeconds(vc.end) });
      }
      rawSpans.sort(function (a, b) { return a.s - b.s; });

      var spans = [];
      for (var j = 0; j < rawSpans.length; j++) {
        if (spans.length === 0 || rawSpans[j].s > spans[spans.length - 1].e + mergeGap) {
          spans.push({ s: rawSpans[j].s, e: rawSpans[j].e });
        } else if (rawSpans[j].e > spans[spans.length - 1].e) {
          spans[spans.length - 1].e = rawSpans[j].e;
        }
      }

      // 2. Apply keyframes to each BGM clip on bgmTrack
      var normalLin = DEFAULT_ZERO_DB_LEVEL * Math.pow(10, normalDb / 20.0);
      var duckedLin = DEFAULT_ZERO_DB_LEVEL * Math.pow(10, duckedDb / 20.0);
      var duckedClips = 0;
      var totalKeys = 0;

      for (var b = 0; b < bTrack.clips.numItems; b++) {
        var bc = bTrack.clips[b];
        if (!bc || bc.disabled) continue;
        var levelProp = findComponentProp(bc, ["Volume", "AE.ADBE Volume"], ["Level"]);
        if (!levelProp) continue;

        var tlStart = safeSeconds(bc.start);
        var tlEnd = safeSeconds(bc.end);
        var mediaIn = safeSeconds(bc.inPoint);
        var mediaOut = safeSeconds(bc.outPoint);

        try { levelProp.setTimeVarying(true); } catch (e) {}

        // Helper converting timeline time -> clip internal media time
        function toMedia(tlSec) {
          var m = mediaIn + (tlSec - tlStart);
          if (m < mediaIn) m = mediaIn;
          if (m > mediaOut) m = mediaOut;
          return m;
        }

        // Set clip baseline at start
        try {
          levelProp.addKey(mediaIn);
          levelProp.setValueAtKey(mediaIn, normalLin, true);
          totalKeys++;
        } catch (e) {}

        var hitAny = false;
        for (var sIdx = 0; sIdx < spans.length; sIdx++) {
          var sp = spans[sIdx];
          if (sp.e <= tlStart || sp.s >= tlEnd) continue;
          hitAny = true;
          var t1 = Math.max(tlStart, sp.s - fadeSec);
          var t2 = Math.max(tlStart, sp.s);
          var t3 = Math.min(tlEnd, sp.e);
          var t4 = Math.min(tlEnd, sp.e + fadeSec);

          var pts = [
            { t: toMedia(t1), v: normalLin },
            { t: toMedia(t2), v: duckedLin },
            { t: toMedia(t3), v: duckedLin },
            { t: toMedia(t4), v: normalLin }
          ];
          for (var k = 0; k < pts.length; k++) {
            try {
              levelProp.addKey(pts[k].t);
              levelProp.setValueAtKey(pts[k].t, pts[k].v, true);
              totalKeys++;
            } catch (e) {}
          }
        }
        if (hitAny) duckedClips++;
      }

      return ok({
        sequence: seq.name,
        voiceSpansMerged: spans.length,
        bgmClipsDucked: duckedClips,
        keyframesWritten: totalKeys,
        normalDb: normalDb,
        duckedDb: duckedDb
      });
    } catch (e) {
      return fail("applyAutoDucking error: " + e.toString());
    }
  }

  function muteOrClearAudioTrack(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var trackIdx = typeof payload.audioTrack === "number" ? payload.audioTrack : 0;
      var mode = payload.mode || "mute"; // "mute" | "unmute" | "clear"
      if (trackIdx < 0 || trackIdx >= seq.audioTracks.numTracks) {
        return fail("Invalid audioTrack index: " + trackIdx);
      }
      var tr = seq.audioTracks[trackIdx];
      var count = 0;
      for (var i = tr.clips.numItems - 1; i >= 0; i--) {
        var cl = tr.clips[i];
        if (!cl) continue;
        if (mode === "clear") {
          try { cl.remove(false, false); count++; } catch (e) {}
        } else if (mode === "unmute") {
          cl.disabled = false;
          count++;
        } else {
          cl.disabled = true;
          count++;
        }
      }
      return ok({ sequence: seq.name, audioTrack: "A" + (trackIdx + 1), mode: mode, affectedClips: count });
    } catch (e) {
      return fail("muteOrClearAudioTrack error: " + e.toString());
    }
  }

  function applyVisualFxToClip(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var vIdx = typeof payload.videoTrack === "number" ? payload.videoTrack : 0;
      if (vIdx < 0 || vIdx >= seq.videoTracks.numTracks) return fail("Invalid videoTrack index.");
      var vt = seq.videoTracks[vIdx];

      var clip = null;
      if (typeof payload.clipIndex === "number" && payload.clipIndex >= 0 && payload.clipIndex < vt.clips.numItems) {
        clip = vt.clips[payload.clipIndex];
      } else if (typeof payload.atSec === "number") {
        clip = findClipAtTime(vt, payload.atSec, 0.2);
      }
      if (!clip) return fail("Video clip not found on V" + (vIdx + 1));

      applyVideoTransformAndFades(clip, payload);
      return ok({ sequence: seq.name, videoTrack: "V" + (vIdx + 1), clip: clip.name });
    } catch (e) {
      return fail("applyVisualFxToClip error: " + e.toString());
    }
  }

  function insertVideoClip(payloadStr) {
    try {
      var payload = JSON.parse(payloadStr);
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var filePath = payload.filePath;
      if (!filePath) return fail("Missing filePath.");

      var bin = findOrCreateBin(payload.binName || "AI_Media");
      var item = findItemByMediaPathOrName(app.project.rootItem, filePath, null);
      if (!item) {
        app.project.importFiles([filePath], true, bin, false);
        item = findItemByMediaPathOrName(app.project.rootItem, filePath, null);
      }
      if (!item) return fail("Failed to import video file: " + filePath);

      try {
        item.clearInPoint();
        item.clearOutPoint();
      } catch (e) {}

      if (typeof payload.inSec === "number" && typeof payload.outSec === "number" && payload.outSec > payload.inSec) {
        try {
          item.setInPoint(String(Math.round(payload.inSec * TICKS_PER_SEC)), 4);
          item.setOutPoint(String(Math.round(payload.outSec * TICKS_PER_SEC)), 4);
        } catch (e) {}
      }

      var trackIdx = typeof payload.videoTrack === "number" ? payload.videoTrack : 0;
      if (trackIdx >= seq.videoTracks.numTracks) trackIdx = seq.videoTracks.numTracks - 1;
      var vTrack = seq.videoTracks[trackIdx];
      var startSec = typeof payload.startSec === "number" ? payload.startSec : safeSeconds(seq.getPlayerPosition());

      vTrack.overwriteClip(item, makeTime(startSec));
      if (payload.muteOriginalAudio) {
        removeOrMuteAudioAtTime(seq, startSec, payload.audioStripMode || "remove");
      }
      var placedV = findClipAtTime(vTrack, startSec, 0.08);
      if (placedV) {
        applyVideoTransformAndFades(placedV, payload);
      }

      return ok({
        sequence: seq.name,
        videoTrack: "V" + (trackIdx + 1),
        file: item.name,
        startSec: startSec
      });
    } catch (e) {
      return fail("insertVideoClip error: " + e.toString());
    }
  }

  function setPlayhead(sec) {
    try {
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var ticks = String(Math.round(Number(sec || 0) * TICKS_PER_SEC));
      seq.setPlayerPosition(ticks);
      return ok({ playhead: Number(sec || 0) });
    } catch (e) {
      return fail("setPlayhead error: " + e.toString());
    }
  }

  function getSelectedTimelineClips() {
    try {
      var seq = app.project.activeSequence;
      if (!seq) return fail("No active sequence.");
      var selected = [];
      for (var v = 0; v < seq.videoTracks.numTracks; v++) {
        var vt = seq.videoTracks[v];
        for (var c = 0; c < vt.clips.numItems; c++) {
          var clip = vt.clips[c];
          if (clip.isSelected && clip.isSelected()) {
            var mp = "";
            try { if (clip.projectItem) mp = clip.projectItem.getMediaPath() || ""; } catch (e) {}
            selected.push({
              trackType: "video",
              trackIndex: v,
              index: c,
              name: clip.name,
              mediaPath: mp,
              start: safeSeconds(clip.start),
              end: safeSeconds(clip.end),
              duration: safeSeconds(clip.duration),
              inPoint: safeSeconds(clip.inPoint),
              outPoint: safeSeconds(clip.outPoint)
            });
          }
        }
      }
      return ok({ sequence: seq.name, selected: selected });
    } catch (e) {
      return fail("getSelectedTimelineClips error: " + e.toString());
    }
  }

  function runCustomScript(codeStr) {
    try {
      var res = eval(codeStr);
      return ok({ result: res === undefined ? "executed" : res });
    } catch (e) {
      return fail("runCustomScript error: " + e.toString());
    }
  }

  return {
    getProjectSummary: getProjectSummary,
    getTimelineState: getTimelineState,
    addClipMarkers: addClipMarkers,
    addSequenceMarkers: addSequenceMarkers,
    importFilesToBin: importFilesToBin,
    buildRoughCut: buildRoughCut,
    insertAudioClip: insertAudioClip,
    batchInsertAudio: batchInsertAudio,
    applyAutoDucking: applyAutoDucking,
    muteOrClearAudioTrack: muteOrClearAudioTrack,
    applyVisualFxToClip: applyVisualFxToClip,
    insertVideoClip: insertVideoClip,
    setPlayhead: setPlayhead,
    getSelectedTimelineClips: getSelectedTimelineClips,
    runCustomScript: runCustomScript
  };
})();
