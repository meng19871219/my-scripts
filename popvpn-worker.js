// popvpn-worker - PopVPN 通用订阅链接（Cloudflare Workers 版）
//
// 架构（关键：不要每次拉订阅都登录，那样会刷设备数）：
//   Cron Trigger 定时 refresh(): 用 KV 里存的 token 拉节点 -> 存 KV 缓存
//   fetch /sub/<SUB_TOKEN>:      只读 KV 缓存返回订阅，零 PopVPN 请求
// 登录只在 token/refresh 都失效时发生，且 device_id 固定（Secret
// POPVPN_DEVICE_ID），所以长期只占账号的 1 台设备。
//
// 需要的绑定/密钥见 wrangler.toml 和 README.md。

const BASE = "https://api.popvpn.app/api/";
const PLATFORMS = {
  windows: { channel: "direct", appVersion: "1.1.4.6",
             userAgent: "PopVPN-Windows/1.1.4.6", deviceName: "Windows PC" },
  android: { channel: "store", appVersion: "1.1.3",
             userAgent: "okhttp/4.12.0", deviceName: "Pixel 8" },
};
const DEFAULT_LOCATIONS = ["JP", "HK", "TW", "SG", "KR", "US:SanJose",
  "US:Seattle", "GB", "DE", "FR", "NL", "CA", "AU", "CH", "SE"];
const PROTOCOL_PREFERENCE = ["vless_reality", "vmess_tls", "vless_grpc",
  "vless", "vmess", "shadowsocks"];

// App 内置材料，key = SHA256(ctx前半 || label || ctx后半)
const MATERIAL = {
  hmac: ["d1c9b5605a620763419ffbd969d1062f", "popvpn.hmac.secret.v1",
         "10d31a4220b19cff590239afa6e0ba4d"],
  payload: ["b7bc75fcb59498bdf64a21966a9326a6", "popvpn.payload.enc.v1",
            "3f287af60202aacdd1c103e29fabe949"],
};
const PUBLISHER_PUBKEY_HEX =
  "e84307124c8f87e7df278f2885beca0c5d420ceeafb76ce6b40e41179ec10833";

// ---------------- 工具 ----------------
const enc = new TextEncoder();
const dec = new TextDecoder();
const hexToBytes = (h) => Uint8Array.from(h.match(/../g), (b) => parseInt(b, 16));
const bytesToHex = (buf) => [...new Uint8Array(buf)]
  .map((b) => b.toString(16).padStart(2, "0")).join("");
const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes)));
const b64url = (bytes) => b64(bytes).replaceAll("+", "-")
  .replaceAll("/", "_").replaceAll("=", "");
const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const sha256 = (data) => crypto.subtle.digest("SHA-256", data);

async function deriveKey([a, label, b]) {
  const parts = [hexToBytes(a), enc.encode(label), hexToBytes(b)];
  const buf = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let off = 0;
  for (const p of parts) { buf.set(p, off); off += p.length; }
  return sha256(buf);
}

