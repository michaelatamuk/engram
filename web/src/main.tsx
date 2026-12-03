import { render } from "preact";

import { App } from "./app";
import { applyTheme } from "./store";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/app.css";

applyTheme();

const root = document.getElementById("app");
if (root) {
  render(<App />, root);
}
