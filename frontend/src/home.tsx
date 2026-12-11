import React from "react";
import ReactDOM from "react-dom/client";
import { HomeApp } from "@/features/landing/HomeApp";
import "@/styles/index.css";

const root = document.getElementById("root")!;
const app = <React.StrictMode><HomeApp /></React.StrictMode>;
// The HTML was rendered at build time (scripts/prerender.mjs): hydrate it rather than draw it again.
if (root.firstElementChild) ReactDOM.hydrateRoot(root, app);
else ReactDOM.createRoot(root).render(app);