async function gunzip(bytes) {
  const stream = new Blob([bytes]).stream()
    .pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

// ---------------- API 客户端 ----------------
export class PopVPNClient {
  constructor({ token = null, refreshToken = null, deviceId, nonce = 0,
                platform = "windows" }) {
    if (!deviceId) throw new Error("deviceId is required (fixed, see README)");
    this.token = token;
    this.refreshToken = refreshToken;
    this.deviceId = deviceId;
    this.nonce = nonce;
    this.platform = PLATFORMS[platform] ? platform : "windows";
    this._keys = null;
  }

  async keys() {
    if (!this._keys) {
      const [hmacRaw, payloadRaw] = await Promise.all(
        [deriveKey(MATERIAL.hmac), deriveKey(MATERIAL.payload)]);
      this._keys = {
        hmac: await crypto.subtle.importKey(
          "raw", hmacRaw, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]),
        payload: await crypto.subtle.importKey(
          "raw", payloadRaw, { name: "AES-GCM" }, false,
          ["encrypt", "decrypt"]),
      };
    }
    return this._keys;
  }

  async request(method, rel, bodyObj = null, query = null, auth = true) {
    let refreshed = false;
    for (let attempt = 0; attempt < 10; attempt++) {
      const [status, data] = await this._requestOnce(
        method, rel, bodyObj, query, auth);
      const msg = (data && data.message) || "";
      if (status === 401 && msg.toLowerCase().includes("nonce")) {
        this.nonce += 100000; // 本地 nonce 落后于服务端高水位，跳一大步
        continue;
      }
      if (status === 401 && auth && this.refreshToken && !refreshed
          && msg.toLowerCase().includes("unauthenticated")) {
        refreshed = true;
        if (await this._doRefresh()) continue;
      }
      return [status, data];
    }
    throw new Error(`request failed after retries: ${method} ${rel}`);
  }

  async _doRefresh() {
    const [st, data] = await this._requestOnce(
      "POST", "v1/auth/refresh", { refresh_token: this.refreshToken },
      null, false);
    const dd = (data && data.data) || {};
    if (st === 200 && dd.token) {
      this.token = dd.token;
      if (dd.refresh_token) this.refreshToken = dd.refresh_token;
      return true;
    }
    return false;
  }

  async _requestOnce(method, rel, bodyObj, query, auth) {
    const { hmac, payload } = await this.keys();
    const path = "/api/" + rel;
    const body = bodyObj != null ? enc.encode(JSON.stringify(bodyObj)) : null;
    this.nonce += 1;
    const ts = String(Math.floor(Date.now() / 1000));
    const qs = Object.entries(query || {}).sort()
      .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
      .join("&");
    const bodyHash = body ? bytesToHex(await sha256(body)) : "";
    const canonical = [method, path, qs, ts, String(this.nonce),
                       this.deviceId, bodyHash].join("\n");
    const sig = bytesToHex(await crypto.subtle.sign(
      "HMAC", hmac, enc.encode(canonical)));
    const reqId = b64url(crypto.getRandomValues(new Uint8Array(16)));
    const ident = PLATFORMS[this.platform];
    const headers = {
      "Accept": "application/json",
      "Content-Type": "application/json",
      "X-Platform": this.platform,
      "X-Pop-Platform": this.platform,
      "X-Channel": ident.channel,
      "X-App-Version": ident.appVersion,
      "X-Pop-App-Version": ident.appVersion,
      "User-Agent": ident.userAgent,
      "X-Request-Timestamp": ts,
      "X-Request-Nonce": String(this.nonce),
      "X-Request-Device-Id": this.deviceId,
      "X-Request-Signature": sig,
      "X-Payload-Enc": "v1",
      "X-Payload-Req-Id": reqId,
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Origin": "https://account.popvpn.app",
      "Referer": "https://account.popvpn.app/",
      "X-Payload-Accept-Comp": "gzip",
    };
    if (auth && this.token) headers["Authorization"] = "Bearer " + this.token;
    let wire = null;
    if (body) {
      const nonce = crypto.getRandomValues(new Uint8Array(12));
      const ct = await crypto.subtle.encrypt(
        { name: "AES-GCM", iv: nonce,
          additionalData: enc.encode(`v1|req|${method}|${path}|${reqId}`) },
        payload, body);
      wire = JSON.stringify({ v: 1, nonce: b64(nonce), ct: b64(ct) });
      headers["Content-Type"] = "application/vnd.popvpn.enc+json";
    }
    const url = BASE + rel + (qs ? "?" + qs : "");
    const resp = await fetch(url, { method, headers, body: wire });
    let raw = new Uint8Array(await resp.arrayBuffer());
    if (resp.headers.get("x-payload-enc") === "v1" && raw.length) {
      const comp = resp.headers.get("x-payload-comp");
      const aad = `v1|resp|${method}|${path}|${reqId}` + (comp ? `|${comp}` : "");
      const env = JSON.parse(dec.decode(raw));
      raw = new Uint8Array(await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: unb64(env.nonce),
          additionalData: enc.encode(aad) },
        payload, unb64(env.ct)));
      if (comp === "gzip") raw = await gunzip(raw);
    }
    try {
      return [resp.status, JSON.parse(dec.decode(raw))];
    } catch {
      return [resp.status, { raw: dec.decode(raw.slice(0, 500)) }];
    }
  }

  async login(email, password) {
    const ident = PLATFORMS[this.platform];
    const [st, data] = await this.request("POST", "v1/auth/login", {
      account_number: email, password, device_id: this.deviceId,
      device_name: ident.deviceName, platform: this.platform,
    }, null, false);
    const dd = (data && data.data) || {};
    if (st === 200 && dd.token) {
      this.token = dd.token;
      this.refreshToken = dd.refresh_token || null;
      return dd;
    }
    throw new Error(`login failed: ${st} ${(data && data.message) || ""}`);
  }
}

