import { render } from "preact";

import { App } from "./app";
import { applyTheme } from "./store";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/app.css";
import "./styles/capture.css";
import "./styles/settings.css";
import "./styles/mobile.css";
import "./styles/reading.css";

applyTheme();

const root = document.getElementById("app");
if (root) {
  render(<App />, root);
}
