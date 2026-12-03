import { createRoot } from "react-dom/client";
import App from "./app/App";
import "@fontsource-variable/source-sans-3/wght.css";
import "./styles/index.css";

createRoot(document.getElementById("root")!).render(<App />);