// ---------------- 节点拉取 ----------------
export async function fetchLocations(client) {
  const parts = [];
  let snapshot = "", total = null, idx = 0;
  while (total === null || idx < total) {
    const [st, data] = await client.request(
      "GET", "v2/servers/envelope",
      null, { chunk: idx, chunk_size: 2048, snapshot });
    if (st !== 200) throw new Error(`envelope failed: ${st}`);
    const d = data.data;
    snapshot = d.snapshot || snapshot;
    total = d.total_chunks;
    parts.push(unb64(d.chunk_data));
    idx += 1;
  }
  const blob = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let off = 0;
  for (const p of parts) { blob.set(p, off); off += p.length; }
  let env;
  try { env = JSON.parse(dec.decode(await gunzip(blob))); }
  catch { env = JSON.parse(dec.decode(blob)); }
  // Ed25519 验签（Workers/Node 的 WebCrypto 支持；不支持时跳过不阻断）
  try {
    const msg = enc.encode(
      `v${env.schema_version}|${env.version}|${env.issued_at}|` +
      bytesToHex(await sha256(enc.encode(env.payload))));
    const key = await crypto.subtle.importKey(
      "raw", hexToBytes(PUBLISHER_PUBKEY_HEX), { name: "Ed25519" },
      false, ["verify"]);
    const ok = await crypto.subtle.verify(
      { name: "Ed25519" }, key, unb64(env.signature), msg);
    if (!ok) console.warn("envelope signature verify failed, continuing");
  } catch (e) {
    console.warn("envelope verify skipped:", e.message);
  }
  return JSON.parse(dec.decode(unb64(env.payload))).locations;
}

export async function resolveLocation(client, loc, includeFallbacks = true,
                                      namePrefix = "PopVPN") {
  const available = loc.available_protocols || [];
  for (const proto of PROTOCOL_PREFERENCE) {
    if (available.length && !available.includes(proto)) continue;
    let st, data;
    for (const wait of [0, 20, 40, 60]) {
      if (wait) await new Promise((r) => setTimeout(r, wait * 1000));
      [st, data] = await client.request("POST", "v2/connect/resolve", {
        location_id: loc.location_id, mode: "auto",
        preferred_protocol: proto, strict_protocol: true,
      });
      if (st !== 429) break;
    }
    const d = (data && data.data) || {};
    if (st === 200 && d.primary_config) {
      const label = loc.location_id.replaceAll(":", "-");
      const proxies = [];
      try {
        proxies.push(configToMihomo(
          `${namePrefix}-${label}-${d.transport_key}`, d.primary_config));
      } catch (e) { console.warn("primary convert failed", e.message); }
      if (includeFallbacks) {
        for (const f of d.fallback_configs || []) {
          if (!(f.config || "").trim()) continue;
          try {
            proxies.push(configToMihomo(
              `${namePrefix}-${label}-${f.transport_key}-fb`, f.config));
          } catch { /* skip */ }
        }
      }
      if (proxies.length) return proxies;
    }
  }
  const [st, data] = await client.request("POST", "v2/connect/resolve",
    { location_id: loc.location_id, mode: "auto" });
  const d = (data && data.data) || {};
  if (st === 200 && d.primary_config) {
    const label = loc.location_id.replaceAll(":", "-");
    try {
      return [configToMihomo(
        `${namePrefix}-${label}-${d.transport_key}`, d.primary_config)];
    } catch { /* fall through */ }
  }
  console.warn(`resolve failed: ${loc.location_id}`);
  return [];
}

