import "@/theme/tokens.css";
import "@/theme/elements.css";
import "@/theme/shared.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { AppErrorBoundary } from "@/features/shell/AppErrorBoundary";
import { DialogHost } from "@/components/DialogHost";
import { ErrorLayer } from "@/components/ErrorLayer";
import { TooltipLayer } from "@/components/TooltipLayer";

const root = document.getElementById("root");
if (root === null) throw new Error("missing #root element");

createRoot(root).render(
  <StrictMode>
    <AppErrorBoundary>
      <DialogHost>
        <App />
      </DialogHost>
      <ErrorLayer />
      <TooltipLayer />
    </AppErrorBoundary>
  </StrictMode>,
);
