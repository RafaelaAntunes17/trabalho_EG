import * as vscode from "vscode";
import { spawn } from "node:child_process";
import { setTimeout, clearTimeout } from "node:timers";
import { instance } from "@viz-js/viz";

// Records emitted by the shared Python/Lark front end. Source positions are one-based.
interface PythonDiagnostic {
  message: string;
  phase: string;
  code: string;
  line: number;
  column: number;
  end_line: number;
  end_column: number;
  severity: string;
}

// A symbol has a full declaration range and a narrower name selection range.
interface PythonSymbol {
  name: string;
  detail: string;
  line: number;
  column: number;
  end_line: number;
  end_column: number;
  name_line: number;
  name_column: number;
  name_end_line: number;
  name_end_column: number;
}

const languageId = "caravela";

/** Register diagnostics and document symbols directly through the VS Code API. */
export function activate(context: vscode.ExtensionContext) {
  const diagnostics = vscode.languages.createDiagnosticCollection(languageId);
  const pending = new Map<string, ReturnType<typeof setTimeout>>();
  context.subscriptions.push(diagnostics);
 context.subscriptions.push(
  vscode.commands.registerCommand(
    "caravela.showCFG", () => showGraph(context, "cfg"),
  ),
  vscode.commands.registerCommand(
    "caravela.showDFG", () => showGraph(context, "dfg"),
  ),
);

  // Debounce edits so each keystroke does not launch a new Python process.
  function scheduleAnalysis(document: vscode.TextDocument) {
    if (document.languageId !== languageId) return;

    const uri = document.uri.toString();
    const oldTimer = pending.get(uri);
    if (oldTimer) clearTimeout(oldTimer);

    pending.set(uri, setTimeout(() => {
      pending.delete(uri);
      analyzeDocument(document, context, diagnostics);
    }, 200));
  }

  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(scheduleAnalysis),
    vscode.workspace.onDidChangeTextDocument(event => scheduleAnalysis(event.document)),
    vscode.workspace.onDidCloseTextDocument(document => {
      const uri = document.uri.toString();
      const timer = pending.get(uri);
      if (timer) clearTimeout(timer);
      pending.delete(uri);
      diagnostics.delete(document.uri);
    }),
    vscode.languages.registerDocumentSymbolProvider(languageId, {
      provideDocumentSymbols: document => outlineSymbols(document, context),
    }),
  );

  for (const document of vscode.workspace.textDocuments) {
    scheduleAnalysis(document);
  }
}

// Both editor features use the same one-shot protocol: text in, JSON out.
function runAnalyzer(document: vscode.TextDocument, context: vscode.ExtensionContext, args: string[] = []): Promise<string> {
  const pythonPath = vscode.workspace.getConfiguration("caravela").get<string>("pythonPath", "python");
  const analyzerPath = context.asAbsolutePath("core/frontend.py");
  return new Promise((resolve, reject) => {
    const process = spawn(pythonPath, [analyzerPath, ...args]);
    let stdout = "";
    let stderr = "";
    process.stdout.setEncoding("utf8").on("data", chunk => stdout += chunk);
    process.stderr.setEncoding("utf8").on("data", chunk => stderr += chunk);
    process.on("error", reject);
    process.on("close", code => code === 0
      ? resolve(stdout)
      : reject(new Error(stderr || `Analyzer exited with code ${code}`)));
    process.stdin.end(document.getText());
  });
}

/** Ask Python for declarations and convert them to VS Code document symbols. */
async function outlineSymbols(document: vscode.TextDocument, context: vscode.ExtensionContext): Promise<vscode.DocumentSymbol[]> {
  const version = document.version;
  try {
    const items = JSON.parse(await runAnalyzer(document, context, ["--symbols"])) as PythonSymbol[];
    if (document.isClosed || document.version !== version) return [];
    return items.map(item => new vscode.DocumentSymbol(
      item.name, item.detail, vscode.SymbolKind.Variable,
      new vscode.Range(item.line - 1, item.column - 1, item.end_line - 1, item.end_column - 1),
      new vscode.Range(item.name_line - 1, item.name_column - 1,
        item.name_end_line - 1, item.name_end_column - 1),
    ));
  } catch {
    return [];
  }
}