// ---------------- 配置转换（与 popvpn2clash.py 一致）----------------
function xrayJsonToMihomo(name, cfg) {
  const ob = cfg.outbounds.find((o) => o.tag === "proxy");
  const proto = ob.protocol;
  const ss = ob.streamSettings || {};
  const net = ss.network || "tcp", sec = ss.security || "none";
  if (proto === "shadowsocks") {
    const s = ob.settings.servers[0];
    return { name, type: "ss", server: s.address, port: s.port,
             cipher: s.method, password: s.password, udp: true };
  }
  const vnext = ob.settings.vnext[0], user = vnext.users[0];
  const p = { name, type: proto, server: vnext.address, port: vnext.port,
              uuid: user.id, udp: true };
  if (proto === "vmess") {
    p.alterId = user.alterId || 0;
    p.cipher = user.security || "auto";
  }
  if (user.flow) p.flow = user.flow;
  if (sec === "tls") {
    const tls = ss.tlsSettings || {};
    p.tls = true;
    if (tls.serverName) p.servername = tls.serverName;
    if (tls.fingerprint) p["client-fingerprint"] = tls.fingerprint;
    if (tls.allowInsecure) p["skip-cert-verify"] = true;
  } else if (sec === "reality") {
    const r = ss.realitySettings || {};
    p.tls = true;
    p.servername = r.serverName || "";
    p["client-fingerprint"] = r.fingerprint || "chrome";
    p["reality-opts"] = { "public-key": r.publicKey || "",
                          "short-id": r.shortId || "" };
  }
  if (net === "ws") {
    const ws = ss.wsSettings || {};
    p.network = "ws";
    p["ws-opts"] = { path: ws.path || "/", headers: ws.headers || {} };
  } else if (net === "grpc") {
    p.network = "grpc";
    p["grpc-opts"] = { "grpc-service-name":
                       (ss.grpcSettings || {}).serviceName || "" };
  } else if (net === "xhttp") {
    const x = ss.xhttpSettings || {};
    p.network = "xhttp";
    p["xhttp-opts"] = { path: x.path || "/", host: x.host || "",
                        mode: x.mode || "auto" };
  } else if (net !== "tcp") {
    p.network = net;
  }
  return p;
}

function shareUriToMihomo(name, uri) {
  const u = new URL(uri);
  const q = Object.fromEntries(u.searchParams);
  if (u.protocol === "ss:") {
    let userinfo = decodeURIComponent(u.username || "");
    if (!userinfo.includes(":")) {
      userinfo = dec.decode(unb64(
        userinfo.replaceAll("-", "+").replaceAll("_", "/")
        + "=".repeat(-userinfo.length % 4)));
    }
    const [method, password] = userinfo.split(/:(.*)/s).slice(0, 2);
    return { name, type: "ss", server: u.hostname, port: Number(u.port),
             cipher: method, password, udp: true };
  }
  if (u.protocol === "vmess:") {
    const v = JSON.parse(dec.decode(unb64(uri.slice(8))));
    const p = { name, type: "vmess", server: v.add, port: Number(v.port),
                uuid: v.id, alterId: Number(v.aid || 0),
                cipher: v.scy || "auto", udp: true };
    if (v.tls === "tls") { p.tls = true; if (v.sni) p.servername = v.sni; }
    if (v.net === "ws") {
      p.network = "ws";
      p["ws-opts"] = { path: v.path || "/",
                       headers: v.host ? { Host: v.host } : {} };
    } else if (v.net === "grpc") {
      p.network = "grpc";
      p["grpc-opts"] = { "grpc-service-name": v.path || "" };
    }
    return p;
  }
  if (u.protocol === "vless:" || u.protocol === "trojan:") {
    const type = u.protocol.slice(0, -1);
    const p = { name, type, server: u.hostname, port: Number(u.port),
                udp: true };
    if (type === "vless") {
      p.uuid = decodeURIComponent(u.username || "");
      if (q.flow) p.flow = q.flow;
    } else {
      p.password = decodeURIComponent(u.username || "");
    }
    const sec = q.security || "none";
    if (sec === "tls" || sec === "reality") {
      p.tls = true;
      p.servername = q.sni || "";
      if (q.fp) p["client-fingerprint"] = q.fp;
      if (sec === "reality") {
        p["reality-opts"] = { "public-key": q.pbk || "",
                              "short-id": q.sid || "" };
      }
    }
    const net = q.type || "tcp";
    if (net === "ws") {
      p.network = "ws";
      p["ws-opts"] = { path: q.path || "/",
                       headers: q.host ? { Host: q.host } : {} };
    } else if (net === "grpc") {
      p.network = "grpc";
      p["grpc-opts"] = { "grpc-service-name": q.serviceName || "" };
    } else if (net === "xhttp") {
      p.network = "xhttp";
      p["xhttp-opts"] = { path: q.path || "/", host: q.host || "",
                          mode: q.mode || "auto" };
    } else if (net !== "tcp") {
      p.network = net;
    }
    return p;
  }
  throw new Error(`unsupported share uri: ${u.protocol}`);
}

