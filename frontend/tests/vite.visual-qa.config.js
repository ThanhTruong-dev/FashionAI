import { fileURLToPath } from "node:url";
import config from "../vite.config.js";

const repoRoot = fileURLToPath(new URL("../../", import.meta.url)).replaceAll("\\", "/").replace(/\/$/, "");
export default {
  ...config,
  root: fileURLToPath(new URL("../", import.meta.url)),
  define: { "import.meta.env.QA_REPO_ROOT": JSON.stringify(repoRoot) },
  server: { ...config.server, host: "127.0.0.1", port: 3007, strictPort: true, fs: { allow: [repoRoot] }, proxy: { "/api": {target:"http://127.0.0.1:5000",changeOrigin:true} } },
};
