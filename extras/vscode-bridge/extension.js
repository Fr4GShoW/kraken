// Kraken AI Bridge — status-bar button for terminal bridged mode.
// Plain JS, no dependencies: packaged into a .vsix by `kraken vscode setup`.
const vscode = require("vscode");
const http = require("http");
const path = require("path");
const fs = require("fs");

let item;
let term;

function cfg() { return vscode.workspace.getConfiguration("kraken"); }

function get(url, timeout = 3000) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout }, (res) => {
      let body = "";
      res.on("data", (c) => (body += c));
      res.on("end", () => { try { resolve(JSON.parse(body)); } catch { resolve(null); } });
    });
    req.on("error", () => resolve(null));
    req.on("timeout", () => { req.destroy(); resolve(null); });
  });
}

function post(url) {
  return new Promise((resolve) => {
    const req = http.request(url, { method: "POST", timeout: 3000 }, (res) => { res.resume(); res.on("end", resolve); });
    req.on("error", resolve); req.end();
  });
}

function krakenBin() {
  const root = cfg().get("root");
  const exe = process.platform === "win32" ? "kraken.cmd" : "kraken";
  if (root) {
    const p = path.join(root, "bin", exe);
    if (fs.existsSync(p)) return p;
  }
  return exe; // fall back to PATH
}

async function ensureServer() {
  const url = cfg().get("serverUrl");
  if (await get(`${url}/health`)) return true;
  return vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: "Kraken: starting server…" },
    async () => {
      const t = vscode.window.createTerminal({ name: "Kraken Server", hideFromUser: true });
      t.sendText(`"${krakenBin()}" start --quiet`);
      for (let i = 0; i < 60; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        if (await get(`${url}/health`)) { t.dispose(); return true; }
      }
      t.show();
      return false;
    });
}

async function openChat(query) {
  // Agent mode is required so Chat can call MCP tools.
  const attempts = [
    ["workbench.action.chat.open", { query, mode: "agent" }],
    ["workbench.action.chat.open", { query }],
  ];
  for (const [cmd, arg] of attempts) {
    try { await vscode.commands.executeCommand(cmd, arg); return true; } catch { /* try next */ }
  }
  return false;
}

async function start() {
  if (!(await ensureServer())) {
    vscode.window.showErrorMessage("Kraken server did not start — run `kraken doctor`.");
    return;
  }
  if (!term || term.exitStatus !== undefined) {
    term = vscode.window.createTerminal({
      name: "Kraken Bridge",
      shellPath: krakenBin(),
      shellArgs: ["terminal"],
      env: { KRAKEN_SERVER: cfg().get("serverUrl") },
      iconPath: new vscode.ThemeIcon("terminal"),
    });
  }
  term.show(false);
  const ok = await openChat(cfg().get("bridgePrompt"));
  if (!ok) vscode.window.showWarningMessage("Could not open Chat — open it in Agent mode and ask it to call terminal_wait_for_prompt.");
  setState(true);
}

async function stop() {
  await post(`${cfg().get("serverUrl")}/api/terminal/end`);
  if (term) { term.dispose(); term = undefined; }
  setState(false);
}

async function models() {
  for (const cmd of ["workbench.action.chat.manage", "github.copilot.chat.manageModels", "workbench.action.chat.openModelPicker"]) {
    try { await vscode.commands.executeCommand(cmd); return; } catch { /* next */ }
  }
  vscode.window.showInformationMessage("Open Chat → model picker → Manage Models… to add Anthropic, OpenAI and Gemini keys.");
}

function setState(on) {
  item.text = on ? "$(debug-stop) Kraken Bridge" : "$(terminal) Kraken Bridge";
  item.tooltip = on ? "Kraken bridged mode is on — click to exit" : "Enter Kraken terminal bridged mode";
  item.command = on ? "kraken.bridge.stop" : "kraken.bridge.start";
  item.backgroundColor = on ? new vscode.ThemeColor("statusBarItem.warningBackground") : undefined;
}

function activate(ctx) {
  item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  setState(false);
  item.show();
  ctx.subscriptions.push(
    item,
    vscode.commands.registerCommand("kraken.bridge.start", start),
    vscode.commands.registerCommand("kraken.bridge.stop", stop),
    vscode.commands.registerCommand("kraken.bridge.models", models),
    vscode.commands.registerCommand("kraken.bridge.mcp", () => vscode.commands.executeCommand("workbench.mcp.listServer")),
    vscode.window.onDidCloseTerminal((t) => { if (t === term) { term = undefined; setState(false); } }),
    // `code --open-url vscode://kraken-ai.kraken-bridge/start` (used by `kraken vscode bridge`)
    vscode.window.registerUriHandler({
      handleUri(uri) {
        if (uri.path === "/start") start();
        else if (uri.path === "/stop") stop();
        else if (uri.path === "/models") models();
      },
    }),
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