function configToMihomo(name, config) {
  config = config.trim();
  return config.startsWith("{")
    ? xrayJsonToMihomo(name, JSON.parse(config))
    : shareUriToMihomo(name, config);
}

// ---------------- 订阅格式输出 ----------------
function dumpYaml(obj, indent = 0) {
  const pad = "  ".repeat(indent), lines = [];
  if (Array.isArray(obj)) {
    for (const item of obj) {
      if (item && typeof item === "object") {
        const sub = dumpYaml(item, indent + 1);
        lines.push(`${pad}- ${sub[0].trim()}`, ...sub.slice(1));
      } else {
        lines.push(`${pad}- ${yamlScalar(item)}`);
      }
    }
  } else if (obj && typeof obj === "object") {
    for (const [k, v] of Object.entries(obj)) {
      if (v && typeof v === "object" && Object.keys(v).length) {
        lines.push(`${pad}${k}:`, ...dumpYaml(v, indent + 1));
      } else if (Array.isArray(v)) {
        lines.push(`${pad}${k}: []`);
      } else if (v && typeof v === "object") {
        lines.push(`${pad}${k}: {}`);
      } else {
        lines.push(`${pad}${k}: ${yamlScalar(v)}`);
      }
    }
  }
  return lines;
}
const yamlScalar = (v) => typeof v === "boolean" || typeof v === "number"
  ? String(v) : JSON.stringify(String(v));

function clashYaml(proxies) {
  const names = proxies.map((p) => p.name);
  const cfg = {
    "mixed-port": 7890, "allow-lan": false, mode: "rule",
    "log-level": "info", ipv6: true,
    dns: { enable: true, "enhanced-mode": "fake-ip",
           nameserver: ["https://dns.google/dns-query",
                        "https://cloudflare-dns.com/dns-query"] },
    proxies,
    "proxy-groups": [
      { name: "PopVPN", type: "select", proxies: ["PopVPN-Auto", ...names] },
      { name: "PopVPN-Auto", type: "url-test", proxies: names,
        url: "https://www.gstatic.com/generate_204", interval: 300 },
    ],
    rules: ["MATCH,PopVPN"],
  };
  return "# PopVPN 订阅，含节点凭证，不要分享\n"
    + dumpYaml(cfg).join("\n") + "\n";
}

