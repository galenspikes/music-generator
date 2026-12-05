import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "@shared/theme.css";
import "./styles.css";

const start = () => createRoot(document.getElementById("root")).render(<App />);

// The serverless build (vite --mode browser) answers /api/* in the page:
// install that before the first render so no request can go out first.
// In the server build this branch (and the engine) is compiled away.
if (import.meta.env.MODE === "browser") {
  import("@shared/browser-engine/install.js").then((m) => {
    m.installBrowserEngine();
    start();
  });
} else {
  start();
}
