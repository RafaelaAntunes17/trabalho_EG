# Caravela — VS Code Extension

Editor support for `.cav` files, adapted from the professor's
[NB09 demonstration](https://github.com/nmacedo/el-material/tree/main/nb09-demo-no-lsp).
Uses the VS Code API directly, without LSP.

## Features

- Syntax highlighting.
- Lexical and syntax errors.
- Semantic errors with source locations where available.
- Backend analysis warnings and information messages.
- Outline of top-level declarations, with navigation.
- Control-flow and data-flow graph previews.
- Nau project generation, with interactive scene selection.

The language processors come from `Fase_I` and `Fase_II`.
The extension connects their results to the editor.

## Setup on Windows

Keep this extension inside the complete repository at
`Fase_II/vscode-caravela`.

Open PowerShell in this directory and run:

```powershell
npm.cmd install
npm.cmd run compile

py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ..\..\Fase_I\requirements.txt -r ..\requirements.txt
```

Graphs use the `@viz-js/viz` dependency.
A separate Graphviz executable is not required for editor previews.

## Launch

From the extension directory:

```powershell
code --new-window --extensionDevelopmentPath="$PWD"
```

In the Extension Development Host:

1. Open Settings.
2. Search for `@id:caravela.pythonPath`.
3. Set the absolute path to the Python executable in the environment
   where the requirements were installed, for example:

   `C:\path\to\trabalho_EG\Fase_II\vscode-caravela\.venv\Scripts\python.exe`

4. Run **Developer: Reload Window**.
5. Open a `.cav` file from `Fase_I/exemplos` or `Fase_II/exemplos`.

An existing Python environment with the required packages can also be used.

## Editor commands

Select the `.cav` code editor, then open the Command Palette
with Ctrl+Shift+P:

- **Caravela: Show Control Flow Graph** — choose a scene, template or pass.
- **Caravela: Show Data Flow Graph** — view declaration dependencies;
  unused declarations are highlighted.
- **Caravela: Generate Nau Project** — saves the current file and runs
  the backend in a terminal. Select a scene number if prompted.

Generated projects are written to `Fase_II/saida_nau/<filename>/`.
Generation may update files already in that directory.
The backend reports missing model or texture resources.
Open the generated `.xml` in Nau to inspect the rendered result.

Use Ctrl+Shift+M for Problems and the Explorer's Outline view
for declaration navigation.

## Suggested checks

- Remove a semicolon: a syntax error should appear.
- Reference an undeclared name: a semantic error should appear.
- Restore valid code: errors should clear; warnings may remain.
- Open `xadrez.cav`: inspect its nested-loop CFG and its DFG.
- Open `sistema_solar.cav`: generate scene 1 and inspect the output.

## Development and limitations

- After TypeScript changes, run `npm.cmd run compile` and reload the host.
- Python changes are picked up by subsequent analyzer calls.
- Graph previews are snapshots; run the command again after editing.
- Semantic validation stops at the first semantic error.
- Some semantic errors may fall back to line 1.
- Outline currently lists top-level declarations.
- Generation validates and writes files; it does not launch Nau.
- The generation terminal remains at the Python `>>>` prompt so its
  output can be reviewed. Type `exit()` to finish.