function shareLink(p) {
  const name = encodeURIComponent(p.name);
  if (p.type === "ss") {
    const userinfo = b64url(enc.encode(`${p.cipher}:${p.password}`));
    return `ss://${userinfo}@${p.server}:${p.port}#${name}`;
  }
  if (p.type === "vmess") {
    const v = { v: "2", ps: p.name, add: p.server, port: String(p.port),
      id: p.uuid, aid: String(p.alterId || 0), scy: p.cipher || "auto",
      net: p.network || "tcp", type: "none", host: "", path: "",
      tls: "", sni: "" };
    if (p.tls) { v.tls = "tls"; v.sni = p.servername || ""; }
    if (p.network === "ws") {
      v.path = p["ws-opts"]?.path || "/";
      v.host = p["ws-opts"]?.headers?.Host || "";
    } else if (p.network === "grpc") {
      v.path = p["grpc-opts"]?.["grpc-service-name"] || "";
    }
    return "vmess://" + b64(enc.encode(JSON.stringify(v)));
  }
  if (p.type === "vless" || p.type === "trojan") {
    const user = encodeURIComponent(p.uuid || p.password || "");
    const q = {};
    if (p.type === "vless") {
      q.encryption = "none";
      if (p.flow) q.flow = p.flow;
    }
    const reality = p["reality-opts"] || {};
    if (reality["public-key"]) {
      q.security = "reality";
      q.pbk = reality["public-key"];
      if (reality["short-id"]) q.sid = reality["short-id"];
    } else {
      q.security = p.tls ? "tls" : "none";
    }
    if (p.servername) q.sni = p.servername;
    if (p["client-fingerprint"]) q.fp = p["client-fingerprint"];
    const net = p.network || "tcp";
    q.type = net;
    if (net === "ws") {
      q.path = p["ws-opts"]?.path || "/";
      const host = p["ws-opts"]?.headers?.Host;
      if (host) q.host = host;
    } else if (net === "grpc") {
      q.serviceName = p["grpc-opts"]?.["grpc-service-name"] || "";
    } else if (net === "xhttp") {
      q.path = p["xhttp-opts"]?.path || "/";
      if (p["xhttp-opts"]?.host) q.host = p["xhttp-opts"].host;
      if (p["xhttp-opts"]?.mode) q.mode = p["xhttp-opts"].mode;
    }
    const qs = Object.entries(q)
      .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
    return `${p.type}://${user}@${p.server}:${p.port}?${qs}#${name}`;
  }
  return null;
}

function singboxJson(proxies) {
  const outbounds = proxies.map((p) => {
    const o = { type: p.type === "ss" ? "shadowsocks" : p.type,
                tag: p.name, server: p.server, server_port: p.port };
    if (p.type === "ss") { o.method = p.cipher; o.password = p.password; }
    if (p.type === "vmess" || p.type === "vless") {
      o.uuid = p.uuid;
      if (p.type === "vmess") {
        o.alter_id = p.alterId || 0;
        o.security = p.cipher || "auto";
      }
      if (p.flow) o.flow = p.flow;
    }
    if (p.type === "trojan") o.password = p.password;
    const reality = p["reality-opts"] || {};
    if (p.tls || reality["public-key"]) {
      const tls = { enabled: true, server_name: p.servername || "" };
      if (p["skip-cert-verify"]) tls.insecure = true;
      if (p["client-fingerprint"]) {
        tls.utls = { enabled: true, fingerprint: p["client-fingerprint"] };
      }
      if (reality["public-key"]) {
        tls.reality = { enabled: true, public_key: reality["public-key"],
                        short_id: reality["short-id"] || "" };
      }
      o.tls = tls;
    }
    if (p.network === "ws") {
      o.transport = { type: "ws", path: p["ws-opts"]?.path || "/",
                      headers: p["ws-opts"]?.headers || {} };
    } else if (p.network === "grpc") {
      o.transport = { type: "grpc",
        service_name: p["grpc-opts"]?.["grpc-service-name"] || "" };
    }
    return o;
  });
  const tags = outbounds.map((o) => o.tag);
  outbounds.push(
    { type: "urltest", tag: "PopVPN-Auto", outbounds: tags,
      url: "https://www.gstatic.com/generate_204", interval: "5m" },
    { type: "selector", tag: "PopVPN",
      outbounds: ["PopVPN-Auto", ...tags], default: "PopVPN-Auto" },
    { type: "direct", tag: "direct" });
  return JSON.stringify({ outbounds, route: { final: "PopVPN" } },
                        null, 2) + "\n";
}

const FORMATS = {
  clash: [clashYaml, "text/yaml; charset=utf-8", "popvpn.yaml"],
  v2ray: [(ps) => b64(enc.encode(
            ps.map(shareLink).filter(Boolean).join("\n"))) + "\n",
          "text/plain; charset=utf-8", "popvpn.txt"],
  singbox: [singboxJson, "application/json; charset=utf-8", "popvpn.json"],
};

