/**
 * Minimal Adobe CEP CSInterface bridge for Premiere Pro 2020-2026+
 */
function CSInterface() {
  this.hostEnvironment = null;
  try {
    if (window.__adobe_cep__) {
      this.hostEnvironment = JSON.parse(window.__adobe_cep__.getHostEnvironment());
    }
  } catch (e) {
    this.hostEnvironment = null;
  }
}

CSInterface.prototype.evalScript = function (script, callback) {
  if (!window.__adobe_cep__) {
    if (callback) {
      callback(JSON.stringify({ ok: false, error: "Not running inside Adobe Premiere Pro CEP host." }));
    }
    return;
  }
  var cb = callback || function () {};
  window.__adobe_cep__.evalScript(script, cb);
};

CSInterface.prototype.getSystemPath = function (pathType) {
  if (!window.__adobe_cep__) return "";
  return decodeURI(window.__adobe_cep__.getSystemPath(pathType));
};

CSInterface.prototype.addEventListener = function (type, listener, obj) {
  if (window.__adobe_cep__) {
    window.__adobe_cep__.addEventListener(type, listener, obj);
  }
};

CSInterface.prototype.isInPremiere = function () {
  return Boolean(window.__adobe_cep__);
};