/** Run lexical, syntactic, and semantic checks and publish their diagnostics. */
async function analyzeDocument(document: vscode.TextDocument, context: vscode.ExtensionContext, collection: vscode.DiagnosticCollection) {
  const version = document.version;
  try {
    const items = JSON.parse(await runAnalyzer(document, context)) as PythonDiagnostic[];
    if (document.isClosed || document.version !== version) return;
    const converted = items.map(item => {
      const start = new vscode.Position(item.line - 1, item.column - 1);
      const end = new vscode.Position(item.end_line - 1, item.end_column - 1);
      const diagnostic = new vscode.Diagnostic(
        new vscode.Range(start, end),
        item.message,
        item.severity === "warning" ? vscode.DiagnosticSeverity.Warning : item.severity === "info" ? vscode.DiagnosticSeverity.Information :  vscode.DiagnosticSeverity.Error,
      );
      diagnostic.source = `Caravela ${item.phase}`;
      diagnostic.code = item.code;
      return diagnostic;
    });
    collection.set(document.uri, converted);
  } catch (error) {
    vscode.window.showErrorMessage(`Caravela analyzer failed: ${String(error)}`);
  }
}
async function generateNau(context: vscode.ExtensionContext) {
  const document = vscode.window.activeTextEditor?.document;

  if (!document || document.languageId !== languageId) {
    vscode.window.showErrorMessage("Open a Caravela (.cav) file first.");
    return;
  }

  if (document.isUntitled || document.uri.scheme !== "file") {
    vscode.window.showErrorMessage("Save the Caravela file first.");
    return;
  }

  if (!(await document.save())) return;

  const pythonPath = vscode.workspace
    .getConfiguration("caravela")
    .get<string>("pythonPath", "python");

  const backend = vscode.Uri.joinPath(context.extensionUri, "..");

  const terminal = vscode.window.createTerminal({
    name: "Caravela: Generate Nau",
    shellPath: pythonPath,
    shellArgs: [
      "-i", "-X", "utf8",
      vscode.Uri.joinPath(backend, "transformacao.py").fsPath,
      document.uri.fsPath,
    ],
    cwd: backend.fsPath,
  });

  terminal.show();
}

async function showGraph(
  context: vscode.ExtensionContext,
  kind: "cfg" | "dfg",
) {
  const document = vscode.window.activeTextEditor?.document;

  if (!document || document.languageId !== languageId) {
    vscode.window.showErrorMessage("Open a Caravela (.cav) file first.");
    return;
  }

  try {
    const graphs = JSON.parse(
      await runAnalyzer(document, context, [`--${kind}`]),
    ) as Array<{ name: string; dot: string }>;

    if (graphs.length === 0) {
      vscode.window.showInformationMessage("No graphs in this program.");
      return;
    }

    const choices = graphs.map(graph => ({
      label: graph.name,
      dot: graph.dot,
    }));

    const selected = choices.length === 1
      ? choices[0]
      : await vscode.window.showQuickPick(choices, {
          placeHolder: "Choose a graph",
        });

    if (!selected) return;

    const renderer = await instance();
    const svg = renderer.renderString(selected.dot, { format: "svg" });

    const panel = vscode.window.createWebviewPanel(
      "caravelaGraph",
      `${kind.toUpperCase()}: ${selected.label}`,
      vscode.ViewColumn.Beside,
      { enableScripts: false },
    );

    panel.webview.html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; style-src 'unsafe-inline';">
  <style>
    body { background: white; padding: 16px; }
    svg { max-width: 100%; height: auto; }
  </style>
</head>
<body>${svg}</body>
</html>`;
  } catch (error) {
    vscode.window.showErrorMessage(
      `Caravela graph failed: ${String(error)}`,
    );
  }
}
