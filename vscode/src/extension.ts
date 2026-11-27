import { execFile } from "child_process";
import * as vscode from "vscode";

type Issue = { code: string; severity: string; message: string };
type Page = { page: number; trust: string; script: string; engine: string; text: string; repairs: Record<string, number>; issues: Issue[] };
type Doc = { path: string; trust: string; summary: Record<string, number>; pages: Page[] };

const cfg = () => vscode.workspace.getConfiguration("trueglyph");

function run(args: string[], input?: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = execFile(cfg().get<string>("cli", "trueglyph"), args,
      { maxBuffer: 256 * 1024 * 1024, encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } },
      (err, stdout, stderr) => err ? reject(new Error(stderr || err.message)) : resolve(stdout));
    if (input !== undefined) { child.stdin?.end(input, "utf8"); }
  });
}

function langArgs(): string[] {
  const lang = cfg().get<string>("lang", "");
  return lang ? ["--lang", lang] : [];
}

const COLORS: Record<string, string> = { high: "#2e7d32", medium: "#b26a00", low: "#c62828", none: "#555" };
const esc = (s: string) => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));

function report(doc: Doc): string {
  const pages = doc.pages.map(p => `
    <section>
      <h3><span class="badge" style="background:${COLORS[p.trust]}">${p.trust}</span> Page ${p.page}
        <small>${esc(p.script)} · via ${esc(p.engine)}</small></h3>
      ${p.issues.length ? `<ul>${p.issues.map(i => `<li><b>${esc(i.severity)}</b>: ${esc(i.message)}</li>`).join("")}</ul>` : "<p>No problems found.</p>"}
      ${Object.keys(p.repairs).length ? `<p class="rep">Repaired: ${Object.entries(p.repairs).map(([k, v]) => `${esc(k)} (${v})`).join(", ")}</p>` : ""}
      <details><summary>Text</summary><pre>${esc(p.text)}</pre></details>
    </section>`).join("");
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body{font-family:var(--vscode-font-family);color:var(--vscode-foreground);padding:0 16px}
    .badge{color:#fff;border-radius:4px;padding:2px 8px;font-size:12px;text-transform:uppercase}
    small{opacity:.7;font-weight:normal} pre{white-space:pre-wrap;font-size:14px} .rep{opacity:.8}
    section{border-bottom:1px solid var(--vscode-panel-border);padding:6px 0}
  </style></head><body>
    <h2>${esc(doc.path.split(/[\\/]/).pop() || doc.path)}: <span class="badge" style="background:${COLORS[doc.trust]}">${doc.trust}</span></h2>
    <p>${Object.entries(doc.summary).filter(([, n]) => n).map(([k, n]) => `${n} page(s) ${k}`).join(" · ")}</p>
    <p><i>high</i>: use it · <i>medium</i>: verify exact quotes · <i>low</i>: do not quote or index · <i>none</i>: no usable text</p>
    ${pages}</body></html>`;
}

export function activate(context: vscode.ExtensionContext) {
  // Copilot agent mode (and any VS Code MCP client) gets read_pdf and check_text.
  const lm = (vscode as any).lm;
  if (lm?.registerMcpServerDefinitionProvider && (vscode as any).McpStdioServerDefinition) {
    context.subscriptions.push(lm.registerMcpServerDefinitionProvider("trueglyph", {
      provideMcpServerDefinitions: async () => [
        new (vscode as any).McpStdioServerDefinition("TrueGlyph", cfg().get<string>("mcpCommand", "trueglyph-mcp"), [])
      ]
    }));
  }

  context.subscriptions.push(vscode.commands.registerCommand("trueglyph.checkPdf", async (uri?: vscode.Uri) => {
    uri = uri ?? (await vscode.window.showOpenDialog({ filters: { PDF: ["pdf"] } }))?.[0];
    if (!uri) { return; }
    const args = ["read", uri.fsPath, "--json", ...langArgs(), ...(cfg().get<boolean>("ocr", true) ? [] : ["--no-ocr"])];
    try {
      const doc: Doc = await vscode.window.withProgress(
        { location: vscode.ProgressLocation.Notification, title: "TrueGlyph: reading PDF..." },
        async () => JSON.parse(await run(args)));
      const panel = vscode.window.createWebviewPanel("trueglyph", `TrueGlyph: ${uri.path.split("/").pop()}`, vscode.ViewColumn.Beside, {});
      panel.webview.html = report(doc);
    } catch (e: any) {
      vscode.window.showErrorMessage(`TrueGlyph failed: ${e.message}. Is it installed? (pip install trueglyph)`);
    }
  }));

  context.subscriptions.push(vscode.commands.registerCommand("trueglyph.checkSelection", async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.selection.isEmpty) { return; }
    const text = editor.document.getText(editor.selection);
    try {
      const r = JSON.parse(await run(["check", "-", "--repair", ...langArgs()], text));
      const issues = (r.issues as Issue[]).map(i => i.code).join(", ") || "none";
      const msg = `TrueGlyph: ${r.trust.toUpperCase()} (${r.script}). Issues: ${issues}.`;
      if (r.text !== undefined && r.text.trim() !== text.trim()) {
        const pick = await vscode.window.showInformationMessage(`${msg} Repaired version: ${r.repaired_trust}.`, "Replace with repaired text");
        if (pick) { await editor.edit(e => e.replace(editor.selection, r.text.replace(/\n$/, ""))); }
      } else {
        vscode.window.showInformationMessage(msg);
      }
    } catch (e: any) {
      vscode.window.showErrorMessage(`TrueGlyph failed: ${e.message}`);
    }
  }));
}

export function deactivate() { }
