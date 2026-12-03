import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const script = resolve(here, "../../scripts/e2e_server.py");
const python =
  process.env.PYTHON || (process.platform === "win32" ? "py" : "python3");

const child = spawn(python, [script], { stdio: "inherit" });
child.on("exit", (code) => process.exit(code ?? 1));
