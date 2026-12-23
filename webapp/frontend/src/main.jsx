import React from "react";
import { createRoot } from "react-dom/client";
import { installBrowserEngine } from "@shared/browser-engine/install.js";
import App from "./App.jsx";
import "@shared/theme.css";
import "./styles.css";

// The engine answers /api/* in the page: install it before the first render, so
// no request can go out first.
installBrowserEngine();
createRoot(document.getElementById("root")).render(<App />);