// ---------------- 刷新（Cron 调用）----------------
async function refresh(env) {
  const kv = env.POPVPN_KV;
  const state = JSON.parse((await kv.get("state")) || "{}");
  const client = new PopVPNClient({
    token: state.token || null,
    refreshToken: state.refresh_token || null,
    deviceId: env.POPVPN_DEVICE_ID, // 固定值，只占 1 台设备
    nonce: state.nonce || 0,
    platform: env.PLATFORM || "windows",
  });
  try {
    // 先用存的 token 验证；request() 内部会自动 refresh 一次
    let ok = false;
    if (client.token) {
      const [st] = await client.request("GET", "v1/account");
      ok = st === 200;
    }
    if (!ok) {
      // token 和 refresh 都失效才真正登录（同 device_id，不新增设备）
      await client.login(env.POPVPN_EMAIL, env.POPVPN_PASSWORD);
    }
    const locations = await fetchLocations(client);
    const wantedIds = (env.LOCATIONS
      ? env.LOCATIONS.split(",").map((s) => s.trim()).filter(Boolean)
      : DEFAULT_LOCATIONS);
    const byId = Object.fromEntries(locations.map((l) => [l.location_id, l]));
    const proxies = [], seen = new Set();
    for (const id of wantedIds) {
      const loc = byId[id];
      if (!loc) { console.warn("unknown location", id); continue; }
      for (const p of await resolveLocation(
             client, loc, env.NO_FALLBACKS !== "1")) {
        if (!seen.has(p.name)) { seen.add(p.name); proxies.push(p); }
      }
      await new Promise((r) => setTimeout(r, 1500)); // resolve 有限流
    }
    if (!proxies.length) throw new Error("no proxies resolved");
    await kv.put("cache", JSON.stringify(
      { updated_at: Date.now(), proxies }));
    console.log(`refreshed ${proxies.length} proxies`);
    return proxies.length;
  } finally {
    // 无论成败都保存 token/nonce，避免下次 nonce 落后或重复登录
    await kv.put("state", JSON.stringify({
      token: client.token, refresh_token: client.refreshToken,
      nonce: client.nonce,
    }));
  }
}

// ---------------- Worker 入口 ----------------
export default {
  async scheduled(event, env, ctx) {
    // Cron 有 15 分钟墙钟上限，直接 await 跑完整轮刷新
    await refresh(env);
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/healthz") return new Response("ok\n");
    const parts = url.pathname.split("/").filter(Boolean);
    if (parts.length !== 2 || parts[0] !== "sub"
        || !env.SUB_TOKEN || parts[1] !== env.SUB_TOKEN) {
      return new Response("not found\n", { status: 404 });
    }
    if (url.searchParams.get("refresh") === "1") {
      // 必须 await：waitUntil 在响应后最多续命 30 秒，而一轮刷新
      // （15 个地区 + 限流间隔）通常超过 30 秒，会被静默砍掉、缓存永远写不进去。
      // HTTP 请求在客户端保持连接时没有墙钟上限，页面会转 1~2 分钟，别关标签页。
      try {
        const n = await refresh(env);
        return new Response(`refresh ok: ${n} proxies\n`);
      } catch (e) {
        return new Response(`refresh failed: ${e.message}\n`,
                            { status: 502 });
      }
    }
    const fmt = (url.searchParams.get("format") || "clash").toLowerCase();
    if (!FORMATS[fmt]) {
      return new Response("format must be clash, v2ray or singbox\n",
                          { status: 400 });
    }
    let cacheRaw = await env.POPVPN_KV.get("cache");
    if (!cacheRaw) {
      // 首次无缓存时同步刷新一次（同上，不能靠 waitUntil 后台跑）
      try { await refresh(env); } catch { /* 下面统一回 503 */ }
      cacheRaw = await env.POPVPN_KV.get("cache");
      if (!cacheRaw) {
        return new Response(
          "nodes not ready yet, open ?refresh=1 to see the error\n",
          { status: 503 });
      }
    }
    const { proxies } = JSON.parse(cacheRaw);
    const [render, ctype, filename] = FORMATS[fmt];
    return new Response(render(proxies), {
      headers: {
        "Content-Type": ctype,
        "Cache-Control": "no-store",
        "Content-Disposition": `attachment; filename="${filename}"`,
        "profile-update-interval": "6",
      },
    });
  },
};
