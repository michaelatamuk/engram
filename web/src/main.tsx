import { render } from "preact";

import { App } from "./app";
import { applyTheme } from "./store";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/app/01-shell.css";
import "./styles/app/02-controls.css";
import "./styles/app/03-notes.css";
import "./styles/app/04-palette.css";
import "./styles/app/05-results.css";
import "./styles/app/06-editor.css";
import "./styles/app/07-markdown.css";
import "./styles/app/08-graph.css";
import "./styles/app/09-board.css";
import "./styles/capture.css";
import "./styles/settings.css";
import "./styles/mobile.css";
import "./styles/reading.css";

applyTheme();

const root = document.getElementById("app");
if (root) {
  render(<App />, root);
}
